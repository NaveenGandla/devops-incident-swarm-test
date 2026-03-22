"""Monitoring tools — service health, error logs, metrics."""

import json
import random
from datetime import datetime, timedelta, timezone

from langchain_core.tools import tool

from core.config import get_tool_config


def _get_mock_service(service: str) -> dict | None:
    config = get_tool_config("monitoring")
    for svc in config.get("services", []):
        if svc["name"] == service:
            return svc
    return None


@tool
def check_service_health(service: str) -> str:
    """Check the health status of a service. Returns health state, latency, and error rate."""
    config = get_tool_config("monitoring")
    if config.get("mock_mode", True):
        svc = _get_mock_service(service)
        if not svc:
            known = [s["name"] for s in config.get("services", [])]
            return f"Service '{service}' not found. Known services: {', '.join(known)}"
        return json.dumps({
            "service": svc["name"],
            "status": svc["health"],
            "latency_ms": svc["latency_ms"],
            "error_rate": svc["error_rate"],
            "errors": svc.get("errors"),
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }, indent=2)

    # Production: call real monitoring API (Datadog, Prometheus, etc.)
    return f"[PRODUCTION] Health check for '{service}' not implemented — configure monitoring API"


@tool
def get_error_logs(service: str, minutes: int = 30) -> str:
    """Get recent error logs for a service within a time window."""
    config = get_tool_config("monitoring")
    if config.get("mock_mode", True):
        svc = _get_mock_service(service)
        if not svc:
            return f"Service '{service}' not found."
        if not svc.get("errors"):
            return f"No errors found for '{service}' in the last {minutes} minutes."

        now = datetime.now(timezone.utc)
        logs = []
        error_msg = svc["errors"]
        for i in range(min(5, minutes // 5)):
            ts = now - timedelta(minutes=random.randint(1, minutes))
            logs.append({
                "timestamp": ts.isoformat(),
                "level": "ERROR",
                "service": service,
                "message": error_msg,
            })
        logs.sort(key=lambda x: x["timestamp"], reverse=True)
        return json.dumps({"service": service, "time_window_minutes": minutes, "logs": logs}, indent=2)

    return f"[PRODUCTION] Error logs for '{service}' not implemented — configure log aggregation API"


@tool
def get_service_metrics(service: str) -> str:
    """Get current service metrics: CPU, memory, request count."""
    config = get_tool_config("monitoring")
    if config.get("mock_mode", True):
        svc = _get_mock_service(service)
        if not svc:
            return f"Service '{service}' not found."

        is_unhealthy = svc["health"] in ("UNHEALTHY", "DEGRADED")
        return json.dumps({
            "service": service,
            "cpu_percent": round(random.uniform(70, 95) if is_unhealthy else random.uniform(15, 40), 1),
            "memory_percent": round(random.uniform(75, 92) if is_unhealthy else random.uniform(30, 55), 1),
            "requests_per_second": round(random.uniform(50, 200), 0),
            "active_connections": random.randint(100, 500) if is_unhealthy else random.randint(10, 80),
            "p99_latency_ms": svc["latency_ms"],
            "measured_at": datetime.now(timezone.utc).isoformat(),
        }, indent=2)

    return f"[PRODUCTION] Metrics for '{service}' not implemented — configure metrics API"
