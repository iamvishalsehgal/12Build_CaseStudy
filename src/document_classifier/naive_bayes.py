import math
import re
from collections import Counter


class MultinomialNaiveBayesClassifier:
    def __init__(self, training_examples):
        self._class_counts = Counter()
        self._word_counts = {}
        self._word_totals = Counter()
        self._vocabulary = set()

        for text, category in training_examples:
            words = _tokens(text)
            self._class_counts[category] += 1
            self._word_counts.setdefault(category, Counter()).update(words)
            self._word_totals[category] += len(words)
            self._vocabulary.update(words)

        if not self._class_counts:
            raise ValueError("Naive Bayes requires labeled training examples")

    def classify(self, text, metadata):
        words = _tokens(text)
        total_examples = sum(self._class_counts.values())
        vocabulary_size = len(self._vocabulary)
        scores = {}
        for category, class_count in self._class_counts.items():
            score = math.log(class_count / total_examples)
            denominator = self._word_totals[category] + vocabulary_size
            word_counts = self._word_counts[category]
            for word in words:
                if word in self._vocabulary:
                    score += math.log((word_counts[word] + 1) / denominator)
            scores[category] = score

        best_score = max(scores.values())
        predicted_category = max(scores, key=scores.get)
        exponentials = {
            category: math.exp(score - best_score)
            for category, score in scores.items()
        }
        confidence = exponentials[predicted_category] / sum(exponentials.values())
        return "classified", predicted_category, confidence


def _tokens(text):
    normalized = text.lower() if isinstance(text, str) else ""
    return re.findall(r"[a-z0-9]+", normalized)
