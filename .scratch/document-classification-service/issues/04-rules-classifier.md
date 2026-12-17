# 04: Implement the rules-first Document classifier

**What to build:** An end-to-end rules-first classification path that uses extracted text as the primary evidence and filename or metadata as supporting evidence.

**Blocked by:** 01: Establish the service skeleton and public result contract; 03: Add local PDF text extraction

**Status:** ready-for-agent

- [ ] The classifier is replaceable behind a common interface.
- [ ] Extracted text is the primary classification evidence.
- [ ] Filename and metadata support text evidence but do not replace it.
- [ ] Positive evidence outside the five named categories produces Other.
- [ ] Insufficient or conflicting evidence produces an Ambiguous Document outcome.
- [ ] A Document with no recognizable category signals becomes ambiguous and is not automatically assigned Other.
- [ ] Ambiguous results retain a strongest-candidate confidence score when available without assigning a category.
- [ ] Retrieval and extraction failures remain processing errors separate from classification.
