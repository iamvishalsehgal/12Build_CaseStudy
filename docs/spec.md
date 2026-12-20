# Document Classification as a Service

## Problem Statement

12Build teams need a Python document classifier that accepts a document URL and metadata, retrieves the document through a replaceable source, extracts useful evidence, assigns a construction-document category, and exposes the result consistently enough for other teams to depend on. The case provides no representative internal dataset. Deployment does not require an AWS account or paid API.

The implementation must show reliable behavior rather than maximize apparent model sophistication. It must distinguish a genuine **Other** document from uncertainty, and it must distinguish classification from retrieval or extraction failures.

## Solution

Build a deployable Python Lambda-style service that can run locally and behind a Lambda entry point. Deployment does not require an AWS account or paid API.

It starts with transparent rules as the first classifier, using extracted document text as the primary evidence and filename or metadata as supporting evidence.

The public result includes the request identifier, **Classification Status**, category, **Confidence**, and processing-error information when applicable. `classified` means exactly one API **Document Category** was selected. `ambiguous` means insufficient or conflicting evidence exists to select a category; it does not add a seventh category. Retrieval and extraction problems are **Processing Error** outcomes.

Synthetic fixtures will be used initially because no representative internal dataset is included. These fixtures demonstrate behavior but do not establish production reliability.

The architecture keeps document retrieval, extraction, and classification replaceable. This allows a lightweight learned classifier to be compared with the rule baseline only when representative data and error analysis justify additional complexity.

Provide a local development runner for a JSON request and a local PDF. Keep this utility separate from the Lambda handler contract and from the direct-PDF-path runner, `scripts/classify_local_pdf.py`. The JSON-request runner is `scripts/classify_request.py`; it does not add live HTTP/HTTPS retrieval.

The service entry point and local JSON runner will accept either one assignment-shaped request object or a top-level array of requests. A single object keeps the existing response shape. A non-empty array of at most 10 requests returns one standard result per item, in input order; an item-level error does not stop later items. Empty and oversized arrays fail before processing. Batch processing is sequential and delegates each item to the existing single-document handler.

When the local JSON runner starts without a request-file argument or PDF flags, it prompts for a JSON file path. It detects single-request versus batch mode from the parsed JSON shape; users do not select a mode separately.

The JSON request uses the assignment contract and a supported fixture URL:

```json
{
  "request_id": "b7e4d2a0-1c3f-4e9b-8f62-5a0d9c7e1b34",
  "document_url": "mock://fixtures/quotation.pdf",
  "metadata": {
    "document_id": "9f1c2e7a",
    "tenant_id": "contractor-1042",
    "file_name": "quotation.pdf",
    "mime_type": "application/pdf"
  }
}
```

Run it with the JSON file followed by the local PDF:

```sh
PYTHONPATH=src .venv/bin/python scripts/classify_request.py "$HOME/Downloads/example_request.json" --pdf "$HOME/Downloads/quotation.pdf"
```

The runner parses the JSON, reads the PDF bytes, registers those bytes in `FixtureDocumentRetriever` using the filename from the mock URL, and passes the original event to `classify_document` with `PypdfTextExtractor` and `RulesDocumentClassifier`. The handler remains responsible for service-level request validation and classification.

For batch JSON, the local runner will accept `--pdf-dir` and resolve each mock URL to a file in that directory using its decoded fixture filename. In local mode, a supplied string `metadata.file_name` must exactly match that URL-derived filename; missing or null `file_name` is allowed. The directory adapter must reject path escapes and symlinks. This local file mapping does not change the Lambda request contract, and HTTP/HTTPS URLs remain unsupported.

For a JSON array, the planned command is:

```sh
PYTHONPATH=src .venv/bin/python scripts/classify_request.py "$HOME/Downloads/requests.json" --pdf-dir "$HOME/Downloads/pdfs"
```

### Locating the PDF from the request JSON

