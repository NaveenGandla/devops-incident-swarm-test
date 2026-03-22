"""Knowledge tools — runbook search via Azure AI Search RAG."""

import json
import logging

from langchain_core.tools import tool

from core.config import get_tool_config

logger = logging.getLogger(__name__)

# Fallback mock runbook data for demo mode
_MOCK_RUNBOOKS = {
    "payment": [
        {
            "title": "Payment Service Runbook",
            "source_file": "payment_service_runbook.md",
            "content": (
                "## Payment Service - Common Failure Modes\n\n"
                "### Payment Provider Timeout\n"
                "**Symptoms:** High latency (>2s), ConnectionTimeout errors to payment-provider.com\n"
                "**Root Cause:** Payment gateway experiencing issues or network connectivity problems\n"
                "**Resolution Steps:**\n"
                "1. Check payment provider status page\n"
                "2. Verify network connectivity from payment-api pods\n"
                "3. If provider is down: enable circuit breaker fallback to queue payments\n"
                "4. If recent deployment changed timeout settings: rollback immediately\n"
                "5. If circuit breaker was removed in recent deploy: rollback and restore it\n\n"
                "### Circuit Breaker Configuration\n"
                "The payment service uses Resilience4j circuit breaker with:\n"
                "- Failure rate threshold: 50%\n"
                "- Wait duration in open state: 30s\n"
                "- Removing the circuit breaker without a replacement will cause cascading failures"
            ),
        },
    ],
    "rollback": [
        {
            "title": "Deployment Rollback Guide",
            "source_file": "deployment_rollback_guide.md",
            "content": (
                "## Standard Rollback Procedure\n\n"
                "### When to Rollback\n"
                "- Service health degrades within 60 minutes of deployment\n"
                "- Error rate exceeds 5% post-deployment\n"
                "- Latency increases by more than 3x baseline\n\n"
                "### Rollback Steps\n"
                "1. Confirm the deployment is the root cause (check error correlation)\n"
                "2. Initiate rollback via CI/CD pipeline\n"
                "3. Monitor service health for 10 minutes post-rollback\n"
                "4. Verify error rates return to baseline\n"
                "5. Create incident ticket with full timeline\n\n"
                "### Post-Rollback Verification\n"
                "- Health check endpoint returns 200\n"
                "- Error rate below 1%\n"
                "- Latency within normal range\n"
                "- No customer complaints in last 15 minutes"
            ),
        },
    ],
    "database": [
        {
            "title": "Database Incident Guide",
            "source_file": "database_incident_guide.md",
            "content": (
                "## Common Database Issues\n\n"
                "### Slow Queries\n"
                "**Symptoms:** High latency, DEGRADED health status, timeout errors\n"
                "**Diagnostic Steps:**\n"
                "1. Check for missing indexes on query columns\n"
                "2. Look for full table scans in query execution plans\n"
                "3. Check if a recent deployment added new queries\n\n"
                "### Connection Pool Exhaustion\n"
                "**Symptoms:** Connection refused errors, increasing latency\n"
                "**Resolution:**\n"
                "1. Check current active connections vs pool size\n"
                "2. Identify queries holding connections too long\n"
                "3. Scale up connection pool or restart affected pods\n\n"
                "### Redis Connection Pool Issues\n"
                "**Symptoms:** Redis connection pool exhausted, falling back to DB\n"
                "**Resolution:**\n"
                "1. Check Redis memory usage and eviction policy\n"
                "2. Increase pool size in configuration\n"
                "3. Check for connection leaks in application code"
            ),
        },
    ],
}


def _mock_search(query: str) -> list[dict]:
    """Search mock runbooks by keyword matching."""
    query_lower = query.lower()
    results = []
    for keyword, docs in _MOCK_RUNBOOKS.items():
        if keyword in query_lower:
            for doc in docs:
                results.append({**doc, "score": 0.95})

    if not results:
        # Return all runbooks with lower scores as fallback
        for docs in _MOCK_RUNBOOKS.values():
            for doc in docs:
                results.append({**doc, "score": 0.5})

    return results[:3]


@tool
def search_runbooks(query: str) -> str:
    """Search operational runbooks for relevant procedures and troubleshooting guides."""
    config = get_tool_config("monitoring")
    mock_mode = config.get("mock_mode", True)

    if mock_mode:
        results = _mock_search(query)
        if not results:
            return "No relevant runbooks found."
        output = []
        for r in results:
            output.append(
                f"### {r['title']} (score: {r['score']:.2f})\n"
                f"Source: {r['source_file']}\n\n{r['content']}"
            )
        return "\n\n---\n\n".join(output)

    # Production: use Azure AI Search
    try:
        from core.rag import search_runbooks_rag

        results = search_runbooks_rag(query, top_k=3)
        if not results:
            return "No relevant runbooks found in Azure AI Search."
        output = []
        for r in results:
            output.append(
                f"### {r['title']} (score: {r['score']:.2f})\n"
                f"Source: {r['source_file']}\n\n{r['content']}"
            )
        return "\n\n---\n\n".join(output)
    except Exception as e:
        logger.error("Runbook search failed: %s", e)
        return f"Runbook search failed: {e}"
