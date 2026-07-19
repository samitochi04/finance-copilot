"""Shared deliverable generation: analyze once, render many formats.

Both the Deliverables buttons and the in chat or by voice requests funnel
through here, so behavior is consistent and the expensive analysis (drafting the
report body, extracting statement tables, choosing a chart) happens exactly
once even when four files are produced. That is the speed win: a full pack is
one analysis and four cheap renders, not four analyses.

A request can be scoped ("a sales report just for Germany"). The scope filters
the data to matching rows and computes an exact subset digest, so the filtered
report carries real numbers rather than a guess.
"""
from __future__ import annotations

import json
import logging
import os

from sqlalchemy.orm import Session

from ..config import settings
from ..models import AnalysisRun, Artifact, Document, Message, Project
from .ai import ai_service
from .documents import generate_csv, generate_docx, generate_pdf, generate_xlsx
from .extraction import detect_kind
from .insights import scoped_digest

logger = logging.getLogger("finance_copilot.generation")

KIND_EXTENSIONS = {
    "report_pdf": "pdf",
    "memo_docx": "docx",
    "model_xlsx": "xlsx",
    "data_csv": "csv",
}
GENERATORS = {
    "report_pdf": generate_pdf,
    "memo_docx": generate_docx,
    "model_xlsx": generate_xlsx,
    "data_csv": generate_csv,
}
DEFAULT_TITLES = {
    "report_pdf": "Executive Financial Report",
    "memo_docx": "Investment Memo",
    "model_xlsx": "Financial Model",
    "data_csv": "Computed Data Tables",
}
LABELS = {
    "report_pdf": "PDF report",
    "memo_docx": "Word memo",
    "model_xlsx": "Excel model",
    "data_csv": "CSV tables",
}

DEFAULT_INSTRUCTION = (
    "Draft a board ready reporting package in the style of a public company's "
    "quarterly shareholder letter and financial statements. Include these "
    "sections, each as a '#' heading: Executive Summary (a short letter style "
    "opening), Key Metrics, Segment and Regional Detail, Trends and Drivers, "
    "Risks, and Outlook and Recommendation. Present financial breakdowns as "
    "markdown pipe tables so they render as real tables. Ground every figure in "
    "the provided documents and conversation, and never invent numbers."
)


def project_context(project: Project) -> str:
    docs = "\n\n".join(
        f"### {d.filename}\n{d.extracted_text}" for d in project.documents if d.extracted_text
    )
    convo = "\n".join(
        f"{m.role.upper()}: {m.content}"
        for m in sorted(project.messages, key=lambda x: x.created_at)
    )
    return f"DOCUMENTS:\n{docs}\n\nCONVERSATION:\n{convo}"


def generate(
    db: Session,
    project: Project,
    kinds: list[str],
    *,
    instruction: str | None = None,
    scope: str | None = None,
    title: str | None = None,
    subject: str | None = None,
    post_message: bool = False,
) -> tuple[list[Artifact], str]:
    """Produce one or more deliverables from a single analysis.

    Returns (artifacts, summary_message). A message is only posted to the
    conversation when post_message is True. Button clicks and voice actions do
    not post (they surface a toast and the file itself), so the conversation is
    never spammed; the chat path persists its own single reply instead.
    """
    kinds = [k for k in kinds if k in KIND_EXTENSIONS] or ["report_pdf"]
    context = project_context(project)

    # Scope: filter to matching rows and compute an exact subset digest.
    scope_note = ""
    matched = 0
    if scope:
        for d in project.documents:
            kind = detect_kind(d.filename or "")
            if kind in ("csv", "xlsx") and d.path and os.path.exists(d.path):
                digest, matched = scoped_digest(d.path, kind, scope)
                if digest:
                    context = f"{digest}\n\n{context}"
                    break
        scope_note = (
            f"\n\nFocus this deliverable ONLY on {scope}. Use the scoped analysis at "
            f"the top of the context for the exact figures, and state clearly that the "
            f"report covers {scope}."
        )

    base_instruction = (instruction or DEFAULT_INSTRUCTION) + scope_note
    language = _detect_language(f"{subject or ''} {instruction or ''}")
    if language:
        base_instruction += (
            f"\n\nWrite the ENTIRE document in {language}, including all headings, "
            f"narrative, and table labels. Keep numbers and currency as they are."
        )

    # The expensive parts, computed once for all requested formats.
    body = ai_service.write_report(base_instruction, context, "").strip()
    if not body:
        raise RuntimeError("Could not draft the document body.")
    try:
        tables = ai_service.extract_tables(context, "")
    except Exception:  # noqa: BLE001
        tables = []
    chart = _latest_chart(db, project.id)
    if chart is None:
        try:
            chart = ai_service.extract_chart(context, "")
        except Exception:  # noqa: BLE001
            chart = None

    company = _guess_company(project) or ""
    period = (_guess_period(context) or "") if not scope else (_guess_period(context) or "")
    meta = {
        "company": company,
        "period": (scope.title() if scope else period) or "",
        "subtitle": "Prepared by Finance Copilot",
        "confidential": True,
    }

    os.makedirs(settings.artifact_dir, exist_ok=True)
    artifacts: list[Artifact] = []
    for kind in kinds:
        this_title = title or _smart_title(company, period, scope, subject, kind)
        artifact = Artifact(
            project_id=project.id, title=this_title, kind=kind, preview=body[:600]
        )
        db.add(artifact)
        db.flush()  # assign id for a unique filename
        safe = "".join(c for c in this_title if c.isalnum() or c in " -_").strip().replace(" ", "_")
        safe = safe or "Finance_Copilot_Document"
        filename = f"{safe}_{artifact.id[:8]}.{KIND_EXTENSIONS[kind]}"
        path = os.path.join(settings.artifact_dir, filename)
        GENERATORS[kind](path, this_title, body, chart, tables, meta)
        artifact.path = path
        artifacts.append(artifact)

    summary = _summary_message(artifacts, kinds, scope, matched)
    if post_message:
        db.add(Message(project_id=project.id, role="assistant", content=summary))
    db.commit()
    for a in artifacts:
        db.refresh(a)
    return artifacts, summary


