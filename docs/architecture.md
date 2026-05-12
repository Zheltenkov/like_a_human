# Архитектура

## Поток обработки сообщения

```mermaid
flowchart TD
    anketa[Anketa] --> classify[ClassifyCase]
    classify --> summary[AnketaSummary]
    classify --> bfl[BFLFormula]
    userMsg[UserMessage] --> analyze[AnalyzeResponse]
    summary --> analyze
    bfl --> analyze
    analyze --> writer[GenerateResponse]
    writer --> guard[Guardrail]
    guard --> reply[AssistantReply]
    analyze --> state[DialogState]
    reply --> logs[JSONLLogs]
```

## Модули

| Модуль | Роль |
|--------|------|
| `core.py` | Классификация, анализ, генерация, guardrail, формула BFL |
| `prompts.py` | Промпты, few-shot, JSON Schema |
| `state.py` | Счётчик сообщений, стадия, факты, закрытие диалога |
| `logger.py` | Запись в `logs/` |
| `app.py` / `main.py` | UI и консольный цикл |

## Контракт истории чата

Перед `process_user_message` последняя реплика клиента уже в `chat_history`. `generate_response` не дублирует текущее сообщение.

После хода состояние обновляется из `result["current_state"]` через `update_dialog_state`.

## Сценарии

Классификатор выбирает один сценарий: `ZALOG_NEDV_MAIN`, `ZALOG_NEDV_HELP`, `PTS`, `AUTO_LOAN`, `BFL_RI`, `BFL_RD`, `CONSUMER`, `MFO`, `OTHER`, `REPEAT`. Правила — в `prompts.py` (`EXPERT_RULES`).

## BFL

При достаточных данных считается `bfl_formula` в state. Для `BFL_RI` / `BFL_RD` при расхождении с формулой сценарий может быть скорректирован в `core.py`.

## Guardrail

Проверяется текст ответа ассистента на запрещённые обещания. Статусы: `ok`, `fixed`, `blocked`.
