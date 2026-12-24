# RB-05: SSL/TLS Handshake Failures, Expired Certificates & Cipher Mismatches

## Symptoms & Error Signatures
- Client errors: `SSLCertVerificationError`, `CERTIFICATE_VERIFY_FAILED`, `tlsv1 alert protocol version`, or `no shared cipher`.
- Sudden 100% outage for API integrations after a certificate rotation or OS upgrade.

## Root Causes
1. **Expired or Incomplete Certificate Chain:** Server leaf certificate expired, or the intermediate CA bundle is missing (browsers cache intermediates, CLI/Python clients do not).
2. **TLS Version / Cipher Mismatch:** Legacy client only supports TLS 1.1/1.2 while the API gateway enforces TLS 1.3 or disables weak RSA ciphers.
3. **SNI (Server Name Indication) Missing:** Client connects via raw IP address instead of hostname, receiving the default fallback certificate.

## Immediate Diagnostics
1. Inspect the full certificate chain and expiry date:
   ```bash
   openssl s_client -connect api.example.com:443 -servername api.example.com -showcerts </dev/null