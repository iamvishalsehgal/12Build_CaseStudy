#!/usr/bin/env python3
import argparse
import json
import stat
from pathlib import Path
from uuid import uuid4

from document_classifier.classification import RulesDocumentClassifier
from document_classifier.extraction import PypdfTextExtractor
from document_classifier.handler import classify_document
from document_classifier.retrieval import FixtureDocumentRetriever


_FIXTURE_NAME = "local-document.pdf"


def _error_result(request_id, code, message):
    return {
        "request_id": request_id,
        "status": None,
        "category": None,
        "confidence": None,
        "error": {
            "code": code,
            "message": message,
        },
    }


def classify_local_pdf(pdf_path):
    request_id = str(uuid4())
    path = Path(pdf_path)

    if not path.is_absolute() or path.suffix.lower() != ".pdf":
        return _error_result(
            request_id,
            "INVALID_FILE_PATH",
            "Provide an absolute path to a PDF file.",
        )

    try:
        file_stat = path.stat()
    except FileNotFoundError:
        return _error_result(request_id, "FILE_NOT_FOUND", "The PDF file was not found.")
    except (OSError, ValueError):
        return _error_result(request_id, "FILE_UNREADABLE", "The PDF file cannot be accessed.")

    if not stat.S_ISREG(file_stat.st_mode):
        return _error_result(
            request_id,
            "INVALID_FILE_PATH",
            "The supplied path is not a regular file.",
        )

    try:
        content = path.read_bytes()
    except FileNotFoundError:
        return _error_result(request_id, "FILE_NOT_FOUND", "The PDF file was not found.")
    except (OSError, ValueError):
        return _error_result(request_id, "FILE_UNREADABLE", "The PDF file cannot be read.")

    retriever = FixtureDocumentRetriever(fixtures={_FIXTURE_NAME: content})
    document_url = "mock://fixtures/{0}".format(_FIXTURE_NAME)
    event = {
        "request_id": request_id,
        "document_url": document_url,
        "metadata": {
            "file_name": path.name,
            "mime_type": "application/pdf",
        },
    }

    result = classify_document(
        event,
        retriever=retriever,
        extractor=PypdfTextExtractor(),
        classifier=RulesDocumentClassifier(),
    )
    for field in ("status", "category", "confidence"):
        result.setdefault(field, None)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Classify a local PDF using the document-classifier service."
    )
    parser.add_argument("pdf_path", help="Absolute path to a local PDF file")
    args = parser.parse_args(argv)

    result = classify_local_pdf(args.pdf_path)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 1 if "error" in result else 0


if __name__ == "__main__":
    raise SystemExit(main())