When `scripts/classify_request.py` is run with neither `--pdf` nor `--pdf-dir`, the request JSON alone says where each PDF is, for a single object or an array. The local runner builds a `LocalDocumentRetriever` rooted at the request file's directory and accepts three forms of `document_url`: `mock://fixtures/<name>.pdf` (a file with that name in the request file's directory), a relative path such as `pdfs/<name>.pdf` (confined to that directory; `.`/`..` segments, absolute paths and symlinks are rejected), and `file:///absolute/path/<name>.pdf` (`.pdf` only, regular files only, no `.`/`..` segments, no symlinks). A string `metadata.file_name` must equal the PDF's file name in every form, otherwise the item returns `FIXTURE_FILENAME_MISMATCH`. HTTP/HTTPS URLs are still not fetched and return `INVALID_DOCUMENT_URL`. This is a local-development convenience only: the Lambda handler and its default fixture retriever are unchanged, so the public request contract does not grant filesystem access. `--pdf` and `--pdf-dir` keep their existing mock-URL-only behavior.

## User Stories

1. As an integration engineer, I want to submit a document URL with metadata, so that another 12Build service can receive a classification.
2. As an integration engineer, I want successful results to include the original request identifier, so that I can correlate the result with upstream work.
3. As an integration engineer, I want a classified result to contain exactly one category identifier, so that downstream code has a stable contract.
4. As an integration engineer, I want category identifiers to remain `quote`, `drawing`, `specification`, `bill_of_quantities`, `contract`, and `other`, so that integrations use the exact API vocabulary.
5. As an integration engineer, I want **Other** used only when evidence positively establishes that the document falls outside the five named categories, so that catch-all behavior is semantically meaningful.
6. As an integration engineer, I want insufficient or conflicting evidence to produce `status: ambiguous` instead of **Other** or a guessed category, so that uncertainty is visible.
7. As an integration engineer, I want ambiguous results to retain the strongest candidate **Confidence** when available, so that callers can inspect evidence strength without mistaking it for category assignment.
8. As an integration engineer, I want **Confidence** documented consistently for classified and ambiguous outcomes, so that I do not interpret it as an unsupported calibrated probability.
9. As an integration engineer, I want **Confidence** to be a 0.0–1.0 strongest-candidate score and null when the selected method cannot produce a meaningful score, so that the API never fabricates a value.
10. As a maintainer, I want a pure Python public handler usable locally and from a Lambda entry point, so that one implementation supports local validation and deployment.
11. As a maintainer, I want document retrieval behind a replaceable interface, so that fixture and future retrieval implementations can be changed independently.
12. As a maintainer, I want fixture-backed retrieval as the default source, so that tests are deterministic and require no external service.
13. As a maintainer, I want fixture names looked up exactly within the configured in-memory fixture mapping, so that retrieval cannot access arbitrary local files.
14. As a maintainer, I want malformed mock URLs and path-traversal attempts rejected, so that fixture retrieval remains a controlled in-memory boundary.
15. As a maintainer, I want known fixture URLs to return deterministic document bytes and unknown fixture names to return a machine-readable `DOCUMENT_NOT_FOUND` processing error.
16. As a maintainer, I want text extraction behind an interface, so that extractors can be changed or compared independently.
17. As a maintainer, I want a lightweight local PDF text extractor in the first implementation, so that extraction requires no paid API.
18. As a maintainer, I want valid, sparse, empty, and corrupted PDF extraction outcomes tested separately, so that extraction quality is visible without contaminating classification data.
19. As a maintainer, I want textless or unreadable PDFs handled explicitly, so that the service never claims to understand unseen content.
20. As a maintainer, I want OCR kept out of the first implementation, so that scanned or image-only PDFs are documented as unsupported rather than silently handled.
21. As a maintainer, I want drawings with little extractable text to remain ambiguous or support only a conservative evidence-based decision, so that sparse evidence is not presented as full understanding.
22. As a maintainer, I want extracted text to be the primary signal and filename or metadata to be supporting evidence, so that classification follows document purpose rather than only naming conventions.
23. As a maintainer, I want each classifier approach exposed through a common interface, so that rules and a lightweight learned classifier can be compared without changing the public service.
24. As a maintainer, I want the rules-first baseline implemented before adding a lightweight learned classifier, so that simplicity wins unless evidence supports more complexity.
25. As a maintainer, I want additional complexity justified by held-out results, error analysis, and representative data, so that synthetic scores alone do not establish production reliability.
26. As a maintainer, I want ambiguous predictions reported rather than silently excluded, so that classification accuracy is not separated from operational coverage.
27. As a maintainer, I want automation coverage reported alongside classification quality, so that accuracy, ambiguity, and automation trade-offs are understandable.
28. As a maintainer, I want held-out macro-F1, per-category precision and recall, a confusion matrix, and ambiguous rate, so that category-level failures are visible.
29. As a maintainer, I want retrieval and extraction failures reported separately from classification metrics, so that processing failures cannot improve or worsen classifier scores.
30. As a maintainer, I want filename-only and extraction-enabled baselines compared, so that the contribution of extracted text is measurable.
31. As a maintainer, I want the ambiguity threshold, if used, selected only from validation data and a conservative initial behavior, so that threshold tuning cannot leak into final-test interpretation.
32. As a maintainer, I want separate training, validation, and final-test datasets, so that final-test data remains unbiased.
33. As a maintainer, I want no template, project, or document-family leakage between dataset splits, so that results do not overstate synthetic generalization.
34. As a maintainer, I want synthetic PDFs generated deterministically, so that test runs are repeatable.
35. As a maintainer, I want fixture coverage for all six API categories, positive **Other** examples, and ambiguous examples, so that all public category outcomes are exercised.
36. As a maintainer, I want classification fixtures separated from extraction and retrieval fixtures, so that processing failures are never mislabeled as classification categories.
37. As a maintainer, I want retrieval fixtures covering existing documents, missing documents, invalid URLs, and path-traversal attempts.
38. As a maintainer, I want extraction fixtures covering valid text, sparse text, empty text, and corrupted PDFs.
39. As a maintainer, I want actual measured results in the evaluation report, so that the walkthrough contains no invented scores.
40. As a maintainer, I want synthetic-data limitations stated prominently, so that fixture performance is not presented as production reliability.
41. As a maintainer, I want the walkthrough to explain what worked, what failed, and what was learned, so that error analysis is part of the hand-in.
42. As a maintainer, I want a request for anonymized representative examples included for follow-up, so that Lodewijk can support stronger validation if examples can be shared safely.
43. As a developer, I want to run the public classification handler locally using an assignment-shaped JSON request and a PDF supplied with `--pdf`, so that I can demonstrate the real request contract without a document-store service.
44. As an integration engineer, I want to submit a bounded array of classification requests, so that I can process a small batch without changing the single-document contract.
45. As an integration engineer, I want one result for every batch position in the same order, so that I can correlate results with submitted requests even when some items fail.
46. As an integration engineer, I want item-level failures represented in their own result while later items continue, so that one bad document does not discard the rest.
47. As a maintainer, I want batch processing to reuse the existing single-document handler and injected dependencies, so that validation, retrieval, extraction, and classification logic is not duplicated.
48. As a maintainer, I want empty and oversized batches rejected before any item is processed, so that request-size limits are deterministic and inexpensive.
49. As a developer, I want local batch execution to map each mock URL to a file under a supplied PDF directory, so that I can demonstrate the same JSON contract with multiple local PDFs.
50. As a developer, I want local metadata filenames checked against the URL-derived fixture filename, so that a mismatch cannot silently classify a different local file than it names.
51. As a maintainer, I want duplicate request IDs handled deterministically within a batch, so that callers do not receive ambiguous correlation identifiers.
52. As a Lambda operator, I want the router to avoid starting an item when the remaining invocation budget is insufficient, so that it can return structured outcomes for work it did not start.
53. As a developer, I want the local JSON runner to prompt for a request-file path when invoked without arguments and infer single or batch mode from the JSON shape, so that I can run either form without selecting a mode.

