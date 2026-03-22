"""Bridge between FastAPI and the existing LangGraph swarm.

Imports the existing build_swarm() function, runs the graph using .stream(),
and yields AgentEvent objects as each agent node completes its work.

IMPORTANT: The agents/ code is NOT modified. This module wraps it as-is.
"""

import asyncio
import logging
import queue
from datetime import datetime, timezone
from functools import lru_cache
from typing import AsyncGenerator

from langchain_core.messages import HumanMessage

from models.requests import IncidentRequest
from models.responses import AgentEvent

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _build_swarm():
    """Build the swarm once and cache it (same pattern as the original Streamlit app)."""
    from core.telemetry import setup_telemetry
    setup_telemetry()

    from agents.swarm import build_swarm
    swarm = build_swarm()
    logger.info("LangGraph swarm built successfully")
    return swarm


def _build_incident_prompt(request: IncidentRequest) -> str:
    """Convert an IncidentRequest into the prompt string for the swarm."""
    parts = [
        f"[Incident Report]",
        f"Description: {request.description}",
        f"Severity: {request.severity}",
        f"Service: {request.service}",
        f"Environment: {request.environment}",
    ]
    if request.additional_context:
        parts.append(f"Additional Context: {request.additional_context}")
    parts.append(
        "\nPlease triage this incident, diagnose the root cause, "
        "take appropriate action, and produce a postmortem."
    )
    return "\n".join(parts)


def _run_swarm_stream(prompt: str, thread_id: str):
    """Run the swarm synchronously using .stream() and yield (node_name, chunk) tuples.

    The langgraph swarm .stream() yields dicts of {node_name: state_update}
    for each step in the graph execution.
    """
    swarm = _build_swarm()
    config = {"configurable": {"thread_id": thread_id}}
    input_state = {"messages": [HumanMessage(content=prompt)]}

    for chunk in swarm.stream(input_state, config=config):
        yield chunk


async def run_swarm_with_events(
    incident_id: str, request: IncidentRequest
) -> AsyncGenerator[AgentEvent, None]:
    """Run the LangGraph swarm and yield AgentEvent objects for SSE streaming.

    Uses asyncio.to_thread to run the synchronous .stream() call without
    blocking the FastAPI event loop. Events are yielded as each graph node
    (agent) produces output.
    """
    prompt = _build_incident_prompt(request)
    thread_id = incident_id
    chunk_queue: queue.Queue = queue.Queue()
    sentinel = object()

    def _stream_worker():
        """Run in a thread — feeds chunks into the queue."""
        try:
            for chunk in _run_swarm_stream(prompt, thread_id):
                chunk_queue.put(chunk)
        except Exception as e:
            chunk_queue.put(e)
        finally:
            chunk_queue.put(sentinel)

    # Start the synchronous stream in a background thread
    loop = asyncio.get_event_loop()
    loop.run_in_executor(None, _stream_worker)

    seen_agents = set()

    while True:
        # Poll the queue, yielding control back to the event loop between checks
        try:
            item = await asyncio.to_thread(chunk_queue.get, timeout=120)
        except Exception:
            # Timeout waiting for next chunk
            yield AgentEvent(
                type="agent_error",
                agent="System",
                data="Timeout waiting for swarm response",
                incident_id=incident_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
            )
            break

        if item is sentinel:
            break

        if isinstance(item, Exception):
            yield AgentEvent(
                type="agent_error",
                agent="System",
                data=str(item),
                incident_id=incident_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
            )
            break

        # Each chunk from .stream() is a dict: {node_name: state_update}
        # state_update contains {"messages": [...]} with the messages produced by that node
        now = datetime.now(timezone.utc).isoformat()

        for node_name, state_update in item.items():
            # Skip internal LangGraph nodes
            if node_name.startswith("__"):
                continue

            # Determine the agent name from the node or message metadata
            agent_name = node_name
            messages = state_update.get("messages", [])

            # Emit agent_start if first time seeing this agent
            if agent_name not in seen_agents:
                seen_agents.add(agent_name)
                yield AgentEvent(
                    type="agent_start",
                    agent=agent_name,
                    data=f"{agent_name} agent activated",
                    incident_id=incident_id,
                    timestamp=now,
                )

            content_parts = []
            for msg in messages:
                msg_type = type(msg).__name__

                if msg_type == "AIMessage":
                    # Extract the agent name from message if available
                    if hasattr(msg, "name") and msg.name:
                        agent_name = msg.name

                    if msg.content:
                        content_parts.append(msg.content)

                    if hasattr(msg, "tool_calls") and msg.tool_calls:
                        for tc in msg.tool_calls:
                            tool_name = tc.get("name", "unknown")
                            tool_args = tc.get("args", {})
                            yield AgentEvent(
                                type="tool_call",
                                agent=agent_name,
                                data=f"Calling tool: {tool_name} with args: {tool_args}",
                                incident_id=incident_id,
                                timestamp=now,
                            )

                elif msg_type == "ToolMessage":
                    yield AgentEvent(
                        type="tool_result",
                        agent=agent_name,
                        data=(msg.content or str(msg))[:500],
                        incident_id=incident_id,
                        timestamp=now,
                    )

            # Emit agent_complete with the agent's text output
            if content_parts:
                yield AgentEvent(
                    type="agent_complete",
                    agent=agent_name,
                    data="\n".join(content_parts),
                    incident_id=incident_id,
                    timestamp=now,
                )
