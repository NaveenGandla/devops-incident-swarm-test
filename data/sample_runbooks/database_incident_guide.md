# Database Incident Guide

## Overview

This guide covers common database incidents across our services, including PostgreSQL (primary data store) and Redis (caching layer). Use this runbook when you see database-related symptoms such as slow queries, connection issues, or replication lag.

---

## Common Issues

### 1. Slow Queries

**Symptoms:**
- Service latency increase (DEGRADED health status)
- Timeout errors on specific endpoints
- High database CPU utilization
- Logs showing "Slow query" or "full table scan detected"

**Diagnostic Steps:**

1. Identify slow queries:
```sql
SELECT pid, now() - pg_stat_activity.query_start AS duration, query, state
FROM pg_stat_activity
WHERE state != 'idle'
  AND now() - pg_stat_activity.query_start > interval '5 seconds'
ORDER BY duration DESC;
```

2. Check for missing indexes:
```sql
SELECT schemaname, tablename, seq_scan, seq_tup_read,
       idx_scan, idx_tup_fetch
FROM pg_stat_user_tables
WHERE seq_scan > 1000
ORDER BY seq_tup_read DESC;
```

3. Analyze query execution plan:
```sql
EXPLAIN ANALYZE <the slow query>;
```

**Resolution:**
- If a new endpoint was deployed with an unindexed query: **rollback the deployment**
- If an existing query became slow due to data growth: add appropriate indexes
- For emergency relief: kill long-running queries with `SELECT pg_terminate_backend(<pid>);`

### 2. Connection Pool Exhaustion

**Symptoms:**
- "Connection is not available" or "too many connections" errors
- All service instances affected simultaneously
- Connection count at or near `max_connections` limit

**Diagnostic Steps:**

1. Check current connections:
```sql
SELECT count(*), state, usename, application_name
FROM pg_stat_activity
GROUP BY state, usename, application_name
ORDER BY count DESC;
```

2. Check for idle-in-transaction connections (leaked connections):
```sql
SELECT pid, now() - xact_start AS duration, query
FROM pg_stat_activity
WHERE state = 'idle in transaction'
  AND now() - xact_start > interval '1 minute';
```

**Resolution:**
1. Kill leaked connections: `SELECT pg_terminate_backend(<pid>);`
2. Restart affected service pods to reset connection pools
3. If caused by a code bug (missing connection close): rollback deployment
4. Increase `max_connections` if workload has legitimately grown

### 3. Replication Lag

**Symptoms:**
- Read replicas returning stale data
- Inconsistencies between write and read operations
- Monitoring shows replication lag > 10 seconds

**Resolution:**
1. Check replica status: `SELECT * FROM pg_stat_replication;`
2. Check for long-running transactions on primary blocking WAL replay
3. Check network bandwidth between primary and replica
4. If lag is critical: redirect read traffic to primary temporarily

---

## Redis Issues

### 4. Redis Connection Pool Exhausted

**Symptoms:**
- "Redis connection pool exhausted" in service logs
- Service falls back to database (increased DB latency)
- Health status: DEGRADED

**Diagnostic Steps:**

1. Check Redis memory:
```bash
redis-cli INFO memory
```

2. Check connected clients:
```bash
redis-cli INFO clients
```

3. Check for slow commands:
```bash
redis-cli SLOWLOG GET 10
```

**Resolution:**
1. Check if maxmemory is reached and eviction policy is appropriate
2. Increase connection pool size in service configuration
3. Check for connection leaks (connections not being returned to pool)
4. If Redis is memory-constrained: scale up the Redis instance
5. Restart service pods to reset connection pools

### 5. Redis Key Eviction

**Symptoms:**
- Cache miss rate increases
- Service latency increases as more requests hit the database
- Redis `evicted_keys` counter is increasing

**Resolution:**
1. Review eviction policy (should be `volatile-lru` for caching)
2. Check for oversized keys: `redis-cli --bigkeys`
3. Scale up Redis memory or optimize key sizes
4. Review TTL settings — some keys may be stored without expiry

---

## Emergency Procedures

### Database is Completely Unresponsive
1. Check Azure Portal for service health alerts
2. Check if storage is full: `SELECT pg_database_size('dbname');`
3. Attempt failover to replica if available
4. Contact Azure support if managed service issue
5. Notify all dependent service teams

### Data Corruption Suspected
1. **Do NOT restart the database** — preserve state for investigation
2. Take an immediate snapshot/backup
3. Check recent DDL changes in deployment history
4. Engage DBA team immediately
5. If caused by application bug: isolate the service (stop writes)

---

## Key Metrics

| Metric | Warning Threshold | Critical Threshold |
|--------|------------------|--------------------|
| Active connections | > 80% of max | > 95% of max |
| CPU utilization | > 70% | > 90% |
| Replication lag | > 5 seconds | > 30 seconds |
| Slow queries (> 1s) | > 10/min | > 50/min |
| Redis memory usage | > 80% | > 95% |
| Redis eviction rate | > 100/min | > 1000/min |
| Connection pool wait time | > 100ms | > 1000ms |
