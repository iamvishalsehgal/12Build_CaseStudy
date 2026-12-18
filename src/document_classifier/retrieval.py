import stat
from pathlib import Path
from urllib.parse import unquote, urlparse

from document_classifier.errors import ProcessingError


def fixture_name_from_url(url):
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
    return name


class FixtureDocumentRetriever:
    def __init__(self, fixtures=None):
        self.fixtures = dict(fixtures) if fixtures is not None else {}

    def retrieve(self, url):
        name = fixture_name_from_url(url)
        if name not in self.fixtures:
            raise ProcessingError("DOCUMENT_NOT_FOUND")
        return self.fixtures[name]


class PdfDirectoryRetriever:
    def __init__(self, directory):
        path = Path(directory)
        if not path.is_absolute() or path.is_symlink():
            raise ProcessingError("INVALID_FILE_PATH")
        try:
            resolved_directory = path.resolve(strict=True)
        except FileNotFoundError:
            raise ProcessingError("FILE_NOT_FOUND")
        except (OSError, RuntimeError, ValueError):
            raise ProcessingError("FILE_UNREADABLE")
        if not resolved_directory.is_dir():
            raise ProcessingError("INVALID_FILE_PATH")
        self.directory = resolved_directory

    def retrieve(self, url):
        name = fixture_name_from_url(url)
        path = self.directory / name
        if path.is_symlink():
            raise ProcessingError("INVALID_DOCUMENT_URL")
        try:
            resolved_path = path.resolve(strict=True)
        except FileNotFoundError:
            raise ProcessingError("DOCUMENT_NOT_FOUND")
        except (OSError, RuntimeError, ValueError):
            raise ProcessingError("FILE_UNREADABLE")

        if resolved_path.parent != self.directory or resolved_path.name != name:
            raise ProcessingError("INVALID_DOCUMENT_URL")

        try:
            file_stat = resolved_path.stat()
        except FileNotFoundError:
            raise ProcessingError("DOCUMENT_NOT_FOUND")
        except (OSError, ValueError):
            raise ProcessingError("FILE_UNREADABLE")
        if not stat.S_ISREG(file_stat.st_mode):
            raise ProcessingError("FILE_UNREADABLE")

        try:
            return resolved_path.read_bytes()
        except FileNotFoundError:
            raise ProcessingError("DOCUMENT_NOT_FOUND")
        except (OSError, ValueError):
            raise ProcessingError("FILE_UNREADABLE")


class MetadataFilenameCheckingRetriever:
    def __init__(self, retriever, metadata_file_name):
        self.retriever = retriever
        self.metadata_file_name = metadata_file_name

    def retrieve(self, url):
        fixture_name = fixture_name_from_url(url)
        if (
            isinstance(self.metadata_file_name, str)
            and self.metadata_file_name != fixture_name
        ):
            raise ProcessingError("FIXTURE_FILENAME_MISMATCH")
        return self.retriever.retrieve(url)
