from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_path: str = os.getenv("VOXGUARD_DB_PATH", "./data/voxguard.db")
    api_key: str = os.getenv("VOXGUARD_API_KEY", "")
    dashboard_username: str = os.getenv("DASHBOARD_USERNAME", "")
    dashboard_password: str = os.getenv("DASHBOARD_PASSWORD", "")
    session_secret: str = os.getenv("SESSION_SECRET", "")
    session_cookie_secure: bool = os.getenv("SESSION_COOKIE_SECURE", "false").lower() in {"1", "true", "yes"}
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_base_url: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
    llm_model: str = os.getenv("LLM_MODEL", "gpt-4o-mini")
    max_transcript_chars: int = int(os.getenv("MAX_TRANSCRIPT_CHARS", "50000"))
    max_csv_bytes: int = int(os.getenv("MAX_CSV_BYTES", "5000000"))
    max_csv_rows: int = int(os.getenv("MAX_CSV_ROWS", "1000"))
    llm_timeout_seconds: float = float(os.getenv("LLM_TIMEOUT_SECONDS", "8"))


settings = Settings()


def ensure_database_parent(path: str) -> None:
    if path != ":memory:":
        Path(path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
