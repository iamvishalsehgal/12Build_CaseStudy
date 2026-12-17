# 05: Build deterministic three-way synthetic fixture generation

**What to build:** Deterministically generated training, validation, and final-test synthetic fixtures with separate classification and processing-failure coverage.

**Blocked by:** 01: Establish the service skeleton and public result contract

**Status:** ready-for-agent

- [ ] Fixtures cover quote, drawing, specification, bill_of_quantities, contract, positive Other, and Ambiguous Document examples.
- [ ] Training, validation, and final-test sets are separate.
- [ ] Deterministic plain-text fixtures are generated for classifier development, validation, and final-test evaluation.
- [ ] Deterministic PDFs are generated separately for extraction and end-to-end integration tests.
- [ ] A reproducible manifest records fixture labels and metadata.
- [ ] Template, project, and document-family leakage is prevented across splits.
- [ ] Final-test fixtures are never used for training, rule tuning, or confidence-threshold selection.
- [ ] Valid, sparse, empty, and corrupted PDF extraction cases are separated from classification outcomes.
- [ ] Retrieval cases cover existing documents, missing documents, invalid URLs, unsafe destinations, redirects, timeouts, and oversized downloads.
