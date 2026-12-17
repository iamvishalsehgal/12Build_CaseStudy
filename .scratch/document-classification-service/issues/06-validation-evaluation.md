# 06: Build validation-only baseline comparison and threshold tuning

**What to build:** A reproducible evaluation runner that compares filename-only and extraction-enabled rules using validation fixtures and tunes ambiguity behavior without inspecting final-test data.

**Blocked by:** 04: Implement the rules-first Document classifier; 05: Build deterministic three-way synthetic fixture generation

**Status:** ready-for-agent

- [ ] Filename-only and extraction-enabled rules are compared against plain-text validation fixtures.
- [ ] Ambiguity thresholds are selected only from validation data.
- [ ] Macro-F1, per-category precision and recall, confusion analysis, ambiguity rate, and coverage are reported.
- [ ] A confusion matrix is generated for the six Document Categories and keeps ambiguous predictions visible as abstentions rather than successful category predictions.
- [ ] Ambiguous predictions are not silently excluded from classification-performance reporting.
- [ ] Classification quality is reported alongside coverage, ambiguous rate, and automatic-classification rate.
- [ ] Expected ambiguous fixtures are evaluated separately from the six Document Category outcomes.
- [ ] Validation metrics are clearly labeled as model-selection results, not unbiased final performance.
- [ ] The final-test split remains completely untouched.
- [ ] Retrieval and extraction failures are reported separately from classification metrics.
- [ ] The output clearly labels results as synthetic-fixture evidence.
