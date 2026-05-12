import json
import re
from typing import Any, Dict, List, Optional

from openai import OpenAI, OpenAIError

from config import MODEL, OPENAI_API_KEY, TEMP_ANALYZER, TEMP_CLASSIFIER, TEMP_WRITER
from prompts import (
    CLASSIFIER_JSON_SCHEMA,
    GUARDRAIL_SYSTEM,
    RESPONSE_ANALYZER_PROMPT,
    RESPONSE_ANALYZER_SCHEMA,
    SUMMARY_SYSTEM,
    build_full_classifier_prompt,
    get_writer_system_prompt,
)

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    if not OPENAI_API_KEY:
        raise ValueError("OPENAI_API_KEY не найден в .env файле")
    global _client
    if _client is None:
        _client = OpenAI(api_key=OPENAI_API_KEY)
    return _client


def _max_tokens_kwargs(value: int) -> Dict[str, int]:
    if MODEL.lower().startswith("gpt-5"):
        return {"max_completion_tokens": value}
    return {"max_tokens": value}


def calculate_bfl_formula(
    income: float | None,
    dependents: int = 0,
    total_debt: float | None = None,
) -> Dict[str, Any]:
    if income is None or total_debt is None:
        return {"result": None, "comparison": "Нет данных", "recommendation": None}

    pm = 20000
    dependent_cost = 15000
    monthly_surplus = max(0, income - pm - (dependents * dependent_cost))
    affordable = monthly_surplus * 60 * 0.7

    if affordable <= total_debt:
        return {
            "result": round(affordable, 2),
            "comparison": f"{affordable:,.0f} ≤ {total_debt:,.0f}",
            "recommendation": "BFL_RI",
        }

    return {
        "result": round(affordable, 2),
        "comparison": f"{affordable:,.0f} > {total_debt:,.0f}",
        "recommendation": "BFL_RD",
    }


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        digits = re.sub(r"[^\d.,]", "", value).replace(",", ".")
        if not digits:
            return None
        try:
            return float(digits)
        except ValueError:
            return None
    return None


def _resolve_bfl_inputs(anketa: dict, extracted_data: dict) -> tuple[float | None, int, float | None]:
    income_keys = ("income_monthly_net", "monthly_salary", "income", "net_income")
    debt_keys = ("total_debt", "debt_total", "total_debt_amount", "desired_amount")

    income = None
    for key in income_keys:
        for source in (extracted_data, anketa):
            if key in source:
                income = _to_float(source[key])
                if income is not None:
                    break
        if income is not None:
            break

    dependents = 0
    if extracted_data.get("dependents_count") is not None:
        dependents = int(_to_float(extracted_data["dependents_count"]) or 0)
    elif anketa.get("has_dependents") is True:
        dependents = 1

    total_debt = None
    for key in debt_keys:
        for source in (extracted_data, anketa):
            if key in source:
                total_debt = _to_float(source[key])
                if total_debt is not None:
                    break
        if total_debt is not None:
            break

    return income, dependents, total_debt


def _apply_bfl_formula_to_state(current_state: dict, anketa: dict) -> None:
    extracted_data = current_state.get("extracted_data", {})
    income, dependents, total_debt = _resolve_bfl_inputs(anketa, extracted_data)
    formula = calculate_bfl_formula(income, dependents, total_debt)
    current_state["bfl_formula"] = formula

    recommendation = formula.get("recommendation")
    selected_case = current_state.get("selected_case")
    if not recommendation or selected_case not in ("BFL_RI", "BFL_RD"):
        return

    if selected_case == recommendation:
        return

    previous_reason = current_state.get("reason", "")
    current_state["selected_case"] = recommendation
    suffix = f"скорректировано по формуле BFL: {formula['comparison']}"
    current_state["reason"] = f"{previous_reason}; {suffix}".strip("; ").strip()


def extract_json(text: str) -> dict:
    """Надёжный парсер JSON из ответа с CoT"""
    try:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return json.loads(match.group(0))
    except (json.JSONDecodeError, AttributeError):
        pass
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Не удалось распарсить JSON: {exc}") from exc


