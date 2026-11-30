"""Environment-backed RAG configuration."""

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic.fields import AliasChoices
from pydantic_settings import BaseSettings, SettingsConfigDict


class RAGSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="RAG_",
        env_file=".env",
        extra="ignore",
    )

    index_dir: Path = Path("storage/rag")
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_device: str = "cpu"
    embedding_dimension: int = Field(default=384, gt=0)
    chunk_size: int = Field(default=900, gt=0)
    chunk_overlap: int = Field(default=120, ge=0)
    retrieval_top_k: int = Field(default=8, gt=0)
    retrieval_candidate_k: int = Field(default=30, gt=0)
    rrf_k: int = Field(default=60, gt=0)
    min_relevance_score: float = Field(default=0.22, ge=0, le=1)
    llm_model: str = "gpt-4o-mini"
    llm_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("OPENAI_API_KEY", "OPENROUTER_API_KEY"),
    )
    llm_base_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("OPENAI_BASE_URL", "OPENROUTER_BASE_URL"),
    )
    llm_temperature: float = Field(default=0, ge=0, le=2)
    llm_max_tokens: int = Field(default=1000, gt=0)
