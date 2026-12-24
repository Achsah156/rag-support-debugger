# RB-03: 422 Unprocessable Entity & Payload Schema Validation Errors

## Symptoms & Error Signatures
- HTTP `422 Unprocessable Entity` or `400 Bad Request` with JSON validation errors (e.g., `field required`, `value is not a valid integer`, `JSON decode error`).
- Errors spike immediately following a client SDK upgrade or upstream API version change.

## Root Causes
1. **Breaking Schema Change:** API v2 changed a field type (e.g., `amount` from string `"10.50"` to integer cents `1050`) or added a required property.
2. **Malformed JSON / Encoding Issues:** Unescaped control characters, trailing commas, or sending `application/x-www-form-urlencoded` with an `application/json` `Content-Type` header.
3. **Null vs Missing Field Mismatch:** Client serializes optional fields as `null` when the Pydantic/OpenAPI schema forbids `None`.

## Immediate Diagnostics
1. Capture the exact failing request body (scrubbing PII/API keys) and compare against the active OpenAPI `/openapi.json` schema.
2. Check the `Content-Type` header and request byte length.
3. Inspect the `detail[].loc` path in the 422 response body to pinpoint the exact failing field.

## Resolution Steps
1. **Validate Before Sending:** Add client-side JSON Schema or Pydantic validation in CI/CD before releasing payload changes.
2. **Fix Content-Type & Serialization:** Ensure UTF-8 encoding and strip `null` values if the endpoint expects omitted keys (`model_dump(exclude_none=True)`).
3. **Version Pinning:** Pin the API version header (e.g., `X-API-Version: 2025-01-01`) until client migrations complete.

## Escalation Criteria
Escalate to Tier 3 API Engineering if a valid payload matching the published OpenAPI spec is rejected with `422` across all environments.