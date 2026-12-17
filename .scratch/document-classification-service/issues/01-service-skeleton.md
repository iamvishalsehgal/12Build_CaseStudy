# 01: Establish the service skeleton and public result contract

**What to build:** A locally runnable public handler and Lambda entry point that accepts document request metadata and returns the exact classification or processing-error contract, using injected in-memory dependencies.

**Blocked by:** None (can start immediately).

**Status:** ready-for-agent

- [ ] The public handler returns request_id for success and processing errors.
- [ ] Successful classified responses use exactly one API Document Category.
- [ ] Ambiguous responses use an outcome status with no assigned category.
- [ ] Confidence is a 0.0–1.0 strongest-candidate score or null when no meaningful score exists.
- [ ] Processing errors use stable machine-readable error codes and preserve request_id.
- [ ] A mock retrieval and extraction path demonstrates the contract end to end.
