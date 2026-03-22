"""Ticketing tools — Jira ticket management, on-call schedule."""

import json
import uuid
from datetime import datetime, timezone

from langchain_core.tools import tool


@tool
def create_jira_ticket(
    title: str, description: str, severity: str, service: str
) -> str:
    """Create a Jira incident ticket. Returns the ticket ID and URL."""
    ticket_id = f"INC-{uuid.uuid4().hex[:6].upper()}"
    return json.dumps({
        "action": "create_ticket",
        "ticket_id": ticket_id,
        "url": f"https://jira.example.com/browse/{ticket_id}",
        "title": title,
        "severity": severity,
        "service": service,
        "status": "Open",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "message": f"Jira ticket {ticket_id} created successfully",
    }, indent=2)


@tool
def update_jira_ticket(ticket_id: str, comment: str) -> str:
    """Add a comment or postmortem update to an existing Jira ticket."""
    return json.dumps({
        "action": "update_ticket",
        "ticket_id": ticket_id,
        "comment_added": True,
        "comment_preview": comment[:200] + ("..." if len(comment) > 200 else ""),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "message": f"Comment added to {ticket_id}",
    }, indent=2)


@tool
def get_oncall_schedule(service: str) -> str:
    """Get the current on-call engineer for a service."""
    oncall_map = {
        "payment-api": {"engineer": "@oncall-alice", "backup": "@oncall-bob", "escalation": "@manager-carol"},
        "user-service": {"engineer": "@oncall-dave", "backup": "@oncall-eve", "escalation": "@manager-frank"},
        "order-service": {"engineer": "@oncall-grace", "backup": "@oncall-heidi", "escalation": "@manager-ivan"},
        "notification-service": {"engineer": "@oncall-judy", "backup": "@oncall-karl", "escalation": "@manager-leo"},
        "inventory-service": {"engineer": "@oncall-mallory", "backup": "@oncall-niaj", "escalation": "@manager-oscar"},
    }
    schedule = oncall_map.get(service, {
        "engineer": "@oncall-default",
        "backup": "@oncall-backup-default",
        "escalation": "@manager-default",
    })
    return json.dumps({
        "service": service,
        "oncall": schedule,
        "schedule_source": "PagerDuty",
        "queried_at": datetime.now(timezone.utc).isoformat(),
    }, indent=2)
