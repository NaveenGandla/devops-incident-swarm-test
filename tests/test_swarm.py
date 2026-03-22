"""Integration tests for the full swarm."""

import sys
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


@pytest.fixture(autouse=True)
def mock_llm():
    """Mock the LLM to avoid needing Azure credentials in tests."""
    mock = MagicMock()
    mock.bind_tools = MagicMock(return_value=mock)
    with patch("core.llm.get_llm", return_value=mock):
        yield mock


class TestSwarmAssembly:
    def test_build_swarm(self, mock_llm):
        from agents.swarm import build_swarm
        app = build_swarm()
        assert app is not None

    def test_swarm_has_checkpointer(self, mock_llm):
        from agents.swarm import build_swarm
        from langgraph.checkpoint.memory import InMemorySaver
        app = build_swarm()
        # The compiled graph should have a checkpointer
        assert app.checkpointer is not None


class TestConfigIntegration:
    def test_full_config_loads(self):
        from core.config import load_config
        config = load_config()
        assert "project" in config
        assert "model" in config
        assert "agents" in config
        assert "tools" in config
        assert "ui" in config

    def test_all_agents_in_config(self):
        from core.config import load_config
        config = load_config()
        agents = config["agents"]
        assert "triage" in agents
        assert "diagnostics" in agents
        assert "responder" in agents
        assert "postmortem" in agents

    def test_mock_mode_enabled(self):
        from core.config import get_tool_config
        monitoring = get_tool_config("monitoring")
        assert monitoring["mock_mode"] is True
        deployments = get_tool_config("deployments")
        assert deployments["mock_mode"] is True
