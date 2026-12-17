from io import BytesIO

from pypdf import PdfReader

from document_classifier.errors import ProcessingError


class PypdfTextExtractor:
    def extract(self, content, mime_type):
        if not isinstance(content, (bytes, bytearray)):
            raise ProcessingError("PDF_UNREADABLE")
        if mime_type is not None and mime_type != "application/pdf":
            raise ProcessingError("PDF_UNREADABLE")

        try:
            reader = PdfReader(BytesIO(bytes(content)), strict=True)
            text_parts = []
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
        except Exception:
            raise ProcessingError("PDF_UNREADABLE")

        text = "\n".join(text_parts).strip()
        if not text:
            raise ProcessingError("PDF_NO_TEXT")
        return text
