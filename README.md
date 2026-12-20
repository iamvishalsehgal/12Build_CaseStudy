# 12Build Document Classification Service

A Python service that extracts text from PDFs and classifies construction
documents. Retrieval, extraction, and classification are replaceable components;
the Lambda-style handler and local command-line runner use the same service
logic.

## Classification contract

The six category values are `quote`, `drawing`, `specification`,
`bill_of_quantities`, `contract`, and `other`. A result has `status` set to
`classified` or `ambiguous`. Ambiguous is not a category: it indicates
insufficient or conflicting evidence and returns `category: null`. `other` is
used only when there is positive evidence that a document is outside the five
named construction categories. Retrieval and extraction failures are reported
as processing errors.

The selected classifier is a transparent rules baseline. It uses extracted
text as its primary signal and filename or metadata as supporting evidence.
Confidence is a strongest-candidate score, not necessarily a calibrated
probability.

## Local usage

From the repository root, start the interactive request runner:

```sh
PYTHONPATH=src .venv/bin/python scripts/classify_request.py
```

Enter a request JSON path when prompted. A JSON object is treated as one
request; a top-level JSON array is treated as a batch. For example:

```sh
PYTHONPATH=src .venv/bin/python scripts/classify_request.py examples/single-request.json
PYTHONPATH=src .venv/bin/python scripts/classify_request.py examples/batch-requests.json
```

The examples use local PDFs in `examples/`. The batch includes ambiguous,
empty, and corrupt PDFs to exercise error handling; a nonzero exit status is
expected when any item fails. HTTP(S) retrieval and OCR are not implemented.

Run the tests with:

```sh
PYTHONPATH=src:. .venv/bin/pytest -q
```

## Evaluation and limitations

The classifier comparison and final evaluation use synthetic fixtures, not
representative 12Build documents. The final evaluation reports macro-F1 of
`0.111` and automated classification of `1/12` known-category documents.
These results show that the classifier should not be used for unattended
production decisions. Resource limits for large or adversarial PDFs are also
not configured.

See [`docs/spec.md`](docs/spec.md) for the service contract,
[`docs/classifier-selection.md`](docs/classifier-selection.md) for model
comparison, and [`docs/walkthrough.md`](docs/walkthrough.md) for results and
error analysis.
