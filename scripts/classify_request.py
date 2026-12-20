#!/usr/bin/env python3
import argparse
import json
import os
import stat
from pathlib import Path

from document_classifier.classification import RulesDocumentClassifier
from document_classifier.errors import ProcessingError
from document_classifier.extraction import PypdfTextExtractor
from document_classifier.handler import classify_document, lambda_handler
from document_classifier.retrieval import (
    FixtureDocumentRetriever,
    LocalDocumentRetriever,
    MetadataFilenameCheckingRetriever,
    PdfDirectoryRetriever,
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


def _metadata_file_name(event):
    if not isinstance(event, dict):
        return None
    metadata = event.get("metadata")
    if not isinstance(metadata, dict):
        return None
    return metadata.get("file_name")


def _retriever_for_request(event, retriever):
    return MetadataFilenameCheckingRetriever(retriever, _metadata_file_name(event))


def _request_directory(request_json_path):
    return str(Path(os.path.abspath(request_json_path)).parent)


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


def _run_interactive():
    print(
        "Enter a request JSON path (for example, "
        "examples/single-request.json or examples/batch-requests.json)."
    )
    try:
        request_json = input("Request JSON file: ").strip()
    except EOFError:
        return 0

    if not request_json or request_json.lower() in ("q", "quit"):
        return 0

    return main([str(Path(request_json).expanduser())])


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Local development/demo runner for assignment-shaped JSON requests. "
            "With no PDF flag, each document_url names the PDF to read: "
            "mock://fixtures/<name>.pdf (file next to the request JSON), a "
            "relative path such as pdfs/<name>.pdf (under the request JSON's "
            "directory), or file:///absolute/path/<name>.pdf. Use --pdf for one "
            "request or --pdf-dir for a request array to supply the PDFs "
            "explicitly via mock URLs. HTTP/HTTPS is never fetched."
        )
    )
    parser.add_argument(
        "request_json",
        nargs="?",
        help="Path to the assignment-shaped JSON request",
    )
    pdf_source = parser.add_mutually_exclusive_group()
    pdf_source.add_argument("--pdf", help="Absolute path to one local PDF")
    pdf_source.add_argument(
        "--pdf-dir", help="Absolute directory containing local PDFs for a batch"
    )
    args = parser.parse_args(argv)
    if args.request_json is None:
        if args.pdf is not None or args.pdf_dir is not None:
            parser.error("provide a request JSON path when using --pdf or --pdf-dir")
        return _run_interactive()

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
    if isinstance(event, list):
        if args.pdf is not None:
            return _print_result(
                _error_result(
                    None,
                    "INVALID_CLI_ARGUMENT",
                    "Use --pdf-dir with a JSON array of requests.",
                )
            )
        try:
            if args.pdf_dir is None:
                retriever = LocalDocumentRetriever(
                    _request_directory(args.request_json)
                )
            else:
                retriever = PdfDirectoryRetriever(args.pdf_dir)
        except ProcessingError as error:
            return _print_result(
                _error_result(
                    None,
                    error.code,
                    "The local PDF directory cannot be used.",
                )
            )

        result = lambda_handler(
            event,
            retriever=retriever,
            extractor=PypdfTextExtractor(),
            classifier=RulesDocumentClassifier(),
            retriever_for_request=_retriever_for_request,
        )
        return _print_result(result)

    if not isinstance(event, dict):
        return _print_result(classify_document(event))

    if args.pdf_dir is not None:
        return _print_result(
            _error_result(
                request_id,
                "INVALID_CLI_ARGUMENT",
                "Use --pdf with a single JSON request object.",
            )
        )

    if args.pdf is None:
        try:
            retriever = LocalDocumentRetriever(
                _request_directory(args.request_json)
            )
        except ProcessingError as error:
            return _print_result(
                _error_result(
                    request_id,
                    error.code,
                    "The request directory cannot be used to find PDFs.",
                )
            )
        return _print_result(
            classify_document(
                event,
                retriever=_retriever_for_request(event, retriever),
                extractor=PypdfTextExtractor(),
                classifier=RulesDocumentClassifier(),
            )
        )

    content, error = _read_pdf(args.pdf, request_id)
    if error is not None:
        return _print_result(error)

    retriever = FixtureDocumentRetriever(
        fixtures=_fixtures_for_request(event, content)
    )
    result = classify_document(
        event,
        retriever=_retriever_for_request(event, retriever),
        extractor=PypdfTextExtractor(),
        classifier=RulesDocumentClassifier(),
    )
    return _print_result(result)


def _print_result(result):
    print(json.dumps(result, indent=2, sort_keys=True))
    if isinstance(result, list):
        return 1 if any("error" in item for item in result) else 0
    return 1 if "error" in result else 0


if __name__ == "__main__":
    raise SystemExit(main())
