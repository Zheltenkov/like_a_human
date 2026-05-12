from __future__ import annotations
import hmac
import json
import os
from datetime import datetime
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

# ====================== ИМПОРТ НАШЕЙ ЛОГИКИ ======================
from core import process_user_message
from state import init_dialog_state, update_dialog_state, should_close_dialog
from logger import log_dialog, log_summary

# ====================== НАСТРОЙКИ ======================
ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

st.set_page_config(
    page_title="MBK Simple Bot",
    page_icon="💬",
    layout="wide",
)


def _read_env_value(name: str) -> str | None:
    return os.getenv(name) or os.getenv(f"$env:{name}")


def require_static_auth() -> None:
    if st.session_state.get("is_authenticated"):
        return

    expected_user = _read_env_value("MBK_AUTH_USERNAME") or _read_env_value("MBK_DEPLOY_USER")
    expected_password = _read_env_value("MBK_AUTH_PASSWORD") or _read_env_value("MBK_DEPLOY_PASSWORD")

    st.title("Авторизация")

    if not expected_user or not expected_password:
        st.error("Не настроены MBK_AUTH_USERNAME/MBK_AUTH_PASSWORD или MBK_DEPLOY_USER/MBK_DEPLOY_PASSWORD")
        st.stop()

    with st.form("static_auth_form"):
        login = st.text_input("Логин")
        password = st.text_input("Пароль", type="password")
        submitted = st.form_submit_button("Войти", type="primary")

    if submitted:
        is_valid_login = hmac.compare_digest(login, expected_user)
        is_valid_password = hmac.compare_digest(password, expected_password)

        if is_valid_login and is_valid_password:
            st.session_state.is_authenticated = True
            st.rerun()

        st.error("Неверный логин или пароль")

    st.stop()


def require_openai_key() -> None:
    if not _read_env_value("OPENAI_API_KEY"):
        st.error("Не настроен OPENAI_API_KEY в .env")
        st.stop()


require_static_auth()
require_openai_key()

# ====================== SESSION STATE ======================
if "session_id" not in st.session_state:
    st.session_state.session_id = f"ui_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

for key in ["state", "history", "anketa", "applied_form", "turn_records"]:
    if key not in st.session_state:
        st.session_state[key] = {} if key in ["state", "anketa", "applied_form"] else []

# ====================== SIDEBAR ======================
with st.sidebar:
    st.header("MBK Simple Bot")
    st.caption("Александр • Простая версия")

    if st.button("🔄 Сбросить диалог", use_container_width=True):
        for key in ["state", "history", "anketa", "applied_form", "turn_records"]:
            st.session_state[key] = {} if key in ["state", "anketa", "applied_form"] else []
        st.rerun()

    st.divider()
    st.markdown("**Анкета (root-level)**")

    with st.form("manual_form", clear_on_submit=False):
        # Основные данные
        full_name = st.text_input("ФИО", key="form_full_name")
        desired_amount = st.number_input("Сумма", min_value=0, step=50000, key="form_desired_amount")
        phone = st.text_input("Телефон", key="form_phone")
        birth_date = st.text_input("Дата рождения", placeholder="ДД.ММ.ГГГГ", key="form_birth_date")

        # Адреса
        st.markdown("**Адреса**")
        registration_address = st.text_input("Адрес регистрации", key="form_registration_address")
        addresses_match = st.checkbox(
            "Адрес проживания совпадает с адресом регистрации",
            key="form_addresses_match"
        )
        if addresses_match:
            living_address = registration_address
            st.caption("Адрес проживания будет взят из адреса регистрации")
        else:
            living_address = st.text_input("Адрес проживания", key="form_living_address")

        # Квалификация
        st.markdown("**Квалификация**")
        col1, col2 = st.columns(2)
        with col1:
            has_current_loans = st.selectbox(
                "Есть текущие кредиты или займы?", 
                ["—", "Да", "Нет"], 
                key="form_has_current_loans"
            )
            marital_status = st.selectbox(
                "Семейное положение", 
                ["—", "Женат", "Замужем", "Не женат", "Не замужем", "Холост"], 
                key="form_marital_status"
            )
            has_dependents = st.selectbox(
                "Иждивенцы", 
                ["—", "Да", "Нет"], 
                key="form_has_dependents"
            )

        with col2:
            employment_type = st.text_input(
                "Тип занятости (найм / ИП / самозанятый / безработный)", 
                key="form_employment_type"
            )
            has_car = st.selectbox(
                "Есть ли в собственности авто?", 
                ["—", "Да", "Нет"], 
                key="form_has_car"
            )
            rent_expenses = st.number_input(
                "Расходы на аренду жилья", 
                min_value=0, 
                step=5000, 
                key="form_rent_expenses"
            )
            asset_type = st.selectbox(
                "Тип актива", 
                ["—", "Недвижимость", "Нет активов"], 
                key="form_asset_type"
            )

        submitted = st.form_submit_button("Запустить чат по анкете", type="primary", use_container_width=True)

    if submitted:
        st.session_state.anketa = {
            "full_name": full_name or None,
            "desired_amount": int(desired_amount) if desired_amount > 0 else None,
            "phone": phone or None,
            "birth_date": birth_date or None,
            "registration_address": registration_address or None,
            "addresses_match": addresses_match,
            "living_address": living_address or None,
            "has_current_loans": has_current_loans == "Да" if has_current_loans != "—" else None,
            "marital_status": marital_status if marital_status != "—" else None,
            "has_dependents": has_dependents == "Да" if has_dependents != "—" else None,
            "employment_type": employment_type or None,
            "has_car": has_car == "Да" if has_car != "—" else None,
            "rent_expenses": int(rent_expenses) if rent_expenses > 0 else None,
            "asset_type": asset_type if asset_type != "—" else None,
        }

        st.session_state.state = init_dialog_state(st.session_state.anketa)
        st.session_state.history = []
        st.session_state.applied_form = {k: v for k, v in st.session_state.anketa.items() if v is not None}
        st.session_state.turn_records = []
        st.success("✅ Анкета применена. Диалог запущен.")
        st.rerun()

