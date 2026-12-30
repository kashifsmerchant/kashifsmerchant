"""Read local files as bounded, addressable evidence blocks."""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

MAX_BYTES = 16 * 1024 * 1024
MAX_TEXT = 1_000_000
MAX_BLOCKS = 10_000
WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _docx(data):
    try:
        with ZipFile(BytesIO(data)) as zipped:
            members = zipped.infolist()
            if len(members) > 2000 or sum(i.file_size for i in members) > 64 * 1024**2:
                raise ValueError("DOCX archive exceeds the size limit")
            if sum(i.filename == "word/document.xml" for i in members) != 1:
                raise ValueError("DOCX must have one document body")
            with zipped.open("word/document.xml") as stream:
                xml = stream.read(MAX_BYTES + 1)
        if len(xml) > MAX_BYTES or b"\0" in xml:
            raise ValueError("Expected a bounded UTF-8 DOCX body")
        if re.search(rb"<!\s*(?:ENTITY|DOCTYPE)", xml, re.I):
            raise ValueError("DOCX entity declarations are unsupported")
        root = ET.fromstring(xml.decode("utf-8-sig"))
    except (BadZipFile, ET.ParseError, RuntimeError, KeyError) as exc:
        raise ValueError("Unreadable DOCX document") from exc
    body = root.find(WORD + "body")
    if body is None:
        raise ValueError("Missing Word document body")
    if any(n.tag in (WORD+"del", WORD+"ins", WORD+"moveFrom", WORD+"moveTo")
           for n in body.iter()):
        raise ValueError("Resolve tracked changes in Word before reviewing this document")
    for number, paragraph in enumerate(body.iter(WORD + "p"), 1):
        words = []
        for item in paragraph.iter():
            if item.tag == WORD + "t":
                words.append(item.text or "")
            elif item.tag in (WORD + "tab", WORD + "br", WORD + "cr"):
                words.append(" ")
        yield f"Paragraph {number}", "".join(words)


def _pdf(data, warnings):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ValueError('PDF input needs the optional dependency. Install ".[pdf]"') from exc
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise ValueError("Encrypted PDFs are unsupported")
        if len(reader.pages) > 250:
            raise ValueError("PDF is over 250 pages")
        for number, page in enumerate(reader.pages, 1):
            content = page.extract_text() or ""
            if not content.strip():
                warnings.append(f"Page {number} has no text. Check the original or use OCR.")
            for line, text in enumerate(content.splitlines(), 1):
                yield f"Page {number}, line {line}", text
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Unable to extract PDF text") from exc


def ingest(path: str | Path) -> dict:
    """Load a local UTF-8 text, DOCX, or text PDF. Never extract archives to disk."""
    source = Path(path)
    if not source.is_file():
        raise ValueError(f"Expected a regular file at {source}")
    with source.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Input is over 16 MiB")
    warnings = []
    match source.suffix.lower():
        case ".txt" | ".md":
            text = data.decode("utf-8-sig")
            if "\x00" in text:
                raise ValueError("Expected plain UTF-8 text")
            rows = ((f"Line {i}", s) for i, s in enumerate(text.splitlines(), 1))
        case ".docx":
            rows = _docx(data)
            warnings.append("Only the main Word body is included. Check headers, footnotes and attachments.")
        case ".pdf":
            rows = _pdf(data, warnings)
            warnings.append("PDF text order and line breaks can change the meaning. Verify against the original.")
        case _:
            raise ValueError("Use a .txt, .md, .docx or .pdf file")
    blocks, size = [], 0
    for location, raw in rows:
        text = " ".join(raw.split())
        if not text:
            continue
        size += len(text)
        if size > MAX_TEXT or len(blocks) >= MAX_BLOCKS or len(text) > 25_000:
            raise ValueError("Document too large. Split it into sections or shorter paragraphs.")
        blocks.append({"id": f"E{len(blocks)+1:03}", "location": location, "text": text})
    if not blocks:
        raise ValueError("No readable text. Use OCR first for scanned documents.")
    return {"name": source.name, "sha256": sha256(data).hexdigest(),
            "blocks": blocks, "warnings": warnings}
