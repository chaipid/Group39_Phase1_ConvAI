"""All settings in one place, read from .env (with safe defaults)."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    llm_provider: str = os.getenv("LLM_PROVIDER", "none")        # none | ollama
    llm_model: str = os.getenv("LLM_MODEL", "qwen2.5:3b")
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    llm_timeout: float = float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))
    db_path: str = os.getenv("DB_PATH", "data/custody.db")
    log_path: str = os.getenv("LOG_PATH", "logs/app.jsonl")


settings = Settings()
