import os
from base64 import b64decode
from document_classifier.errors import ProcessingError
from document_classifier.classification import RulesDocumentClassifier
from document_classifier.extraction import PypdfTextExtractor
from document_classifier.models import DocumentMetadata
from document_classifier.retrieval import FixtureDocumentRetriever


_DEFAULT_DOCUMENT_PDF = (
    "JVBERi0xLjMKJZOMi54gUmVwb3J0TGFiIEdlbmVyYXRlZCBQREYgZG9jdW1lbnQgKG9wZW5zb3Vy"
    "Y2UpCjEgMCBvYmoKPDwKL0YxIDIgMCBSCj4+CmVuZG9iagoyIDAgb2JqCjw8Ci9CYXNlRm9udCAv"
    "SGVsdmV0aWNhIC9FbmNvZGluZyAvV2luQW5zaUVuY29kaW5nIC9OYW1lIC9GMSAvU3VidHlwZSAv"
    "VHlwZTEgL1R5cGUgL0ZvbnQKPj4KZW5kb2JqCjMgMCBvYmoKPDwKL0NvbnRlbnRzIDcgMCBSIC9N"
    "ZWRpYUJveCBbIDAgMCA1OTUuMjc1NiA4NDEuODg5OCBdIC9QYXJlbnQgNiAwIFIgL1Jlc291cmNl"
    "cyA8PAovRm9udCAxIDAgUiAvUHJvY1NldCBbIC9QREYgL1RleHQgL0ltYWdlQiAvSW1hZ2VDIC9J"
    "bWFnZUkgXQo+PiAvUm90YXRlIDAgL1RyYW5zIDw8Cgo+PiAKICAvVHlwZSAvUGFnZQo+PgplbmRv"
    "YmoKNCAwIG9iago8PAovUGFnZU1vZGUgL1VzZU5vbmUgL1BhZ2VzIDYgMCBSIC9UeXBlIC9DYXRh"
    "bG9nCj4+CmVuZG9iago1IDAgb2JqCjw8Ci9BdXRob3IgKGFub255bW91cykgL0NyZWF0aW9uRGF0"
    "ZSAoRDoyMDAwMDEwMTAwMDAwMCswMCcwMCcpIC9DcmVhdG9yIChhbm9ueW1vdXMpIC9LZXl3b3Jk"
    "cyAoKSAvTW9kRGF0ZSAoRDoyMDAwMDEwMTAwMDAwMCswMCcwMCcpIC9Qcm9kdWNlciAoUmVwb3J0"
    "TGFiIFBERiBMaWJyYXJ5IC0gXChvcGVuc291cmNlXCkpIAogIC9TdWJqZWN0ICh1bnNwZWNpZmll"
    "ZCkgL1RpdGxlICh1bnRpdGxlZCkgL1RyYXBwZWQgL0ZhbHNlCj4+CmVuZG9iago2IDAgb2JqCjw8"
    "Ci9Db3VudCAxIC9LaWRzIFsgMyAwIFIgXSAvVHlwZSAvUGFnZXMKPj4KZW5kb2JqCjcgMCBvYmoK"
    "PDwKL0ZpbHRlciBbIC9BU0NJSTg1RGVjb2RlIC9GbGF0ZURlY29kZSBdIC9MZW5ndGggMTM0Cj4+"
    "CnN0cmVhbQpHYXBARTBhYFMhJ0xSNENuXUcsRmYuVmBoVEppLDkhbE9kTCdIS0lFY2dScWQjcERE"
    "dEtKSCxqb0diMFtWXGMtcV5JVllba1hfVVNpcHJeIjxIPHE2XUVTYWVcLnVjNkJIYHRIPl4jJkJv"
    "SDw8QVA9N0Y2azhSXlJyLShTUSIoNC8yZ0F+PmVuZHN0cmVhbQplbmRvYmoKeHJlZgowIDgKMDAw"
    "MDAwMDAwMCA2NTUzNSBmIAowMDAwMDAwMDYxIDAwMDAwIG4gCjAwMDAwMDAwOTIgMDAwMDAgbiAK"
    "MDAwMDAwMDE5OSAwMDAwMCBuIAowMDAwMDAwNDAyIDAwMDAwIG4gCjAwMDAwMDA0NzAgMDAwMDAg"
    "biAKMDAwMDAwMDczMSAwMDAwMCBuIAowMDAwMDAwNzkwIDAwMDAwIG4gCnRyYWlsZXIKPDwKL0lE"
    "IApbPDFjMTc4MTk4ZmJkZmE1MWIyNTk5NWQ4OWQ0MTAyMDQzPjwxYzE3ODE5OGZiZGZhNTFiMjU5"
    "OTVkODlkNDEwMjA0Mz5dCiUgUmVwb3J0TGFiIGdlbmVyYXRlZCBQREYgZG9jdW1lbnQgLS0gZGln"
    "ZXN0IChvcGVuc291cmNlKQoKL0luZm8gNSAwIFIKL1Jvb3QgNCAwIFIKL1NpemUgOAo+PgpzdGFy"
    "dHhyZWYKMTAxNAolJUVPRgo="
)
_MAX_BATCH_ITEMS = 10
_DEFAULT_BATCH_TIME_RESERVE_MS = 1000
_BATCH_TIME_RESERVE_ENV_VAR = "DOCUMENT_CLASSIFICATION_BATCH_TIME_RESERVE_MS"


