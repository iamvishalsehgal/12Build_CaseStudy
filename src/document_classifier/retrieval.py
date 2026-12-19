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
        document_file_name = document_file_name_from_url(url)
        if (
            isinstance(self.metadata_file_name, str)
            and self.metadata_file_name != document_file_name
        ):
            raise ProcessingError("FIXTURE_FILENAME_MISMATCH")
        return self.retriever.retrieve(url)


def _url_scheme(url):
    if not isinstance(url, str):
        raise ProcessingError("INVALID_DOCUMENT_URL")
    try:
        return urlparse(url).scheme
    except ValueError:
        raise ProcessingError("INVALID_DOCUMENT_URL")


def local_file_path_from_url(url):
    """Return the absolute path named by a file:///absolute/path.pdf URL."""
    try:
        parsed = urlparse(url)
    except (TypeError, ValueError):
        raise ProcessingError("INVALID_DOCUMENT_URL")

    if parsed.scheme != "file" or parsed.netloc not in ("", "localhost"):
        raise ProcessingError("INVALID_DOCUMENT_URL")
    if parsed.params or parsed.query or parsed.fragment:
        raise ProcessingError("INVALID_DOCUMENT_URL")

    decoded_path = unquote(parsed.path)
    if (
        not decoded_path.startswith("/")
        or "\\" in decoded_path
        or "\x00" in decoded_path
    ):
        raise ProcessingError("INVALID_DOCUMENT_URL")
    segments = decoded_path.split("/")[1:]
    if any(segment in ("", ".", "..") for segment in segments):
        raise ProcessingError("INVALID_DOCUMENT_URL")
    if not segments[-1].lower().endswith(".pdf"):
        raise ProcessingError("INVALID_DOCUMENT_URL")
    return Path(decoded_path)


def relative_pdf_parts(url):
    """Return the path segments of a relative path such as pdfs/quote.pdf."""
    if not isinstance(url, str) or not url:
        raise ProcessingError("INVALID_DOCUMENT_URL")
    if (
        url.startswith("/")
        or "\\" in url
        or "\x00" in url
        or "?" in url
        or "#" in url
    ):
        raise ProcessingError("INVALID_DOCUMENT_URL")
    parts = tuple(url.split("/"))
    if any(part in ("", ".", "..") for part in parts):
        raise ProcessingError("INVALID_DOCUMENT_URL")
    if not parts[-1].lower().endswith(".pdf"):
        raise ProcessingError("INVALID_DOCUMENT_URL")
    return parts


def document_file_name_from_url(url):
    scheme = _url_scheme(url)
    if scheme == "file":
        return local_file_path_from_url(url).name
    if scheme == "":
        return relative_pdf_parts(url)[-1]
    return fixture_name_from_url(url)


def _read_regular_pdf_file(path):
    if path.is_symlink():
        raise ProcessingError("INVALID_DOCUMENT_URL")
    try:
        resolved_path = path.resolve(strict=True)
        file_stat = resolved_path.stat()
    except FileNotFoundError:
        raise ProcessingError("DOCUMENT_NOT_FOUND")
    except (OSError, RuntimeError, ValueError):
        raise ProcessingError("FILE_UNREADABLE")
    if not stat.S_ISREG(file_stat.st_mode):
        raise ProcessingError("FILE_UNREADABLE")
    try:
        return resolved_path.read_bytes()
    except FileNotFoundError:
        raise ProcessingError("DOCUMENT_NOT_FOUND")
    except (OSError, ValueError):
        raise ProcessingError("FILE_UNREADABLE")


class LocalDocumentRetriever:
    """Local-runner retriever that reads the PDF named by ``document_url``.

    Supported forms: ``mock://fixtures/<name>.pdf`` (file in the base
    directory), a relative path such as ``pdfs/<name>.pdf`` (confined to the
    base directory), and ``file:///absolute/path/<name>.pdf``. Symlinks are
    rejected and HTTP/HTTPS is never fetched. This class is for local
    development only; the Lambda handler does not use it by default.
    """

    def __init__(self, base_directory):
        self._directory_retriever = PdfDirectoryRetriever(base_directory)
        self.directory = self._directory_retriever.directory

    def retrieve(self, url):
        scheme = _url_scheme(url)
        if scheme == "mock":
            return self._directory_retriever.retrieve(url)
        if scheme == "file":
            return _read_regular_pdf_file(local_file_path_from_url(url))
        if scheme == "":
            return self._retrieve_relative(url)
        raise ProcessingError("INVALID_DOCUMENT_URL")

    def _retrieve_relative(self, url):
        parts = relative_pdf_parts(url)
        current = self.directory
        for part in parts[:-1]:
            current = current / part
            if current.is_symlink():
                raise ProcessingError("INVALID_DOCUMENT_URL")
        path = current / parts[-1]
        if path.is_symlink():
            raise ProcessingError("INVALID_DOCUMENT_URL")
        try:
            resolved_path = path.resolve(strict=True)
        except FileNotFoundError:
            raise ProcessingError("DOCUMENT_NOT_FOUND")
        except (OSError, RuntimeError, ValueError):
            raise ProcessingError("FILE_UNREADABLE")
        if self.directory not in resolved_path.parents:
            raise ProcessingError("INVALID_DOCUMENT_URL")
        return _read_regular_pdf_file(resolved_path)
