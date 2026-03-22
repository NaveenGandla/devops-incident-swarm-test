# Deployment Rollback Guide

## Overview

This guide covers the standard rollback procedure for production services. A rollback reverts the most recent deployment to the previous known-good version.

---

## When to Rollback

### Rollback Criteria (any one is sufficient)
- Service health status changes to **UNHEALTHY** within 60 minutes of deployment
- Error rate exceeds **5%** post-deployment (baseline is < 0.1%)
- P99 latency increases by more than **3x** compared to pre-deployment baseline
- Customer-facing functionality is broken
- On-call team confirms deployment caused the issue

### When NOT to Rollback
- Issue existed before the deployment (check pre-deployment metrics)
- Issue is in a non-critical path and a hotfix can be applied within 30 minutes
- The deployment includes a critical security patch (evaluate risk of rolling back)
- Database migrations that cannot be reversed were included (consult DBA)

---

## Standard Rollback Procedure

### Step 1: Confirm Root Cause
Before rolling back, verify the deployment is the actual root cause:

1. Check timing correlation: Did the issue start within the deployment window?
2. Review the deployment diff: Are the changed components related to the failing functionality?
3. Check for other confounding factors (provider outages, infrastructure issues)

### Step 2: Initiate Rollback

**Via CI/CD Pipeline (preferred):**
```bash
# Azure App Service
az webapp deployment slot swap --name <app-name> --resource-group <rg> --slot staging --target-slot production

# Kubernetes
kubectl rollout undo deployment/<service-name> -n production
```

**Via Azure DevOps:**
1. Navigate to Pipelines > Releases
2. Find the last successful release before the problematic deployment
3. Click "Deploy" to redeploy that release to production

### Step 3: Verify Rollback
After rollback completes (typically 2-5 minutes):

1. Health check: `curl https://<service>.example.com/health`
2. Check error rate dashboard — should return to baseline within 5 minutes
3. Check latency dashboard — should return to baseline
4. Verify customer-facing flows work (manual smoke test or synthetic monitors)

### Step 4: Post-Rollback Actions
1. **Create incident ticket** with full context (Jira, type: Incident)
2. **Notify the team** via Slack #incidents channel
3. **Alert the PR author** — they need to investigate and fix before re-deploying
4. **Document timeline** — when deployed, when issue detected, when rolled back

---

## Post-Rollback Verification Checklist

- [ ] Health check endpoint returns `200 OK`
- [ ] Error rate below 1%
- [ ] Latency within normal range (P99 < SLA threshold)
- [ ] No new error patterns in logs
- [ ] Synthetic monitors passing
- [ ] No customer complaints in last 15 minutes
- [ ] Incident ticket created with timeline
- [ ] On-call team notified

---

## Service-Specific Notes

### payment-api
- Has circuit breaker that may need manual reset after rollback
- Check payment-provider.com connectivity post-rollback
- Verify pending transactions queue is draining

### order-service
- Check for any database migration state inconsistencies
- Verify order processing queue is not backed up
- May need to restart dependent notification-service

### inventory-service
- Redis connection pool may need time to rebuild after rollback
- Check inventory count consistency post-rollback

---

## Rollback Failure Scenarios

### Rollback itself fails
1. Check deployment logs for errors
2. Try manual pod restart: `kubectl delete pod -l app=<service> -n production`
3. If container image is unavailable, check container registry
4. Escalate to platform team if infrastructure-level issue

### Rollback succeeds but issue persists
1. The deployment was not the root cause — investigate other factors
2. Check for configuration changes deployed separately
3. Check for infrastructure changes (scaling, network policies)
4. Check external dependency status
