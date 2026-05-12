import os
from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
MODEL = os.getenv("OPENAI_MODEL", "gpt-5.4-mini")

TEMP_CLASSIFIER = float(os.getenv("TEMP_CLASSIFIER", "0.2"))
TEMP_ANALYZER = float(os.getenv("TEMP_ANALYZER", "0.3"))
TEMP_WRITER = float(os.getenv("TEMP_WRITER", "0.75"))
MAX_DIALOG_MESSAGES = int(os.getenv("MAX_DIALOG_MESSAGES", "10"))
