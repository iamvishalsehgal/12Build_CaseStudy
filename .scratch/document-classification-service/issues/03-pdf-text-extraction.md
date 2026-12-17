# 03: Add local PDF text extraction

**What to build:** A replaceable local PDF text-extraction adapter that exposes clear outcomes for valid, sparse, empty, and corrupted documents without OCR.

**Blocked by:** 01: Establish the service skeleton and public result contract

**Status:** ready-for-agent

- [ ] Valid text is extracted through a lightweight local dependency.
- [ ] Sparse text is returned without being mistaken for full document understanding.
- [ ] A valid PDF with no extractable text produces a distinct stable machine-readable processing outcome.
- [ ] A corrupted or unreadable PDF produces a distinct stable machine-readable processing outcome.
- [ ] Both no-text and unreadable outcomes preserve request_id and are controlled processing errors.
- [ ] Extraction behavior is usable behind the public handler.
- [ ] Scanned or image-only PDFs are not silently interpreted as extracted text.
