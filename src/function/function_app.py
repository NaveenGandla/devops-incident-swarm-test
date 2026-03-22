"""Azure Function HTTP trigger for incident webhooks."""

import json
import logging
import os
import sys
import uuid

import azure.functions as func

# Add src to path so we can import the swarm
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)
logger = logging.getLogger(__name__)


@app.route(route="incident", methods=["POST"])
def incident_webhook(req: func.HttpRequest) -> func.HttpResponse:
    """Handle incoming incident webhooks from monitoring tools.

    Expected payload:
    {
        "source": "datadog|pagerduty|azure_monitor",
        "service": "payment-api",
        "severity": "critical|high|medium|low",
        "description": "Payment API is returning 503 errors..."
    }
    """
    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(
            json.dumps({"error": "Invalid JSON payload"}),
            status_code=400,
            mimetype="application/json",
        )

    # Validate required fields
    required = ["source", "service", "severity", "description"]
    missing = [f for f in required if f not in body]
    if missing:
        return func.HttpResponse(
            json.dumps({"error": f"Missing required fields: {', '.join(missing)}"}),
            status_code=400,
            mimetype="application/json",
        )

    source = body["source"]
    service = body["service"]
    severity = body["severity"]
    description = body["description"]

    incident_id = f"INC-{uuid.uuid4().hex[:8].upper()}"
    logger.info(
        "Received incident webhook: id=%s source=%s service=%s severity=%s",
        incident_id,
        source,
        service,
        severity,
    )

    # Build the incident prompt
    incident_prompt = (
        f"[Incident Alert from {source}]\n"
        f"Service: {service}\n"
        f"Severity: {severity}\n"
        f"Description: {description}\n\n"
        f"Please triage this incident, diagnose the root cause, "
        f"take appropriate action, and produce a postmortem."
    )

    try:
        from langchain_core.messages import HumanMessage
        from agents.swarm import build_swarm

        swarm_app = build_swarm()
        thread_id = incident_id

        result = swarm_app.invoke(
            {"messages": [HumanMessage(content=incident_prompt)]},
            config={"configurable": {"thread_id": thread_id}},
        )

        # Extract agent responses
        actions_taken = []
        final_response = ""
        for msg in result.get("messages", []):
            msg_type = type(msg).__name__
            if msg_type == "AIMessage" and msg.content:
                agent_name = getattr(msg, "name", "Unknown")
                final_response = msg.content
                if hasattr(msg, "tool_calls") and msg.tool_calls:
                    for tc in msg.tool_calls:
                        actions_taken.append({
                            "agent": agent_name,
                            "tool": tc.get("name"),
                            "args": tc.get("args", {}),
                        })

        response = {
            "incident_id": incident_id,
            "source": source,
            "service": service,
            "severity": severity,
            "status": "resolved",
            "actions_taken": actions_taken,
            "postmortem": final_response,
        }

        return func.HttpResponse(
            json.dumps(response, indent=2),
            status_code=200,
            mimetype="application/json",
        )

    except Exception as e:
        logger.error("Swarm invocation failed: %s", e, exc_info=True)
        return func.HttpResponse(
            json.dumps({
                "incident_id": incident_id,
                "status": "error",
                "error": str(e),
            }),
            status_code=500,
            mimetype="application/json",
        )
