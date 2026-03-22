# Payment Service Runbook

## Service Overview

The **payment-api** service handles all payment processing for customer transactions. It acts as a gateway between our order service and the external payment provider (`payment-provider.com`).

### Architecture
- **Runtime:** Java 17, Spring Boot 3.2
- **Hosting:** Kubernetes (AKS), 3 replicas minimum
- **Database:** PostgreSQL (Azure Database for PostgreSQL)
- **Dependencies:** payment-provider.com (external), order-service (internal), notification-service (internal)

### SLA
- Availability: 99.95%
- P99 latency: < 500ms
- Error rate: < 0.1%

---

## Common Failure Modes

### 1. Payment Provider Timeout

**Symptoms:**
- High latency (> 2000ms) on payment endpoints
- `ConnectionTimeout` errors to `payment-provider.com:443`
- Repeated timeout errors in logs (pattern: "ConnectionTimeout after Xs")
- Error rate spike above 50%

**Root Cause Analysis:**
- The payment provider may be experiencing downtime
- Network connectivity issues between AKS and the external provider
- Recent deployment may have changed timeout configuration
- DNS resolution failures

**Resolution Steps:**
1. Check payment provider status page: https://status.payment-provider.com
2. Verify network connectivity: `kubectl exec -it payment-api-pod -- curl -v payment-provider.com`
3. Check if a recent deployment modified timeout or circuit breaker settings
4. If circuit breaker is active: the service should automatically recover when provider comes back
5. If circuit breaker was removed in recent deployment: **rollback immediately**
6. If provider is down for extended period: enable queue-based fallback mode

### 2. Circuit Breaker Tripped

**Symptoms:**
- Rapid fail responses (< 10ms latency but high error rate)
- Log message: "Circuit breaker OPEN for PaymentGatewayClient"
- Error rate around 100% but no timeout errors

**Resolution:**
- This is expected behavior — the circuit breaker is protecting against cascading failures
- Monitor for automatic recovery (circuit breaker transitions to HALF_OPEN after 30s)
- If the upstream provider is confirmed healthy, you can force-close the circuit breaker:
  ```bash
  kubectl exec payment-api-pod -- curl -X POST localhost:8080/actuator/circuitbreakers/paymentGateway/force-close
  ```

### 3. Database Connection Pool Exhaustion

**Symptoms:**
- `HikariPool-1 - Connection is not available` errors
- Increasing latency across all endpoints
- Database CPU/connections at or near limits

**Resolution:**
1. Check active DB connections: `SELECT count(*) FROM pg_stat_activity WHERE datname = 'payments';`
2. Kill long-running queries if found
3. Restart payment-api pods if pool is completely exhausted: `kubectl rollout restart deployment/payment-api`
4. Consider increasing pool size in `application.yml` (default: 10, max recommended: 30)

---

## Circuit Breaker Configuration

The payment service uses **Resilience4j** circuit breaker with the following settings:

| Parameter | Value |
|-----------|-------|
| Failure rate threshold | 50% |
| Slow call rate threshold | 80% |
| Slow call duration | 2000ms |
| Wait duration in open state | 30s |
| Permitted calls in half-open | 5 |
| Sliding window size | 100 |

**WARNING:** Removing the circuit breaker without a replacement will cause cascading failures when the payment provider has issues. The circuit breaker is a critical resiliency component.

---

## Rollback Procedure

1. Identify the problematic deployment PR number
2. Run rollback: `az webapp deployment source rollback --name payment-api --resource-group prod-rg`
3. Verify health endpoint: `curl https://payment-api.example.com/health`
4. Monitor error rates for 10 minutes post-rollback
5. Notify on-call and create incident ticket

---

## Escalation Contacts

| Level | Contact | Method |
|-------|---------|--------|
| L1 | On-call engineer | PagerDuty |
| L2 | @team-payments | Slack #payments-oncall |
| L3 | VP Engineering | Phone |

---

## Key Metrics to Monitor

- `payment_api_request_duration_seconds` — request latency histogram
- `payment_api_error_rate` — 5xx error rate
- `payment_gateway_circuit_breaker_state` — CLOSED/OPEN/HALF_OPEN
- `hikari_connections_active` — active DB connections
- `payment_provider_response_time` — external provider latency
