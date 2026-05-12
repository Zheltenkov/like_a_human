# Запуск и установка

## Требования

- Python 3.11+
- Ключ OpenAI API

## Установка

```powershell
cd c:\Users\zvp\VS_projects\like_a_human
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Скопируйте `.env.example` в `.env` и заполните переменные. Подробности — в [configuration.md](configuration.md).

## Streamlit

```powershell
streamlit run app.py
```

Перед чатом заполните анкету в боковой панели и нажмите «Запустить чат по анкете». Для UI нужны `MBK_AUTH_USERNAME` и `MBK_AUTH_PASSWORD` в `.env`.

## Консоль

```powershell
python main.py
```

Анкета задана в `main.py`. Завершение: `exit`, `quit` или `стоп`.

## Логи

Каталог `logs/` создаётся при первом сообщении:

- `dialog_<session_id>.jsonl` — пошаговый диалог;
- `summary_<session_id>.json` — итог сессии.

Папка `logs/` в `.gitignore` и в репозиторий не попадает.
