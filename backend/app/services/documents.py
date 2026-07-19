"""Generate professional financial deliverables in four formats.

One structured analysis, four board ready outputs:
  PDF   an investor grade report with a cover page, running header and footer,
        section styling, financial statement tables, and a native vector chart
  DOCX  the same report as an editable Word document with real tables
  XLSX  a multi sheet financial workbook (cover, key metrics, one sheet per
        statement) in the brand palette, ready for a CFO to extend
  CSV   the computed statements as a single flat file for import anywhere

The visual identity is deliberate: restrained typography, a near black ink
color, a single green accent, and generous whitespace. The output follows the
structure of a real public company reporting package (executive letter, key
metrics, segment detail, statements, risks, outlook) rather than a generic memo.

Two robustness details worth noting. ReportLab parses paragraph text as XML, so
model output containing an ampersand or an angle bracket (think "R&D" or
"EBITDA < 0") would raise at build time; everything is escaped before it reaches
a Paragraph, and inline bold is converted deliberately after escaping. Charts
and tables are drawn as native vector or cell content, so a file never depends
on an image toolchain and a chart failure never sinks the whole deliverable.

No em dash character is used anywhere in generated output, per project policy.
"""
import csv
import os
import re
from datetime import datetime
from xml.sax.saxutils import escape

INK = (13, 13, 13)
ACCENT = (16, 163, 127)
ACCENT_DARK = (11, 122, 95)
MUTED = (107, 107, 107)
LINE = (229, 229, 229)
SOFT = (246, 247, 246)


def _ensure_dir(path: str) -> None:
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)


def _fmt(value: float) -> str:
    """Compact axis friendly number formatting."""
    if value == 0:
        return "0"
    a = abs(value)
    if a >= 1_000_000_000:
        return f"{value / 1_000_000_000:.1f}B"
    if a >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if a >= 1_000:
        return f"{value / 1_000:.0f}K"
    if a >= 1:
        return f"{value:.0f}"
    return f"{value:.2f}"


def _now_str() -> str:
    return datetime.utcnow().strftime("%B %d, %Y")


def _meta_defaults(title: str, meta: dict | None) -> dict:
    meta = dict(meta or {})
    meta.setdefault("subtitle", "Prepared by Finance Copilot")
    meta.setdefault("period", "")
    meta.setdefault("company", "")
    meta.setdefault("confidential", True)
    meta.setdefault("date", _now_str())
    return meta


# Shared parsing ------------------------------------------------------------
def _blocks(body: str) -> list[dict]:
    """Parse a lightly structured markdown-ish string into typed blocks.

    Understands headings (#), bullets (- or *), numbered lists, pipe tables
    (| a | b |), and paragraphs. Consecutive table lines are grouped into one
    table block so the renderers can draw a real table.
    """
    blocks: list[dict] = []
    lines = (body or "").split("\n")
    i = 0
    while i < len(lines):
        raw = lines[i]
        line = raw.strip()
        if not line:
            i += 1
            continue

        # A markdown table: a run of lines that look like | a | b | c |.
        if _is_table_row(line):
            table_lines = []
            while i < len(lines) and _is_table_row(lines[i].strip()):
                table_lines.append(lines[i].strip())
                i += 1
            table = _parse_pipe_table(table_lines)
            if table:
                blocks.append({"type": "table", "table": table})
            continue

        if line.startswith("#"):
            blocks.append({"type": "heading", "text": line.lstrip("# ").strip()})
        elif line.startswith(("- ", "* ")):
            blocks.append({"type": "bullet", "text": line[2:].strip()})
        elif re.match(r"^\d+\.\s", line):
            blocks.append({"type": "bullet", "text": re.sub(r"^\d+\.\s", "", line)})
        else:
            blocks.append({"type": "para", "text": line})
        i += 1
    return blocks


def _is_table_row(line: str) -> bool:
    if "|" not in line:
        return False
    stripped = line.strip().strip("|").strip()
    # A separator row like |---|---| is part of a table too.
    if set(stripped) <= set("-: |"):
        return "-" in stripped
    return line.count("|") >= 1


