import os
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from threading import Lock

_pdfium = Lock()
LIMIT = 500000


@contextmanager
def output_path(path, exclusive=False):
    """Commit only complete exports. Keep an existing destination on failure."""
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=path.suffix, delete=False) as f:
        temp = Path(f.name)
    try:
        yield temp
        if not temp.stat().st_size:
            raise OSError("No document was produced.")
        if exclusive:
            if os.name == "nt":
                temp.rename(path)
            else:
                os.link(temp, path)
        else:
            os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def pdf_sections(path, cancel, emit):
    import pypdfium2 as pdf
    try:
        with _pdfium:
            doc = pdf.PdfDocument(path)
        try:
            with _pdfium:
                count = len(doc)
            for index in range(count):
                if cancel.is_set():
                    return
                emit(f"Reading page {index+1} of {count}")
                with _pdfium:
                    page = doc[index]
                    try:
                        reader = page.get_textpage()
                        try:
                            text = reader.get_text_bounded().strip()
                        finally:
                            reader.close()
                        if not text:
                            scale = min(3, 3200 / max(page.get_size()))
                            bitmap = page.render(scale=scale)
                            try:
                                image = bitmap.to_pil().copy()
                            finally:
                                bitmap.close()
                    finally:
                        page.close()
                if not cancel.is_set():
                    yield text or ocr(image)
        finally:
            with _pdfium:
                doc.close()
    except pdf.PdfiumError as error:
        raise ValueError("PDF could not be read. Check for damage or password protection.") from error


def ocr(image):
    from io import BytesIO
    import subprocess
    binary = Path(os.getenv("ProgramFiles", "C:/Program Files")) / "Tesseract-OCR/tesseract.exe"
    command = str(binary) if binary.exists() else shutil.which("tesseract")
    if not command:
        raise ValueError("Install Tesseract OCR and add it to PATH.")
    try:
        import pytesseract as engine
    except ImportError:
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        result = subprocess.run([command, "stdin", "stdout"], input=buffer.getvalue(),
                                capture_output=True, timeout=40, check=True,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return result.stdout.decode("utf-8", errors="replace")
    engine.pytesseract.tesseract_cmd = command
    return engine.image_to_string(image, timeout=40)


def sections(path, cancel, emit):
    ext = path.suffix.lower()
    if ext in (".txt", ".md"):
        with path.open(encoding="utf-8-sig", errors="replace") as stream:
            yield stream.read(LIMIT + 1)
    elif ext == ".docx":
        from docx import Document
        doc = Document(path)
        for paragraph in doc.paragraphs:
            yield paragraph.text
        for table in doc.tables:
            for row in table.rows:
                yield " | ".join(cell.text for cell in row.cells)
    elif ext == ".pdf":
        yield from pdf_sections(path, cancel, emit)
    elif ext in (".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"):
        from PIL import Image
        with Image.open(path) as image:
            yield ocr(image)
    else:
        raise ValueError("Unsupported file type")


def read(path, cancel, emit, limit=LIMIT):
    result = []
    size = 0
    for part in sections(Path(path), cancel, emit):
        if cancel.is_set():
            return ""
        result.append(part[:limit-size])
        size += len(part) + 1
        if size > limit:
            result.append("[Preview limit reached]")
            break
    return "\n".join(result).strip()


def combine(paths, target, cancel, span=None):
    import pypdfium2 as pdf
    if not paths:
        raise ValueError("Select a PDF first.")
    try:
        with _pdfium, pdf.PdfDocument.new() as writer:
            for path in paths:
                if Path(path).resolve() == Path(target).resolve():
                    raise ValueError("Choose a different output file.")
                with pdf.PdfDocument(path) as source:
                    start, end = span or (1, len(source))
                    if not 1 <= start <= end <= len(source):
                        raise ValueError("Invalid page range")
                    for pos in range(start-1, end, 16):
                        if cancel.is_set():
                            return
                        writer.import_pages(source, list(range(pos, min(end,pos+16))))
            with output_path(target) as temp:
                writer.save(temp)
                if cancel.is_set():
                    raise InterruptedError("PDF save cancelled.")
    except pdf.PdfiumError as error:
        raise ValueError("PDF import failed. Check password protection and page data.") from error


def export(path, text, *, exclusive=False):
    with output_path(path, exclusive) as temp:
        _write(temp,text)


def _write(path, text):
    if path.suffix.lower() == ".docx":
        from docx import Document
        doc = Document()
        doc.add_paragraph(text)
        doc.save(path)
    elif path.suffix.lower() == ".xlsx":
        from .sheet import write_sheet
        write_sheet(path, text)
    elif path.suffix.lower() == ".pdf":
        from PySide6.QtGui import QPdfWriter, QTextDocument, QFont, QGuiApplication
        if QGuiApplication.instance() is None:
            raise RuntimeError("Start the desktop application before exporting PDF.")
        # Offscreen Qt on Windows can have an empty system font database.
        # Without a resolved font Qt prints outlines or a blank page.
        from PySide6.QtGui import QFontDatabase, QFontInfo
        font = QFont("Segoe UI", 11)
        if not QFontInfo(font).family():
            fonts = Path(os.environ.get("SystemRoot", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "arial.ttf"):
                index = QFontDatabase.addApplicationFont(str(fonts / name))
                if index >= 0:
                    font = QFont(QFontDatabase.applicationFontFamilies(index)[0], 11)
                    break
            else:
                raise RuntimeError("No usable PDF font. Check Windows font access.")
        writer = QPdfWriter(str(path))
        writer.setResolution(144)
        doc = QTextDocument()
        doc.setDefaultFont(font)
        doc.setPlainText(text)
        doc.print_(writer)
        del writer
    else:
        path.write_text(text, encoding="utf-8")