DOCTYPE = {
    "report_pdf": "Report",
    "memo_docx": "Memo",
    "model_xlsx": "Model",
    "data_csv": "Data",
}


def _detect_language(text: str) -> str | None:
    """Detect a requested output language such as 'in German' or 'en français'."""
    low = (text or "").lower()
    langs = {
        "german": "German", "deutsch": "German", "allemand": "German",
        "french": "French", "français": "French", "francais": "French",
        "spanish": "Spanish", "español": "Spanish", "espanol": "Spanish",
        "italian": "Italian", "italiano": "Italian",
        "portuguese": "Portuguese", "português": "Portuguese",
        "dutch": "Dutch", "chinese": "Chinese", "mandarin": "Chinese",
        "japanese": "Japanese", "korean": "Korean", "arabic": "Arabic",
    }
    for key, name in langs.items():
        # Require a language cue nearby so ordinary text is not misread.
        if key in low and (f"in {key}" in low or f"en {key}" in low or f"{key}" == low.strip()
                           or f" {key} " in f" {low} "):
            return name
    return None


def _smart_title(company: str, period: str, scope: str | None, subject: str | None, kind: str) -> str:
    """Build a filename that matches the content, e.g. Nexova Q3 2025 Germany Sales Report."""
    base = DOCTYPE.get(kind, "Report")
    subj = (subject or "").lower()
    qualifier = ""
    for word, label in (
        ("sales", "Sales"), ("revenue", "Revenue"), ("margin", "Margin"),
        ("investment", "Investment"), ("budget", "Budget"), ("forecast", "Forecast"),
        ("financial", "Financial"),
    ):
        if word in subj:
            qualifier = label + " "
            break
    parts = []
    if company:
        parts.append(company)
    if period:
        parts.append(period)
    if scope:
        parts.append(scope.title())
    prefix = " ".join(parts).strip()
    title = f"{prefix} {qualifier}{base}".strip()
    return title or f"Finance Copilot {qualifier}{base}".strip()


def _summary_message(artifacts, kinds, scope, matched) -> str:
    match_bit = f" ({matched} matching rows)" if scope and matched else ""
    if len(artifacts) >= 3:
        name = artifacts[0].title
        return (
            f"Done. I prepared the full package from one analysis, starting with "
            f"\"{name}\"{match_bit}. All formats are in Deliverables."
        )
    titles = ", ".join(f"\"{a.title}\"" for a in artifacts)
    fmts = ", ".join(LABELS.get(k, "document") for k in kinds)
    return f"Done. I prepared {titles}{match_bit} ({fmts}). It is ready in Deliverables."


