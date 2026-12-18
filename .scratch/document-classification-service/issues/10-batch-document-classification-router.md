# 10: Single and batch document classification router

**Background:** The service currently handles one assignment-shaped request at a time. Callers need a bounded way to submit several independent documents while preserving the existing single-document request and response contract. Local demonstrations also need to map each request's mock URL to its own PDF without changing retrieval or classification logic.

**Status:** planned (not started)

**Triage label:** `ready-for-agent`

## Problem Statement

The current public handler is a single-document operation. A client that has several documents must make separate calls and implement its own ordering, partial-failure, and correlation behavior. The local JSON runner also accepts one PDF path, which is insufficient to demonstrate a batch using the same request contract.

## Solution

Add a shared router that accepts either the existing single request object or a top-level array. Preserve current single-object behavior and delegate each array item to the existing single-document handler. Process arrays sequentially, preserve input order, return one standard result per position, and continue after item-level errors. Bound batches to 10 positions and reject empty or oversized arrays before processing.

Extend the local JSON runner to use `--pdf` for one request and `--pdf-dir` for an array. Resolve local files from the decoded fixture filename in each `mock://fixtures/...` URL. Keep the fixture-backed retriever replaceable, do not add live network retrieval, and leave the classifier and evaluation artifacts unchanged.

## User Stories

1. As an integration engineer, I want to submit one request using the current contract, so that existing clients retain the same response shape.
2. As an integration engineer, I want to submit a top-level array of requests, so that I can classify several documents in one invocation.
3. As an integration engineer, I want an array containing one item to return an array, so that response shape depends on input shape rather than item count.
4. As an integration engineer, I want one result for every input position in the same order, so that I can correlate results without matching or sorting them afterward.
5. As an integration engineer, I want each item to retain its request ID and metadata, so that downstream systems receive the same request context they supplied.
6. As an integration engineer, I want one item's processing error to remain in that item's result while later items continue, so that a bad document does not discard successful work.
7. As a maintainer, I want the router to delegate each item to the existing single-document handler, so that service validation and classification behavior are not duplicated.
8. As a maintainer, I want the router to reuse one injected retrieval, extraction, and classification dependency set per batch, so that item handling remains consistent.
9. As a maintainer, I want batches to be processed sequentially, so that memory and concurrency behavior remain predictable.
10. As a maintainer, I want batches larger than 10 positions rejected before processing, so that a caller cannot bypass the intended synchronous-work bound.
11. As a maintainer, I want malformed entries to count toward the batch limit, so that invalid items cannot be used to evade the bound.
12. As an integration engineer, I want an empty array to return a clear `EMPTY_BATCH` error, so that an empty request is not mistaken for successful no-op work.
13. As an integration engineer, I want an oversized array to return `BATCH_TOO_LARGE` with the configured maximum and actual item count, so that I can correct the request.
14. As an integration engineer, I want invalid top-level values to retain the existing `INVALID_REQUEST` behavior, so that malformed payloads have a consistent error contract.
15. As an integration engineer, I want duplicate non-empty request IDs in a batch to be reported deterministically, so that results cannot be confused during correlation.
16. As an integration engineer, I want the first valid non-empty request ID to reserve that ID even if its processing later fails, so that duplicate handling does not depend on downstream success.
17. As a developer, I want a local single request to use `--pdf` and a local array to use `--pdf-dir`, so that both forms exercise the same JSON contract.
18. As a developer, I want each local mock URL to resolve to a file by its decoded fixture filename, so that the PDF bytes used are determined by the request URL.
19. As a developer, I want a supplied string `metadata.file_name` to match the URL-derived fixture filename exactly, so that a mismatch cannot silently classify the wrong local document.
20. As a developer, I want absent or null `metadata.file_name` to remain allowed, so that filename metadata is optional rather than required for retrieval.
21. As a developer, I want local file resolution confined to the selected PDF directory, so that a request cannot read a file outside the directory.
22. As a developer, I want symlinks rejected during local directory resolution, so that a link cannot bypass directory confinement.
23. As a developer, I want missing, unreadable, and corrupt local PDFs reported as `DOCUMENT_NOT_FOUND`, `FILE_UNREADABLE`, and `PDF_UNREADABLE`, so that local failures are distinguishable.
24. As an integration engineer, I want unsupported HTTP/HTTPS document URLs rejected without network access, so that the fixture-only retrieval boundary remains explicit.
25. As a Lambda operator, I want the router to check remaining invocation time before starting each item, so that it can return a structured error for work not started when the safe time reserve is exhausted.
26. As a maintainer, I want request IDs treated as correlation data only within an invocation, so that the service does not imply cross-invocation idempotency it does not provide.
27. As a maintainer, I want repeated URLs retrieved and classified independently, so that batching does not introduce hidden caching semantics.
28. As a maintainer, I want the router free of document-content logging, so that sensitive text is not added to operational output.
29. As a product owner, I want production limits based on representative document and runtime measurements, so that synthetic fixtures do not create false confidence about resource safety.
30. As a maintainer, I want the batch feature documented as internal/demo-only until secure retrieval, authorization, resource limits, and redacted observability are addressed, so that the synchronous API is not misrepresented as production-ready.

