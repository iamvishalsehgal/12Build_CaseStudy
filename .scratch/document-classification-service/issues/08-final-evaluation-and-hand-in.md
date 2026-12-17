# 08: Run final-test evaluation and produce the walkthrough hand-in

**What to build:** One unbiased final-test evaluation of the selected classifier followed by a reproducible walkthrough-ready hand-in.

**Blocked by:** 07: Make the final classifier selection

**Status:** ready-for-agent

- [ ] The final-test split is used once after implementation and threshold selection are complete.
- [ ] Final reporting includes macro-F1, per-category precision and recall, a confusion matrix, ambiguous rate, and automation coverage.
- [ ] Ambiguous predictions are abstentions and are reported alongside classification quality rather than silently excluded.
- [ ] Retrieval and extraction failures are reported separately from classification metrics.
- [ ] The selected approach is not tuned or modified based on final-test results.
- [ ] Any post-final-test change requires a new untouched evaluation set or is explicitly labelled exploratory.
- [ ] The walkthrough documents what worked, what failed, and what was learned.
- [ ] Confidence semantics, ambiguous-status behavior, SSRF controls, extraction limits, and OCR omission are documented.
- [ ] Processing errors use stable machine-readable codes and preserve request_id.
- [ ] The report states that synthetic-fixture performance does not establish production reliability.
- [ ] Reproducible commands, a locked fixture manifest, and expected evaluation locations are included.
- [ ] The hand-in records whether anonymized representative examples were requested and received.
- [ ] The implementation does not depend on receiving anonymized examples.
