"""Responder agent — takes action to mitigate incidents."""

from langchain_core.messages import SystemMessage
from langgraph.prebuilt import create_react_agent
from langgraph_swarm import create_handoff_tool

from core.config import get_agent_config
from core.llm import get_llm
from tools.deployment import rollback_deployment
from tools.ticketing import create_jira_ticket, update_jira_ticket, get_oncall_schedule
from tools.communication import send_slack_alert, send_pagerduty_alert

agent_config = get_agent_config("responder")

responder_agent = create_react_agent(
    model=get_llm(),
    tools=[
        rollback_deployment,
        create_jira_ticket,
        update_jira_ticket,
        get_oncall_schedule,
        send_slack_alert,
        send_pagerduty_alert,
        create_handoff_tool(agent_name="Diagnostics"),
        create_handoff_tool(agent_name="Postmortem"),
    ],
    prompt=SystemMessage(content=agent_config["prompt"]),
    name=agent_config["name"],
)
