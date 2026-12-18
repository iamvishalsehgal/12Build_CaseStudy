# 14: Running local JSON batches from a PDF directory

**What to build:** Let developers exercise the assignment-shaped JSON contract locally for one request or a batch, using the existing public handler and local PDF files selected by each supported mock URL.

**Blocked by:** 11: Routing bounded classification batches; 12: Rejecting duplicate batch request IDs.

**Status:** ready-for-agent

- [ ] The local JSON runner retains `--pdf` for one request and accepts `--pdf-dir` for an array; incompatible argument combinations fail clearly.
- [ ] Each mock URL resolves only to the local PDF whose name matches its decoded URL-derived fixture filename, using the existing replaceable retrieval interface.
- [ ] If `metadata.file_name` is a string, it must exactly and case-sensitively match the URL-derived filename. An absent or null value is allowed; a mismatch returns `FIXTURE_FILENAME_MISMATCH`.
- [ ] The same filename consistency rule applies to single-request and batch local execution; metadata is not used as a retrieval override or authorization.
- [ ] Local directory resolution rejects symlinks and paths escaping the selected directory.
- [ ] Missing, unreadable, and corrupt PDFs produce `DOCUMENT_NOT_FOUND`, `FILE_UNREADABLE`, and `PDF_UNREADABLE`, respectively, through the actual public handler where applicable.
- [ ] Unsupported HTTP/HTTPS URLs are rejected without network access.
- [ ] Batch outputs preserve input order, item-level failures do not stop later items, and duplicate request IDs use the shared router behavior.
- [ ] Tests cover the CLI boundary, actual handler integration, filename mapping/mismatch, path confinement, and file/PDF errors.
- [ ] Documentation identifies this as a local development/demo utility. Changes are limited to the runner and retrieval adapter; classifier behavior, threshold, fixtures, locked evaluation, and reports remain unchanged.
