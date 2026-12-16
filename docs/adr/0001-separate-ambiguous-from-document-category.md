# Separate Ambiguous Results from Document Categories

The classifier will return `status: ambiguous` with no category when evidence is insufficient, while `other` remains reserved for documents whose primary purpose is outside the five named categories. This prevents uncertainty from being misrepresented as an actual document category and keeps ambiguity separate from processing errors.

## Considered Options

- Add `ambiguous` as a seventh category: rejected because it would misclassify insufficient evidence as a domain category and blur coverage reporting.
- Return the strongest category whenever confidence is low: rejected because it could silently create false automation and conceal uncertainty.
