# 07: Make the final classifier selection

**What to build:** An evidence-based final classifier decision using validation results and error analysis, reserving the final-test data for unbiased evaluation.

**Blocked by:** 06: Build validation-only baseline comparison and threshold tuning

**Status:** ready-for-agent

- [ ] Validation results and concrete error analysis determine whether rules or a lightweight learned classifier should be selected.
- [ ] ML must earn its place through measurable improvement, not complexity or novelty.
- [ ] A simpler model that performs reliably and is easier to explain is preferred over a more complex model with marginal or unclear benefit.
- [ ] Any learned classifier is trained only on training fixtures.
- [ ] Any learned classifier is compared only against validation fixtures.
- [ ] Threshold and hyperparameter choices are made only from validation results.
- [ ] Final-test data remains untouched during training and selection.
- [ ] The selected approach is delivered behind the existing modular classifier interface.
- [ ] The rules baseline is retained unless the lightweight learned classifier demonstrates meaningful measured improvement.
- [ ] The decision documents why additional complexity was selected or rejected.
- [ ] The classifier, preprocessing, rules or model parameters, confidence threshold, and fixture manifest are locked before final testing.
