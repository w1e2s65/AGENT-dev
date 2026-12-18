import os

LLM_API_URL = os.getenv(
    "LLM_API_URL",
    "http://127.0.0.1:11434/v1/chat/completions"
)

LLM_API_KEY = os.getenv("LLM_API_KEY", "")

LLM_MODEL = os.getenv("LLM_MODEL", "qwen3:8b")

LLM_TIMEOUT = 120