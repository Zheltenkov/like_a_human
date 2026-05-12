from datetime import datetime
from core import process_user_message
from state import init_dialog_state, update_dialog_state, should_close_dialog
from logger import log_dialog, log_summary

if __name__ == "__main__":
    anketa = {
        "full_name": "Алексей Иванов",
        "desired_amount": 1500000,
        "asset_type": "недвижимость",
        "has_car": False,
        "has_current_loans": True,
    }

    session_id = f"console_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    state = init_dialog_state(anketa)
    history = []

    print("=== MBK Simple Bot запущен ===\n")
    print("Напишите 'exit' для завершения.\n")

    while True:
        user_input = input("Клиент: ").strip()
        if user_input.lower() in ["exit", "quit", "стоп"]:
            print("Диалог завершён.")
            log_summary(session_id, state)
            break

        if not user_input:
            continue

        history.append({"role": "user", "content": user_input})

        result = process_user_message(
            anketa=anketa,
            user_message=user_input,
            chat_history=history,
            current_state=state,
        )

        print(f"\nАлександр: {result['message']}\n")

        log_dialog(session_id, user_input, True, result["current_state"], result.get("analysis"))
        log_dialog(session_id, result["message"], False, result["current_state"], result.get("analysis"))

        history.append({"role": "assistant", "content": result["message"]})

        state = update_dialog_state(result["current_state"], result.get("analysis", {}))

        if should_close_dialog(state, result.get("analysis", {})):
            print("\n=== Диалог завершён ===")
            log_summary(session_id, state)
            break