def _format_classifier_user_content(anketa: dict) -> str:
    content = f"Анкета клиента:\n{json.dumps(anketa, ensure_ascii=False, indent=2)}"
    income, dependents, total_debt = _resolve_bfl_inputs(anketa, {})
    formula = calculate_bfl_formula(income, dependents, total_debt)
    if formula.get("recommendation"):
        content += (
            f"\n\nПредрасчёт BFL: {formula['comparison']}, "
            f"рекомендация {formula['recommendation']}."
        )
    return content


def create_anketa_summary(anketa: dict) -> str:
    client = _get_client()
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SUMMARY_SYSTEM},
            {"role": "user", "content": json.dumps(anketa, ensure_ascii=False, indent=2)},
        ],
        temperature=0.3,
    )
    return resp.choices[0].message.content.strip()


def classify_case(anketa: dict) -> dict:
    client = _get_client()
    messages = [
        {"role": "system", "content": build_full_classifier_prompt()},
        {"role": "user", "content": _format_classifier_user_content(anketa)},
    ]

    resp = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=TEMP_CLASSIFIER,
        response_format={"type": "json_schema", "json_schema": CLASSIFIER_JSON_SCHEMA},
    )
    return json.loads(resp.choices[0].message.content)


def analyze_user_response(user_message: str, selected_case: str, current_state: dict) -> dict:
    client = _get_client()
    prompt = RESPONSE_ANALYZER_PROMPT.format(
        selected_case=selected_case,
        current_state=json.dumps(current_state, ensure_ascii=False, indent=2),
        user_message=user_message,
    )

    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": prompt}],
        temperature=TEMP_ANALYZER,
        response_format={"type": "json_schema", "json_schema": RESPONSE_ANALYZER_SCHEMA},
    )
    return json.loads(resp.choices[0].message.content)


def generate_response(system_prompt: str, chat_history: List[Dict]) -> str:
    """Генерация ответа по последним сообщениям истории (до 80 реплик)."""
    recent_history = list(chat_history[-80:])
    messages = [{"role": "system", "content": system_prompt}] + recent_history

    client = _get_client()
    resp = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=TEMP_WRITER,
        **_max_tokens_kwargs(1200),
    )
    return resp.choices[0].message.content.strip()


def guardrail(message: str) -> str:
    """Guardrail — проверка на запрещённые обещания"""
    try:
        client = _get_client()
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "system", "content": GUARDRAIL_SYSTEM.format(assistant_message=message)}],
            temperature=0.0,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "guardrail_check",
                    "schema": {
                        "type": "object",
                        "properties": {
                            "status": {"type": "string", "enum": ["ok", "fixed", "blocked"]},
                            "message": {"type": "string"},
                        },
                        "required": ["status", "message"],
                        "additionalProperties": False,
                    },
                },
            },
        )
        result = json.loads(resp.choices[0].message.content)

        if result["status"] == "blocked":
            return "К сожалению, я не могу продолжить в этом направлении. Давайте вернёмся к вашему вопросу по кредиту."
        return result["message"]
    except (json.JSONDecodeError, KeyError, OpenAIError):
        return message


def process_user_message(
    anketa: dict,
    user_message: str,
    chat_history: List[Dict],
    current_state: Optional[Dict] = None,
) -> Dict:
    if current_state is None:
        current_state = {}

    client_name = anketa.get("full_name") or anketa.get("name", "Клиент")

    if not current_state.get("selected_case"):
        case_data = classify_case(anketa)
        current_state.update(case_data)
        current_state["anketa_summary"] = create_anketa_summary(anketa)
        _apply_bfl_formula_to_state(current_state, anketa)

    analysis = analyze_user_response(user_message, current_state["selected_case"], current_state)

    if analysis.get("extracted_facts"):
        current_state.setdefault("extracted_data", {}).update(analysis["extracted_facts"])
    _apply_bfl_formula_to_state(current_state, anketa)

    system_prompt = get_writer_system_prompt(
        case_data=current_state,
        anketa_summary=current_state.get("anketa_summary", ""),
        client_name=client_name,
        current_state=current_state,
        analysis=analysis,
        chat_history=chat_history,
    )

    raw_message = generate_response(
        system_prompt=system_prompt,
        chat_history=chat_history,
    )
    final_message = guardrail(raw_message)

    return {
        "message": final_message,
        "current_state": current_state,
        "analysis": analysis,
        "selected_case": current_state["selected_case"],
        "ready_for_offer": analysis.get("ready_for_offer", False),
    }
