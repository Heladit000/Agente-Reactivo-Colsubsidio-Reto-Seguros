import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Config:
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL", "postgresql://lmg@/colsubsidio"
        )
    )
    llm_api_key: str = field(
        default_factory=lambda: os.getenv("LLM_API_KEY", "sk-placeholder")
    )
    llm_base_url: str = field(
        default_factory=lambda: os.getenv("LLM_BASE_URL", "https://api.deepseek.com")
    )
    llm_model: str = field(
        default_factory=lambda: os.getenv("LLM_MODEL", "deepseek-v4-pro")
    )
    llm_max_concurrency: int = field(
        default_factory=lambda: int(os.getenv("LLM_MAX_CONCURRENCY", "5"))
    )
    agent_url: str = field(
        default_factory=lambda: os.getenv("AGENT_URL", "http://localhost:8000")
    )
    stale_conversation_days: int = field(
        default_factory=lambda: int(os.getenv("STALE_CONVERSATION_DAYS", "30"))
    )

    @classmethod
    def from_env(cls) -> "Config":
        return cls()


config = Config.from_env()
