"""Script to populate demo/mock data for local development."""

import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def verify_mock_config():
    """Verify that config.yaml has mock data configured."""
    from core.config import load_config

    config = load_config()

    # Check monitoring mock data
    monitoring = config["tools"]["monitoring"]
    services = monitoring.get("services", [])
    logger.info("Mock mode: %s", monitoring.get("mock_mode", False))
    logger.info("Configured services: %d", len(services))
    for svc in services:
        logger.info("  - %s: %s (latency: %dms, error_rate: %.3f)",
                     svc["name"], svc["health"], svc["latency_ms"], svc["error_rate"])

    # Check deployment mock data
    deployments = config["tools"]["deployments"]
    recent = deployments.get("recent", [])
    logger.info("Recent deployments: %d", len(recent))
    for dep in recent:
        logger.info("  - %s: %s by %s (%s)",
                     dep["service"], dep["title"], dep["author"], dep["deployed_at"])


def verify_runbooks():
    """Verify sample runbooks exist."""
    runbook_dir = Path(__file__).parent.parent / "data" / "sample_runbooks"
    runbooks = list(runbook_dir.glob("*.md"))
    logger.info("Sample runbooks: %d", len(runbooks))
    for rb in runbooks:
        logger.info("  - %s (%d bytes)", rb.name, rb.stat().st_size)


def print_demo_scenarios():
    """Print demo scenarios for testing."""
    scenarios = [
        {
            "name": "Payment API Down",
            "input": "Payment API is down, checkout failing for all customers",
            "expected_flow": "Triage -> Diagnostics -> Responder -> Postmortem",
        },
        {
            "name": "Order Service Slow",
            "input": "Order service is slow, queries taking 5+ seconds",
            "expected_flow": "Triage -> Diagnostics -> Responder -> Postmortem",
        },
        {
            "name": "Redis Pool Exhausted",
            "input": "Inventory service Redis connection pool exhausted",
            "expected_flow": "Triage -> Diagnostics -> Responder -> Postmortem",
        },
    ]

    logger.info("\nDemo Scenarios:")
    for s in scenarios:
        logger.info("  Scenario: %s", s["name"])
        logger.info("  Input: %s", s["input"])
        logger.info("  Expected flow: %s", s["expected_flow"])
        logger.info("")

    # Print webhook example
    webhook_payload = {
        "source": "datadog",
        "service": "payment-api",
        "severity": "critical",
        "description": "Payment API is returning 503 errors for all checkout requests. Error rate spiked to 73% in the last 20 minutes.",
    }
    logger.info("Webhook payload example:")
    logger.info(json.dumps(webhook_payload, indent=2))


def main():
    logger.info("=== DevOps Incident Response Swarm — Demo Data Verification ===\n")
    verify_mock_config()
    logger.info("")
    verify_runbooks()
    logger.info("")
    print_demo_scenarios()
    logger.info("\n=== Demo data verified successfully ===")


if __name__ == "__main__":
    main()
