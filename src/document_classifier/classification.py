import re


class RulesDocumentClassifier:
    STRONG_TEXT_TERMS = {
        "quote": ("quotation", "offerte", "quoted", "estimate", "quote"),
        "drawing": ("technical drawing", "floor plan", "site plan", "blueprint", "dwg"),
        "specification": ("technical specification", "material specification", "specification"),
        "bill_of_quantities": ("bill of quantities", "quantity schedule", "boq"),
        "contract": ("contract", "agreement", "terms and conditions"),
    }
    WEAK_TEXT_TERMS = {
        "quote": ("price", "estimated cost", "total"),
        "drawing": ("drawing", "plan", "scale"),
        "specification": ("materials", "performance requirement"),
        "bill_of_quantities": ("measurement", "quantities"),
        "contract": ("party", "signatory"),
    }
    OTHER_TEXT_TERMS = (
        "employee handbook",
        "company policy",
        "holiday procedure",
        "parking permit",
        "parking ticket",
        "personal letter",
    )
    FILENAME_TERMS = {
        "quote": ("quote", "quotation", "offerte"),
        "drawing": ("drawing", "drawings", "plan", "dwg", "blueprint"),
        "specification": ("specification", "spec", "technical"),
        "bill_of_quantities": ("boq", "quantity", "quantities"),
        "contract": ("contract", "agreement"),
    }

    def classify(self, text, metadata):
        normalized = self._normalize(text)
        strong_categories = self._strong_category_matches(normalized)
        weak_categories = self._weak_category_matches(normalized)
        other_match = any(
            self._contains_phrase(normalized, term)
            for term in self.OTHER_TEXT_TERMS
        )
        filename_category = self._filename_match(metadata.file_name)

        if len(strong_categories) > 1:
            return "ambiguous", None, self._strong_confidence(normalized, strong_categories)

        if strong_categories and other_match:
            return "ambiguous", None, self._strong_confidence(normalized, strong_categories)

        if strong_categories:
            return "classified", strong_categories[0], self._strong_confidence(
                normalized, strong_categories
            )

        if other_match and weak_categories:
            return "ambiguous", None, 0.55

        if other_match:
            return "classified", "other", 0.75

        if len(weak_categories) > 1:
            return "ambiguous", None, None

        weak_matches = [
            category
            for category in weak_categories
            if category == filename_category
        ]
        if len(weak_matches) == 1:
            return "classified", weak_matches[0], 0.55

        return "ambiguous", None, None

    def _strong_confidence(self, normalized, categories):
        strongest_count = max(
            sum(
                1
                for term in self.STRONG_TEXT_TERMS[category]
                if self._contains_phrase(normalized, term)
            )
            for category in categories
        )
        return min(0.75, 0.55 + 0.05 * strongest_count)

    @staticmethod
    def _normalize(text):
        if not isinstance(text, str):
            return ""
        return re.sub(r"\s+", " ", text.lower()).strip()

    @staticmethod
    def _contains_phrase(normalized, term):
        escaped = re.escape(term).replace(r"\ ", r"\s+")
        return re.search(rf"(?<!\w){escaped}(?!\w)", normalized) is not None

    def _strong_category_matches(self, normalized):
        return [
            category
            for category, terms in self.STRONG_TEXT_TERMS.items()
            if any(self._contains_phrase(normalized, term) for term in terms)
        ]

    def _weak_category_matches(self, normalized):
        return [
            category
            for category, terms in self.WEAK_TEXT_TERMS.items()
            if any(self._contains_phrase(normalized, term) for term in terms)
        ]

    def _filename_match(self, file_name):
        if not isinstance(file_name, str):
            return None
        normalized = self._normalize(file_name).replace("_", " ").replace("-", " ")
        matches = [
            category
            for category, terms in self.FILENAME_TERMS.items()
            if any(self._contains_phrase(normalized, term) for term in terms)
        ]
        if len(matches) == 1:
            return matches[0]
        return None