## Implementation Decisions

- Start with transparent rules using extracted text as primary evidence and filename or metadata as supporting evidence.
- Keep retrieval, extraction, and classification behind replaceable interfaces.
- Keep one pure Python public handler usable both locally and from a Lambda entry point.
- Use fixture-backed retrieval for deterministic tests and keep retrieval behind the existing replaceable interface.
- Live HTTP retrieval and SSRF protection are potential future extensions, not implementation requirements for the initial service.
- Look up fixture names exactly in the configured in-memory fixture mapping. Do not resolve fixture names to filesystem paths.
- Reject malformed mock URLs and path-traversal attempts with `INVALID_DOCUMENT_URL`.
- Return `DOCUMENT_NOT_FOUND` for a syntactically valid fixture URL whose key is absent from the fixture mapping.
- Return `request_id`, `status`, `category`, `confidence`, and structured processing error fields when applicable.
- `status` is `classified` or `ambiguous`. Ambiguous is an outcome status, not a seventh **Document Category**.
- Use **Other** only for positive evidence that a **Document** falls outside the five named categories. Use ambiguous for insufficient or conflicting evidence.
- **Confidence** is a 0.0–1.0 strongest-candidate score under the selected method. It is not necessarily calibrated and may be null when no meaningful score exists.
- For an ambiguous result, preserve the strongest candidate score when available while not assigning that category.
- Keep retrieval, MIME, and extraction failures as explicit processing errors, separate from category classification. Processing errors preserve `request_id` and use stable machine-readable identifiers.
- Do not implement OCR in the first implementation.
- Keep a lightweight learned classifier modular and optional. Compare it with the rules baseline only after held-out synthetic evaluation and, when available, representative data.
- Select ambiguity behavior only from validation data and document the resulting coverage and error trade-offs.
- Reserve a final-test dataset for one unbiased evaluation after implementation and threshold decisions are complete.
- Prevent template, project, and document-family leakage across training, validation, and final-test splits.
- Report classification metrics separately from retrieval and extraction failures.
- Use deterministic, small synthetic fixtures, with separate training, validation, and final-test sets.
- Ask Lodewijk for anonymized representative examples, but proceed with synthetic fixtures without waiting.
- Use the existing ADR for ambiguous status versus document category as the governing API decision.
- Keep `scripts/classify_local_pdf.py` as the direct local-PDF runner and add `scripts/classify_request.py` as a separate JSON-contract runner.
- When `scripts/classify_request.py` is invoked without a request path or PDF flags, prompt for a JSON file path and infer single or batch mode from whether the parsed content is an object or array.
- The JSON-contract runner accepts a request JSON path and a local PDF path via `--pdf`. It reads and parses the JSON, reads the PDF bytes, derives the fixture key from the mock URL, and registers those bytes in `FixtureDocumentRetriever`.
- Pass the original parsed JSON event to `classify_document`, injecting the fixture retriever, `PypdfTextExtractor`, and `RulesDocumentClassifier`. Do not duplicate handler validation, PDF extraction, or classification logic, and do not rewrite the public request contract.
- Malformed JSON, invalid CLI argument combinations, invalid/unreadable local PDF paths, corrupt PDFs, and unsupported URL schemes must be reported clearly. A missing request-file argument without PDF flags starts the interactive path prompt. The fixture retriever remains the only retrieval implementation used by this local runner; HTTP/HTTPS URLs are not fetched.
- Accept either a single request object or a top-level array at the service router. Keep `classify_document` as the single-document operation. A single object preserves its existing response; arrays return an array, including for one-item arrays.
- Process arrays sequentially, with a maximum of 10 positions. Count malformed entries toward the limit, reject empty and oversized arrays before processing, preserve result order, and continue after item-level errors.
- Return exactly one existing handler result per array position; do not add item indexes, filter errors, or append an aggregate summary.
- Reuse one injected retriever, extractor, and classifier dependency set per batch; do not cache repeated URLs or introduce cross-invocation idempotency. Preserve each original request ID and metadata when passing the item to the single-document handler.
- Treat `document_url` as the retrieval key. Metadata is passed through unchanged and is not an authorization credential or a retrieval override. HTTP/HTTPS remains unsupported.
- In local CLI mode, support `--pdf` for a single request and `--pdf-dir` for an array. Resolve local files only from the URL-derived fixture filename; if `metadata.file_name` is a string, require an exact, case-sensitive match. Absent or null metadata filenames are allowed. A mismatch returns `FIXTURE_FILENAME_MISMATCH`.
- Confine directory-backed local retrieval to the selected directory and reject symlinks and path escapes. Map missing files, unreadable files, and corrupt PDFs to `DOCUMENT_NOT_FOUND`, `FILE_UNREADABLE`, and `PDF_UNREADABLE`, respectively.
- Reject a duplicate non-empty request ID at each later occurrence with `DUPLICATE_REQUEST_ID`. The first valid non-empty ID reserves it even if processing that item later fails. Request IDs correlate only within one batch; there is no cross-invocation idempotency.
- For a non-empty array of at most 10 items, return exactly one standard result per input position in order. Item errors do not stop subsequent processing. Empty arrays return `EMPTY_BATCH`; arrays over the limit return `BATCH_TOO_LARGE` with `max_items` and `actual_items`, before any item is processed. Batch-level errors have no document `request_id`. Non-array, non-object top-level values retain the existing `INVALID_REQUEST` behavior.
- In Lambda, check the remaining invocation time before starting each item and return `BATCH_TIME_BUDGET_EXCEEDED` for items not started when the configured reserve cannot be maintained, preserving a valid item request ID for correlation. This is best-effort: a hard timeout during an in-flight item can still lose the whole synchronous response.
- Configure the Lambda reserve with `DOCUMENT_CLASSIFICATION_BATCH_TIME_RESERVE_MS`; the 1000 ms default is provisional and must not be presented as production-calibrated. Tune it using representative document and runtime measurements. The local JSON runner does not use this Lambda guard.
- Do not choose byte or page limits from the current synthetic fixtures. Measure anonymized representative documents and runtime/memory before setting numeric production limits. Keep the feature internal/demo-only until retrieval security, authorization, measured resource limits, and observability are addressed.
- Keep orchestration free of logging side effects. Any later production telemetry must redact document text, full URLs, and raw metadata.

