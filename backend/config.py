"""Application configuration loaded from .env without exposing secrets to clients."""
from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT_DIR / ".env"
load_dotenv(ENV_PATH, override=True)


class Settings:
    NEO4J_URI: str = os.getenv("NEO4J_URI", "bolt://localhost:7687").strip()
    NEO4J_USERNAME: str = os.getenv("NEO4J_USERNAME", "neo4j").strip()
    NEO4J_PASSWORD: str = os.getenv("NEO4J_PASSWORD", "").strip()
    NEO4J_DATABASE: str = os.getenv("NEO4J_DATABASE", "neo4j").strip() or "neo4j"

    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
    GROQ_REASONING_EFFORT: str = os.getenv("GROQ_REASONING_EFFORT", "low").strip()

    BACKEND_HOST: str = os.getenv("BACKEND_HOST", "127.0.0.1").strip()
    BACKEND_PORT: int = int(os.getenv("BACKEND_PORT", "8000"))

    SQLITE_DB_PATH: Path = (ROOT_DIR / os.getenv("SQLITE_DB_PATH", "data/deltaaig_chat.db")).resolve()
    VECTOR_INDEX_DIR: Path = (ROOT_DIR / os.getenv("VECTOR_INDEX_DIR", "data/vector_index")).resolve()
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2").strip()

    QUERY_TIMEOUT_SECONDS: float = max(2.0, min(60.0, float(os.getenv("QUERY_TIMEOUT_SECONDS", "12"))))
    MAX_RESULT_ROWS: int = max(5, min(100, int(os.getenv("MAX_RESULT_ROWS", "30"))))


settings = Settings()
settings.SQLITE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
settings.VECTOR_INDEX_DIR.mkdir(parents=True, exist_ok=True)