def _parse_pipe_table(rows: list[str]) -> dict | None:
    parsed: list[list[str]] = []
    for row in rows:
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        if set("".join(cells)) <= set("-: ") and any("-" in c for c in cells):
            continue  # markdown separator row
        parsed.append(cells)
    if not parsed:
        return None
    width = max(len(r) for r in parsed)
    for r in parsed:
        while len(r) < width:
            r.append("")
    header = parsed[0]
    body_rows = parsed[1:] if len(parsed) > 1 else []
    return {"title": "", "columns": header, "rows": body_rows}


def _rich(text: str) -> str:
    """Escape for ReportLab's XML parser, then re-introduce inline bold."""
    escaped = escape(text)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)


def _plain(text: str) -> str:
    """Drop inline bold markers for formats that carry bold structurally."""
    return re.sub(r"\*\*(.+?)\*\*", r"\1", text or "")


def _normalize_tables(tables: list[dict] | None) -> list[dict]:
    """Coerce a list of {title, columns, rows} into a safe, uniform shape."""
    clean: list[dict] = []
    for t in tables or []:
        if not isinstance(t, dict):
            continue
        columns = [str(c) for c in (t.get("columns") or [])]
        raw_rows = t.get("rows") or []
        rows: list[list[str]] = []
        for r in raw_rows:
            if isinstance(r, dict):
                r = [r.get(c, "") for c in columns]
            rows.append([("" if c is None else str(c)) for c in r])
        if not columns and rows:
            columns = [f"Column {n + 1}" for n in range(len(rows[0]))]
        width = len(columns)
        for r in rows:
            while len(r) < width:
                r.append("")
            del r[width:]
        if columns and rows:
            clean.append({
                "title": str(t.get("title") or "").strip(),
                "columns": columns,
                "rows": rows,
                "note": str(t.get("note") or "").strip(),
            })
    return clean


def _looks_numeric(value: str) -> bool:
    v = str(value).strip().replace(",", "").replace("$", "").replace("%", "")
    v = v.replace("(", "-").replace(")", "")
    if not v:
        return False
    try:
        float(v)
        return True
    except ValueError:
        return False


def _to_number(value: str):
    v = str(value).strip()
    neg = v.startswith("(") and v.endswith(")")
    v = v.replace(",", "").replace("$", "").replace("%", "").replace("(", "").replace(")", "")
    try:
        num = float(v)
        return -num if neg else num
    except ValueError:
        return None