## Testing Decisions

The highest-level external seam is the public classification handler. Tests at this seam inject fixture retrieval and extraction and assert request correlation, classification or ambiguous status, category, confidence, and structured processing errors.

The second seam is the classifier-comparison seam. It compares approaches against held-out synthetic fixtures and measures classification quality, ambiguity rate, coverage, and errors without asserting private implementation details. Threshold selection uses validation fixtures only; final-test fixtures are used once for final reporting.

The third seam group consists of narrow adapter tests for retrieval and extraction. Fixture retrieval tests cover known fixture lookup, missing documents, malformed mock URLs, and path-traversal attempts. Extraction tests cover valid text, sparse text, empty text, and corrupted PDFs.

The local JSON-request runner is tested as a CLI boundary and through the actual public handler. Tests cover interactive request-file input, object/array mode detection, assignment-shaped request preservation, mapping the mock URL filename to the supplied PDF bytes, malformed JSON and invalid CLI arguments, invalid local paths, corrupt PDFs, and unsupported HTTP/HTTPS URLs. These tests must not invoke fixture generation or the locked final evaluation.

The batch router is tested through its public service boundary with injected dependencies. Cover single-object compatibility, one-item and multi-item arrays, exact ordering and cardinality, continuation after item errors, metadata and request-ID preservation, duplicate IDs, empty and oversized batches before retrieval, malformed positions counting toward the limit, top-level invalid input, and deadline exhaustion before an item starts. Test the local `--pdf-dir` adapter for URL-to-file mapping, filename mismatch, missing/unreadable/corrupt files, and directory confinement including symlinks. Verify no HTTP request is made.

