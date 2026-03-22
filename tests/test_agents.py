"""Unit tests for agent definitions."""

import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


@pytest.fixture(autouse=True)
def mock_llm():
    """Mock the LLM to avoid needing Azure credentials in tests."""
    mock = MagicMock()
    mock.bind_tools = MagicMock(return_value=mock)
    with patch("core.llm.get_llm", return_value=mock):
        yield mock


class TestAgentCreation:
    def test_triage_agent_exists(self, mock_llm):
        from agents.triage import triage_agent
        assert triage_agent is not None
        assert triage_agent.name == "Triage"

    def test_diagnostics_agent_exists(self, mock_llm):
        from agents.diagnostics import diagnostics_agent
        assert diagnostics_agent is not None
        assert diagnostics_agent.name == "Diagnostics"

    def test_responder_agent_exists(self, mock_llm):
        from agents.responder import responder_agent
        assert responder_agent is not None
        assert responder_agent.name == "Responder"

    def test_postmortem_agent_exists(self, mock_llm):
        from agents.postmortem import postmortem_agent
        assert postmortem_agent is not None
        assert postmortem_agent.name == "Postmortem"


class TestAgentConfig:
    def test_triage_config_loaded(self):
        from core.config import get_agent_config
        config = get_agent_config("triage")
        assert config["name"] == "Triage"
        assert "prompt" in config
        assert "severity" in config["prompt"].lower()

    def test_diagnostics_config_loaded(self):
        from core.config import get_agent_config
        config = get_agent_config("diagnostics")
        assert config["name"] == "Diagnostics"
        assert "root cause" in config["prompt"].lower()

    def test_responder_config_loaded(self):
        from core.config import get_agent_config
        config = get_agent_config("responder")
        assert config["name"] == "Responder"
        assert "rollback" in config["prompt"].lower()

    def test_postmortem_config_loaded(self):
        from core.config import get_agent_config
        config = get_agent_config("postmortem")
        assert config["name"] == "Postmortem"
        assert "timeline" in config["prompt"].lower()
