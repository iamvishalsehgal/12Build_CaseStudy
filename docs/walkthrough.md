# Document classifier walkthrough

## Final decision and scope

The service uses the extraction-enabled `RulesDocumentClassifier`, with the
confidence threshold selected on validation: `0.6000000000000001`. The
multinomial Naive Bayes implementation remains an evaluation candidate and is
not the default classifier. The final-test report is
[`final-evaluation.json`](final-evaluation.json); it records one evaluation
with the locked approach and threshold.

The final evaluation used 12 known-category fixtures and 2 expected-ambiguous
fixtures. Results are synthetic evidence only and do not establish production
reliability.

## Final-test results

| Metric | Result |
| --- | ---: |
| Macro-F1 | 0.111 |
| Category coverage | 1/12 (8.3%) |
| Automatic classification rate | 1/14 (7.1%) |
| Ambiguous prediction rate | 13/14 (92.9%) |
| False acceptance of expected-ambiguous fixtures | 0/2 (0%) |

Per-category precision and recall:

| Category | Precision | Recall |
| --- | ---: | ---: |
| quote | 0.000 | 0.000 |
| drawing | 0.000 | 0.000 |
| specification | 0.000 | 0.000 |
| bill_of_quantities | 0.000 | 0.000 |
| contract | 1.000 | 0.500 |
| other | 0.000 | 0.000 |

Confusion matrix; ambiguous predictions are abstentions, not a seventh
Document Category:

| Actual \ Predicted | quote | drawing | specification | bill_of_quantities | contract | other | ambiguous |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| quote | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| drawing | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| specification | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| bill_of_quantities | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| contract | 0 | 0 | 0 | 0 | 1 | 0 | 1 |
| other | 0 | 0 | 0 | 0 | 0 | 0 | 2 |

The rules correctly abstained on both expected-ambiguous documents and
classified one contract fixture. It abstained on the other 11 known-category
documents. This preserves uncertainty rather than guessing, but the low
coverage and missed categories make the classifier unsuitable for unattended
production decisions.

## Validation comparison and error analysis

Validation selected the rules baseline using category macro-F1 minus the
false-acceptance rate on expected-ambiguous fixtures. The rules scored 0.222
macro-F1 with 16.7% coverage and no false acceptance. Naive Bayes reached 0.603
macro-F1 and 100% coverage at its category-only threshold, but falsely
classified 11 of 12 ambiguous fixtures. At an ambiguity-aware threshold it
scored 0.111 macro-F1 with 8.3% coverage and no false acceptance, so the rules
baseline remained the better selected approach.

The principal failure is abstention on valid category documents whose wording
does not match the rule evidence. The final confusion matrix shows this for
five categories; the lone contract classification has 50% recall. This is
consistent with the validation error analysis and shows that a zero false
acceptance result does not imply useful category coverage.

## Contract and limitations

- **Categories and ambiguity:** A classified result has one of `quote`,
  `drawing`, `specification`, `bill_of_quantities`, `contract`, or `other`.
  `ambiguous` is an outcome status, not a category. Use `other` only with
  positive evidence that a document is outside the five named categories.
- **Confidence:** A 0.0–1.0 strongest-candidate score under the selected
  classifier; it is not necessarily a calibrated probability. It may be null
  when the method has no meaningful score. Ambiguous results do not assign the
  strongest candidate as their category.
- **Processing errors:** Retrieval and extraction failures are separate from
  classification. Stable codes include `INVALID_DOCUMENT_URL`,
  `DOCUMENT_NOT_FOUND`, `PDF_NO_TEXT`, and `PDF_UNREADABLE`; the handler
  preserves `request_id` in processing-error responses when supplied.
- **Retrieval and SSRF:** The implemented retriever accepts only exact fixture
  names from an in-memory mapping and rejects malformed mock URLs and
  path-traversal attempts. Live HTTP(S) retrieval is not implemented, so this
  service does not provide SSRF protection. Any future network retriever must
  add and test SSRF safeguards before use.
- **Extraction limits:** The current PDF extractor has no configured byte,
  page-count, or processing-time limit. Large or adversarial documents need
  resource limits before production deployment.
- **OCR:** OCR is not implemented. Scanned or image-only PDFs may produce
  `PDF_NO_TEXT` and remain unsupported.
- **Evidence:** Fixtures are deterministic synthetic examples. Their scores
  do not establish production reliability or replace testing with
  representative, anonymized documents.

## Reproducibility and artifacts

The final report is `docs/final-evaluation.json`. The fixture manifest SHA-256
is `7212e9d33fdc1513069ff4a8a2f74ade6810ce57b664f8359231ff3b133c375f`.
The report records the selected approach, validation threshold, metrics,
confusion matrix, category errors, ambiguous false acceptance, and separate
retrieval/extraction fixture outcomes.

To generate the fixtures and run the locked final evaluation in a fresh
workspace, use:

```sh
.venv/bin/python -c 'from document_classifier.fixture_generation import generate_fixtures; generate_fixtures("/tmp/document-classification-fixtures")'
.venv/bin/python -m document_classifier.evaluation /tmp/document-classification-fixtures --final-test --output docs/final-evaluation.json
```

The final-test evaluation must not be used to adjust the classifier or
threshold. Any post-evaluation model changes are exploratory and require a new,
untouched evaluation set.

## Representative data request

No anonymized representative examples were received or recorded as requested
in this workspace. The implementation and evaluation do not depend on receiving
them. A follow-up request for safely anonymized examples remains useful before
making any production-readiness claim.
