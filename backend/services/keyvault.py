"""Azure Key Vault integration for fetching secrets at startup."""

import logging

logger = logging.getLogger(__name__)


def get_openai_key(vault_name: str, secret_name: str) -> str:
    """Fetch OpenAI API key from Azure Key Vault. Falls back gracefully."""
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient

        credential = DefaultAzureCredential()
        vault_url = f"https://{vault_name}.vault.azure.net"
        client = SecretClient(vault_url=vault_url, credential=credential)
        secret = client.get_secret(secret_name)
        logger.info(f"Successfully retrieved API key from Key Vault: {vault_name}")
        return secret.value
    except Exception as e:
        logger.warning(f"Key Vault access failed: {e}. Falling back to env var.")
        return ""