## Implementation Decisions

- Accept either one request object or a top-level array at a shared routing boundary used by the Lambda adapter and local JSON CLI. Keep the current single-document handler unchanged as the per-item operation.
- A single request preserves its current response. Any array returns an array, including a one-item array. For accepted non-empty arrays, return exactly one result per input position in input order.
- Process array positions sequentially and cap the array at 10 positions. Count malformed entries toward the cap. Reject an empty array and an oversized array before processing any item.
- Continue after item-level validation, retrieval, extraction, or classification errors. Do not filter failed positions or add per-item indices or aggregate summaries.
- Batch-level errors have no document `request_id`. Return `EMPTY_BATCH` for an empty array. Return `BATCH_TOO_LARGE` with `max_items` and `actual_items` for an oversized array. Other invalid top-level values retain `INVALID_REQUEST`.
- Pass each original request item to the existing handler. Preserve its request ID and metadata. Reuse one injected retriever, extractor, and classifier dependency set per batch.
- Treat `document_url` as the retrieval key. Metadata is neither a retrieval override nor authorization proof. Do not cache repeated URLs.
- Within one batch, the first valid non-empty request ID reserves the exact, case-sensitive value, even if its item later fails. A later occurrence returns `DUPLICATE_REQUEST_ID` at that position. Request IDs do not provide idempotency across invocations.
- The local CLI accepts `--pdf` for a single request and `--pdf-dir` for an array. The directory adapter implements the existing retrieval interface and resolves the decoded fixture filename from each supported mock URL.
- In local mode, a string `metadata.file_name` must exactly match the URL-derived fixture filename. Absent or null metadata filename is allowed. A mismatch returns `FIXTURE_FILENAME_MISMATCH` without changing the public handler's structural validation.
- Local directory retrieval is confined to the selected directory and rejects symlinks and path escapes. Missing, unreadable, and corrupt documents use `DOCUMENT_NOT_FOUND`, `FILE_UNREADABLE`, and `PDF_UNREADABLE`.
- HTTP/HTTPS retrieval and SSRF controls remain out of scope. The fixture-backed interface remains replaceable for a future retrieval implementation.
- Before starting each Lambda item, compare remaining invocation time with a configured reserve. Return `BATCH_TIME_BUDGET_EXCEEDED` for items not started when the reserve cannot be maintained, preserving a valid item request ID for correlation. This is best-effort; a hard timeout during an in-flight item can still lose the full synchronous response.
- Do not select byte or page limits from current synthetic fixtures. Measure anonymized representative documents, runtime, and memory before setting numeric production limits. Until secure retrieval, authorization, measured limits, and redacted observability are in place, treat this capability as internal/demo-only.
- Keep batch orchestration free of logging side effects. Any future production observability must redact document text, full URLs, and raw metadata.
- Do not change classifier behavior, the selected threshold, fixtures, the locked evaluation, or existing reports. The batch router inherits the current public handler behavior; any discrepancy between evaluation threshold behavior and the handler is separate work.
- If measured work cannot safely fit within the synchronous invocation budget, assess a separate asynchronous API rather than increasing batch size or adding uncontrolled concurrency.

## Implementation Tasks

- Add a shared router for single-object and top-level array inputs while retaining the existing single-document handler as the per-item operation.
- Wire the Lambda adapter and local JSON CLI through the shared router without changing the existing single-object response contract.
- Implement batch preflight checks, ordered per-position results, item-level continuation, duplicate-ID handling, and remaining-time checks.
- Add the local `--pdf-dir` retrieval adapter with URL-derived filename mapping, exact optional metadata filename consistency, and directory/symlink confinement.
- Preserve existing fixture-only retrieval; do not add HTTP/HTTPS fetching.
- Add focused public-boundary and CLI tests for the acceptance criteria.
- Update the specification and local usage documentation. Do not modify classifier selection, threshold, fixtures, or evaluation artifacts.

## Acceptance Criteria

