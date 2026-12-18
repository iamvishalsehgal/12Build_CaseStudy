# Classifier selection

## Decision

Keep the rules classifier as the service baseline. Retain multinomial Naive
Bayes as an evaluation candidate, not the default handler classifier. The
candidate improves category macro-F1 only when it accepts almost every document
as a category, including documents explicitly labeled ambiguous. With an
ambiguity-aware threshold it has lower macro-F1 and coverage than the rules
baseline.

These are validation results from synthetic fixtures, not production
reliability evidence.

## Validation protocol

The comparison used 12 category-labeled training fixtures and 24 validation
fixtures: 12 category-labeled examples and 12 ambiguous examples, split evenly
between conflicting and insufficient evidence. Conflicting examples contain
strong signals for at least two categories; insufficient examples lack enough
content to identify a document purpose. Ambiguous fixture text is unique across
training, validation, and final-test splits.

The evaluator trains Naive Bayes using only category-labeled training fixtures,
then predicts validation fixtures. It does not open final-test document files.
The final-test fixture IDs remain unchanged. The validation threshold is
selected by maximizing:

`category macro-F1 - ambiguous false-acceptance rate`

Ties select the higher threshold. Coverage is the share of known-category
validation fixtures automatically classified. False-acceptance rate is the
share of expected-ambiguous fixtures assigned a category. Ambiguous predictions
on known-category fixtures count as misses in macro-F1. The category-only
threshold result is also reported as a diagnostic, not used for selection.

The deterministic manifest generated from the current fixture generator has
SHA-256:

`7212e9d33fdc1513069ff4a8a2f74ade6810ce57b664f8359231ff3b133c375f`

## Results

| Approach | Selected threshold | Macro-F1 | Coverage | Ambiguous false acceptance | Selection score |
| --- | ---: | ---: | ---: | ---: | ---: |
| Filename-only rules | 1.0 | 0.000 | 0.0% | 0/12 (0%) | 0.000 |
| Extraction-enabled rules | 0.6000000000000001 | 0.222 | 16.7% | 0/12 (0%) | 0.222 |
| Naive Bayes candidate | 0.9648483557561639 | 0.111 | 8.3% | 0/12 (0%) | 0.111 |

If Naive Bayes selects its threshold by category macro-F1 alone, it reaches
0.603 macro-F1 and 100% coverage, but falsely accepts 11 of the 12 ambiguous
fixtures (91.7%). It falsely accepts all 6 conflicting examples and 5 of the 6
insufficient-evidence examples. This is why the category-only result is not the
selection objective.

At the ambiguity-aware selected threshold, the rules baseline abstains on all
12 expected-ambiguous fixtures and correctly classifies two of the twelve
known-category fixtures (one quote and one contract). The remaining ten
known-category fixtures are abstentions. Naive Bayes avoids false acceptance
only at substantially lower category coverage and macro-F1 than the rules
baseline.

## Locked approach

- **Service classifier:** `RulesDocumentClassifier`, behind the existing
  classifier interface.
- **Candidate:** `MultinomialNaiveBayesClassifier`, trained on the training
  split only; lowercase alphanumeric word tokens and Laplace smoothing of 1.
- **Selected threshold:** `0.6000000000000001` for the extraction-enabled
  rules comparison, selected using validation only.
- **Final-test use:** no final-test data was used for training or selection.
  One locked evaluation is recorded in `docs/final-evaluation.json`.

The Naive Bayes confidence is a model score, not a calibrated probability.
Neither approach has enough synthetic evidence to support production
reliability claims. The current rules baseline is retained because it wins the
ambiguity-aware validation comparison, not because its category coverage is
sufficient.

## Reproducing the comparison

Generate fixtures and run the validation evaluator with:

```sh
.venv/bin/python -c 'from document_classifier.fixture_generation import generate_fixtures; generate_fixtures("/tmp/document-classification-fixtures")'
.venv/bin/python -m document_classifier.evaluation /tmp/document-classification-fixtures
```