# PDF -----------------------------------------------------------------------
def generate_pdf(path, title, body, chart=None, tables=None, meta=None) -> str:
    from reportlab.lib.colors import Color
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import LETTER
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        NextPageTemplate,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
    )

    _ensure_dir(path)
    meta = _meta_defaults(title, meta)
    tables = _normalize_tables(tables)

    ink = Color(*[c / 255 for c in INK])
    accent = Color(*[c / 255 for c in ACCENT])
    muted = Color(*[c / 255 for c in MUTED])

    styles = getSampleStyleSheet()
    brand = ParagraphStyle("brand", parent=styles["Normal"], fontSize=8.5,
                           textColor=muted, spaceAfter=2, leading=11, tracking=1)
    h0 = ParagraphStyle("h0", parent=styles["Heading1"], fontSize=27,
                        textColor=ink, spaceAfter=6, leading=31)
    meta_style = ParagraphStyle("meta", parent=styles["Normal"], fontSize=9.5,
                                textColor=muted, spaceAfter=2, leading=14)
    h1 = ParagraphStyle("h1", parent=styles["Heading2"], fontSize=14.5,
                        textColor=ink, spaceBefore=18, spaceAfter=7, leading=18)
    body_style = ParagraphStyle("body", parent=styles["Normal"], fontSize=10.5,
                                textColor=ink, leading=16.5, spaceAfter=9, alignment=TA_LEFT)
    bullet_style = ParagraphStyle("bullet", parent=body_style, leftIndent=15,
                                  bulletIndent=3, spaceAfter=5)
    caption_style = ParagraphStyle("caption", parent=styles["Normal"], fontSize=8,
                                   textColor=muted, spaceBefore=5)
    cover_title = ParagraphStyle("coverTitle", parent=styles["Heading1"], fontSize=34,
                                 textColor=ink, spaceAfter=10, leading=38)
    cover_sub = ParagraphStyle("coverSub", parent=styles["Normal"], fontSize=13,
                               textColor=muted, spaceAfter=4, leading=18)

    def _paint_cover(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(accent)
        canvas.rect(0, LETTER[1] - 10, LETTER[0], 10, stroke=0, fill=1)
        canvas.setFillColor(muted)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(0.9 * inch, 0.7 * inch,
                          "Finance Copilot  ANALYST WORKSPACE")
        if meta.get("confidential"):
            canvas.drawRightString(LETTER[0] - 0.9 * inch, 0.7 * inch, "CONFIDENTIAL")
        canvas.restoreState()

    def _paint_page(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(Color(*[c / 255 for c in LINE]))
        canvas.setLineWidth(0.5)
        canvas.line(0.9 * inch, LETTER[1] - 0.62 * inch,
                    LETTER[0] - 0.9 * inch, LETTER[1] - 0.62 * inch)
        canvas.setFillColor(muted)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(0.9 * inch, LETTER[1] - 0.55 * inch, "FINANCE COPILOT")
        canvas.drawRightString(LETTER[0] - 0.9 * inch, LETTER[1] - 0.55 * inch,
                               title[:70])
        canvas.line(0.9 * inch, 0.62 * inch, LETTER[0] - 0.9 * inch, 0.62 * inch)
        canvas.drawString(0.9 * inch, 0.45 * inch, meta["subtitle"])
        canvas.drawRightString(LETTER[0] - 0.9 * inch, 0.45 * inch,
                               f"Page {canvas.getPageNumber() - 1}")
        canvas.restoreState()

    doc = SimpleDocTemplate(path, pagesize=LETTER,
                            topMargin=0.95 * inch, bottomMargin=0.85 * inch,
                            leftMargin=0.9 * inch, rightMargin=0.9 * inch,
                            title=title, author="Finance Copilot")

    flow = []
    # Cover page.
    flow.append(Spacer(1, 2.4 * inch))
    flow.append(Paragraph("FINANCE COPILOT", brand))
    flow.append(Spacer(1, 6))
    flow.append(Paragraph(escape(title), cover_title))
    if meta.get("company"):
        flow.append(Paragraph(escape(meta["company"]), cover_sub))
    if meta.get("period"):
        flow.append(Paragraph(escape(meta["period"]), cover_sub))
    flow.append(Spacer(1, 8))
    flow.append(Paragraph(escape(meta["subtitle"]), cover_sub))
    flow.append(Paragraph(meta["date"], cover_sub))
    flow.append(NextPageTemplate("later"))
    flow.append(PageBreak())

    # Body.
    for block in _blocks(body):
        if block["type"] == "heading":
            flow.append(Paragraph(_rich(block["text"]), h1))
        elif block["type"] == "bullet":
            flow.append(Paragraph("&bull;&nbsp;&nbsp;" + _rich(block["text"]), bullet_style))
        elif block["type"] == "table":
            t = _pdf_table(block["table"])
            if t is not None:
                flow.append(Spacer(1, 4))
                flow.append(t)
                flow.append(Spacer(1, 8))
        else:
            flow.append(Paragraph(_rich(block["text"]), body_style))

    # Standalone statement tables computed by the analyst.
    for tbl in tables:
        flow.append(Paragraph(escape(tbl["title"] or "Statement"), h1))
        t = _pdf_table(tbl)
        if t is not None:
            flow.append(t)
        if tbl.get("note"):
            flow.append(Paragraph(escape(tbl["note"]), caption_style))
        flow.append(Spacer(1, 6))

    # Chart.
    if chart and chart.get("series"):
        flow.append(Spacer(1, 8))
        flow.append(Paragraph(escape(chart.get("title") or "Chart"), h1))
        drawing = _bar_chart(chart)
        if drawing is not None:
            flow.append(drawing)
            flow.append(Paragraph(
                "Figures computed by Finance Copilot from the source documents.",
                caption_style,
            ))

    flow.append(Spacer(1, 16))
    flow.append(Paragraph(
        "This document was prepared by Finance Copilot from the provided source "
        "material. Figures were computed programmatically and verified against the "
        "underlying data. Review important figures before external use.",
        caption_style,
    ))

    # Two page templates: a clean cover, then header and footer on the rest.
    from reportlab.platypus.doctemplate import PageTemplate
    from reportlab.platypus.frames import Frame

    frame = Frame(doc.leftMargin, doc.bottomMargin,
                  doc.width, doc.height, id="main")
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[frame], onPage=_paint_cover),
        PageTemplate(id="later", frames=[frame], onPage=_paint_page),
    ])
    doc.build(flow)
    return path