def detect_generation_request(text: str) -> dict | None:
    """Detect a request to produce a downloadable deliverable file.

    Returns {kinds, scope} or None. Returns None when the user wants the report
    written inline in the conversation instead of as a file (e.g. "in chat",
    "in this conversation", "as markdown here", "write it out", "show me").
    """
    if not text:
        return None
    low = text.lower()

    # Explicit in-chat signals: the user wants the content as a reply, not a
    # file. Return None so the agent writes it as its streaming answer.
    inline_signals = (
        "in chat", "in this conversation", "in the conversation", "in the chat",
        "as markdown", "as text", "as a text", "write it out", "write out",
        "write it here", "show me the report", "show the report",
        "not a pdf", "not pdf", "not a file", "not a document",
        "in your response", "in your reply", "directly", "right here",
        "just write", "just show",
    )
    if any(s in low for s in inline_signals):
        return None

    # "markdown" alone without a delivery format means inline.
    if "markdown" in low and not any(k in low for k in ("pdf", "docx", "word", "excel", "xlsx", "csv")):
        return None

    verbs = ("generate", "create", "produce", "make", "build", "prepare", "export", "draft", "give me")
    nouns = ("report", "memo", "document", "deliverable", "excel", "spreadsheet",
             "workbook", "model", "csv", "pdf", "word doc", "pack", "package")
    if not (any(v in low for v in verbs) and any(n in low for n in nouns)):
        return None

    kinds: list[str] = []
    if "pack" in low or "package" in low or "everything" in low or "all format" in low:
        kinds = ["report_pdf", "memo_docx", "model_xlsx", "data_csv"]
    else:
        if any(k in low for k in ("pdf", "report")):
            kinds.append("report_pdf")
        if any(k in low for k in ("memo", "word")):
            kinds.append("memo_docx")
        if any(k in low for k in ("excel", "xlsx", "spreadsheet", "workbook", "model")):
            kinds.append("model_xlsx")
        if any(k in low for k in ("csv", "raw data", "data table")):
            kinds.append("data_csv")
    if not kinds:
        kinds = ["report_pdf"]

    scope = _detect_scope(text)
    return {"kinds": kinds, "scope": scope}


def detect_inline_report_request(text: str) -> bool:
    """Return True when the user wants a full written report in the chat reply.

    Covers phrasing like "create a markdown report", "write a report here",
    "give me a text report", "summarize as a report", "write a financial report",
    as opposed to asking a question that happens to mention the word 'report'.
    The caller is responsible for passing inline context into the answer prompt.
    """
    if not text:
        return False
    low = text.lower()
    write_verbs = (
        "create", "write", "generate", "make", "produce", "draft",
        "give me", "show me", "write out", "write up",
    )
    report_nouns = ("report", "summary", "analysis", "breakdown", "overview", "writeup", "write-up")
    has_verb = any(v in low for v in write_verbs)
    has_noun = any(n in low for n in report_nouns)
    if not (has_verb and has_noun):
        return False
    # Already routed to a file — not inline.
    if detect_generation_request(text) is not None:
        return False
    return True


def _detect_scope(text: str) -> str | None:
    """Pull a "for X" / "just X" / "only X" scope phrase, if any."""
    import re

    for pat in (
        r"\bjust for ([A-Z][\w &-]+)",
        r"\bonly (?:for )?([A-Z][\w &-]+)",
        r"\bfor ([A-Z][\w &-]+?)(?: region| market| only|\.|,|$)",
    ):
        m = re.search(pat, text)
        if m:
            scope = m.group(1).strip().rstrip(".,")
            # Avoid catching sentence starts like "For the board".
            if scope.lower() not in ("the", "me", "us", "this", "that", "a") and len(scope) < 40:
                return scope
    return None


def _latest_chart(db: Session, project_id: str) -> dict | None:
    run = (
        db.query(AnalysisRun)
        .filter(AnalysisRun.project_id == project_id, AnalysisRun.chart.isnot(None))
        .order_by(AnalysisRun.created_at.desc())
        .first()
    )
    if not run or not run.chart:
        return None
    try:
        return json.loads(run.chart)
    except (TypeError, ValueError):
        return None


def smart_project_name(project: Project, fallback: str | None = None) -> str | None:
    """A meaningful conversation title from the documents, else a hint."""
    company = _guess_company(project)
    period = _guess_period(project_context(project)) if project.documents else None
    if company:
        return f"{company} {period}".strip() if period else company
    if fallback:
        clean = fallback.strip().rstrip("?.! ")
        return (clean[:57] + "...") if len(clean) > 60 else clean or None
    return None


def _guess_company(project: Project) -> str | None:
    import re

    for d in project.documents:
        stem = os.path.splitext(d.filename or "")[0]
        stem = re.sub(r"[_-]+", " ", stem).strip()
        stem = re.sub(
            r"\b(q[1-4]|fy|20\d\d|sales|report|financials?|quarterly|annual|statement).*$",
            "", stem, flags=re.IGNORECASE,
        ).strip()
        if len(stem) >= 3:
            return stem.title()
    return None


def _guess_period(context: str) -> str | None:
    import re

    m = re.search(r"\bQ([1-4])[ -]?(20\d\d)\b", context)
    if m:
        return f"Q{m.group(1)} {m.group(2)}"
    m = re.search(r"\b(20\d\d)\b", context)
    return m.group(1) if m else None