Classification fixtures cover all six API category identifiers, positive **Other** examples, and ambiguous examples. Extraction or retrieval failures must not be relabeled as classification categories. Fixture splits avoid template, project, and document-family leakage.

Tests assert externally visible behavior and measured outcomes rather than library internals or private score formulas.

The evaluation report reports actual results only and labels synthetic-fixture performance clearly as synthetic evidence, not production reliability.

## Out of Scope

- AWS deployment or paid API dependencies; deployment does not require an AWS account or paid API.
- Live HTTP or HTTPS retrieval, SSRF protection, DNS rebinding protection, redirect validation, TLS-specific handling, network timeouts, and download-size limits.
- OCR for scanned or image-only PDFs.
- Multi-label classification or assignment of more than one primary category.
- Treating ambiguous as a seventh category.
- Production reliability claims based only on synthetic fixtures.
- Cloud storage, authentication, tenant authorization, or persistent document indexing.
- Concurrent batch processing, retries, cross-invocation idempotency, and caching repeated URLs.
- Asynchronous job submission and polling. Consider a separate asynchronous API if measured item work cannot safely fit within the synchronous invocation budget.
- Selecting production byte/page limits or claiming production readiness without representative documents and resource measurements.

## Further Notes

Live HTTP retrieval and SSRF protection may be considered as future extensions behind the existing replaceable retrieval interface.

The repository hand-in should include the implementation, deterministic evaluation fixtures, reproducible evaluation commands, and a walkthrough covering design choices, measured results, failures, ambiguity semantics, and limitations.
