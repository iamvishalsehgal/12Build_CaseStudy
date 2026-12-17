from urllib.parse import unquote, urlparse

from document_classifier.errors import ProcessingError


class FixtureDocumentRetriever:
    def __init__(self, fixtures=None):
        self.fixtures = dict(fixtures) if fixtures is not None else {}

    def retrieve(self, url):
        try:
            parsed = urlparse(url)
        except (TypeError, ValueError):
            raise ProcessingError("INVALID_DOCUMENT_URL")

        if parsed.scheme != "mock" or parsed.netloc != "fixtures":
            raise ProcessingError("INVALID_DOCUMENT_URL")
        if parsed.query or parsed.fragment:
            raise ProcessingError("INVALID_DOCUMENT_URL")

        decoded_path = unquote(parsed.path)
        for _ in range(2):
            next_decoded = unquote(decoded_path)
            if next_decoded == decoded_path:
                break
            decoded_path = next_decoded

        if (
            not decoded_path.startswith("/")
            or "\\" in decoded_path
            or "\x00" in decoded_path
        ):
            raise ProcessingError("INVALID_DOCUMENT_URL")

        name = decoded_path[1:]
        if not name or "/" in name or name in (".", ".."):
            raise ProcessingError("INVALID_DOCUMENT_URL")
        if not name.endswith(".pdf"):
            raise ProcessingError("INVALID_DOCUMENT_URL")

        if name not in self.fixtures:
            raise ProcessingError("DOCUMENT_NOT_FOUND")
        return self.fixtures[name]
