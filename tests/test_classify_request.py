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
    def test_json_batch_resolves_each_url_from_pdf_directory(self):
        requests = [
            {
                "request_id": "request-quotation",
                "document_url": "mock://fixtures/quotation.pdf",
                "metadata": {
                    "mime_type": "application/pdf",
                },
            },
            {
                "request_id": "request-contract",
                "document_url": "mock://fixtures/contract.pdf",
                "metadata": {
                    "file_name": "contract.pdf",
                    "mime_type": "application/pdf",
                },
            },
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request_path = root / "requests.json"
            pdf_directory = root / "pdfs"
            pdf_directory.mkdir()
            request_path.write_text(json.dumps(requests), encoding="utf-8")
            _write_pdf(pdf_directory / "quotation.pdf", "Quotation total 1200 EUR")
            _write_pdf(pdf_directory / "contract.pdf", "Contract agreement terms")
            output = io.StringIO()

            with contextlib.redirect_stdout(output):
                exit_code = main([str(request_path), "--pdf-dir", str(pdf_directory)])

        results = json.loads(output.getvalue())

        self.assertEqual(0, exit_code)
        self.assertEqual(
            ["request-quotation", "request-contract"],
            [result["request_id"] for result in results],
        )
        self.assertEqual(["quote", "contract"], [result["category"] for result in results])

    def test_batch_keeps_order_and_continues_after_missing_and_duplicate_items(self):
        requests = [
            {
                "request_id": "shared-id",
                "document_url": "mock://fixtures/quotation.pdf",
                "metadata": {"file_name": "quotation.pdf"},
            },
            {
                "request_id": "request-missing",
                "document_url": "mock://fixtures/missing.pdf",
                "metadata": {"file_name": "missing.pdf"},
            },
            {
                "request_id": "shared-id",
                "document_url": "mock://fixtures/contract.pdf",
                "metadata": {"file_name": "contract.pdf"},
            },
            {
                "request_id": "request-contract",
                "document_url": "mock://fixtures/contract.pdf",
                "metadata": {"file_name": "contract.pdf"},
            },
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request_path = root / "requests.json"
            pdf_directory = root / "pdfs"
            pdf_directory.mkdir()
            request_path.write_text(json.dumps(requests), encoding="utf-8")
            _write_pdf(pdf_directory / "quotation.pdf", "Quotation total 1200 EUR")
            _write_pdf(pdf_directory / "contract.pdf", "Contract agreement terms")
            output = io.StringIO()

            with contextlib.redirect_stdout(output):
                exit_code = main([str(request_path), "--pdf-dir", str(pdf_directory)])

        results = json.loads(output.getvalue())

        self.assertEqual(1, exit_code)
        self.assertEqual(
            ["shared-id", "request-missing", "shared-id", "request-contract"],
            [result["request_id"] for result in results],
        )
        self.assertEqual("quote", results[0]["category"])
        self.assertEqual("DOCUMENT_NOT_FOUND", results[1]["error"]["code"])
        self.assertEqual("DUPLICATE_REQUEST_ID", results[2]["error"]["code"])
        self.assertEqual("contract", results[3]["category"])

    def test_filename_mismatch_is_rejected_for_single_and_batch_requests(self):
        single_request = {
            "request_id": "request-single-mismatch",
            "document_url": "mock://fixtures/quotation.pdf",
            "metadata": {"file_name": "Quotation.pdf"},
        }
        batch_request = {
            "request_id": "request-batch-mismatch",
            "document_url": "mock://fixtures/quotation.pdf",
            "metadata": {"file_name": "Quotation.pdf"},
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            single_json = root / "single.json"
            single_pdf = root / "quotation.pdf"
            single_json.write_text(json.dumps(single_request), encoding="utf-8")
            _write_pdf(single_pdf, "Quotation total 1200 EUR")
            single_output = io.StringIO()
            with contextlib.redirect_stdout(single_output):
                single_exit_code = main([str(single_json), "--pdf", str(single_pdf)])

            batch_json = root / "batch.json"
            pdf_directory = root / "pdfs"
            pdf_directory.mkdir()
            batch_json.write_text(json.dumps([batch_request]), encoding="utf-8")
            _write_pdf(pdf_directory / "quotation.pdf", "Quotation total 1200 EUR")
            batch_output = io.StringIO()
            with contextlib.redirect_stdout(batch_output):
                batch_exit_code = main([str(batch_json), "--pdf-dir", str(pdf_directory)])

        single_result = json.loads(single_output.getvalue())
        batch_result = json.loads(batch_output.getvalue())[0]
        self.assertEqual(1, single_exit_code)
        self.assertEqual(1, batch_exit_code)
        self.assertEqual(
            "FIXTURE_FILENAME_MISMATCH", single_result["error"]["code"]
        )
        self.assertEqual("FIXTURE_FILENAME_MISMATCH", batch_result["error"]["code"])

    def test_directory_retrieval_rejects_symlinked_pdfs(self):
        request = {
            "request_id": "request-symlink",
            "document_url": "mock://fixtures/linked.pdf",
            "metadata": {"file_name": "linked.pdf"},
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request_path = root / "request.json"
            pdf_directory = root / "pdfs"
            pdf_directory.mkdir()
            outside_pdf = root / "outside.pdf"
            _write_pdf(outside_pdf, "Quotation")
            (pdf_directory / "linked.pdf").symlink_to(outside_pdf)
            request_path.write_text(json.dumps([request]), encoding="utf-8")
            output = io.StringIO()

            with contextlib.redirect_stdout(output):
                exit_code = main([str(request_path), "--pdf-dir", str(pdf_directory)])

        result = json.loads(output.getvalue())[0]
        self.assertEqual(1, exit_code)
        self.assertEqual("INVALID_DOCUMENT_URL", result["error"]["code"])

    def test_pdf_directory_must_be_absolute_existing_and_not_a_symlink(self):
        request = [
            {
                "request_id": "request-directory-path",
                "document_url": "mock://fixtures/quotation.pdf",
            }
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request_path = root / "request.json"
            request_path.write_text(json.dumps(request), encoding="utf-8")
            pdf_directory = root / "pdfs"
            pdf_directory.mkdir()
            symlink_directory = root / "pdfs-link"
            symlink_directory.symlink_to(pdf_directory)
            cases = (
                ("relative-pdfs", "INVALID_FILE_PATH"),
                (str(root / "missing"), "FILE_NOT_FOUND"),
                (str(request_path), "INVALID_FILE_PATH"),
                (str(symlink_directory), "INVALID_FILE_PATH"),
            )

            for path, error_code in cases:
                with self.subTest(path=path):
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        exit_code = main([str(request_path), "--pdf-dir", path])

                    result = json.loads(output.getvalue())
                    self.assertEqual(1, exit_code)
                    self.assertIsNone(result["request_id"])
                    self.assertEqual(error_code, result["error"]["code"])

    def test_directory_retrieval_reports_unreadable_pdf_and_continues(self):
        requests = [
            {
                "request_id": "request-unreadable",
                "document_url": "mock://fixtures/quotation.pdf",
                "metadata": {"file_name": "quotation.pdf"},
            },
            {
                "request_id": "request-after-unreadable",
                "document_url": "mock://fixtures/contract.pdf",
                "metadata": {"file_name": "contract.pdf"},
            },
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request_path = root / "requests.json"
            pdf_directory = root / "pdfs"
            pdf_directory.mkdir()
            request_path.write_text(json.dumps(requests), encoding="utf-8")
            _write_pdf(pdf_directory / "quotation.pdf", "Quotation")
            _write_pdf(pdf_directory / "contract.pdf", "Contract")
            output = io.StringIO()

            with patch.object(Path, "read_bytes", side_effect=PermissionError):
                with contextlib.redirect_stdout(output):
                    exit_code = main(
                        [str(request_path), "--pdf-dir", str(pdf_directory)]
                    )

        results = json.loads(output.getvalue())
        self.assertEqual(1, exit_code)
        self.assertEqual("FILE_UNREADABLE", results[0]["error"]["code"])
        self.assertEqual("FILE_UNREADABLE", results[1]["error"]["code"])

    def test_batch_corrupt_pdf_is_reported_by_handler_and_later_items_run(self):
        requests = [
            {
                "request_id": "request-corrupt",
                "document_url": "mock://fixtures/corrupt.pdf",
                "metadata": {"file_name": "corrupt.pdf"},
            },
            {
                "request_id": "request-valid",
                "document_url": "mock://fixtures/contract.pdf",
                "metadata": {"file_name": "contract.pdf"},
            },
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request_path = root / "requests.json"
            pdf_directory = root / "pdfs"
            pdf_directory.mkdir()
            request_path.write_text(json.dumps(requests), encoding="utf-8")
            (pdf_directory / "corrupt.pdf").write_bytes(b"not a PDF")
            _write_pdf(pdf_directory / "contract.pdf", "Contract agreement terms")
            output = io.StringIO()

            with contextlib.redirect_stdout(output):
                exit_code = main([str(request_path), "--pdf-dir", str(pdf_directory)])

        results = json.loads(output.getvalue())
        self.assertEqual(1, exit_code)
        self.assertEqual("PDF_UNREADABLE", results[0]["error"]["code"])
        self.assertEqual("contract", results[1]["category"])

    def test_http_and_https_urls_are_rejected_in_directory_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pdf_directory = root / "pdfs"
            pdf_directory.mkdir()
            _write_pdf(pdf_directory / "document.pdf", "Quotation")

            urls = (
                ("http", "http://127.0.0.1/document.pdf"),
                ("https", "https://127.0.0.1/document.pdf"),
                ("traversal", "mock://fixtures/%252e%252e%252foutside.pdf"),
            )
            for name, url in urls:
                with self.subTest(url=url):
                    request_path = root / f"{name}.json"
                    request_path.write_text(
                        json.dumps(
                            [
                                {
                                    "request_id": f"request-{name}",
                                    "document_url": url,
                                }
                            ]
                        ),
                        encoding="utf-8",
                    )
                    output = io.StringIO()

                    with contextlib.redirect_stdout(output):
                        exit_code = main(
                            [str(request_path), "--pdf-dir", str(pdf_directory)]
                        )

                    result = json.loads(output.getvalue())[0]
                    self.assertEqual(1, exit_code)
                    self.assertEqual(
                        "INVALID_DOCUMENT_URL", result["error"]["code"]
                    )

    def test_pdf_source_flag_must_match_request_shape(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            single_json = root / "single.json"
            batch_json = root / "batch.json"
            pdf_path = root / "document.pdf"
            pdf_directory = root / "pdfs"
            pdf_directory.mkdir()
            single_json.write_text(
                json.dumps({"request_id": "request-single"}),
                encoding="utf-8",
            )
            batch_json.write_text("[]", encoding="utf-8")
            _write_pdf(pdf_path, "Quotation")

            cases = (
                ([str(single_json), "--pdf-dir", str(pdf_directory)], "request-single"),
                ([str(batch_json), "--pdf", str(pdf_path)], None),
            )
            for arguments, request_id in cases:
                with self.subTest(arguments=arguments):
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        exit_code = main(arguments)
                    result = json.loads(output.getvalue())
                    self.assertEqual(1, exit_code)
                    self.assertEqual(request_id, result["request_id"])
                    self.assertEqual(
                        "INVALID_CLI_ARGUMENT", result["error"]["code"]
                    )

    def test_json_request_and_pdf_are_classified_by_public_handler(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request_path = root / "request.json"
            pdf_path = root / "quotation.pdf"
            request_path.write_text(
                json.dumps(
                    {
                        "request_id": "request-json-runner",
                        "document_url": "mock://fixtures/quotation.pdf",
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
                "file_name": "url-name.pdf",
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

    def test_interactive_prompt_uses_json_shape_to_detect_single_or_batch(self):
        for request_path, expected_text, expected_exit, expected_shape in (
            ("examples/single-request.json", '"category": "quote"', 0, "{"),
            ("examples/batch-requests.json", '"PDF_NO_TEXT"', 1, "["),
        ):
            with self.subTest(request_path=request_path):
                output = io.StringIO()
                with patch("builtins.input", return_value=request_path):
                    with contextlib.redirect_stdout(output):
                        exit_code = main([])

                self.assertEqual(expected_exit, exit_code)
                self.assertIn("Enter a request JSON path", output.getvalue())
                self.assertIn(expected_text, output.getvalue())
                result_json = output.getvalue().split("\n", 1)[1].lstrip()
                self.assertTrue(result_json.startswith(expected_shape))

    def test_interactive_prompt_can_exit_without_a_request(self):
        with patch("builtins.input", return_value=""):
            self.assertEqual(0, main([]))

    def test_pdf_source_flags_remain_exclusive(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as raised:
                main(["request.json", "--pdf", "one.pdf", "--pdf-dir", "pdfs"])

        self.assertEqual(2, raised.exception.code)
        self.assertIn("not allowed with argument", stderr.getvalue())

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


class ClassifyRequestFromJsonLocationTest(unittest.TestCase):
    """No --pdf/--pdf-dir: the JSON alone says where each PDF is."""

    def _run(self, *arguments):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            exit_code = main([str(argument) for argument in arguments])
        return exit_code, json.loads(output.getvalue())

    def test_mock_url_resolves_pdf_next_to_request_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_pdf(root / "quotation.pdf", "Quotation total 1200 EUR")
            request_path = root / "request.json"
            request_path.write_text(
                json.dumps(
                    {
                        "request_id": "request-next-to-json",
                        "document_url": "mock://fixtures/quotation.pdf",
                        "metadata": {"file_name": "quotation.pdf"},
                    }
                ),
                encoding="utf-8",
            )

            exit_code, result = self._run(request_path)

        self.assertEqual(0, exit_code)
        self.assertEqual("request-next-to-json", result["request_id"])
        self.assertEqual("quote", result["category"])

    def test_relative_path_resolves_under_request_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pdfs").mkdir()
            _write_pdf(root / "pdfs" / "contract.pdf", "Contract agreement terms")
            request_path = root / "request.json"
            request_path.write_text(
                json.dumps(
                    {
                        "request_id": "request-relative",
                        "document_url": "pdfs/contract.pdf",
                        "metadata": {"file_name": "contract.pdf"},
                    }
                ),
                encoding="utf-8",
            )

            exit_code, result = self._run(request_path)

        self.assertEqual(0, exit_code)
        self.assertEqual("contract", result["category"])

    def test_file_url_reads_absolute_path_elsewhere(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "requests").mkdir()
            (root / "documents").mkdir()
            pdf_path = root / "documents" / "quotation.pdf"
            _write_pdf(pdf_path, "Quotation total 1200 EUR")
            request_path = root / "requests" / "request.json"
            request_path.write_text(
                json.dumps(
                    {
                        "request_id": "request-file-url",
                        "document_url": pdf_path.resolve().as_uri(),
                    }
                ),
                encoding="utf-8",
            )

            exit_code, result = self._run(request_path)

        self.assertEqual(0, exit_code)
        self.assertEqual("quote", result["category"])

    def test_batch_mixes_url_forms_keeps_order_and_continues_after_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pdfs").mkdir()
            _write_pdf(root / "quotation.pdf", "Quotation total 1200 EUR")
            _write_pdf(root / "pdfs" / "contract.pdf", "Contract agreement terms")
            (root / "corrupt.pdf").write_bytes(b"not a pdf")
            requests = [
                {"request_id": "r1", "document_url": "mock://fixtures/quotation.pdf"},
                {"request_id": "r2", "document_url": "pdfs/contract.pdf"},
                {"request_id": "r3", "document_url": "missing.pdf"},
                {"request_id": "r4", "document_url": "mock://fixtures/corrupt.pdf"},
                {"request_id": "r5", "document_url": "https://example.com/a.pdf"},
                {"request_id": "r1", "document_url": "mock://fixtures/quotation.pdf"},
            ]
            request_path = root / "requests.json"
            request_path.write_text(json.dumps(requests), encoding="utf-8")

            exit_code, results = self._run(request_path)

        self.assertEqual(1, exit_code)
        self.assertEqual(
            ["r1", "r2", "r3", "r4", "r5", "r1"],
            [result["request_id"] for result in results],
        )
        self.assertEqual("quote", results[0]["category"])
        self.assertEqual("contract", results[1]["category"])
        self.assertEqual(
            [
                "DOCUMENT_NOT_FOUND",
                "PDF_UNREADABLE",
                "INVALID_DOCUMENT_URL",
                "DUPLICATE_REQUEST_ID",
            ],
            [result["error"]["code"] for result in results[2:]],
        )

    def test_unsafe_locations_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sandbox = root / "sandbox"
            sandbox.mkdir()
            outside = root / "outside.pdf"
            _write_pdf(outside, "Quotation total 1200 EUR")
            (sandbox / "link.pdf").symlink_to(outside)
            (sandbox / "notes.txt").write_text("Quotation", encoding="utf-8")
            (sandbox / "folder.pdf").mkdir()

            cases = (
                ("../outside.pdf", "INVALID_DOCUMENT_URL"),
                ("pdfs/../../outside.pdf", "INVALID_DOCUMENT_URL"),
                ("/etc/passwd", "INVALID_DOCUMENT_URL"),
                ("notes.txt", "INVALID_DOCUMENT_URL"),
                ("link.pdf", "INVALID_DOCUMENT_URL"),
                ("folder.pdf", "FILE_UNREADABLE"),
                ("file:///etc/passwd", "INVALID_DOCUMENT_URL"),
                ("file://example.com/a.pdf", "INVALID_DOCUMENT_URL"),
                ("file:///a/../b.pdf", "INVALID_DOCUMENT_URL"),
                ((root / "missing.pdf").resolve().as_uri(), "DOCUMENT_NOT_FOUND"),
                (
                    sandbox.resolve().as_uri() + "/link.pdf",
                    "INVALID_DOCUMENT_URL",
                ),
                ("mock://fixtures/%252e%252e%252foutside.pdf", "INVALID_DOCUMENT_URL"),
                ("http://127.0.0.1/a.pdf", "INVALID_DOCUMENT_URL"),
            )
            for url, error_code in cases:
                with self.subTest(url=url):
                    request_path = sandbox / "request.json"
                    request_path.write_text(
                        json.dumps({"request_id": "request-unsafe", "document_url": url}),
                        encoding="utf-8",
                    )

                    exit_code, result = self._run(request_path)

                    self.assertEqual(1, exit_code)
                    self.assertEqual("request-unsafe", result["request_id"])
                    self.assertEqual(error_code, result["error"]["code"])
                    self.assertNotIn("status", result)

    def test_metadata_file_name_must_match_name_in_every_url_form(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pdfs").mkdir()
            _write_pdf(root / "pdfs" / "quotation.pdf", "Quotation total 1200 EUR")
            urls = (
                "mock://fixtures/quotation.pdf",
                "pdfs/quotation.pdf",
                (root / "pdfs" / "quotation.pdf").resolve().as_uri(),
            )
            for url in urls:
                with self.subTest(url=url):
                    if url.startswith("mock://"):
                        _write_pdf(root / "quotation.pdf", "Quotation total 1200 EUR")
                    request_path = root / "request.json"
                    request_path.write_text(
                        json.dumps(
                            {
                                "request_id": "request-mismatch",
                                "document_url": url,
                                "metadata": {"file_name": "other.pdf"},
                            }
                        ),
                        encoding="utf-8",
                    )

                    exit_code, result = self._run(request_path)

                    self.assertEqual(1, exit_code)
                    self.assertEqual(
                        "FIXTURE_FILENAME_MISMATCH", result["error"]["code"]
                    )

    def test_missing_request_file_is_reported_without_pdf_flags(self):
        exit_code, result = self._run("does-not-exist-request.json")

        self.assertEqual(1, exit_code)
        self.assertEqual("REQUEST_FILE_NOT_FOUND", result["error"]["code"])

    def test_explicit_pdf_dir_mode_still_rejects_relative_and_file_urls(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pdf_directory = root / "pdfs"
            pdf_directory.mkdir()
            _write_pdf(pdf_directory / "quotation.pdf", "Quotation")
            request_path = root / "requests.json"
            request_path.write_text(
                json.dumps(
                    [
                        {"request_id": "r1", "document_url": "quotation.pdf"},
                        {
                            "request_id": "r2",
                            "document_url": (pdf_directory / "quotation.pdf").resolve().as_uri(),
                        },
                    ]
                ),
                encoding="utf-8",
            )

            exit_code, results = self._run(
                request_path, "--pdf-dir", pdf_directory
            )

        self.assertEqual(1, exit_code)
        self.assertEqual(
            ["INVALID_DOCUMENT_URL", "INVALID_DOCUMENT_URL"],
            [result["error"]["code"] for result in results],
        )


def _write_pdf(path, text):
    output = io.BytesIO()
    page = canvas.Canvas(output, invariant=1)
    page.drawString(72, 720, text)
    page.save()
    path.write_bytes(output.getvalue())


if __name__ == "__main__":
    unittest.main()
