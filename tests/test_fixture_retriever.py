import unittest

from document_classifier.errors import ProcessingError
from document_classifier.retrieval import FixtureDocumentRetriever


class FixtureDocumentRetrieverTest(unittest.TestCase):
    def test_known_fixture_url_returns_deterministic_document_content(self):
        retriever = FixtureDocumentRetriever(
            fixtures={"quote.pdf": b"%PDF-1.4\nquote fixture"}
        )

        result = retriever.retrieve("mock://fixtures/quote.pdf")

        self.assertEqual(b"%PDF-1.4\nquote fixture", result)

    def test_unknown_fixture_url_returns_document_not_found(self):
        retriever = FixtureDocumentRetriever(fixtures={"quote.pdf": b"quote"})

        with self.assertRaises(ProcessingError) as raised:
            retriever.retrieve("mock://fixtures/missing.pdf")

        self.assertEqual("DOCUMENT_NOT_FOUND", raised.exception.code)

    def test_invalid_mock_url_format_returns_invalid_document_url(self):
        retriever = FixtureDocumentRetriever(fixtures={"quote.pdf": b"quote"})

        for url in (
            "http://fixtures/quote.pdf",
            "mock://other/quote.pdf",
            "mock://fixtures/",
            "mock://fixtures/quote.txt",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ProcessingError) as raised:
                    retriever.retrieve(url)
                self.assertEqual("INVALID_DOCUMENT_URL", raised.exception.code)

    def test_path_traversal_mock_url_is_rejected(self):
        retriever = FixtureDocumentRetriever(fixtures={"quote.pdf": b"quote"})

        for url in (
            "mock://fixtures/../secret.pdf",
            "mock://fixtures/%2e%2e/secret.pdf",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ProcessingError) as raised:
                    retriever.retrieve(url)
                self.assertEqual("INVALID_DOCUMENT_URL", raised.exception.code)
