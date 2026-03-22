"""Unit tests for tool functions."""

import json
import sys
from pathlib import Path

import pytest

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


class TestMonitoringTools:
    def test_check_service_health_known_service(self):
        from tools.monitoring import check_service_health
        result = check_service_health.invoke({"service": "payment-api"})
        data = json.loads(result)
        assert data["service"] == "payment-api"
        assert data["status"] == "UNHEALTHY"
        assert "latency_ms" in data
        assert "error_rate" in data

    def test_check_service_health_unknown_service(self):
        from tools.monitoring import check_service_health
        result = check_service_health.invoke({"service": "nonexistent-service"})
        assert "not found" in result.lower()

    def test_get_error_logs(self):
        from tools.monitoring import get_error_logs
        result = get_error_logs.invoke({"service": "payment-api", "minutes": 30})
        data = json.loads(result)
        assert data["service"] == "payment-api"
        assert "logs" in data
        assert len(data["logs"]) > 0

    def test_get_error_logs_healthy_service(self):
        from tools.monitoring import get_error_logs
        result = get_error_logs.invoke({"service": "user-service", "minutes": 30})
        assert "No errors" in result

    def test_get_service_metrics(self):
        from tools.monitoring import get_service_metrics
        result = get_service_metrics.invoke({"service": "payment-api"})
        data = json.loads(result)
        assert data["service"] == "payment-api"
        assert "cpu_percent" in data
        assert "memory_percent" in data


class TestDeploymentTools:
    def test_get_recent_deployments(self):
        from tools.deployment import get_recent_deployments
        result = get_recent_deployments.invoke({"service": "payment-api"})
        data = json.loads(result)
        assert data["service"] == "payment-api"
        assert len(data["deployments"]) > 0

    def test_get_recent_deployments_no_deployments(self):
        from tools.deployment import get_recent_deployments
        result = get_recent_deployments.invoke({"service": "user-service"})
        assert "No recent deployments" in result

    def test_rollback_deployment(self):
        from tools.deployment import rollback_deployment
        result = rollback_deployment.invoke({"service": "payment-api", "reason": "test rollback"})
        data = json.loads(result)
        assert data["action"] == "rollback"
        assert data["status"] == "SUCCESS"

    def test_get_deployment_diff(self):
        from tools.deployment import get_deployment_diff
        result = get_deployment_diff.invoke({"service": "payment-api", "pr_number": "#456"})
        data = json.loads(result)
        assert data["pr"] == "#456"
        assert "diff_summary" in data


class TestTicketingTools:
    def test_create_jira_ticket(self):
        from tools.ticketing import create_jira_ticket
        result = create_jira_ticket.invoke({
            "title": "Test incident",
            "description": "Test description",
            "severity": "high",
            "service": "payment-api",
        })
        data = json.loads(result)
        assert data["action"] == "create_ticket"
        assert data["ticket_id"].startswith("INC-")
        assert data["status"] == "Open"

    def test_update_jira_ticket(self):
        from tools.ticketing import update_jira_ticket
        result = update_jira_ticket.invoke({
            "ticket_id": "INC-123456",
            "comment": "Incident resolved",
        })
        data = json.loads(result)
        assert data["comment_added"] is True

    def test_get_oncall_schedule(self):
        from tools.ticketing import get_oncall_schedule
        result = get_oncall_schedule.invoke({"service": "payment-api"})
        data = json.loads(result)
        assert "oncall" in data
        assert "engineer" in data["oncall"]


class TestCommunicationTools:
    def test_send_slack_alert(self):
        from tools.communication import send_slack_alert
        result = send_slack_alert.invoke({
            "channel": "#incidents",
            "message": "Test alert",
        })
        data = json.loads(result)
        assert data["status"] == "sent"
        assert data["channel"] == "#incidents"

    def test_send_pagerduty_alert(self):
        from tools.communication import send_pagerduty_alert
        result = send_pagerduty_alert.invoke({
            "service": "payment-api",
            "severity": "critical",
            "description": "Test PD alert",
        })
        data = json.loads(result)
        assert data["status"] == "triggered"
        assert data["severity"] == "critical"


class TestKnowledgeTools:
    def test_search_runbooks_payment(self):
        from tools.knowledge import search_runbooks
        result = search_runbooks.invoke({"query": "payment timeout circuit breaker"})
        assert "Payment Service Runbook" in result
        assert "circuit breaker" in result.lower()

    def test_search_runbooks_rollback(self):
        from tools.knowledge import search_runbooks
        result = search_runbooks.invoke({"query": "rollback deployment procedure"})
        assert "Rollback" in result

    def test_search_runbooks_database(self):
        from tools.knowledge import search_runbooks
        result = search_runbooks.invoke({"query": "database slow query connection pool"})
        assert "Database" in result