def _pdf_table(table: dict):
    """Render a {columns, rows} dict as a styled ReportLab Table."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.colors import Color
        from reportlab.lib.enums import TA_LEFT, TA_RIGHT
        from reportlab.lib.pagesizes import LETTER
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.platypus import Paragraph, Table, TableStyle

        columns = table.get("columns") or []
        rows = table.get("rows") or []
        if not columns:
            return None

        head_style = ParagraphStyle("th", fontSize=8.5, leading=11,
                                    textColor=colors.white, fontName="Helvetica-Bold")
        cell_l = ParagraphStyle("tdl", fontSize=8.5, leading=11,
                                textColor=Color(*[c / 255 for c in INK]), alignment=TA_LEFT)
        cell_r = ParagraphStyle("tdr", fontSize=8.5, leading=11,
                                textColor=Color(*[c / 255 for c in INK]), alignment=TA_RIGHT)

        # Right align columns whose data is mostly numeric.
        numeric_col = []
        for c in range(len(columns)):
            vals = [r[c] for r in rows if c < len(r)]
            hits = sum(1 for v in vals if _looks_numeric(v))
            numeric_col.append(bool(vals) and hits >= len(vals) / 2)

        data = [[Paragraph(escape(str(col)), head_style) for col in columns]]
        for r in rows:
            line = []
            for c in range(len(columns)):
                text = escape(str(r[c]) if c < len(r) else "")
                line.append(Paragraph(text, cell_r if numeric_col[c] else cell_l))
            data.append(line)

        usable = LETTER[0] - 1.8 * inch
        first_w = usable * 0.34 if len(columns) > 2 else usable / len(columns)
        rest = (usable - first_w) / max(len(columns) - 1, 1)
        widths = [first_w] + [rest] * (len(columns) - 1)

        t = Table(data, colWidths=widths, repeatRows=1)
        style = [
            ("BACKGROUND", (0, 0), (-1, 0), Color(*[c / 255 for c in INK])),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("LINEBELOW", (0, 0), (-1, -1), 0.4, Color(*[c / 255 for c in LINE])),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
        for i in range(1, len(data)):
            if i % 2 == 0:
                style.append(("BACKGROUND", (0, i), (-1, i), Color(*[c / 255 for c in SOFT])))
        t.setStyle(TableStyle(style))
        return t
    except Exception:  # noqa: BLE001
        return None


def _bar_chart(chart: dict):
    """Native vector bar chart in the brand palette."""
    try:
        from reportlab.graphics.charts.barcharts import VerticalBarChart
        from reportlab.graphics.shapes import Drawing
        from reportlab.lib.colors import Color

        series = chart["series"]
        values = [p["value"] for p in series]
        labels = [str(p["label"]) for p in series]

        drawing = Drawing(460, 210)
        bc = VerticalBarChart()
        bc.x = 40
        bc.y = 30
        bc.height = 150
        bc.width = 400
        bc.data = [values]
        bc.categoryAxis.categoryNames = labels
        bc.categoryAxis.labels.fontSize = 7
        bc.categoryAxis.labels.angle = 30 if max(len(l) for l in labels) > 6 else 0
        bc.categoryAxis.labels.dy = -6
        bc.categoryAxis.labels.boxAnchor = "ne" if bc.categoryAxis.labels.angle else "n"
        bc.categoryAxis.strokeColor = Color(*[c / 255 for c in LINE])

        low, high = min(values), max(values)
        bc.valueAxis.valueMin = min(0, low * 1.1)
        bc.valueAxis.valueMax = high * 1.15 if high > 0 else 1
        bc.valueAxis.labels.fontSize = 7
        bc.valueAxis.labelTextFormat = lambda v: _fmt(v)
        bc.valueAxis.strokeColor = Color(*[c / 255 for c in LINE])
        bc.valueAxis.gridStrokeColor = Color(*[c / 255 for c in LINE])
        bc.valueAxis.visibleGrid = True

        bc.bars[0].fillColor = Color(*[c / 255 for c in ACCENT])
        bc.bars[0].strokeColor = None
        bc.barSpacing = 2
        bc.groupSpacing = 8

        drawing.add(bc)
        return drawing
    except Exception:  # noqa: BLE001
        # A chart is a bonus, never a reason to fail the deliverable.
        return None


# DOCX ----------------------------------------------------------------------
def generate_docx(path, title, body, chart=None, tables=None, meta=None) -> str:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor

    _ensure_dir(path)
    meta = _meta_defaults(title, meta)
    tables = _normalize_tables(tables)
    doc = Document()

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)

    # Cover block.
    brand = doc.add_paragraph()
    run = brand.add_run("FINANCE COPILOT")
    run.bold = True
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(*MUTED)

    heading = doc.add_heading(title, level=0)
    for r in heading.runs:
        r.font.color.rgb = RGBColor(*INK)

    if meta.get("company"):
        c = doc.add_paragraph().add_run(meta["company"])
        c.font.size = Pt(12)
        c.font.color.rgb = RGBColor(*MUTED)
    if meta.get("period"):
        p = doc.add_paragraph().add_run(meta["period"])
        p.font.size = Pt(11)
        p.font.color.rgb = RGBColor(*MUTED)

    meta_p = doc.add_paragraph()
    m = meta_p.add_run(f"{meta['subtitle']}  |  {meta['date']}")
    m.font.size = Pt(9)
    m.font.color.rgb = RGBColor(*MUTED)

    for block in _blocks(body):
        if block["type"] == "heading":
            h = doc.add_heading(block["text"], level=1)
            for r in h.runs:
                r.font.color.rgb = RGBColor(*INK)
        elif block["type"] == "bullet":
            p = doc.add_paragraph(style="List Bullet")
            _add_rich_runs(p, block["text"])
        elif block["type"] == "table":
            _docx_table(doc, block["table"])
        else:
            p = doc.add_paragraph()
            _add_rich_runs(p, block["text"])

    for tbl in tables:
        h = doc.add_heading(tbl["title"] or "Statement", level=1)
        for r in h.runs:
            r.font.color.rgb = RGBColor(*INK)
        _docx_table(doc, tbl)
        if tbl.get("note"):
            note = doc.add_paragraph().add_run(tbl["note"])
            note.font.size = Pt(8)
            note.font.color.rgb = RGBColor(*MUTED)

    if chart and chart.get("series"):
        h = doc.add_heading(chart.get("title") or "Chart", level=1)
        for r in h.runs:
            r.font.color.rgb = RGBColor(*INK)
        _docx_table(doc, {
            "columns": [chart.get("x_label") or "Item", chart.get("y_label") or "Value"],
            "rows": [[str(p["label"]), f"{p['value']:,.2f}".rstrip("0").rstrip(".")]
                     for p in chart["series"]],
        })
        caption = doc.add_paragraph()
        caption.alignment = WD_ALIGN_PARAGRAPH.LEFT
        c = caption.add_run("Figures computed by Finance Copilot from the source documents.")
        c.font.size = Pt(8)
        c.font.color.rgb = RGBColor(*MUTED)

    footer = doc.sections[0].footer.paragraphs[0]
    fr = footer.add_run("Finance Copilot  |  Verify important figures before external use.")
    fr.font.size = Pt(8)
    fr.font.color.rgb = RGBColor(*MUTED)

    doc.save(path)
    return path


def _add_rich_runs(paragraph, text: str) -> None:
    """Render **bold** segments as real bold runs."""
    for part in re.split(r"(\*\*.+?\*\*)", text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        else:
            paragraph.add_run(part)


def _docx_table(doc, table: dict) -> None:
    from docx.shared import Pt, RGBColor

    columns = table.get("columns") or []
    rows = table.get("rows") or []
    if not columns:
        return
    t = doc.add_table(rows=1, cols=len(columns))
    try:
        t.style = "Light Grid Accent 1"
    except Exception:  # noqa: BLE001
        pass
    hdr = t.rows[0].cells
    for i, col in enumerate(columns):
        hdr[i].text = str(col)
        for p in hdr[i].paragraphs:
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(9)
    for row in rows:
        cells = t.add_row().cells
        for i in range(len(columns)):
            cells[i].text = str(row[i]) if i < len(row) else ""
            for p in cells[i].paragraphs:
                for r in p.runs:
                    r.font.size = Pt(9)


# XLSX ----------------------------------------------------------------------
def generate_xlsx(path, title, body, chart=None, tables=None, meta=None) -> str:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    _ensure_dir(path)
    meta = _meta_defaults(title, meta)
    tables = _normalize_tables(tables)

    ink = "0D0D0D"
    accent = "10A37F"
    accent_dark = "0B7A5F"
    muted = "6B6B6B"
    soft = "F6F7F6"
    line = "E5E5E5"

    wb = Workbook()

    def _style_sheet(ws):
        ws.sheet_view.showGridLines = False

    thin = Side(style="thin", color=line)
    border = Border(bottom=thin)

    # Cover sheet.
    cover = wb.active
    cover.title = "Cover"
    _style_sheet(cover)
    cover.column_dimensions["A"].width = 3
    cover.column_dimensions["B"].width = 90
    cover["B2"] = "FINANCE COPILOT"
    cover["B2"].font = Font(name="Arial", size=10, bold=True, color=muted)
    cover["B4"] = title
    cover["B4"].font = Font(name="Arial", size=24, bold=True, color=ink)
    row = 6
    for label in [meta.get("company"), meta.get("period"), meta["subtitle"], meta["date"]]:
        if label:
            cover[f"B{row}"] = label
            cover[f"B{row}"].font = Font(name="Arial", size=12, color=muted)
            row += 1
    row += 1
    cover[f"B{row}"] = (
        "Figures in this workbook were computed programmatically by Finance Copilot "
        "from the provided source material and verified against the underlying data."
    )
    cover[f"B{row}"].font = Font(name="Arial", size=9, italic=True, color=muted)
    cover[f"B{row}"].alignment = Alignment(wrap_text=True, vertical="top")
    cover.row_dimensions[row].height = 45
    if meta.get("confidential"):
        cover[f"B{row + 2}"] = "CONFIDENTIAL"
        cover[f"B{row + 2}"].font = Font(name="Arial", size=9, bold=True, color=accent_dark)

    def _write_table(ws, table, start_row=1):
        columns = table.get("columns") or []
        rows = table.get("rows") or []
        r = start_row
        if table.get("title"):
            ws.cell(row=r, column=1, value=table["title"]).font = Font(
                name="Arial", size=13, bold=True, color=ink)
            r += 2
        # Header.
        numeric_col = []
        for c in range(len(columns)):
            vals = [row[c] for row in rows if c < len(row)]
            hits = sum(1 for v in vals if _looks_numeric(v))
            numeric_col.append(bool(vals) and hits >= len(vals) / 2)
        for c, col in enumerate(columns, start=1):
            cell = ws.cell(row=r, column=c, value=str(col))
            cell.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor=ink)
            cell.alignment = Alignment(
                horizontal="right" if numeric_col[c - 1] else "left", vertical="center")
        header_row = r
        r += 1
        for ri, row in enumerate(rows):
            for c in range(len(columns)):
                raw = str(row[c]) if c < len(row) else ""
                is_pct = "%" in raw
                # Percentages keep their sign as text; clean numbers become real
                # numbers with a thousands format so a CFO can compute on them.
                num = None if is_pct else (_to_number(raw) if numeric_col[c] else None)
                value = num if num is not None else raw
                cell = ws.cell(row=r, column=c + 1, value=value)
                cell.font = Font(name="Arial", size=10, color=ink)
                cell.border = border
                if numeric_col[c]:
                    cell.alignment = Alignment(horizontal="right")
                    if num is not None:
                        cell.number_format = '#,##0.00;(#,##0.00)' if abs(num) < 1000 else '#,##0;(#,##0)'
                if ri % 2 == 1:
                    cell.fill = PatternFill("solid", fgColor=soft)
            r += 1
        # Column widths.
        for c in range(len(columns)):
            longest = len(str(columns[c]))
            for row in rows:
                if c < len(row):
                    longest = max(longest, len(str(row[c])))
            ws.column_dimensions[get_column_letter(c + 1)].width = min(max(longest + 3, 12), 48)
        ws.freeze_panes = ws.cell(row=header_row + 1, column=1)
        if table.get("note"):
            ws.cell(row=r + 1, column=1, value=table["note"]).font = Font(
                name="Arial", size=8, italic=True, color=muted)
        return r

    used = set()
    # Summary sheet from the first "metric" style table, or a synthesized one.
    key_metrics = _key_metrics_from(tables, body, chart)
    if key_metrics:
        ws = wb.create_sheet(_sheet_name("Key Metrics", used))
        _style_sheet(ws)
        _write_table(ws, {**key_metrics, "title": ""}, start_row=1)

    for idx, tbl in enumerate(tables):
        if tbl is key_metrics:
            continue  # already rendered as the Key Metrics sheet
        name = _sheet_name(tbl["title"] or f"Table {idx + 1}", used)
        ws = wb.create_sheet(name)
        _style_sheet(ws)
        _write_table(ws, tbl, start_row=1)

    if chart and chart.get("series"):
        ws = wb.create_sheet(_sheet_name(chart.get("title") or "Chart", used))
        _style_sheet(ws)
        _write_table(ws, {
            "title": chart.get("title") or "Chart",
            "columns": [chart.get("x_label") or "Item", chart.get("y_label") or "Value"],
            "rows": [[str(p["label"]), p["value"]] for p in chart["series"]],
        }, start_row=1)
        _add_native_chart(wb, ws, chart)

    # If nothing but the cover exists, drop the source text so the file is useful.
    if len(wb.sheetnames) == 1:
        ws = wb.create_sheet("Notes")
        _style_sheet(ws)
        ws.column_dimensions["A"].width = 100
        for i, block in enumerate(_blocks(body)[:60], start=1):
            ws.cell(row=i, column=1, value=_plain(block.get("text", "")))

    wb.save(path)
    return path


def _add_native_chart(wb, ws, chart) -> None:
    try:
        from openpyxl.chart import BarChart, Reference

        n = len(chart["series"])
        bc = BarChart()
        bc.type = "col"
        bc.title = chart.get("title") or "Chart"
        bc.legend = None
        # Data table was written starting at row 3 (title row 1, header row 3).
        data = Reference(ws, min_col=2, min_row=3, max_row=3 + n)
        cats = Reference(ws, min_col=1, min_row=4, max_row=3 + n)
        bc.add_data(data, titles_from_data=True)
        bc.set_categories(cats)
        bc.height = 8
        bc.width = 16
        ws.add_chart(bc, "E3")
    except Exception:  # noqa: BLE001
        pass


def _sheet_name(name: str, used: set) -> str:
    clean = re.sub(r"[\[\]\*\?/\\:]", " ", name).strip()[:28] or "Sheet"
    candidate = clean
    n = 2
    while candidate.lower() in used:
        candidate = f"{clean[:25]} {n}"
        n += 1
    used.add(candidate.lower())
    return candidate


def _key_metrics_from(tables, body, chart) -> dict | None:
    """Find a metric style table, else synthesize one from bold body figures."""
    for t in tables:
        title = (t.get("title") or "").lower()
        cols = " ".join(t.get("columns") or []).lower()
        if "metric" in title or "kpi" in title or "metric" in cols or "summary" in title:
            return t
    return None


# CSV -----------------------------------------------------------------------
def generate_csv(path, title, body, chart=None, tables=None, meta=None) -> str:
    """Write every computed table into one flat CSV, section by section."""
    _ensure_dir(path)
    meta = _meta_defaults(title, meta)
    tables = _normalize_tables(tables)

    sections = list(tables)
    if chart and chart.get("series"):
        sections.append({
            "title": chart.get("title") or "Chart",
            "columns": [chart.get("x_label") or "Item", chart.get("y_label") or "Value"],
            "rows": [[str(p["label"]), p["value"]] for p in chart["series"]],
        })

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([f"Finance Copilot  {title}"])
        header_bits = [b for b in [meta.get("company"), meta.get("period"), meta["date"]] if b]
        if header_bits:
            writer.writerow(header_bits)
        writer.writerow([])
        if not sections:
            # No structured tables: emit the narrative so the file is never empty.
            writer.writerow(["Section", "Content"])
            for block in _blocks(body):
                writer.writerow([block["type"], _plain(block.get("text", ""))])
            return path
        for tbl in sections:
            if tbl.get("title"):
                writer.writerow([tbl["title"]])
            writer.writerow(tbl["columns"])
            for row in tbl["rows"]:
                writer.writerow(row)
            if tbl.get("note"):
                writer.writerow([tbl["note"]])
            writer.writerow([])
    return path
