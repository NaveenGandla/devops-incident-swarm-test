"""Streamlit frontend — calls the FastAPI backend via HTTP SSE."""

import json
import os

import requests
import sseclient
import streamlit as st

from components.incident_form import render_incident_form
from components.agent_trace import render_agent_trace

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

st.set_page_config(
    page_title="DevOps Incident Response Swarm",
    page_icon="🚨",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Agent display config
AGENT_DISPLAY = {
    "Triage":       {"icon": "🔍", "color": "#3B82F6", "desc": "Classifying severity and routing..."},
    "Diagnostics":  {"icon": "🔬", "color": "#8B5CF6", "desc": "Analyzing root cause..."},
    "Responder":    {"icon": "🛠️", "color": "#F97316", "desc": "Generating remediation steps..."},
    "Postmortem":   {"icon": "📝", "color": "#10B981", "desc": "Compiling incident timeline..."},
}


def check_backend_health() -> dict | None:
    """Check if the backend is reachable."""
    try:
        resp = requests.get(f"{BACKEND_URL}/health", timeout=5)
        resp.raise_for_status()
        return resp.json()
    except Exception:
        return None


def render_sidebar():
    """Render sidebar with backend status and incident history."""
    with st.sidebar:
        st.title("🚨 DevOps Incident Response")
        st.caption("Multi-Agent AI System")
        st.divider()

        # Backend health
        st.subheader("Backend Status")
        health = check_backend_health()
        if health:
            st.success(f"Connected — {health.get('llm_deployment', 'unknown')}")
            api_key = health.get("api_key_configured", False)
            st.text(f"API key: {'✅ configured' if api_key else '❌ missing'}")
        else:
            st.error(f"Cannot reach backend at {BACKEND_URL}")

        st.divider()

        # Agent legend
        st.subheader("Agent Pipeline")
        for name, info in AGENT_DISPLAY.items():
            st.markdown(
                f"<span style='color:{info['color']}'>{info['icon']} **{name}**</span>",
                unsafe_allow_html=True,
            )
        st.caption("Triage → Diagnostics → Responder → Postmortem")

        st.divider()

        # Incident history
        st.subheader("📋 Incident History")
        try:
            resp = requests.get(f"{BACKEND_URL}/api/incidents", timeout=5)
            resp.raise_for_status()
            history = resp.json()
            incidents = history.get("incidents", [])
            if incidents:
                for inc in incidents[:10]:
                    status = inc.get("status", "unknown")
                    emoji = "✅" if status == "completed" else "❌" if status == "failed" else "⏳"
                    inc_id = inc.get("incident_id", "N/A")
                    desc = inc.get("description", "")[:40]
                    st.text(f"{emoji} {inc_id}: {desc}")
            else:
                st.info("No incidents yet")
        except Exception:
            st.info("No incidents yet or backend unavailable")

        st.divider()
        st.caption("Built with LangGraph Swarm + FastAPI + Azure OpenAI")


def process_incident(payload: dict):
    """Submit incident to backend and stream agent events via SSE."""
    try:
        response = requests.post(
            f"{BACKEND_URL}/api/incidents",
            json=payload,
            stream=True,
            headers={"Accept": "text/event-stream"},
            timeout=180,
        )
        response.raise_for_status()

        client = sseclient.SSEClient(response)
        agent_results = {}

        progress_container = st.container()

        for event in client.events():
            if not event.data:
                continue

            data = json.loads(event.data)
            event_type = data.get("type", "")
            agent_name = data.get("agent", "unknown")

            with progress_container:
                render_agent_trace(event_type, agent_name, data, AGENT_DISPLAY)

            if event_type == "agent_complete":
                agent_results[agent_name] = data.get("data", "")

            elif event_type == "swarm_complete":
                inc_id = data.get("incident_id", "N/A")
                st.success(f"✅ Incident analysis complete — ID: {inc_id}")

            elif event_type == "error":
                st.error(f"❌ Error: {data.get('message', 'Unknown error')}")

        return agent_results

    except requests.exceptions.ConnectionError:
        st.error(f"❌ Cannot connect to backend at {BACKEND_URL}. Is it running?")
        return {}
    except requests.exceptions.Timeout:
        st.error("❌ Backend timed out. The incident may be too complex.")
        return {}
    except Exception as e:
        st.error(f"❌ Unexpected error: {e}")
        return {}


def main():
    render_sidebar()

    st.header("🚨 Incident Response Chat")

    # Quick start scenarios
    QUICK_SCENARIOS = [
        "🔴 Payment API is down, checkout failing for all customers",
        "🟡 Order service is slow, queries taking 5+ seconds",
        "🟠 Inventory service Redis connection pool exhausted",
    ]

    if "submitted" not in st.session_state:
        st.session_state.submitted = False

    if not st.session_state.submitted:
        st.markdown("### Quick Start Scenarios")
        cols = st.columns(len(QUICK_SCENARIOS))
        for i, scenario in enumerate(QUICK_SCENARIOS):
            with cols[i]:
                if st.button(scenario, key=f"scenario_{i}", use_container_width=True):
                    clean_input = scenario[2:].strip()
                    st.session_state.quick_input = clean_input

    # Incident form
    payload = render_incident_form()

    # Handle quick scenario click
    if hasattr(st.session_state, "quick_input") and st.session_state.quick_input:
        payload = {
            "description": st.session_state.quick_input,
            "severity": "unknown",
            "service": "unknown",
            "environment": "production",
            "additional_context": "",
        }
        st.session_state.quick_input = None
        st.session_state.submitted = True

    if payload:
        st.session_state.submitted = True
        st.divider()
        st.subheader("🔄 Agent Swarm Progress")

        agent_results = process_incident(payload)

        if agent_results:
            st.divider()
            st.subheader("📊 Incident Analysis Summary")
            tabs = st.tabs(list(agent_results.keys()))
            for tab, result in zip(tabs, agent_results.values()):
                with tab:
                    st.markdown(result)


if __name__ == "__main__":
    main()
