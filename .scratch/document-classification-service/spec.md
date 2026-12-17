Status: ready-for-agent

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
11. As a maintainer, I want document retrieval behind an interface, so that live HTTP, fixture, and mock sources can be changed independently.
12. As a maintainer, I want mock retrieval as the default test source, so that tests are deterministic and require no external service.
13. As a maintainer, I want an HTTP retrieval adapter, so that a real document URL can be retrieved without coupling retrieval to classification.
14. As a maintainer, I want HTTP and HTTPS URL validation, blocking of private, link-local, loopback, reserved, and otherwise internal destinations, and validation of every redirect destination before following it, so that document retrieval is resistant to SSRF.
15. As a maintainer, I want retrieval requests to use timeouts and a maximum download size, so that hung or oversized responses fail safely.
16. As a maintainer, I want retrieval failures reported as explicit, machine-readable **Processing Error** results that preserve `request_id`, so that callers can handle failures reliably.
17. As a maintainer, I want text extraction behind an interface, so that extractors can be changed or compared independently.
18. As a maintainer, I want a lightweight local PDF text extractor in the first implementation, so that extraction requires no paid API.
19. As a maintainer, I want valid, sparse, empty, and corrupted PDF extraction outcomes tested separately, so that extraction quality is visible without contaminating classification data.
20. As a maintainer, I want textless or unreadable PDFs handled explicitly, so that the service never claims to understand unseen content.
21. As a maintainer, I want OCR kept out of the first implementation, so that scanned or image-only PDFs are documented as unsupported rather than silently handled.
22. As a maintainer, I want drawings with little extractable text to remain ambiguous or support only a conservative evidence-based decision, so that sparse evidence is not presented as full understanding.
23. As a maintainer, I want extracted text to be the primary signal and filename or metadata to be supporting evidence, so that classification follows document purpose rather than only naming conventions.
24. As a maintainer, I want each classifier approach exposed through a common interface, so that rules and a lightweight learned classifier can be compared without changing the public service.
25. As a maintainer, I want the rules-first baseline implemented before adding a lightweight learned classifier, so that simplicity wins unless evidence supports more complexity.
26. As a maintainer, I want additional complexity justified by held-out results, error analysis, and representative data, so that synthetic scores alone do not establish production reliability.
27. As a maintainer, I want ambiguous predictions reported rather than silently excluded, so that classification accuracy is not separated from operational coverage.
28. As a maintainer, I want automation coverage reported alongside classification quality, so that accuracy, ambiguity, and automation trade-offs are understandable.
29. As a maintainer, I want held-out macro-F1, per-category precision and recall, a confusion matrix, and ambiguous rate, so that category-level failures are visible.
30. As a maintainer, I want retrieval and extraction failures reported separately from classification metrics, so that processing failures cannot improve or worsen classifier scores.
31. As a maintainer, I want filename-only and extraction-enabled baselines compared, so that the contribution of extracted text is measurable.
32. As a maintainer, I want the ambiguity threshold, if used, selected only from validation data and a conservative initial behavior, so that threshold tuning cannot leak into final-test interpretation.
33. As a maintainer, I want separate training, validation, and final-test datasets, so that final-test data remains unbiased.
34. As a maintainer, I want no template, project, or document-family leakage between dataset splits, so that results do not overstate synthetic generalization.
35. As a maintainer, I want synthetic PDFs generated deterministically, so that test runs are repeatable.
36. As a maintainer, I want fixture coverage for all six API categories, positive **Other** examples, and ambiguous examples, so that all public category outcomes are exercised.
37. As a maintainer, I want classification fixtures separated from extraction and retrieval fixtures, so that processing failures are never mislabeled as classification categories.
38. As a maintainer, I want retrieval fixtures covering existing documents, missing documents, invalid URLs, SSRF destinations, redirects, timeouts, and oversized downloads.
39. As a maintainer, I want extraction fixtures covering valid text, sparse text, empty text, and corrupted PDFs.
40. As a maintainer, I want actual measured results in the evaluation report, so that the walkthrough contains no invented scores.
41. As a maintainer, I want synthetic-data limitations stated prominently, so that fixture performance is not presented as production reliability.
42. As a maintainer, I want the walkthrough to explain what worked, what failed, and what was learned, so that error analysis is part of the hand-in.
43. As a maintainer, I want a request for anonymized representative examples included for follow-up, so that Lodewijk can support stronger validation if examples can be shared safely.

## Implementation Decisions

- Start with transparent rules using extracted text as primary evidence and filename or metadata as supporting evidence.
- Keep retrieval, extraction, and classification behind replaceable interfaces.
- Keep one pure Python public handler usable both locally and from a Lambda entry point.
- Use mock retrieval for deterministic tests and a separate HTTP retrieval adapter for live document retrieval.
- Retrieve only validated HTTP or HTTPS URLs. Block private, loopback, link-local, reserved, and otherwise internal destination classes. Revalidate every redirect destination and preserve timeout and maximum-download-size controls.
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

## Testing Decisions

The highest-level external seam is the public classification handler. Tests at this seam inject mock retrieval and extraction and assert request correlation, classification or ambiguous status, category, confidence, structured processing errors, and SSRF-policy outcomes where retrieval behavior is caller-visible.

The second seam is the classifier-comparison seam. It compares approaches against held-out synthetic fixtures and measures classification quality, ambiguity rate, coverage, and errors without asserting private implementation details. Threshold selection uses validation fixtures only; final-test fixtures are used once for final reporting.

The third seam group consists of narrow adapter tests for retrieval and extraction. Retrieval tests cover existing documents, missing documents, invalid URLs, SSRF destinations, redirect destinations, timeouts, and oversized downloads. Extraction tests cover valid text, sparse text, empty text, and corrupted PDFs.

Classification fixtures cover all six API category identifiers, positive **Other** examples, and ambiguous examples. Extraction or retrieval failures must not be relabeled as classification categories. Fixture splits avoid template, project, and document-family leakage.

Tests assert externally visible behavior and measured outcomes rather than library internals or private score formulas.

The evaluation report reports actual results only and labels synthetic-fixture performance clearly as synthetic evidence, not production reliability.

## Out of Scope

- AWS deployment or paid API dependencies; deployment does not require an AWS account or paid API.
- OCR for scanned or image-only PDFs.
- Multi-label classification or assignment of more than one primary category.
- Treating ambiguous as a seventh category.
- Production reliability claims based only on synthetic fixtures.
- Cloud storage, authentication, tenant authorization, or persistent document indexing.

## Further Notes

The repository hand-in should include the implementation, deterministic evaluation fixtures, reproducible evaluation commands, and a walkthrough covering design choices, measured results, failures, ambiguity semantics, and limitations.
