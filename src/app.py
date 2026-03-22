"""Streamlit UI for the DevOps Incident Response Swarm."""

import uuid
import streamlit as st
from langchain_core.messages import HumanMessage

from core.config import load_config, get_ui_config
from core.telemetry import setup_telemetry

# Page config
st.set_page_config(
    page_title="DevOps Incident Response",
    page_icon="🚨",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Agent color mapping
AGENT_COLORS = {
    "Triage": "#3B82F6",       # blue
    "Diagnostics": "#8B5CF6",  # purple
    "Responder": "#F97316",    # orange
    "Postmortem": "#10B981",   # green
}

AGENT_ICONS = {
    "Triage": "🔍",
    "Diagnostics": "🔬",
    "Responder": "🛠️",
    "Postmortem": "📝",
}

QUICK_SCENARIOS = [
    "🔴 Payment API is down, checkout failing for all customers",
    "🟡 Order service is slow, queries taking 5+ seconds",
    "🟠 Inventory service Redis connection pool exhausted",
]


def init_session_state():
    """Initialize Streamlit session state."""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "thread_id" not in st.session_state:
        st.session_state.thread_id = str(uuid.uuid4())
    if "swarm_app" not in st.session_state:
        st.session_state.swarm_app = None
    if "active_agent" not in st.session_state:
        st.session_state.active_agent = None
    if "processing" not in st.session_state:
        st.session_state.processing = False


@st.cache_resource
def get_swarm():
    """Build the swarm (cached)."""
    setup_telemetry()
    from agents.swarm import build_swarm
    return build_swarm()


def render_sidebar():
    """Render the sidebar with project info and agent status."""
    ui_config = get_ui_config()

    with st.sidebar:
        st.title(f"🚨 {ui_config['title']}")
        st.caption(ui_config["subtitle"])
        st.divider()

        # Agent status
        st.subheader("Agent Status")
        for agent_name, color in AGENT_COLORS.items():
            icon = AGENT_ICONS[agent_name]
            if st.session_state.active_agent == agent_name:
                st.markdown(
                    f"<span style='color:{color}'>🟠 {icon} **{agent_name}** — active</span>",
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f"<span style='color:{color}'>🟢 {icon} {agent_name} — idle</span>",
                    unsafe_allow_html=True,
                )

        st.divider()

        # Configuration
        config = load_config()
        st.subheader("Configuration")
        st.text(f"Model: {config['model']['deployment']}")
        st.text(f"Temperature: {config['model']['temperature']}")
        st.text(f"Mock mode: {config['tools']['monitoring']['mock_mode']}")

        st.divider()

        # Architecture diagram
        with st.expander("Architecture", expanded=False):
            st.markdown("""
```mermaid
graph TD
    User[User / Webhook] --> Triage
    Triage -->|handoff| Diagnostics
    Triage -->|known issue| Responder
    Diagnostics -->|diagnosis| Responder
    Responder -->|resolved| Postmortem
```
            """)

        # New conversation button
        if st.button("🔄 New Conversation", use_container_width=True):
            st.session_state.messages = []
            st.session_state.thread_id = str(uuid.uuid4())
            st.session_state.active_agent = None
            st.rerun()

        st.divider()
        st.caption("Built with LangGraph Swarm + Azure OpenAI")


def render_message(msg_data: dict):
    """Render a single message in the chat."""
    role = msg_data.get("role", "assistant")
    content = msg_data.get("content", "")
    agent = msg_data.get("agent")
    tool_calls = msg_data.get("tool_calls", [])
    tool_results = msg_data.get("tool_results", [])

    if role == "user":
        with st.chat_message("user"):
            st.markdown(content)
    elif role == "agent":
        icon = AGENT_ICONS.get(agent, "🤖")
        color = AGENT_COLORS.get(agent, "#6B7280")
        with st.chat_message("assistant", avatar=icon):
            st.markdown(
                f"<span style='color:{color}; font-weight:bold'>{agent}</span>",
                unsafe_allow_html=True,
            )
            if content:
                st.markdown(content)
            # Show tool calls
            for tc in tool_calls:
                with st.expander(f"🔧 Tool: {tc['name']}", expanded=False):
                    st.json(tc.get("args", {}))
                    if tc.get("result"):
                        st.code(tc["result"], language="json")
    elif role == "tool":
        pass  # tool results are shown inline with agent messages


def process_incident(user_input: str):
    """Run the swarm with the user's input and stream results."""
    swarm_app = get_swarm()
    thread_config = {"configurable": {"thread_id": st.session_state.thread_id}}

    # Add user message
    st.session_state.messages.append({"role": "user", "content": user_input})

    try:
        st.session_state.processing = True

        result = swarm_app.invoke(
            {"messages": [HumanMessage(content=user_input)]},
            config=thread_config,
        )

        # Process response messages
        current_agent = None
        current_content = []
        current_tool_calls = []

        for msg in result.get("messages", []):
            msg_type = type(msg).__name__

            if msg_type == "HumanMessage":
                continue  # skip the input we already displayed

            if msg_type == "AIMessage":
                # Determine which agent produced this
                agent_name = getattr(msg, "name", None) or current_agent or "Unknown"

                if agent_name != current_agent and current_agent is not None:
                    # Flush previous agent's message
                    st.session_state.messages.append({
                        "role": "agent",
                        "agent": current_agent,
                        "content": "\n".join(current_content),
                        "tool_calls": current_tool_calls,
                    })
                    current_content = []
                    current_tool_calls = []

                current_agent = agent_name
                st.session_state.active_agent = agent_name

                if msg.content:
                    current_content.append(msg.content)

                if hasattr(msg, "tool_calls") and msg.tool_calls:
                    for tc in msg.tool_calls:
                        current_tool_calls.append({
                            "name": tc.get("name", "unknown"),
                            "args": tc.get("args", {}),
                            "result": None,
                        })

            elif msg_type == "ToolMessage":
                # Attach result to the last tool call
                if current_tool_calls:
                    current_tool_calls[-1]["result"] = msg.content

        # Flush final agent message
        if current_agent and (current_content or current_tool_calls):
            st.session_state.messages.append({
                "role": "agent",
                "agent": current_agent,
                "content": "\n".join(current_content),
                "tool_calls": current_tool_calls,
            })

    except Exception as e:
        error_msg = str(e)
        if "rate limit" in error_msg.lower() or "429" in error_msg:
            st.session_state.messages.append({
                "role": "agent",
                "agent": "System",
                "content": "⚠️ Rate limit reached. Please wait a moment and try again.",
                "tool_calls": [],
            })
        else:
            st.session_state.messages.append({
                "role": "agent",
                "agent": "System",
                "content": f"❌ Error: {error_msg}",
                "tool_calls": [],
            })
    finally:
        st.session_state.processing = False
        st.session_state.active_agent = None


def main():
    init_session_state()
    render_sidebar()

    # Main chat area
    st.header("🚨 Incident Response Chat")

    # Quick start scenarios
    if not st.session_state.messages:
        st.markdown("### Quick Start Scenarios")
        cols = st.columns(len(QUICK_SCENARIOS))
        for i, scenario in enumerate(QUICK_SCENARIOS):
            with cols[i]:
                if st.button(scenario, key=f"scenario_{i}", use_container_width=True):
                    # Strip the emoji prefix for the actual input
                    clean_input = scenario[2:].strip()
                    process_incident(clean_input)
                    st.rerun()

    # Display message history
    for msg_data in st.session_state.messages:
        render_message(msg_data)

    # Chat input
    if user_input := st.chat_input(
        "Describe the incident...",
        disabled=st.session_state.processing,
    ):
        process_incident(user_input)
        st.rerun()


if __name__ == "__main__":
    main()
