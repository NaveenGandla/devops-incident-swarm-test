"""Postmortem agent — compiles incident timeline and lessons learned."""

from langchain_core.messages import SystemMessage
from langgraph.prebuilt import create_react_agent
from langgraph_swarm import create_handoff_tool

from core.config import get_agent_config
from core.llm import get_llm
from tools.ticketing import update_jira_ticket

agent_config = get_agent_config("postmortem")

postmortem_agent = create_react_agent(
    model=get_llm(),
    tools=[
        update_jira_ticket,
        create_handoff_tool(agent_name="Triage"),
    ],
    prompt=SystemMessage(content=agent_config["prompt"]),
    name=agent_config["name"],
)
