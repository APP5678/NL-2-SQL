import os
from pathlib import Path
from dotenv import load_dotenv
from urllib.parse import quote_plus

# -----------------------------------------
# Load .env from project root
# -----------------------------------------
BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(dotenv_path=ENV_PATH)


class Config:
    # -----------------------------
    # Database Settings
    # -----------------------------
    DB_TYPE = os.getenv("DB_TYPE", "postgresql")
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = os.getenv("DB_PORT", "5432")
    DB_NAME = os.getenv("DB_NAME")
    DB_USER = os.getenv("DB_USER")
    DB_PASSWORD = os.getenv("DB_PASSWORD")
    DB_SCHEMA = os.getenv("DB_SCHEMA", "1WAVDY30JV")

    # -----------------------------
    # Ollama / LLM Settings
    # -----------------------------
    OLLAMA_BASE_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
    LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:32b")
    LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "120"))
    LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0"))
    LLM_CONTEXT_SIZE = int(os.getenv("LLM_CONTEXT_SIZE", "32768"))

    # These are required by agents
    MAPPER_MODEL = LLM_MODEL
    PLANNER_MODEL = LLM_MODEL
    CODER_MODEL = LLM_MODEL

    # Retry control
    MAX_RETRIES: int = int(os.getenv("MAX_RETRIES", "3"))

    # Default number of rows for "top N" queries
    TOP_N: int = int(os.getenv("TOP_N", "5"))

    # -----------------------------
    # Ollama Endpoint Builder
    # -----------------------------
    def get_ollama_endpoint(self, route: str) -> str:
        return f"{self.OLLAMA_BASE_URL.rstrip('/')}/api/{route}"

    # -----------------------------
    # Database URL Builder
    # -----------------------------
    def get_db_url(self) -> str:
        password_encoded = quote_plus(self.DB_PASSWORD or "")
        return (
            f"postgresql+psycopg2://{self.DB_USER}:{password_encoded}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
            f"?options=-csearch_path%3D%22{self.DB_SCHEMA}%22&client_encoding=utf8"
        )


# Single instance
config = Config()