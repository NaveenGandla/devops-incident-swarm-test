"""Real-time agent progress display component."""

import streamlit as st


def render_agent_trace(event_type: str, agent_name: str, data: dict, agent_display: dict):
    """Render a single SSE event as real-time agent progress.

    Args:
        event_type: The event type (agent_start, agent_complete, tool_call, etc.)
        agent_name: Name of the agent producing this event
        data: Full event data dict
        agent_display: Agent display config (icons, colors, descriptions)
    """
    display = agent_display.get(agent_name, {
        "icon": "⚙️",
        "color": "#6B7280",
        "desc": "Processing...",
    })
    icon = display["icon"]
    color = display["color"]

    if event_type == "agent_start":
        st.markdown(
            f"<div style='border-left: 3px solid {color}; padding-left: 12px; margin: 8px 0;'>"
            f"<span style='color:{color}; font-weight:bold'>{icon} {agent_name}</span> — "
            f"<em>{display['desc']}</em></div>",
            unsafe_allow_html=True,
        )

    elif event_type == "tool_call":
        tool_info = data.get("data", "")
        with st.expander(f"🔧 {agent_name} → Tool Call", expanded=False):
            st.code(tool_info, language="text")

    elif event_type == "tool_result":
        tool_result = data.get("data", "")
        with st.expander(f"📋 {agent_name} → Tool Result", expanded=False):
            st.code(tool_result, language="json")

    elif event_type == "agent_complete":
        content = data.get("data", "")
        if content:
            st.markdown(
                f"<div style='border-left: 3px solid {color}; padding-left: 12px; margin: 8px 0;'>"
                f"<span style='color:{color}; font-weight:bold'>{icon} {agent_name} — Complete</span>"
                f"</div>",
                unsafe_allow_html=True,
            )
            st.markdown(content)
            st.divider()

    elif event_type == "agent_error":
        error_msg = data.get("data", "Unknown error")
        st.error(f"❌ {agent_name}: {error_msg}")
