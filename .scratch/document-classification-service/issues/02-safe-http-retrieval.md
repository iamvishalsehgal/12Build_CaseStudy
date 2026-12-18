# 02: Future extension — live HTTP retrieval

**Current scope:** Document retrieval is fixture-backed through `FixtureDocumentRetriever`. It accepts supported `mock://fixtures/<filename>.pdf` URLs and resolves them only from the configured in-memory fixture mapping. HTTP and HTTPS retrieval are not implemented or required.

**Status:** deferred (future extension; not part of the current implementation scope)

If live document-store retrieval becomes a product requirement, implement it behind the existing replaceable retrieval interface. That future work should assess:

- Allowlisting acceptable schemes and destinations.
- Blocking private, loopback, link-local, reserved, and otherwise internal destinations.
- Validating each redirect destination before following it.
- Preventing DNS rebinding and ensuring the connection uses a validated address.
- Applying bounded timeouts and a maximum download size.
- Returning machine-readable processing errors while preserving `request_id`.