def compose_dependencies(retriever=None, extractor=None, classifier=None):
    return (
        retriever
        if retriever is not None
        else FixtureDocumentRetriever(
            fixtures={"document.pdf": b64decode(_DEFAULT_DOCUMENT_PDF)}
        ),
        extractor if extractor is not None else PypdfTextExtractor(),
        classifier if classifier is not None else RulesDocumentClassifier(),
    )


def _processing_error(request_id, code):
    return {
        "request_id": request_id,
        "error": {"code": code},
    }


def _batch_error(code, **details):
    return {"error": {"code": code, **details}}


def _configured_batch_time_reserve_ms():
    configured_value = os.environ.get(
        _BATCH_TIME_RESERVE_ENV_VAR,
        str(_DEFAULT_BATCH_TIME_RESERVE_MS),
    )
    try:
        reserve_ms = int(configured_value)
    except ValueError as error:
        raise ValueError(
            f"{_BATCH_TIME_RESERVE_ENV_VAR} must be a non-negative integer"
        ) from error
    if reserve_ms < 0:
        raise ValueError(
            f"{_BATCH_TIME_RESERVE_ENV_VAR} must be a non-negative integer"
        )
    return reserve_ms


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


def lambda_handler(
    event,
    context=None,
    retriever=None,
    extractor=None,
    classifier=None,
    retriever_for_request=None,
):
    if isinstance(event, list):
        if not event:
            return _batch_error("EMPTY_BATCH")
        if len(event) > _MAX_BATCH_ITEMS:
            return _batch_error(
                "BATCH_TOO_LARGE",
                max_items=_MAX_BATCH_ITEMS,
                actual_items=len(event),
            )

        time_reserve_ms = (
            _configured_batch_time_reserve_ms() if context is not None else None
        )
        retriever, extractor, classifier = compose_dependencies(
            retriever=retriever,
            extractor=extractor,
            classifier=classifier,
        )
        seen_request_ids = set()
        results = []
        time_budget_exhausted = False
        for item in event:
            request_id = item.get("request_id") if isinstance(item, dict) else None
            duplicate_request_id = False
            if isinstance(request_id, str) and request_id:
                duplicate_request_id = request_id in seen_request_ids
                if not duplicate_request_id:
                    seen_request_ids.add(request_id)

            if context is not None:
                if time_budget_exhausted or (
                    context.get_remaining_time_in_millis() <= time_reserve_ms
                ):
                    time_budget_exhausted = True
                    results.append(
                        _processing_error(
                            request_id,
                            "BATCH_TIME_BUDGET_EXCEEDED",
                        )
                    )
                    continue

            if duplicate_request_id:
                results.append(_processing_error(request_id, "DUPLICATE_REQUEST_ID"))
                continue

            item_retriever = (
                retriever_for_request(item, retriever)
                if retriever_for_request is not None
                else retriever
            )
            results.append(
                classify_document(
                    item,
                    retriever=item_retriever,
                    extractor=extractor,
                    classifier=classifier,
                )
            )
        return results

    if retriever_for_request is not None:
        retriever = retriever_for_request(event, retriever)
    return classify_document(
        event,
        retriever=retriever,
        extractor=extractor,
        classifier=classifier,
    )
