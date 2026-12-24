# RB-02: Webhook Retry Storms, 429 Rate Limits & Idempotency

## Symptoms & Error Signatures
- HTTP `429 Too Many Requests` with `Retry-After` header.
- Inbound webhook queue depth spikes 10x after a brief downstream latency blip.
- Duplicate records or double-billed events created during recovery.

## Root Causes
1. **Synchronous Retry Without Jitter:** Failed webhook deliveries retry immediately on fixed intervals, synchronizing into a thundering herd against the API gateway.
2. **Missing Idempotency Keys:** Upstream treats network timeouts as failures and re-sends payloads, causing duplicate side effects on non-idempotent POST endpoints.
3. **Slow Consumer Ack:** Webhook receiver performs heavy DB/ML work inline before returning `200 OK`, triggering upstream timeout retries.

## Immediate Diagnostics
1. Check `X-RateLimit-Remaining` and `Retry-After` headers in gateway access logs.
2. Query webhook delivery tables for identical `event_id` values arriving multiple times within 60 seconds.
3. Measure p95 response time of the webhook consumer endpoint (must be < 2 seconds).

## Resolution Steps
1. **Ack Fast, Process Async:** Return `202 Accepted` immediately after signature verification and push the payload to a durable queue (SQS/Kafka/Redis Streams).
2. **Enforce Exponential Backoff with Full Jitter:**
   ```python
   delay = random.uniform(0, min(max_cap, base * (2 ** attempt)))