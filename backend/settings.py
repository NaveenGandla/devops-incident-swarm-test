"""Pydantic-settings configuration for the FastAPI backend."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Azure OpenAI (all values loaded from .env — no defaults for secrets/endpoints)
    azure_openai_endpoint: str = ""
    azure_openai_deployment: str = ""
    azure_openai_api_version: str = "2024-08-01-preview"
    azure_openai_api_key: str = ""

    # Azure Key Vault (names loaded from .env)
    azure_keyvault_name: str = ""
    azure_keyvault_secret_name: str = ""
    use_keyvault: bool = False

    # App
    log_level: str = "INFO"
    cors_origins: list[str] = ["*"]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"
