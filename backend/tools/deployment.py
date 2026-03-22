"""Deployment tools — recent deployments, rollback, git diff."""

import json
from datetime import datetime, timezone

from langchain_core.tools import tool

from core.config import get_tool_config


@tool
def get_recent_deployments(service: str) -> str:
    """Get the most recent deployments for a service."""
    config = get_tool_config("deployments")
    if config.get("mock_mode", True):
        deployments = [
            d for d in config.get("recent", []) if d["service"] == service
        ]
        if not deployments:
            return f"No recent deployments found for '{service}'."
        return json.dumps({
            "service": service,
            "deployments": deployments,
            "queried_at": datetime.now(timezone.utc).isoformat(),
        }, indent=2)

    return f"[PRODUCTION] Deployment history for '{service}' not implemented — configure CI/CD API"


@tool
def rollback_deployment(service: str, reason: str) -> str:
    """Initiate a rollback for a service deployment. Requires a reason."""
    config = get_tool_config("deployments")
    if config.get("mock_mode", True):
        deployments = [
            d for d in config.get("recent", []) if d["service"] == service
        ]
        if not deployments:
            return f"Cannot rollback '{service}' — no recent deployments found."

        deploy = deployments[0]
        return json.dumps({
            "action": "rollback",
            "service": service,
            "rolled_back_pr": deploy["pr"],
            "rolled_back_title": deploy["title"],
            "rolled_back_author": deploy["author"],
            "reason": reason,
            "status": "SUCCESS",
            "message": f"Successfully rolled back {service} deployment {deploy['pr']} by {deploy['author']}",
            "executed_at": datetime.now(timezone.utc).isoformat(),
        }, indent=2)

    return f"[PRODUCTION] Rollback for '{service}' not implemented — configure CI/CD API"


@tool
def get_deployment_diff(service: str, pr_number: str) -> str:
    """Get the code diff summary for a specific deployment PR."""
    config = get_tool_config("deployments")
    if config.get("mock_mode", True):
        for deploy in config.get("recent", []):
            if deploy["service"] == service and deploy["pr"] == pr_number:
                return json.dumps({
                    "service": service,
                    "pr": pr_number,
                    "title": deploy["title"],
                    "author": deploy["author"],
                    "diff_summary": deploy["diff_summary"],
                }, indent=2)
        return f"No deployment found for '{service}' with PR {pr_number}."

    return f"[PRODUCTION] Diff for '{service}' PR {pr_number} not implemented — configure Git API"
