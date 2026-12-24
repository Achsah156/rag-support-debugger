# RB-04: 504 Gateway Timeout vs Upstream Latency & Packet Loss

## Symptoms & Error Signatures
- HTTP `504 Gateway Timeout` returned by NGINX, Envoy, AWS ALB, or Cloudflare after 30s or 60s.
- Application logs may show the request still running or completing *after* the client already disconnected.
- Intermittent timeouts correlated with specific availability zones (AZs) or egress NAT gateways.

## Root Causes
1. **Upstream Thread Pool Exhaustion:** Downstream microservice is blocked on slow SQL queries, unindexed joins, or synchronous external HTTP calls.
2. **Timeout Budget Mismatch:** Load balancer timeout (30s) is shorter than the backend worker timeout (60s), cutting off legitimate work.
3. **Network Packet Loss / MTU Black Hole:** Packets silently dropped between VPC peering connections or misconfigured security groups.

## Immediate Diagnostics
1. Compare edge gateway latency vs backend service `upstream_response_time` in access logs.
2. Run connectivity and packet loss checks from the gateway subnet:
   ```bash
   mtr -rw -c 20 <upstream-host>
   curl -w "connect:%{time_connect} ttfb:%{time_starttransfer} total:%{time_total}\n" -o /dev/null -s <url>