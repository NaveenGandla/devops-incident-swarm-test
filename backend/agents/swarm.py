"""Swarm assembly — composes all agents into a LangGraph Swarm."""

from langgraph.checkpoint.memory import InMemorySaver
from langgraph_swarm import create_swarm

from agents.triage import triage_agent
from agents.diagnostics import diagnostics_agent
from agents.responder import responder_agent
from agents.postmortem import postmortem_agent


def build_swarm():
    """Build and compile the multi-agent swarm.

    Returns a compiled LangGraph app with in-memory checkpointing.
    """
    swarm = create_swarm(
        [triage_agent, diagnostics_agent, responder_agent, postmortem_agent],
        default_active_agent="Triage",
    )
    app = swarm.compile(checkpointer=InMemorySaver())
    return app
