import unittest

from document_classifier.classification import RulesDocumentClassifier
from document_classifier.handler import classify_document
from document_classifier.models import DocumentMetadata


class RulesDocumentClassifierTest(unittest.TestCase):
    def setUp(self):
        self.classifier = RulesDocumentClassifier()

    def test_quote_text_returns_classified_quote(self):
        status, category, confidence = self.classifier.classify(
            "Quotation Offerte total price 12,000 EUR",
            DocumentMetadata(file_name="document.pdf"),
        )

        self.assertEqual("classified", status)
        self.assertEqual("quote", category)
        self.assertGreaterEqual(confidence, 0.0)
        self.assertLessEqual(confidence, 1.0)

    def test_drawing_text_returns_classified_drawing(self):
        status, category, _ = self.classifier.classify(
            "Technical drawing floor plan scale 1:50",
            DocumentMetadata(file_name="plan.pdf"),
        )

        self.assertEqual(("classified", "drawing"), (status, category))

    def test_specification_text_returns_classified_specification(self):
        status, category, _ = self.classifier.classify(
            "Technical specification for concrete materials",
            DocumentMetadata(file_name="spec.pdf"),
        )

        self.assertEqual(("classified", "specification"), (status, category))

    def test_bill_of_quantities_text_returns_classified_category(self):
        status, category, _ = self.classifier.classify(
            "Bill of Quantities quantity schedule measurement",
            DocumentMetadata(file_name="boq.pdf"),
        )

        self.assertEqual(("classified", "bill_of_quantities"), (status, category))

    def test_contract_text_returns_classified_contract(self):
        status, category, _ = self.classifier.classify(
            "Contract agreement terms and conditions",
            DocumentMetadata(file_name="agreement.pdf"),
        )

        self.assertEqual(("classified", "contract"), (status, category))

    def test_positive_outside_evidence_returns_other(self):
        status, category, _ = self.classifier.classify(
            "Employee handbook company policies and holiday procedure",
            DocumentMetadata(file_name="handbook.pdf"),
        )

        self.assertEqual(("classified", "other"), (status, category))

    def test_no_recognizable_signals_returns_ambiguous(self):
        status, category, confidence = self.classifier.classify(
            "General contents cover and contact details",
            DocumentMetadata(file_name="document.pdf"),
        )

        self.assertEqual("ambiguous", status)
        self.assertIsNone(category)
        self.assertIsNone(confidence)

    def test_conflicting_category_signals_return_ambiguous(self):
        status, category, confidence = self.classifier.classify(
            "Quotation and contract agreement with terms",
            DocumentMetadata(file_name="document.pdf"),
        )

        self.assertEqual("ambiguous", status)
        self.assertIsNone(category)
        self.assertGreaterEqual(confidence, 0.0)
        self.assertLessEqual(confidence, 1.0)

    def test_filename_supports_text_evidence(self):
        status, category, _ = self.classifier.classify(
            "Estimated cost and price",
            DocumentMetadata(file_name="quote_v2.pdf"),
        )

        self.assertEqual(("classified", "quote"), (status, category))

    def test_filename_only_evidence_returns_ambiguous_without_confidence(self):
        status, category, confidence = self.classifier.classify(
            "General contents cover and contact details",
            DocumentMetadata(file_name="quote_v2.pdf"),
        )

        self.assertEqual("ambiguous", status)
        self.assertIsNone(category)
        self.assertIsNone(confidence)

    def test_strong_text_evidence_is_primary_over_filename(self):
        status, category, _ = self.classifier.classify(
            "Contract agreement terms",
            DocumentMetadata(file_name="quote.pdf"),
        )

        self.assertEqual(("classified", "contract"), (status, category))

    def test_false_positive_category_word_is_not_matched(self):
        status, category, confidence = self.classifier.classify(
            "planning document with contractual language",
            DocumentMetadata(file_name="document.pdf"),
        )

        self.assertEqual("ambiguous", status)
        self.assertIsNone(category)
        self.assertIsNone(confidence)

    def test_false_positive_multiword_phrase_is_not_matched(self):
        status, category, confidence = self.classifier.classify(
            "Office floor planning and project overview",
            DocumentMetadata(file_name="document.pdf"),
        )

        self.assertEqual("ambiguous", status)
        self.assertIsNone(category)
        self.assertIsNone(confidence)

    def test_other_phrase_does_not_match_across_underscore_word_boundary(self):
        status, category, confidence = self.classifier.classify(
            "non_employee handbook",
            DocumentMetadata(file_name="document.pdf"),
        )

        self.assertEqual("ambiguous", status)
        self.assertIsNone(category)
        self.assertIsNone(confidence)

    def test_broad_weak_terms_alone_do_not_classify(self):
        for text in (
            "The total is shown",
            "Construction materials are listed",
            "The party is identified",
            "Measurement details are included",
        ):
            with self.subTest(text=text):
                status, category, confidence = self.classifier.classify(
                    text,
                    DocumentMetadata(file_name="document.pdf"),
                )
                self.assertEqual("ambiguous", status)
                self.assertIsNone(category)
                self.assertIsNone(confidence)

    def test_positive_outside_evidence_conflicting_with_weak_category_is_ambiguous(self):
        status, category, confidence = self.classifier.classify(
            "Employee handbook with price information",
            DocumentMetadata(file_name="handbook.pdf"),
        )

        self.assertEqual("ambiguous", status)
        self.assertIsNone(category)
        self.assertEqual(0.55, confidence)


class RulesClassifierPublicHandlerTest(unittest.TestCase):
    def test_public_handler_returns_rules_classification(self):
        result = classify_document(
            {
                "request_id": "request-rules",
                "document_url": "mock://fixtures/spec.pdf",
                "metadata": {
                    "document_id": "spec-1",
                    "tenant_id": "tenant-1",
                    "file_name": "specification.pdf",
                    "mime_type": "application/pdf",
                },
            },
            retriever=_FixedRetriever(b"technical specification"),
            extractor=_FixedExtractor("Technical specification materials"),
            classifier=RulesDocumentClassifier(),
        )

        self.assertEqual("request-rules", result["request_id"])
        self.assertEqual("classified", result["status"])
        self.assertEqual("specification", result["category"])
        self.assertIn("confidence", result)

    def test_public_handler_returns_processing_error_before_classification(self):
        result = classify_document(
            {
                "request_id": "request-extraction",
                "document_url": "mock://fixtures/blank.pdf",
                "metadata": {"file_name": "blank.pdf", "mime_type": "application/pdf"},
            },
            retriever=_FixedRetriever(b"blank"),
            extractor=_FailingExtractor("PDF_NO_TEXT"),
            classifier=RulesDocumentClassifier(),
        )

        self.assertEqual("request-extraction", result["request_id"])
        self.assertEqual("PDF_NO_TEXT", result["error"]["code"])
        self.assertNotIn("status", result)
        self.assertNotIn("category", result)
        self.assertNotIn("confidence", result)


class _FixedRetriever:
    def __init__(self, content):
        self.content = content

    def retrieve(self, url):
        return self.content


class _FixedExtractor:
    def __init__(self, text):
        self.text = text

    def extract(self, content, mime_type):
        return self.text


class _FailingExtractor:
    def __init__(self, code):
        self.code = code

    def extract(self, content, mime_type):
        from document_classifier.errors import ProcessingError
        raise ProcessingError(self.code)


if __name__ == "__main__":
    unittest.main()
