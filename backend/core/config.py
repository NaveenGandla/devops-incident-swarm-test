"""Configuration loader for the DevOps Incident Response Swarm."""

import os
from pathlib import Path
from functools import lru_cache

import yaml
from dotenv import load_dotenv


def _find_env_file() -> Path | None:
    """Locate .env file walking up from src/."""
    candidates = [
        Path(__file__).parent.parent / ".env",       # src/.env
        Path(__file__).parent.parent.parent / ".env", # project root .env
    ]
    for p in candidates:
        if p.exists():
            return p
    return None


def _find_config_yaml() -> Path:
    """Locate config.yaml next to the src package."""
    candidates = [
        Path(__file__).parent.parent / "config.yaml",       # src/config.yaml
        Path(__file__).parent.parent.parent / "config.yaml", # root config.yaml
    ]
    for p in candidates:
        if p.exists():
            return p
    raise FileNotFoundError("config.yaml not found in expected locations")


@lru_cache(maxsize=1)
def load_config() -> dict:
    """Load and merge .env + config.yaml into a single config dict."""
    env_file = _find_env_file()
    if env_file:
        load_dotenv(env_file)

    config_path = _find_config_yaml()
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    return config


def get_env(key: str, default: str | None = None) -> str:
    """Get an environment variable, loading .env if not already loaded."""
    load_config()  # ensures dotenv is loaded
    value = os.getenv(key, default)
    if value is None:
        raise ValueError(f"Required environment variable '{key}' is not set")
    return value


def get_agent_config(agent_name: str) -> dict:
    """Get configuration for a specific agent."""
    config = load_config()
    return config["agents"][agent_name]


def get_tool_config(tool_category: str) -> dict:
    """Get configuration for a tool category."""
    config = load_config()
    return config["tools"][tool_category]


def get_model_config() -> dict:
    """Get model configuration."""
    config = load_config()
    return config["model"]


def get_ui_config() -> dict:
    """Get UI configuration."""
    config = load_config()
    return config["ui"]
