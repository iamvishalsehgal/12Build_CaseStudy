import io
import unittest

from pypdf import PdfWriter
from reportlab.pdfgen import canvas

from document_classifier.errors import ProcessingError
from document_classifier.extraction import PypdfTextExtractor
from document_classifier.handler import classify_document


class PypdfTextExtractorTest(unittest.TestCase):
    def setUp(self):
        self.extractor = PypdfTextExtractor()

    def test_extracts_text_from_valid_pdf(self):
        pdf_bytes = _pdf_with_text("Quotation for window frames")

        text = self.extractor.extract(pdf_bytes, "application/pdf")

        self.assertIn("Quotation for window frames", text)

    def test_sparse_text_is_returned_without_treating_it_as_full_understanding(self):
        pdf_bytes = _pdf_with_text("DWG")

        text = self.extractor.extract(pdf_bytes, "application/pdf")

        self.assertEqual("DWG", text)

    def test_valid_pdf_without_extractable_text_returns_controlled_error(self):
        pdf_bytes = _blank_pdf()

        with self.assertRaises(ProcessingError) as raised:
            self.extractor.extract(pdf_bytes, "application/pdf")

        self.assertEqual("PDF_NO_TEXT", raised.exception.code)

    def test_corrupted_pdf_returns_controlled_error(self):
        with self.assertRaises(ProcessingError) as raised:
            self.extractor.extract(b"not a pdf", "application/pdf")

        self.assertEqual("PDF_UNREADABLE", raised.exception.code)

    def test_public_handler_preserves_request_id_for_no_text_error(self):
        result = classify_document(
            {
                "request_id": "request-no-text",
                "document_url": "mock://fixtures/blank.pdf",
                "metadata": {
                    "document_id": "blank-1",
                    "tenant_id": "tenant-1",
                    "file_name": "blank.pdf",
                    "mime_type": "application/pdf",
                },
            },
            retriever=_FixedRetriever(_blank_pdf()),
            extractor=PypdfTextExtractor(),
            classifier=_UnusedClassifier(),
        )

        self.assertEqual("request-no-text", result["request_id"])
        self.assertEqual("PDF_NO_TEXT", result["error"]["code"])
        self.assertNotIn("status", result)
        self.assertNotIn("category", result)
        self.assertNotIn("confidence", result)

    def test_public_handler_preserves_request_id_for_unreadable_error(self):
        result = classify_document(
            {
                "request_id": "request-unreadable",
                "document_url": "mock://fixtures/corrupt.pdf",
                "metadata": {
                    "document_id": "corrupt-1",
                    "tenant_id": "tenant-1",
                    "file_name": "corrupt.pdf",
                    "mime_type": "application/pdf",
                },
            },
            retriever=_FixedRetriever(b"not a pdf"),
            extractor=PypdfTextExtractor(),
            classifier=_UnusedClassifier(),
        )

        self.assertEqual("request-unreadable", result["request_id"])
        self.assertEqual("PDF_UNREADABLE", result["error"]["code"])
        self.assertNotIn("status", result)
        self.assertNotIn("category", result)
        self.assertNotIn("confidence", result)


def _pdf_with_text(text):
    output = io.BytesIO()
    page = canvas.Canvas(output, invariant=1)
    page.drawString(72, 720, text)
    page.save()
    return output.getvalue()


def _blank_pdf():
    output = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.write(output)
    return output.getvalue()


class _FixedRetriever:
    def __init__(self, content):
        self.content = content

    def retrieve(self, url):
        return self.content


class _UnusedClassifier:
    def classify(self, text, metadata):
        raise AssertionError("classifier should not run after extraction failure")


if __name__ == "__main__":
    unittest.main()
