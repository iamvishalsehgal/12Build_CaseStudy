import unittest
from unittest.mock import patch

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

    def test_lambda_adapter_returns_ordered_result_for_each_batch_item(self):
        requests = [
            _request("request-first"),
            _request("request-missing"),
            _request("request-last"),
        ]
        requests[1]["document_url"] = "mock://fixtures/missing.pdf"
        retriever = _SelectiveFailingRetriever("mock://fixtures/missing.pdf")

        results = lambda_handler(
            requests,
            None,
            retriever=retriever,
            extractor=_SuccessExtractor(),
            classifier=_QuoteClassifier(),
        )

        self.assertEqual(
            [
                {
                    "request_id": "request-first",
                    "status": "classified",
                    "category": "quote",
                    "confidence": 0.87,
                },
                {
                    "request_id": "request-missing",
                    "error": {"code": "DOCUMENT_NOT_FOUND"},
                },
                {
                    "request_id": "request-last",
                    "status": "classified",
                    "category": "quote",
                    "confidence": 0.87,
                },
            ],
            results,
        )
        self.assertEqual(
            [
                "mock://fixtures/document.pdf",
                "mock://fixtures/missing.pdf",
                "mock://fixtures/document.pdf",
            ],
            retriever.urls,
        )

    def test_lambda_adapter_preserves_array_shape_for_one_request(self):
        results = lambda_handler(
            [_request("request-single-item-array")],
            None,
            retriever=_SuccessRetriever(),
            extractor=_SuccessExtractor(),
            classifier=_QuoteClassifier(),
        )

        self.assertIsInstance(results, list)
        self.assertEqual(1, len(results))
        self.assertEqual("request-single-item-array", results[0]["request_id"])
        self.assertEqual("quote", results[0]["category"])

    def test_batch_of_ten_items_is_accepted(self):
        requests = [_request(f"request-{index}") for index in range(10)]

        results = lambda_handler(
            requests,
            None,
            retriever=_SuccessRetriever(),
            extractor=_SuccessExtractor(),
            classifier=_QuoteClassifier(),
        )

        self.assertEqual(10, len(results))
        self.assertEqual(
            [request["request_id"] for request in requests],
            [result["request_id"] for result in results],
        )

    def test_batch_rejects_later_duplicate_request_id_at_its_position(self):
        requests = [
            _request("duplicate-id"),
            _request("duplicate-id"),
            _request("request-after-duplicate"),
        ]
        retriever = _TrackingRetriever()

        results = lambda_handler(
            requests,
            None,
            retriever=retriever,
            extractor=_SuccessExtractor(),
            classifier=_QuoteClassifier(),
        )

        self.assertEqual(
            [
                {
                    "request_id": "duplicate-id",
                    "status": "classified",
                    "category": "quote",
                    "confidence": 0.87,
                },
                {
                    "request_id": "duplicate-id",
                    "error": {"code": "DUPLICATE_REQUEST_ID"},
                },
                {
                    "request_id": "request-after-duplicate",
                    "status": "classified",
                    "category": "quote",
                    "confidence": 0.87,
                },
            ],
            results,
        )
        self.assertEqual(
            [
                "mock://fixtures/document.pdf",
                "mock://fixtures/document.pdf",
            ],
            retriever.urls,
        )

    def test_batch_reserves_request_id_when_first_item_processing_fails(self):
        requests = [
            _request("reused-id"),
            _request("reused-id"),
            _request("request-after-failure"),
        ]
        requests[0]["document_url"] = "mock://fixtures/missing.pdf"
        retriever = _SelectiveFailingRetriever("mock://fixtures/missing.pdf")

        results = lambda_handler(
            requests,
            None,
            retriever=retriever,
            extractor=_SuccessExtractor(),
            classifier=_QuoteClassifier(),
        )

        self.assertEqual(
            [
                {
                    "request_id": "reused-id",
                    "error": {"code": "DOCUMENT_NOT_FOUND"},
                },
                {
                    "request_id": "reused-id",
                    "error": {"code": "DUPLICATE_REQUEST_ID"},
                },
                {
                    "request_id": "request-after-failure",
                    "status": "classified",
                    "category": "quote",
                    "confidence": 0.87,
                },
            ],
            results,
        )
        self.assertEqual(
            [
                "mock://fixtures/missing.pdf",
                "mock://fixtures/document.pdf",
            ],
            retriever.urls,
        )

    def test_batch_request_id_comparison_is_case_sensitive(self):
        requests = [_request("Request-ID"), _request("request-id")]

        results = lambda_handler(
            requests,
            None,
            retriever=_TrackingRetriever(),
            extractor=_SuccessExtractor(),
            classifier=_QuoteClassifier(),
        )

        self.assertEqual(
            ["Request-ID", "request-id"],
            [result["request_id"] for result in results],
        )
        self.assertEqual(
            ["classified", "classified"],
            [result["status"] for result in results],
        )

    def test_invalid_request_ids_follow_handler_validation_without_reservation(self):
        requests = [_request(17), _request(17)]
        retriever = _TrackingRetriever()

        results = lambda_handler(
            requests,
            None,
            retriever=retriever,
            extractor=_SuccessExtractor(),
            classifier=_QuoteClassifier(),
        )

        self.assertEqual(
            [
                {
                    "request_id": 17,
                    "error": {"code": "INVALID_REQUEST_ID"},
                },
                {
                    "request_id": 17,
                    "error": {"code": "INVALID_REQUEST_ID"},
                },
            ],
            results,
        )
        self.assertEqual([], retriever.urls)

    def test_request_id_duplication_is_scoped_to_each_batch(self):
        retriever = _TrackingRetriever()
        request = _request("per-batch-id")

        first_result = lambda_handler(
            [request],
            None,
            retriever=retriever,
            extractor=_SuccessExtractor(),
            classifier=_QuoteClassifier(),
        )
        second_result = lambda_handler(
            [request],
            None,
            retriever=retriever,
            extractor=_SuccessExtractor(),
            classifier=_QuoteClassifier(),
        )

        self.assertEqual("classified", first_result[0]["status"])
        self.assertEqual("classified", second_result[0]["status"])
        self.assertEqual(2, len(retriever.urls))

    def test_lambda_batch_marks_unstarted_items_when_time_reserve_is_exhausted(self):
        requests = [
            _request("request-started"),
            _request("request-unstarted-1"),
            _request("request-unstarted-2"),
        ]
        retriever = _TrackingRetriever()
        context = _RemainingTimeContext([1001, 1000])

        with patch.dict(
            "os.environ",
            {"DOCUMENT_CLASSIFICATION_BATCH_TIME_RESERVE_MS": "1000"},
        ):
            results = lambda_handler(
                requests,
                context,
                retriever=retriever,
                extractor=_SuccessExtractor(),
                classifier=_QuoteClassifier(),
            )

        self.assertEqual(
            [
                {
                    "request_id": "request-started",
                    "status": "classified",
                    "category": "quote",
                    "confidence": 0.87,
                },
                {
                    "request_id": "request-unstarted-1",
                    "error": {"code": "BATCH_TIME_BUDGET_EXCEEDED"},
                },
                {
                    "request_id": "request-unstarted-2",
                    "error": {"code": "BATCH_TIME_BUDGET_EXCEEDED"},
                },
            ],
            results,
        )
        self.assertEqual(["mock://fixtures/document.pdf"], retriever.urls)
        self.assertEqual(2, context.calls)

    def test_lambda_batch_starts_items_while_time_reserve_is_available(self):
        requests = [_request("request-one"), _request("request-two")]
        retriever = _TrackingRetriever()
        context = _RemainingTimeContext([5000, 4000])

        with patch.dict(
            "os.environ",
            {"DOCUMENT_CLASSIFICATION_BATCH_TIME_RESERVE_MS": "1000"},
        ):
            results = lambda_handler(
                requests,
                context,
                retriever=retriever,
                extractor=_SuccessExtractor(),
                classifier=_QuoteClassifier(),
            )

        self.assertEqual(
            ["classified", "classified"],
            [result["status"] for result in results],
        )
        self.assertEqual(2, len(retriever.urls))
        self.assertEqual(2, context.calls)

    def test_time_budget_error_takes_precedence_for_unstarted_duplicate_id(self):
        requests = [
            _request("repeated-id"),
            _request("repeated-id"),
        ]
        retriever = _TrackingRetriever()
        context = _RemainingTimeContext([1001, 1000])

        with patch.dict(
            "os.environ",
            {"DOCUMENT_CLASSIFICATION_BATCH_TIME_RESERVE_MS": "1000"},
        ):
            results = lambda_handler(
                requests,
                context,
                retriever=retriever,
                extractor=_SuccessExtractor(),
                classifier=_QuoteClassifier(),
            )

        self.assertEqual("classified", results[0]["status"])
        self.assertEqual(
            {
                "request_id": "repeated-id",
                "error": {"code": "BATCH_TIME_BUDGET_EXCEEDED"},
            },
            results[1],
        )
        self.assertEqual(["mock://fixtures/document.pdf"], retriever.urls)
        self.assertEqual(2, context.calls)

    def test_lambda_batch_time_reserve_is_configurable(self):
        requests = [_request("request-before-reserve"), _request("request-at-reserve")]
        context = _RemainingTimeContext([251, 250])

        with patch.dict(
            "os.environ",
            {"DOCUMENT_CLASSIFICATION_BATCH_TIME_RESERVE_MS": "250"},
        ):
            results = lambda_handler(
                requests,
                context,
                retriever=_TrackingRetriever(),
                extractor=_SuccessExtractor(),
                classifier=_QuoteClassifier(),
            )

        self.assertEqual("classified", results[0]["status"])
        self.assertEqual(
            "BATCH_TIME_BUDGET_EXCEEDED",
            results[1]["error"]["code"],
        )

    def test_lambda_batch_uses_provisional_default_time_reserve(self):
        context = _RemainingTimeContext([1000])

        with patch.dict("os.environ", {}, clear=True):
            results = lambda_handler(
                [_request("request-at-default-reserve")],
                context,
                retriever=_TrackingRetriever(),
                extractor=_SuccessExtractor(),
                classifier=_QuoteClassifier(),
            )

        self.assertEqual(
            "BATCH_TIME_BUDGET_EXCEEDED",
            results[0]["error"]["code"],
        )

    def test_empty_batch_is_rejected_before_retrieval(self):
        retriever = _TrackingRetriever()

        result = lambda_handler(
            [],
            None,
            retriever=retriever,
            extractor=_SuccessExtractor(),
            classifier=_QuoteClassifier(),
        )

        self.assertEqual({"error": {"code": "EMPTY_BATCH"}}, result)
        self.assertEqual([], retriever.urls)

    def test_oversized_batch_is_rejected_before_processing_malformed_positions(self):
        retriever = _TrackingRetriever()

        result = lambda_handler(
            [None] * 11,
            None,
            retriever=retriever,
            extractor=_SuccessExtractor(),
            classifier=_QuoteClassifier(),
        )

        self.assertEqual(
            {
                "error": {
                    "code": "BATCH_TOO_LARGE",
                    "max_items": 10,
                    "actual_items": 11,
                }
            },
            result,
        )
        self.assertEqual([], retriever.urls)

    def test_invalid_non_array_top_level_retains_invalid_request_error(self):
        result = lambda_handler("not a request", None)

        self.assertEqual(
            {"request_id": None, "error": {"code": "INVALID_REQUEST"}},
            result,
        )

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


class _SelectiveFailingRetriever:
    def __init__(self, failing_url):
        self.failing_url = failing_url
        self.urls = []

    def retrieve(self, url):
        self.urls.append(url)
        if url == self.failing_url:
            raise ProcessingError("DOCUMENT_NOT_FOUND")
        return b"mock document"


class _TrackingRetriever:
    def __init__(self):
        self.urls = []

    def retrieve(self, url):
        self.urls.append(url)
        return b"mock document"


class _RemainingTimeContext:
    def __init__(self, remaining_times):
        self.remaining_times = iter(remaining_times)
        self.calls = 0

    def get_remaining_time_in_millis(self):
        self.calls += 1
        return next(self.remaining_times)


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
