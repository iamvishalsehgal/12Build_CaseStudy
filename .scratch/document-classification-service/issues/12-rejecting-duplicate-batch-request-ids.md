# 12: Rejecting duplicate batch request IDs

**What to build:** Make request correlation unambiguous within each batch by accepting the first valid non-empty request ID and returning a per-item `DUPLICATE_REQUEST_ID` result for later exact duplicates, even if the first item's processing failed.

**Blocked by:** 11: Routing bounded classification batches.

**Status:** ready-for-agent

- [ ] Request IDs are compared exactly and case-sensitively within one batch.
- [ ] The first valid non-empty request ID is reserved before document processing, including when that item later fails validation or processing.
- [ ] Each later occurrence receives `DUPLICATE_REQUEST_ID` at its original result position; processing continues for subsequent items.
- [ ] Missing, empty, or otherwise structurally invalid IDs follow the existing handler validation behavior and do not reserve an ID.
- [ ] Duplicate tracking is scoped to one batch and does not imply cross-invocation idempotency.
- [ ] Public-boundary tests cover duplicates after success and after an earlier item failure, case differences, and preservation of result ordering.
