"""LLM factory for Azure OpenAI via DefaultAzureCredential."""

import logging
import os
from functools import lru_cache

from langchain_openai import AzureChatOpenAI

from core.config import get_env, get_model_config

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_llm() -> AzureChatOpenAI:
    """Create an AzureChatOpenAI instance.

    Authentication priority:
    1. DefaultAzureCredential (Managed Identity on Azure, az login locally)
    2. API key from AZURE_OPENAI_API_KEY env var
    """
    model_config = get_model_config()
    endpoint = get_env("AZURE_OPENAI_ENDPOINT")
    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT", model_config["deployment"])
    api_version = get_env("AZURE_OPENAI_API_VERSION", "2024-10-21")

    api_key = os.getenv("AZURE_OPENAI_API_KEY")

    if api_key:
        logger.info("Using API key authentication for Azure OpenAI")
        return AzureChatOpenAI(
            azure_endpoint=endpoint,
            azure_deployment=deployment,
            api_version=api_version,
            api_key=api_key,
            temperature=model_config.get("temperature", 0.1),
            max_tokens=model_config.get("max_tokens", 4096),
        )

    # Use DefaultAzureCredential with bearer token provider
    logger.info("Using DefaultAzureCredential for Azure OpenAI")
    try:
        from azure.identity import DefaultAzureCredential, get_bearer_token_provider

        credential = DefaultAzureCredential()
        token_provider = get_bearer_token_provider(
            credential, "https://cognitiveservices.azure.com/.default"
        )
        return AzureChatOpenAI(
            azure_endpoint=endpoint,
            azure_deployment=deployment,
            api_version=api_version,
            azure_ad_token_provider=token_provider,
            temperature=model_config.get("temperature", 0.1),
            max_tokens=model_config.get("max_tokens", 4096),
        )
    except Exception as e:
        raise RuntimeError(
            f"Failed to authenticate with Azure OpenAI. "
            f"Set AZURE_OPENAI_API_KEY or run 'az login'. Error: {e}"
        ) from e
