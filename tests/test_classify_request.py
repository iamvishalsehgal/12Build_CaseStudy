import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from reportlab.pdfgen import canvas

from scripts.classify_request import main


class ClassifyRequestIntegrationTest(unittest.TestCase):
    def test_json_request_and_pdf_are_classified_by_public_handler(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request_path = root / "request.json"
            pdf_path = root / "quotation.pdf"
            request_path.write_text(
                json.dumps(
                    {
                        "request_id": "request-json-runner",
                        "document_url": "mock://fixtures/from-request.pdf",
                        "metadata": {
                            "document_id": "document-42",
                            "tenant_id": "tenant-12build",
                            "file_name": "quotation.pdf",
                            "mime_type": "application/pdf",
                        },
                    }
                ),
                encoding="utf-8",
            )
            _write_pdf(pdf_path, "Price 1200 EUR")
            output = io.StringIO()

            with contextlib.redirect_stdout(output):
                exit_code = main([str(request_path), "--pdf", str(pdf_path)])

        result = json.loads(output.getvalue())

        self.assertEqual(0, exit_code)
        self.assertEqual("request-json-runner", result["request_id"])
        self.assertEqual("classified", result["status"])
        self.assertEqual("quote", result["category"])
        self.assertEqual(0.55, result["confidence"])
        self.assertNotIn("error", result)

    def test_original_event_and_metadata_reach_public_handler_unchanged(self):
        request = {
            "request_id": "request-metadata-preserved",
            "document_url": "mock://fixtures/url-name.pdf",
            "metadata": {
                "document_id": "document-42",
                "tenant_id": "tenant-12build",
                "file_name": "metadata-name.pdf",
                "mime_type": "application/pdf",
                "note": "preserve this field",
            },
        }
        pdf_content = b"supplied fixture bytes"

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request_path = root / "request.json"
            pdf_path = root / "document.pdf"
            request_path.write_text(json.dumps(request), encoding="utf-8")
            pdf_path.write_bytes(pdf_content)
            output = io.StringIO()
            handler_arguments = {}

            def record_handler(event, retriever, extractor, classifier):
                handler_arguments["event"] = event
                handler_arguments["retriever"] = retriever
                return {"request_id": event["request_id"], "status": "ambiguous"}

            with patch(
                "scripts.classify_request.classify_document",
                side_effect=record_handler,
            ):
                with contextlib.redirect_stdout(output):
                    exit_code = main([str(request_path), "--pdf", str(pdf_path)])

        self.assertEqual(0, exit_code)
        self.assertEqual(request, handler_arguments["event"])
        self.assertEqual(
            pdf_content,
            handler_arguments["retriever"].retrieve("mock://fixtures/url-name.pdf"),
        )
        self.assertEqual(
            "request-metadata-preserved",
            json.loads(output.getvalue())["request_id"],
        )

    def test_corrupt_pdf_returns_public_handler_error_and_nonzero_exit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request_path = root / "request.json"
            pdf_path = root / "corrupt.pdf"
            request_path.write_text(
                json.dumps(
                    {
                        "request_id": "request-corrupt-pdf",
                        "document_url": "mock://fixtures/corrupt.pdf",
                        "metadata": {"mime_type": "application/pdf"},
                    }
                ),
                encoding="utf-8",
            )
            pdf_path.write_bytes(b"not a PDF")
            output = io.StringIO()

            with contextlib.redirect_stdout(output):
                exit_code = main([str(request_path), "--pdf", str(pdf_path)])

        result = json.loads(output.getvalue())

        self.assertEqual(1, exit_code)
        self.assertEqual("request-corrupt-pdf", result["request_id"])
        self.assertEqual("PDF_UNREADABLE", result["error"]["code"])
        self.assertNotIn("status", result)

    def test_malformed_json_is_reported_as_a_clear_cli_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request_path = root / "request.json"
            pdf_path = root / "quotation.pdf"
            request_path.write_text("{", encoding="utf-8")
            _write_pdf(pdf_path, "Quotation")
            output = io.StringIO()

            with contextlib.redirect_stdout(output):
                exit_code = main([str(request_path), "--pdf", str(pdf_path)])

        result = json.loads(output.getvalue())

        self.assertEqual(1, exit_code)
        self.assertIsNone(result["request_id"])
        self.assertEqual("INVALID_REQUEST_JSON", result["error"]["code"])
        self.assertIn("valid JSON", result["error"]["message"])

    def test_missing_pdf_argument_is_reported_by_argument_parser(self):
        cases = (([], "request_json"), (["request.json"], "--pdf"))

        for arguments, expected_argument in cases:
            with self.subTest(arguments=arguments):
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    with self.assertRaises(SystemExit) as raised:
                        main(arguments)

                self.assertEqual(2, raised.exception.code)
                self.assertIn(expected_argument, stderr.getvalue())

    def test_relative_missing_and_non_file_pdf_paths_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request_path = root / "request.json"
            request_path.write_text(
                json.dumps({"request_id": "request-path-errors"}),
                encoding="utf-8",
            )
            directory_path = root / "directory.pdf"
            directory_path.mkdir()

            cases = (
                ("relative.pdf", "INVALID_FILE_PATH"),
                (str(root / "missing.pdf"), "FILE_NOT_FOUND"),
                (str(directory_path), "INVALID_FILE_PATH"),
            )

            for pdf_path, error_code in cases:
                with self.subTest(pdf_path=pdf_path):
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        exit_code = main(
                            [str(request_path), "--pdf", pdf_path]
                        )

                    result = json.loads(output.getvalue())
                    self.assertEqual(1, exit_code)
                    self.assertEqual("request-path-errors", result["request_id"])
                    self.assertEqual(error_code, result["error"]["code"])

    def test_unreadable_pdf_path_is_reported_without_classifying(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request_path = root / "request.json"
            pdf_path = root / "quotation.pdf"
            request_path.write_text(
                json.dumps({"request_id": "request-unreadable-pdf"}),
                encoding="utf-8",
            )
            pdf_path.write_bytes(b"readable before permission check")
            output = io.StringIO()

            with patch.object(Path, "read_bytes", side_effect=PermissionError):
                with contextlib.redirect_stdout(output):
                    exit_code = main(
                        [str(request_path), "--pdf", str(pdf_path)]
                    )

        result = json.loads(output.getvalue())

        self.assertEqual(1, exit_code)
        self.assertEqual("request-unreadable-pdf", result["request_id"])
        self.assertEqual("FILE_UNREADABLE", result["error"]["code"])

    def test_http_and_https_urls_are_rejected_by_fixture_retriever(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pdf_path = root / "quotation.pdf"
            _write_pdf(pdf_path, "Quotation")

            for scheme in ("http", "https"):
                with self.subTest(scheme=scheme):
                    request_path = root / f"{scheme}.json"
                    request_path.write_text(
                        json.dumps(
                            {
                                "request_id": f"request-{scheme}",
                                "document_url": f"{scheme}://127.0.0.1/document.pdf",
                                "metadata": {"mime_type": "application/pdf"},
                            }
                        ),
                        encoding="utf-8",
                    )
                    output = io.StringIO()

                    with contextlib.redirect_stdout(output):
                        exit_code = main(
                            [str(request_path), "--pdf", str(pdf_path)]
                        )

                    result = json.loads(output.getvalue())
                    self.assertEqual(1, exit_code)
                    self.assertEqual(f"request-{scheme}", result["request_id"])
                    self.assertEqual(
                        "INVALID_DOCUMENT_URL", result["error"]["code"]
                    )


def _write_pdf(path, text):
    output = io.BytesIO()
    page = canvas.Canvas(output, invariant=1)
    page.drawString(72, 720, text)
    page.save()
    path.write_bytes(output.getvalue())


if __name__ == "__main__":
    unittest.main()
