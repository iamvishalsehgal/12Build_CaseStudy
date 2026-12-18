# 11: Routing bounded classification batches

**What to build:** Allow callers to submit either the existing single request or a small array of requests through the public service entry point. Preserve the single-request behavior, and return a standard ordered result for every accepted array position while allowing later documents to proceed after an item-level error.

**Blocked by:** None (can start immediately).

**Status:** completed

- [x] A single request retains its existing response shape and behavior.
- [x] The Lambda adapter routes both single requests and array requests through the shared routing boundary.
- [x] Arrays of 1–10 positions are processed sequentially and return exactly one standard result per input position, in order; a one-item array still returns an array.
- [x] Each array item is delegated to the existing single-document handler using one shared injected dependency set. Classification and retrieval logic are not duplicated.
- [x] Item-level validation, retrieval, extraction, or classification errors do not stop later items or remove failed positions. Results contain no extra indices or aggregate summary.
- [x] Empty arrays return `EMPTY_BATCH`. Arrays over 10 positions return `BATCH_TOO_LARGE` with `max_items` and `actual_items`, before processing any item.
- [x] Malformed positions count toward the maximum. Other invalid top-level values retain `INVALID_REQUEST`.
- [x] Repeated URLs are processed independently; batching adds no caching or concurrency.
- [x] Tests exercise the public service boundary, including single-request compatibility, array ordering/cardinality, per-item continuation, and preflight rejection without retrieval.
- [x] The classifier, threshold, fixtures, locked evaluation, and reports remain unchanged.
