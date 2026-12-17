import unittest

from document_classifier.errors import ProcessingError
from document_classifier.handler import classify_document, lambda_handler


class PublicHandlerTest(unittest.TestCase):
    def test_classified_result_preserves_request_id_and_category_contract(self):
        result = classify_document(
            _request("request-123"),
            retriever=_SuccessRetriever(),
            extractor=_SuccessExtractor(),
            classifier=_QuoteClassifier(),
        )

        self.assertEqual("request-123", result["request_id"])
        self.assertEqual("classified", result["status"])
        self.assertEqual("quote", result["category"])
        self.assertEqual(0.87, result["confidence"])
        self.assertNotIn("error", result)

    def test_ambiguous_result_retains_strongest_candidate_score(self):
        result = classify_document(
            _request("request-456"),
            retriever=_SuccessRetriever(),
            extractor=_SuccessExtractor(),
            classifier=_AmbiguousClassifier(0.61),
        )

        self.assertEqual("request-456", result["request_id"])
        self.assertEqual("ambiguous", result["status"])
        self.assertIsNone(result["category"])
        self.assertEqual(0.61, result["confidence"])
        self.assertNotIn("error", result)

    def test_ambiguous_result_allows_null_confidence(self):
        result = classify_document(
            _request("request-789"),
            retriever=_SuccessRetriever(),
            extractor=_SuccessExtractor(),
            classifier=_AmbiguousClassifier(None),
        )

        self.assertEqual("request-789", result["request_id"])
        self.assertEqual("ambiguous", result["status"])
        self.assertIsNone(result["category"])
        self.assertIsNone(result["confidence"])
        self.assertNotIn("error", result)

    def test_retrieval_failure_returns_structured_error(self):
        result = classify_document(
            _request("request-retrieval"),
            retriever=_FailingRetriever("DOCUMENT_NOT_FOUND"),
            extractor=_SuccessExtractor(),
            classifier=_QuoteClassifier(),
        )

        self.assertEqual("request-retrieval", result["request_id"])
        self.assertEqual("DOCUMENT_NOT_FOUND", result["error"]["code"])
        self.assertNotIn("status", result)
        self.assertNotIn("category", result)
        self.assertNotIn("confidence", result)

    def test_extraction_failure_returns_structured_error(self):
        result = classify_document(
            _request("request-extraction"),
            retriever=_SuccessRetriever(),
            extractor=_FailingExtractor("PDF_UNREADABLE"),
            classifier=_QuoteClassifier(),
        )

        self.assertEqual("request-extraction", result["request_id"])
        self.assertEqual("PDF_UNREADABLE", result["error"]["code"])
        self.assertNotIn("status", result)
        self.assertNotIn("category", result)
        self.assertNotIn("confidence", result)

    def test_lambda_adapter_delegates_to_public_handler(self):
        result = lambda_handler(
            _request("request-lambda"),
            None,
            retriever=_SuccessRetriever(),
            extractor=_SuccessExtractor(),
            classifier=_QuoteClassifier(),
        )

        self.assertEqual("request-lambda", result["request_id"])
        self.assertEqual("quote", result["category"])

    def test_standard_lambda_adapter_uses_deterministic_default_dependencies(self):
        result = lambda_handler(_request("request-default"), None)

        self.assertEqual("request-default", result["request_id"])
        self.assertEqual("ambiguous", result["status"])
        self.assertIsNone(result["category"])
        self.assertIsNone(result["confidence"])

    def test_classifier_output_must_be_exactly_a_three_item_tuple(self):
        malformed_results = (
            ["classified", "quote", 0.87],
            ("classified", "quote"),
            ("classified", "quote", 0.87, "extra"),
        )

        for malformed in malformed_results:
            with self.subTest(malformed=malformed):
                result = classify_document(
                    _request("request-malformed"),
                    retriever=_SuccessRetriever(),
                    extractor=_SuccessExtractor(),
                    classifier=_MalformedClassifier(malformed),
                )
                self.assertEqual("request-malformed", result["request_id"])
                self.assertEqual("INVALID_CLASSIFICATION_RESULT", result["error"]["code"])
                self.assertNotIn("status", result)
                self.assertNotIn("category", result)
                self.assertNotIn("confidence", result)

    def test_invalid_category_type_returns_controlled_error(self):
        result = classify_document(
            _request("request-category"),
            retriever=_SuccessRetriever(),
            extractor=_SuccessExtractor(),
            classifier=_MalformedClassifier(("classified", 123, 0.5)),
        )

        self.assertEqual("request-category", result["request_id"])
        self.assertEqual("INVALID_DOCUMENT_CATEGORY", result["error"]["code"])
        self.assertNotIn("status", result)

    def test_nan_and_infinite_confidence_return_controlled_error(self):
        for confidence in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(confidence=confidence):
                result = classify_document(
                    _request("request-confidence"),
                    retriever=_SuccessRetriever(),
                    extractor=_SuccessExtractor(),
                    classifier=_MalformedClassifier(("classified", "quote", confidence)),
                )
                self.assertEqual("request-confidence", result["request_id"])
                self.assertEqual("INVALID_CONFIDENCE", result["error"]["code"])
                self.assertNotIn("status", result)

    def test_explicitly_none_optional_metadata_fields_are_accepted(self):
        event = _request("request-none-metadata")
        event["metadata"] = {
            "document_id": None,
            "tenant_id": None,
            "file_name": None,
            "mime_type": None,
        }

        result = classify_document(
            event,
            retriever=_SuccessRetriever(),
            extractor=_SuccessExtractor(),
            classifier=_QuoteClassifier(),
        )

        self.assertEqual("request-none-metadata", result["request_id"])
        self.assertEqual("classified", result["status"])
        self.assertEqual("quote", result["category"])
        self.assertEqual(0.87, result["confidence"])

    def test_infinite_integer_confidence_returns_controlled_error(self):
        confidence = 10 ** 1000

        result = classify_document(
            _request("request-large-confidence"),
            retriever=_SuccessRetriever(),
            extractor=_SuccessExtractor(),
            classifier=_MalformedClassifier(("classified", "quote", confidence)),
        )

        self.assertEqual("request-large-confidence", result["request_id"])
        self.assertEqual("INVALID_CONFIDENCE", result["error"]["code"])
        self.assertNotIn("status", result)


def _request(request_id):
    return {
        "request_id": request_id,
        "document_url": "mock://fixtures/document.pdf",
        "metadata": {
            "document_id": "document-1",
            "tenant_id": "tenant-1",
            "file_name": "document.pdf",
            "mime_type": "application/pdf",
        },
    }


class _SuccessRetriever:
    def retrieve(self, url):
        return b"mock document"


class _FailingRetriever:
    def __init__(self, code):
        self.code = code

    def retrieve(self, url):
        raise ProcessingError(self.code)


class _SuccessExtractor:
    def extract(self, content, mime_type):
        return "Quotation total 1200 EUR"


class _FailingExtractor:
    def __init__(self, code):
        self.code = code

    def extract(self, content, mime_type):
        raise ProcessingError(self.code)


class _QuoteClassifier:
    def classify(self, text, metadata):
        return "classified", "quote", 0.87


class _AmbiguousClassifier:
    def __init__(self, confidence):
        self.confidence = confidence

    def classify(self, text, metadata):
        return "ambiguous", None, self.confidence


class _MalformedClassifier:
    def __init__(self, result):
        self.result = result

    def classify(self, text, metadata):
        return self.result


if __name__ == "__main__":
    unittest.main()