- [ ] A single request object follows the existing handler behavior and response shape.
- [ ] A top-level array of 1–10 positions returns exactly one result per position in input order; an array with one element still returns an array.
- [ ] Each item is passed to the existing single-document handler with its original request ID and metadata, using one injected dependency set for the batch.
- [ ] An item-level validation or processing failure does not stop later positions, and failed positions are not omitted.
- [ ] Array results contain only the existing per-item handler results; there are no added indexes or aggregate summary.
- [ ] Empty arrays return `EMPTY_BATCH`. Arrays larger than 10 return `BATCH_TOO_LARGE` with `max_items` and `actual_items`, before any item is processed. Batch-level errors have no document request ID.
- [ ] Malformed array positions count toward the 10-position limit. Other invalid top-level values retain `INVALID_REQUEST`.
- [ ] The first valid non-empty request ID reserves its exact value even if processing fails; later duplicates return `DUPLICATE_REQUEST_ID` at their own position.
- [ ] The local CLI uses `--pdf` for one request and `--pdf-dir` for arrays. Each mock URL resolves only to the PDF with its decoded URL-derived filename.
- [ ] In local mode, a supplied string `metadata.file_name` must exactly and case-sensitively match the URL-derived filename; absent or null is allowed, and mismatch returns `FIXTURE_FILENAME_MISMATCH`.
- [ ] Local directory retrieval rejects symlinks and path escapes. Missing, unreadable, and corrupt PDFs produce `DOCUMENT_NOT_FOUND`, `FILE_UNREADABLE`, and `PDF_UNREADABLE`.
- [ ] HTTP and HTTPS URLs are rejected without network access.
- [ ] Before starting each Lambda item, the router checks the remaining-time reserve and returns `BATCH_TIME_BUDGET_EXCEEDED` for unstarted work, preserving a valid item request ID. The documentation states that this cannot prevent a hard timeout during an in-flight item.
- [ ] Tests cover the public router and local CLI behavior. The change does not modify classifier behavior, threshold, fixtures, locked final evaluation, or reports.

## Testing Decisions

The highest seam is the shared router exercised through the public service boundary, with the existing single-document handler as the per-item behavior. Tests should assert externally visible result shape, ordering, cardinality, errors, and preservation of request data rather than private orchestration details.

Use the existing public-handler, fixture-retriever, PDF-extractor, and local JSON-runner tests as prior art. Cover single-object compatibility; one-item and multi-item arrays; ordered results; continuation after errors; malformed positions counting toward the maximum; duplicate IDs; empty and oversized preflight rejection before retrieval; invalid top-level input; and deadline exhaustion before starting an item.

At the local CLI boundary, cover `--pdf` and `--pdf-dir`, URL-to-file mapping, exact filename consistency, absent/null filenames, missing and unreadable files, corrupt PDFs, path escapes, symlinks, and unsupported HTTP/HTTPS without network access. Exercise the actual public handler for valid local requests.

Tests must not invoke fixture generation, modify the classifier or threshold, consume final-test data for tuning, or run the locked final evaluation. Do not infer numeric resource limits from synthetic fixture tests.

## Manual Demonstration

```sh
PYTHONPATH=src .venv/bin/python scripts/classify_request.py "$HOME/Downloads/requests.json" --pdf-dir "$HOME/Downloads/pdfs"
```

Use an array of assignment-shaped request objects whose supported mock URL filenames match the PDF filenames in the selected directory. Demonstrate that results retain request order and that one invalid fixture produces an item-level error while later items are still processed. This command describes the planned interface and must not be presented as implemented until the ticket is complete.

## Security and Architectural Considerations

- The local directory adapter is a development/demo boundary, not a document-store implementation. It must confine reads to the selected directory, reject symlinks and traversal, and avoid resolving arbitrary paths from metadata.
- A mock URL filename selects the local file; `metadata.file_name` is a consistency check only. Neither request metadata nor a filename is authorization.
- Do not fetch HTTP/HTTPS or add network access. Any future retrieval implementation requires a separate security design behind the replaceable retrieval interface.
- Batch size and time checks do not replace measured document-size/page limits. Do not present synthetic fixtures as sufficient evidence for production resource limits.
- No document text, full URL, or raw metadata should be added to logs. Production telemetry requires a separate redaction/observability design.

## Out of Scope

- Live HTTP/HTTPS retrieval, SSRF protection, redirect validation, and network access.
- Tenant authorization or treating request metadata as an authorization credential.
- Concurrent processing, automatic retries, URL caching, or cross-invocation idempotency.
- Asynchronous job submission and polling; consider a separate asynchronous API only if measured work cannot fit within synchronous invocation limits.
- Production byte/page limits without representative measurements.
- Changes to the classifier, confidence threshold, fixtures, evaluation methodology, locked final evaluation, or reports.
- Production-readiness claims based only on synthetic data or this fixture-backed synchronous implementation.

## Further Notes

The current request and response contracts remain backward-compatible for a single object. Batch behavior is additive and makes array input explicitly return array output. The 10-item ceiling is a synchronous request bound, not a claim that every permitted batch fits within a Lambda invocation.

The repository currently has synthetic, predominantly small fixtures; they are not adequate evidence for production page, byte, memory, or latency limits. Obtain anonymized representative documents and measure processing costs before making such claims.
