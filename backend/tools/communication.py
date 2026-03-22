"""Communication tools — Slack and PagerDuty alerts."""

import json
from datetime import datetime, timezone

from langchain_core.tools import tool


@tool
def send_slack_alert(channel: str, message: str) -> str:
    """Send an alert message to a Slack channel."""
    return json.dumps({
        "action": "slack_alert",
        "channel": channel,
        "message_preview": message[:300] + ("..." if len(message) > 300 else ""),
        "status": "sent",
        "sent_at": datetime.now(timezone.utc).isoformat(),
        "message_result": f"Slack alert sent to {channel}",
    }, indent=2)


@tool
def send_pagerduty_alert(service: str, severity: str, description: str) -> str:
    """Trigger a PagerDuty alert for the on-call team."""
    return json.dumps({
        "action": "pagerduty_alert",
        "service": service,
        "severity": severity,
        "description_preview": description[:200] + ("..." if len(description) > 200 else ""),
        "incident_key": f"pd-{service}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        "status": "triggered",
        "triggered_at": datetime.now(timezone.utc).isoformat(),
        "message": f"PagerDuty alert triggered for {service} ({severity})",
    }, indent=2)
