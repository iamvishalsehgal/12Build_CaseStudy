#!/usr/bin/env python3
import argparse
import json
import stat
from pathlib import Path

from document_classifier.classification import RulesDocumentClassifier
from document_classifier.errors import ProcessingError
from document_classifier.extraction import PypdfTextExtractor
from document_classifier.handler import classify_document
from document_classifier.retrieval import (
    FixtureDocumentRetriever,
    fixture_name_from_url,
)


def _error_result(request_id, code, message):
    return {
        "request_id": request_id,
        "status": None,
        "category": None,
        "confidence": None,
        "error": {"code": code, "message": message},
    }


def _fixtures_for_request(event, content):
    document_url = event.get("document_url") if isinstance(event, dict) else None
    try:
        name = fixture_name_from_url(document_url)
    except ProcessingError:
        return {}
    return {name: content}


def _read_pdf(pdf_path, request_id):
    path = Path(pdf_path)
    if not path.is_absolute() or path.suffix.lower() != ".pdf":
        return None, _error_result(
            request_id,
            "INVALID_FILE_PATH",
            "Provide an absolute path to a PDF file.",
        )

    try:
        file_stat = path.stat()
    except FileNotFoundError:
        return None, _error_result(
            request_id, "FILE_NOT_FOUND", "The PDF file was not found."
        )
    except (OSError, ValueError):
        return None, _error_result(
            request_id, "FILE_UNREADABLE", "The PDF file cannot be accessed."
        )

    if not stat.S_ISREG(file_stat.st_mode):
        return None, _error_result(
            request_id,
            "INVALID_FILE_PATH",
            "The supplied path is not a regular file.",
        )

    try:
        return path.read_bytes(), None
    except FileNotFoundError:
        return None, _error_result(
            request_id, "FILE_NOT_FOUND", "The PDF file was not found."
        )
    except (OSError, ValueError):
        return None, _error_result(
            request_id, "FILE_UNREADABLE", "The PDF file cannot be read."
        )


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Classify a JSON request using a local PDF registered in the "
            "fixture-backed retriever."
        )
    )
    parser.add_argument(
        "request_json", help="Path to the assignment-shaped JSON request"
    )
    parser.add_argument("--pdf", required=True, help="Absolute path to the local PDF")
    args = parser.parse_args(argv)

    try:
        request_text = Path(args.request_json).read_text(encoding="utf-8")
    except FileNotFoundError:
        return _print_result(
            _error_result(
                None, "REQUEST_FILE_NOT_FOUND", "The request JSON file was not found."
            )
        )
    except (OSError, ValueError):
        return _print_result(
            _error_result(
                None,
                "REQUEST_FILE_UNREADABLE",
                "The request JSON file cannot be read.",
            )
        )

    try:
        event = json.loads(request_text)
    except json.JSONDecodeError:
        return _print_result(
            _error_result(
                None, "INVALID_REQUEST_JSON", "The request file must contain valid JSON."
            )
        )

    request_id = event.get("request_id") if isinstance(event, dict) else None
    content, error = _read_pdf(args.pdf, request_id)
    if error is not None:
        return _print_result(error)

    result = classify_document(
        event,
        retriever=FixtureDocumentRetriever(
            fixtures=_fixtures_for_request(event, content)
        ),
        extractor=PypdfTextExtractor(),
        classifier=RulesDocumentClassifier(),
    )
    return _print_result(result)


def _print_result(result):
    print(json.dumps(result, indent=2, sort_keys=True))
    return 1 if "error" in result else 0


if __name__ == "__main__":
    raise SystemExit(main())