# ====================== MAIN CHAT ======================
st.title("💬 MBK — Простой помощник")

if not st.session_state.get("state"):
    st.info("← Заполните анкету в боковой панели и нажмите «Запустить чат по анкете»")
else:
    # Отображение чата
    for msg in st.session_state.history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Ввод пользователя
    user_input = st.chat_input("Сообщение клиента...")

    if user_input:
        # 1. Сначала добавляем сообщение пользователя в историю
        #    (чтобы LLM видел актуальный контекст и не повторял вопросы)
        st.session_state.history.append({"role": "user", "content": user_input})
        
        # 2. Генерируем ответ с актуальной историей
        with st.spinner("Александр отвечает..."):
            result = process_user_message(
                anketa=st.session_state.anketa,
                user_message=user_input,
                chat_history=st.session_state.history,   # ← теперь история содержит текущее сообщение
                current_state=st.session_state.state
            )

        # 3. Логирование
        log_dialog(
            session_id=st.session_state.session_id,
            message=user_input,
            is_user=True,
            state=result["current_state"],
            analysis=result.get("analysis")
        )
        log_dialog(
            session_id=st.session_state.session_id,
            message=result["message"],
            is_user=False,
            state=result["current_state"],
            analysis=result.get("analysis")
        )

        # 4. Добавляем ответ ассистента
        st.session_state.history.append({"role": "assistant", "content": result["message"]})

        # 5. Обновляем состояние
        st.session_state.state = update_dialog_state(
            result["current_state"],
            result.get("analysis", {}),
        )
        st.session_state.turn_records.append(result)

        if should_close_dialog(st.session_state.state, result.get("analysis", {})):
            log_summary(st.session_state.session_id, st.session_state.state)
            st.success("Диалог завершён")

        st.rerun()

# ====================== DEBUG ======================
with st.expander("Текущее состояние (debug)", expanded=False):
    if st.session_state.get("state"):
        last_analysis = st.session_state.get("turn_records", [{}])[-1].get("analysis", {}) if st.session_state.get("turn_records") else {}
        st.json({
            "selected_case": st.session_state.state.get("selected_case"),
            "message_count": st.session_state.state.get("message_count", 0),
            "dialog_stage": st.session_state.state.get("dialog_stage"),
            "ready_for_offer": last_analysis.get("ready_for_offer", False)
        })
