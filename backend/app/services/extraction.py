"""Extract text and tabular content from uploaded financial documents.

Supported inputs: PDF, XLSX, CSV, PPTX. Each extractor returns plain text that
downstream AI reasoning can consume. Extraction is intentionally defensive: a
malformed file degrades to an empty string rather than crashing an upload.
"""
import logging
import os

logger = logging.getLogger("finance_copilot.extraction")

KIND_BY_EXT = {
    ".pdf": "pdf",
    ".xlsx": "xlsx",
    ".xlsm": "xlsx",
    ".csv": "csv",
    ".pptx": "pptx",
}

MAX_CHARS = 120_000  # keep extracted text within a sane prompt budget


def detect_kind(filename: str) -> str | None:
    _, ext = os.path.splitext(filename.lower())
    return KIND_BY_EXT.get(ext)


def extract_text(path: str, kind: str) -> str:
    try:
        if kind == "pdf":
            text = _from_pdf(path)
        elif kind == "xlsx":
            text = _from_xlsx(path)
        elif kind == "csv":
            text = _from_csv(path)
        elif kind == "pptx":
            text = _from_pptx(path)
        else:
            text = ""
    except Exception as exc:  # noqa: BLE001
        logger.exception("Extraction failed for %s: %s", path, exc)
        return ""
    return text[:MAX_CHARS]


def _from_pdf(path: str) -> str:
    import pdfplumber

    chunks: list[str] = []
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages):
            chunks.append(f"[Page {i + 1}]")
            chunks.append(page.extract_text() or "")
            for table in page.extract_tables():
                chunks.append(_table_to_text(table))
    return "\n".join(chunks)


def _from_xlsx(path: str) -> str:
    import openpyxl

    from .insights import compute_insights, digest_text

    digest = ""
    try:
        ins = compute_insights(path, "xlsx")
        digest = digest_text(ins, os.path.basename(path)) if ins else ""
    except Exception:  # noqa: BLE001
        digest = ""

    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    chunks: list[str] = []
    if digest:
        chunks.append(digest)
        chunks.append("")
    for sheet in wb.worksheets:
        chunks.append(f"[Sheet: {sheet.title}]")
        for row in sheet.iter_rows(values_only=True):
            cells = [str(c) for c in row if c is not None]
            if cells:
                chunks.append(" | ".join(cells))
    return "\n".join(chunks)


def _from_csv(path: str) -> str:
    import pandas as pd

    from .insights import compute_insights, digest_text

    df = pd.read_csv(path)
    # The complete digest goes FIRST so a full period, region, and segment
    # rollup survives even when the raw rows are truncated for the prompt budget.
    digest = ""
    try:
        ins = compute_insights(path, "csv")
        digest = digest_text(ins, os.path.basename(path))
    except Exception:  # noqa: BLE001
        digest = ""
    # A generous row sample for row level questions; the sandbox still reads the
    # complete file for exact math, so this is context, not the source of truth.
    sample_rows = min(len(df), 1000)
    head = df.head(sample_rows).to_csv(index=False)
    stats = ""
    numeric = df.select_dtypes(include="number")
    if not numeric.empty:
        stats = "\n[Summary statistics]\n" + numeric.describe().to_csv()
    note = (
        f"\n[Note] {len(df)} total rows. The first {sample_rows} are shown below; "
        "the digest above covers every row.\n"
    )
    return f"[CSV: {os.path.basename(path)}]\n{digest}\n{note}{head}{stats}"


def _from_pptx(path: str) -> str:
    from pptx import Presentation

    prs = Presentation(path)
    chunks: list[str] = []
    for i, slide in enumerate(prs.slides):
        chunks.append(f"[Slide {i + 1}]")
        for shape in slide.shapes:
            if shape.has_text_frame:
                chunks.append(shape.text_frame.text)
    return "\n".join(chunks)


def _table_to_text(table) -> str:
    rows = []
    for row in table:
        cells = [str(c) if c is not None else "" for c in row]
        rows.append(" | ".join(cells))
    return "\n".join(rows)
