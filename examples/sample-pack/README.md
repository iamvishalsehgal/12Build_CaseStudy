# Sample pack: 12Build document classifier

Fictional documents and requests for trying the service. Nothing here is real project data.

## Contents

| File | Purpose |
|---|---|
| `sample_request.json` | One request in the service contract, pointing at `quotation.pdf` |
| `batch_request.json` | A batch of 8 requests (the service accepts 1 to 10 per batch) |
| `expected_batch_results.json` | Output of the current rules classifier for the batch, in input order |
| `pdfs/` | Eight text-based PDFs: one per category, plus two ambiguous cases |

| PDF | Expected result |
|---|---|
| `quotation.pdf` | classified: `quote` |
| `technical_drawing.pdf` | classified: `drawing` |
| `technical_specification.pdf` | classified: `specification` |
| `bill_of_quantities.pdf` | classified: `bill_of_quantities` |
| `construction_contract.pdf` | classified: `contract` |
| `employee_handbook.pdf` | classified: `other` |
| `ambiguous_quotation_and_contract.pdf` | ambiguous (conflicting evidence) |
| `ambiguous_site_notes.pdf` | ambiguous (insufficient evidence) |

## Request format

```json
{
  "request_id": "3249d090-44fd-5dc9-ab43-54076665e200",
  "document_url": "pdfs/quotation.pdf",
  "metadata": {
    "document_id": "doc-001",
    "tenant_id": "tenant-demo",
    "file_name": "quotation.pdf",
    "mime_type": "application/pdf"
  }
}
```

`document_url` is where the PDF is. When you run the local runner with no PDF flag it accepts:

- a path relative to the request JSON, such as `pdfs/quotation.pdf` (used here; no `..`, no symlinks)
- `mock://fixtures/<name>.pdf`, meaning a file with that name next to the request JSON
- `file:///absolute/path/<name>.pdf`

HTTP/HTTPS URLs are never fetched. If `metadata.file_name` is set it must equal the PDF's file name exactly.

## Result format

```json
{"request_id": "...", "status": "classified", "category": "quote", "confidence": 0.6}
```

- `status` is `classified` or `ambiguous`. Ambiguous results have `category: null`.
- `confidence` is a 0 to 1 strength score, not a calibrated probability, and can be null.
- Failures return `{"request_id": "...", "error": {"code": "..."}}`, for example `DOCUMENT_NOT_FOUND`, `PDF_NO_TEXT`, `PDF_UNREADABLE`, `INVALID_DOCUMENT_URL`, `DUPLICATE_REQUEST_ID`.

## Run it

From the root of the 12Build_CaseStudy repository, with the package installed (`pip install -e .`).
Give the runner only the JSON; it reads each PDF from the location named inside it:

```sh
# one document
python scripts/classify_request.py examples/sample-pack/sample_request.json

# the whole batch
python scripts/classify_request.py examples/sample-pack/batch_request.json
```

Results are synthetic-sample behaviour only and say nothing about accuracy on real construction documents.
