"""Extract plain text from uploaded requirement documents, validating type and size first."""
import html
import io
import re
import zipfile
from pathlib import PurePosixPath

TEXT_EXTENSIONS = {".txt", ".md", ".markdown", ".rst", ".json", ".csv", ".yaml", ".yml"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | {".docx", ".pdf"}
MAX_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_EXTRACTED_CHARS = 50_000
MAX_DOCX_XML_BYTES = 10 * 1024 * 1024
MAX_PDF_PAGES = 200


class DocumentError(ValueError):
    """Raised with a user-facing message when an uploaded document cannot be used."""


def extension_of(filename: str) -> str:
    """Return the lower-case extension of an uploaded file name (path parts are ignored)."""
    return PurePosixPath(filename.replace("\\", "/")).suffix.lower()


def _docx_text(data: bytes) -> str:
    """Read paragraph text from a .docx file without running an XML parser on untrusted input."""
    if not data.startswith(b"PK"):
        raise DocumentError("The file is not a valid .docx document.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            info = archive.getinfo("word/document.xml")
            if info.file_size > MAX_DOCX_XML_BYTES:
                raise DocumentError("The document is too large to process.")
            xml = archive.read("word/document.xml").decode("utf-8", errors="ignore")
    except (zipfile.BadZipFile, KeyError) as error:
        raise DocumentError("The file is not a valid .docx document.") from error
    paragraphs = []
    for block in xml.split("</w:p>"):
        text = "".join(html.unescape(match) for match in re.findall(r"<w:t(?:\s[^>]*)?>([^<]*)</w:t>", block))
        if text.strip():
            paragraphs.append(text.strip())
    return "\n\n".join(paragraphs)


def _pdf_text(data: bytes) -> str:
    """Read text from a PDF using pypdf (a pure-Python parser)."""
    if not data.startswith(b"%PDF"):
        raise DocumentError("The file is not a valid PDF document.")
    try:
        from pypdf import PdfReader
    except ImportError as error:
        raise DocumentError("PDF support is not installed on the server (pip install pypdf).") from error
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise DocumentError("Encrypted PDF files are not supported.")
        pages = [(page.extract_text() or "") for page in reader.pages[:MAX_PDF_PAGES]]
    except DocumentError:
        raise
    except Exception as error:
        raise DocumentError("The PDF could not be read.") from error
    return "\n\n".join(page.strip() for page in pages if page.strip())


def extract_text(filename: str, data: bytes) -> tuple[str, bool]:
    """Return (text, truncated) for an uploaded file, or raise DocumentError with a helpful message."""
    extension = extension_of(filename)
    if extension not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise DocumentError(f"Unsupported file type '{extension or 'unknown'}'. Supported: {allowed}.")
    if not data:
        raise DocumentError("The file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise DocumentError(f"The file is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")

    if extension == ".docx":
        text = _docx_text(data)
    elif extension == ".pdf":
        text = _pdf_text(data)
    else:
        if b"\x00" in data[:4096]:
            raise DocumentError("The file looks like a binary file, not text.")
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise DocumentError("The file is not UTF-8 text.") from error

    text = text.strip()
    if len(text) < 10:
        raise DocumentError("No readable text was found in the document.")
    truncated = len(text) > MAX_EXTRACTED_CHARS
    return text[:MAX_EXTRACTED_CHARS], truncated
