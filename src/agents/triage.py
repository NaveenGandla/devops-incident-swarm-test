"""Triage agent — first responder that assesses incoming incidents."""

from langchain_core.messages import SystemMessage
from langgraph.prebuilt import create_react_agent
from langgraph_swarm import create_handoff_tool

from core.config import get_agent_config
from core.llm import get_llm
from tools.monitoring import check_service_health, get_error_logs, get_service_metrics
from tools.deployment import get_recent_deployments
from tools.knowledge import search_runbooks

agent_config = get_agent_config("triage")

triage_agent = create_react_agent(
    model=get_llm(),
    tools=[
        check_service_health,
        get_error_logs,
        get_service_metrics,
        get_recent_deployments,
        search_runbooks,
        create_handoff_tool(agent_name="Diagnostics"),
        create_handoff_tool(agent_name="Responder"),
    ],
    prompt=SystemMessage(content=agent_config["prompt"]),
    name=agent_config["name"],
)
