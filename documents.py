"""Convert bounded in-memory documents into labeled text segments."""

from io import BytesIO
import re
import subprocess
from xml.etree import ElementTree as ET
from zipfile import ZipFile

FORMATS = {".md", ".txt", ".rst", ".csv", ".docx", ".xlsx", ".pdf"}
MAX_XML = 24 * 1024 * 1024
PDF_TOOL = "/opt/homebrew/bin/pdftotext"


def xml(book, path):
    data = book.read(path)
    # Only accept UTF-8 OOXML without custom entity declarations.
    if b"\0" in data or b"<!" in data:
        raise ValueError("Unsupported XML declaration.")
    return ET.fromstring(data.decode("utf-8-sig"))


def text_nodes(node):
    return "".join(item.text or "" for item in node.iterfind(".//{*}t"))


def spreadsheet(book):
    strings = []
    if "xl/sharedStrings.xml" in book.namelist():
        strings = [
            text_nodes(n) for n in xml(book, "xl/sharedStrings.xml").findall("{*}si")
        ]
    rels = {
        n.get("Id"): n.get("Target", "")
        for n in xml(book, "xl/_rels/workbook.xml.rels")
        if n.get("TargetMode") != "External"
    }
    for sheet in xml(book, "xl/workbook.xml").iterfind(".//{*}sheet"):
        if sheet.get("state", "visible") != "visible":
            continue
        rid = next((v for k, v in sheet.attrib.items() if k.endswith("}id")), None)
        target = rels.get(rid, "").removeprefix("/xl/")
        if not re.fullmatch(r"worksheets/[-\w.]+\.xml", target):
            continue
        label = sheet.get("name", "Sheet")
        for i, row in enumerate(xml(book, "xl/" + target).iterfind(".//{*}row"), 1):
            if row.get("hidden") in ("1", "true"):
                continue
            values = []
            for cell in row.findall("{*}c"):
                value = cell.findtext("{*}v") or ""
                kind = cell.get("t")
                if kind == "s":
                    index = int(value)
                    if not 0 <= index < len(strings):
                        raise ValueError("Invalid shared string.")
                    value = strings[index]
                elif kind == "inlineStr":
                    value = text_nodes(cell)
                if value:
                    values.append(f"{cell.get('r', '?')}={value}")
            if values:
                yield f"{label} row {row.get('r', i)}", " | ".join(values)


def segments(ext, data):
    if ext == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise ValueError("Invalid PDF header.")
        # Poppler gets bytes over stdin. No model-selected paths or options.
        with subprocess.Popen(
            [PDF_TOOL, "-enc", "UTF-8", "-", "-"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as proc:
            try:
                output, _ = proc.communicate(data, timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate()
                raise ValueError("PDF timed out.") from None
        if proc.returncode or len(output) > MAX_XML or not output.strip():
            raise ValueError("No usable PDF text.")
        for i, page in enumerate(output.decode().split("\f"), 1):
            if page.strip():
                yield f"page {i}", page
    elif ext in (".xlsx", ".docx"):
        with ZipFile(BytesIO(data)) as book:
            parts = book.infolist()
            if len(parts) > 1500 or sum(p.file_size for p in parts) > MAX_XML:
                raise ValueError("Office archive too large.")
            if ext == ".xlsx":
                yield from spreadsheet(book)
            else:
                doc = xml(book, "word/document.xml")
                for i, paragraph in enumerate(doc.iterfind(".//{*}p"), 1):
                    yield f"paragraph {i}", text_nodes(paragraph)
    else:
        if b"\0" in data:
            raise ValueError("Binary file.")
        for i, line in enumerate(data.decode("utf-8-sig").splitlines(), 1):
            yield f"line {i}", line


def chunks(ext, data):
    """Group adjacent segments, retaining the first and last source positions."""
    group, size = [], 0
    for label, text in segments(ext, data):
        text = text.strip()
        for start in range(0, len(text), 700):
            part = text[start : start + 700]
            if group and (size + len(part) > 900 or ext in (".pdf", ".xlsx")):
                yield span(group), "\n".join(t for _, t in group)
                group, size = [], 0
            group.append((label, part))
            size += len(part) + 1
    if group:
        yield span(group), "\n".join(t for _, t in group)


def span(group):
    first, last = group[0][0], group[-1][0]
    return first if first == last else f"{first}–{last}"
