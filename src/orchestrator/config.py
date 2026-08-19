from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnv = Literal["local", "staging", "development"]

# Local Vite origins that actually run on a laptop. Staging/dev files use .invalid hosts.
_LOCAL_CORS = ",".join(
    [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:5174",
        "http://localhost:5174",
        "http://127.0.0.1:5175",
        "http://localhost:5175",
    ]
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    llm_provider: str = "openai"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-haiku-latest"
    ollama_model: str = "llama3.1"
    ollama_api_key: str = ""
    ollama_host: str = ""

    azure_openai_api_key: str = ""
    azure_openai_endpoint: str = ""
    azure_openai_deployment: str = ""
    azure_openai_api_version: str = "2024-10-21"

    aws_region: str = ""
    bedrock_model_id: str = ""

    langchain_tracing_v2: bool = False
    langchain_api_key: str = ""
    langchain_project: str = "multi-agent-orchestrator"

    chroma_path: str = ".chroma"
    chroma_collection: str = "orchestrator_memory"
    chroma_pdf_collection: str = "pdf_memory"
    vector_db: str = "auto"
    pinecone_api_key: str = ""
    pinecone_index: str = "orchestrator-memory"
    pinecone_cloud: str = "aws"
    pinecone_region: str = "us-east-1"
    pinecone_embed_model: str = "llama-text-embed-v2"
    max_turns: int = 8

    jwt_secret: str = "local-dev-jwt-secret-change-me-32b+"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    # Login users come from .env only. Do not put real passwords here.
    auth_username: str = ""
    auth_password: str = ""
    guest_username: str = "guest"
    guest_password: str = ""

    # Three named configs for interviews. Only APP_ENV=local is a real running server.
    app_env: AppEnv = Field(
        default="local",
        validation_alias=AliasChoices("APP_ENV", "ENVIRONMENT"),
    )
    public_url: str = "http://127.0.0.1:8002"
    cors_origins: str = _LOCAL_CORS

    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    kafka_enabled: bool = False
    kafka_bootstrap: str = "localhost:9092"
    kafka_topic: str = "orchestrator-events"
    redis_enabled: bool = False
    redis_url: str = "redis://127.0.0.1:6379/0"
    rate_limit_per_minute: int = 60

    # Sample test PDFs: Google Drive folder only (share the folder with the service account).
    google_drive_folder_id: str = ""
    google_drive_credentials_file: str = ""

    # Optional Neo4j. Default off so pytest needs no Bolt server.
    neo4j_enabled: bool = False
    neo4j_uri: str = "bolt://127.0.0.1:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "password"


@lru_cache
def get_settings() -> Settings:
    return Settings()
