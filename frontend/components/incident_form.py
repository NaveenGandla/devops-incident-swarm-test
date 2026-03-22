"""Incident submission form component."""

import streamlit as st


def render_incident_form() -> dict | None:
    """Render the incident input form. Returns payload dict if submitted, None otherwise."""
    with st.form("incident_form"):
        description = st.text_area(
            "Incident Description",
            placeholder="e.g., Production API gateway returning 503 errors for 15% of requests since 14:30 UTC...",
            height=120,
        )

        col1, col2, col3 = st.columns(3)
        with col1:
            severity = st.selectbox("Severity", ["unknown", "P1", "P2", "P3", "P4"])
        with col2:
            service = st.text_input("Affected Service", placeholder="e.g., payment-api")
        with col3:
            environment = st.selectbox("Environment", ["production", "staging", "development"])

        additional_context = st.text_area(
            "Additional Context (logs, error messages, etc.)",
            placeholder="Paste relevant log snippets or error messages here...",
            height=80,
        )

        submitted = st.form_submit_button("🔍 Analyze Incident", use_container_width=True)

    if submitted and description:
        return {
            "description": description,
            "severity": severity,
            "service": service or "unknown",
            "environment": environment,
            "additional_context": additional_context,
        }

    return None
