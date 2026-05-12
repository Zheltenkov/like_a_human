from typing import Dict

from config import MAX_DIALOG_MESSAGES


def init_dialog_state(anketa: dict) -> dict:
    """Инициализация начального состояния диалога"""
    return {
        "selected_case": None,
        "anketa_summary": None,
        "extracted_data": {},
        "dialog_stage": "qualification",
        "message_count": 0,
        "last_objection": None,
    }


def update_dialog_state(current_state: dict, analysis: dict) -> dict:
    """Обновление состояния после каждого сообщения клиента"""
    state = current_state.copy()

    extracted_facts = analysis.get("extracted_facts") or {}
    if extracted_facts:
        state.setdefault("extracted_data", {}).update(extracted_facts)

    state["message_count"] = state.get("message_count", 0) + 1

    if analysis.get("has_objection"):
        state["last_objection"] = {
            "type": analysis.get("objection_type"),
            "details": analysis.get("objection_details"),
        }

    if analysis.get("ready_for_offer"):
        state["dialog_stage"] = "offer"
    elif state["message_count"] >= MAX_DIALOG_MESSAGES:
        state["dialog_stage"] = "closed"

    return state


def should_close_dialog(state: dict, analysis: dict) -> bool:
    """Проверка, можно ли завершать диалог"""
    if analysis.get("ready_for_offer"):
        return True
    if state.get("message_count", 0) >= MAX_DIALOG_MESSAGES:
        return True
    return False
