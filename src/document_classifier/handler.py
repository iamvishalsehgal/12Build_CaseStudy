from document_classifier.errors import ProcessingError
from document_classifier.models import DocumentMetadata


class MockRetriever:
    def retrieve(self, url):
        return b"mock document"


class MockExtractor:
    def extract(self, content, mime_type):
        return "mock document text"


class StubClassifier:
    def classify(self, text, metadata):
        return "ambiguous", None, None


def compose_dependencies(retriever=None, extractor=None, classifier=None):
    return (
        retriever if retriever is not None else MockRetriever(),
        extractor if extractor is not None else MockExtractor(),
        classifier if classifier is not None else StubClassifier(),
    )


def _processing_error(request_id, code):
    return {
        "request_id": request_id,
        "error": {"code": code},
    }


def classify_document(event, retriever=None, extractor=None, classifier=None):
    request_id = event.get("request_id") if isinstance(event, dict) else None

    try:
        if not isinstance(event, dict):
            raise ProcessingError("INVALID_REQUEST")

        request_id = event.get("request_id")
        if not isinstance(request_id, str) or not request_id:
            raise ProcessingError("INVALID_REQUEST_ID")

        document_url = event.get("document_url")
        if not isinstance(document_url, str) or not document_url:
            raise ProcessingError("INVALID_DOCUMENT_URL")

        metadata_value = event.get("metadata")
        if metadata_value is not None and not isinstance(metadata_value, dict):
            raise ProcessingError("INVALID_METADATA")

        metadata_value = metadata_value or {}
        for field in ("document_id", "tenant_id", "file_name", "mime_type"):
            value = metadata_value.get(field)
            if value is not None and not isinstance(value, str):
                raise ProcessingError("INVALID_METADATA")

        retriever, extractor, classifier = compose_dependencies(
            retriever=retriever,
            extractor=extractor,
            classifier=classifier,
        )

        try:
            content = retriever.retrieve(document_url)
        except ProcessingError:
            raise
        except Exception:
            raise ProcessingError("RETRIEVAL_FAILED")

        metadata = DocumentMetadata(
            document_id=metadata_value.get("document_id"),
            tenant_id=metadata_value.get("tenant_id"),
            file_name=metadata_value.get("file_name"),
            mime_type=metadata_value.get("mime_type"),
        )

        try:
            text = extractor.extract(content, metadata.mime_type)
        except ProcessingError:
            raise
        except Exception:
            raise ProcessingError("EXTRACTION_FAILED")

        try:
            classification = classifier.classify(text, metadata)
        except ProcessingError:
            raise
        except Exception:
            raise ProcessingError("CLASSIFICATION_FAILED")

        if not isinstance(classification, tuple) or len(classification) != 3:
            raise ProcessingError("INVALID_CLASSIFICATION_RESULT")

        status, category, confidence = classification

        if not isinstance(status, str):
            raise ProcessingError("INVALID_CLASSIFICATION_STATUS")
        if status not in ("classified", "ambiguous"):
            raise ProcessingError("INVALID_CLASSIFICATION_STATUS")
        if category is not None and not isinstance(category, str):
            raise ProcessingError("INVALID_DOCUMENT_CATEGORY")
        if status == "classified" and category not in {
            "quote",
            "drawing",
            "specification",
            "bill_of_quantities",
            "contract",
            "other",
        }:
            raise ProcessingError("INVALID_DOCUMENT_CATEGORY")
        if status == "ambiguous" and category is not None:
            raise ProcessingError("INVALID_AMBIGUOUS_CATEGORY")
        if confidence is not None:
            if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
                raise ProcessingError("INVALID_CONFIDENCE")
            if not 0.0 <= confidence <= 1.0:
                raise ProcessingError("INVALID_CONFIDENCE")

        return {
            "request_id": request_id,
            "status": status,
            "category": category,
            "confidence": confidence,
        }
    except ProcessingError as error:
        return _processing_error(request_id, error.code)
    except Exception:
        return _processing_error(request_id, "INTERNAL_PROCESSING_ERROR")


def lambda_handler(event, context=None, retriever=None, extractor=None, classifier=None):
    return classify_document(
        event,
        retriever=retriever,
        extractor=extractor,
        classifier=classifier,
    )
