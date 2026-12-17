# 02: Add SSRF-safe HTTP document retrieval

**What to build:** An HTTP and HTTPS document retrieval adapter that validates destinations and redirects and fails safely with structured processing errors.

**Blocked by:** 01: Establish the service skeleton and public result contract

**Status:** ready-for-agent

- [ ] Only HTTP and HTTPS URLs are accepted.
- [ ] Private, loopback, link-local, reserved, and otherwise internal destinations are blocked.
- [ ] Every redirect destination is validated before following.
- [ ] DNS rebinding protection validates resolved IPv4 and IPv6 addresses and prevents the HTTP connection from bypassing destination validation.
- [ ] Retrieval uses bounded timeouts and a maximum download size.
- [ ] Invalid URLs, unsafe destinations, redirects, timeouts, and oversized downloads return machine-readable processing errors preserving request_id.
