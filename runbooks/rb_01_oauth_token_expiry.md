# RB-01: OAuth 2.0 Token Expiry, 401 Refresh Loops & Clock Skew

## Symptoms & Error Signatures
- HTTP `401 Unauthorized` with body `{"error": "invalid_grant", "error_description": "Token expired or revoked"}`.
- Client SDK enters an infinite token refresh loop, hammering `/oauth/token`.
- Sudden 401 bursts on newly provisioned containers or VMs right after deployment.

## Root Causes
1. **System Clock Skew (NTP Drift):** JWT `iat` (issued at) and `exp` (expiration) claims are rejected if the client or auth server clock drifts by more than 60 seconds.
2. **Concurrent Refresh Race Condition:** Multiple worker threads simultaneously detect an expired access token and send the same rotating refresh token; the first succeeds and invalidates the token, causing subsequent requests to fail with `401`.
3. **Revoked Refresh Token:** Admin rotated client secrets or user revoked app permissions.

## Immediate Diagnostics
1. Verify NTP sync on the affected host:
   ```bash
   timedatectl status
   chronyc tracking