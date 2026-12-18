# 09: Local JSON request runner with PDF fixture injection

**Background:** The service already exposes `classify_document` and a fixture-backed retriever. A developer should be able to exercise the assignment-shaped JSON request locally while supplying the referenced PDF from disk, without a remote document store or a change to the Lambda contract.

**What to build:** A local CLI at `scripts/classify_request.py` that accepts a JSON request path and a local PDF path through `--pdf`, registers the PDF bytes under the fixture name in the request's `mock://fixtures/...` URL, and invokes the existing public handler.

**Scope:**

- Parse the original assignment-shaped request JSON, including `request_id`, `document_url`, and `metadata`.
- Read the local PDF supplied through `--pdf`.
- Use `FixtureDocumentRetriever`, `PypdfTextExtractor`, `RulesDocumentClassifier`, and `classify_document`.
- Preserve the original request event, including its request ID and supplied metadata.
- Print the standard classification or structured processing-error response as readable JSON.
- Keep `scripts/classify_local_pdf.py` as the direct PDF-path runner; this ticket adds the JSON-contract runner.

**Non-goals:**

- Changing the Lambda handler, its request/response contract, or existing service behavior.
- Live HTTP/HTTPS retrieval, SSRF handling, redirects, network timeouts, or download-size limits.
- Duplicating request validation, PDF extraction, or classification logic.
- Modifying the classifier, confidence threshold, fixtures, evaluation code, or reports.
- Adding a web interface or additional dependencies.
- Regenerating fixtures or running the locked final-test evaluation.

**Dependencies:** Existing `classify_document` handler, `FixtureDocumentRetriever`, `PypdfTextExtractor`, and `RulesDocumentClassifier` in `src/document_classifier/`.

**Blocked by:** None; the service components this utility composes already exist.

**Status:** completed

## Implementation tasks

- Add a CLI accepting the request JSON path and required `--pdf` path.
- Parse JSON and retain the original event for the handler call.
- Validate the mock URL sufficiently to identify its fixture filename; register the bytes read from `--pdf` using that key.
- Inject the existing fixture retriever, PDF extractor, and rules classifier into `classify_document`.
- Produce stable, readable JSON for success and errors, with a non-zero exit status for invalid input or processing errors.
- Keep path/JSON/CLI error handling local to the script; leave service-level validation and processing errors to existing components.
- Document the manual command and the distinction from `classify_local_pdf.py`.

## Acceptance criteria

- [x] A valid assignment-shaped JSON request and valid PDF produce a response by calling the actual `classify_document` handler.
- [x] The handler receives the original parsed event; `request_id` and supplied metadata are preserved.
- [x] The filename in a supported `mock://fixtures/<filename>.pdf` URL is the fixture key mapped to the bytes supplied through `--pdf`.
- [x] The runner uses `PypdfTextExtractor` and `RulesDocumentClassifier`; it does not duplicate extraction, classification, or handler validation.
- [x] Success output is readable JSON containing `request_id`, `status`, `category`, and `confidence`; structured processing errors are included when present.
- [x] Malformed JSON and missing required CLI arguments fail clearly and do not produce a misleading classification.
- [x] Relative, missing, non-file, or unreadable PDF paths produce clear errors.
- [x] Corrupt PDF bytes produce the existing structured `PDF_UNREADABLE` processing error through the public handler.
- [x] HTTP/HTTPS URLs are rejected by the fixture-backed path and are never silently fetched or rewritten into a mock URL.
- [x] `classify_local_pdf.py` remains available for direct PDF-path classification.
- [x] Existing application behavior and the locked final evaluation remain unchanged.

## Required tests

- [x] Unit-test valid JSON parsing and preservation of request ID and metadata.
- [x] Integration-test a valid request and PDF through the actual public handler, verifying the mock URL resolves to the supplied bytes.
- [x] Test malformed JSON and missing request/`--pdf` arguments.
- [x] Test relative, missing, non-file, and unreadable PDF paths.
- [x] Test corrupt PDF bytes returning `PDF_UNREADABLE`.
- [x] Test HTTP and HTTPS request URLs are rejected without network access.
- [x] Verify tests do not invoke fixture generation, modify the classifier/threshold, or run the locked final evaluation.

## Manual demonstration

```sh
PYTHONPATH=src .venv/bin/python scripts/classify_request.py "$HOME/Downloads/example_request.json" --pdf "$HOME/Downloads/quotation.pdf"
```

For a valid PDF and supported mock URL, expect the standard handler JSON response with the request ID and classification outcome. For malformed input or file errors, expect a clear error; for a corrupt PDF or unsupported mock URL, expect the corresponding structured handler error.

## Security and architectural considerations

- The local path is read only after validation; its bytes are placed in an in-memory mapping and are not resolved as a retriever filesystem path.
- The runner must use the filename from the mock URL as the exact fixture key. It must not infer a different document URL or fetch remote content.
- Passing the original event keeps the local utility honest about the public request contract and avoids a second validation/classification implementation.
- The utility is for local development and demonstration only; it does not add authentication, tenant authorization, or production retrieval safeguards.
