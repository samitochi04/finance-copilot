"""Upload and manage financial documents inside a project."""
import os
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Document, Project, User
from ..schemas import DocumentOut
from ..services.ai import ai_service
from ..services.extraction import detect_kind, extract_text

router = APIRouter(prefix="/projects/{project_id}/documents", tags=["documents"])


def _owned(db: Session, project_id: str, user: User) -> Project:
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    return project


@router.post("", response_model=DocumentOut)
async def upload_document(
    project_id: str,
    file: UploadFile,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _owned(db, project_id, user)

    kind = detect_kind(file.filename or "")
    if not kind:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "Supported types: PDF, XLSX, CSV, PPTX",
        )

    data = await file.read()
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The file is empty")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"File is larger than the {settings.max_upload_mb} MB limit",
        )

    # Never trust the client supplied name on disk: strip any directory
    # component so a crafted filename cannot escape the upload directory.
    original = os.path.basename(file.filename or "upload")
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", original)[:120] or "upload"

    os.makedirs(settings.upload_dir, exist_ok=True)
    stored = os.path.join(settings.upload_dir, f"{uuid.uuid4().hex}_{safe_name}")
    with open(stored, "wb") as f:
        f.write(data)

    doc = Document(
        project_id=project_id,
        filename=original,
        kind=kind,
        size_bytes=len(data),
        path=stored,
        status="processing",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    text = extract_text(stored, kind)
    doc.extracted_text = text
    if text:
        doc.summary = ai_service.summarize_document(text, original)
        doc.status = "ready"
    else:
        doc.summary = "No readable text found. A scanned file may need OCR."
        doc.status = "failed"

    # Precompute the dashboard feed so the Insights panel opens instantly. This
    # runs here rather than in the request critical path of the chat, so it does
    # not slow the conversation or document generation later.
    try:
        import json as _json

        from ..services.insights import compute_insights

        ins = compute_insights(stored, kind)
        doc.insights = _json.dumps(ins) if ins else ""
    except Exception:  # noqa: BLE001
        doc.insights = ""

    db.commit()
    db.refresh(doc)

    # Give the conversation a meaningful name from the file if it is still the
    # default, so the sidebar does not read "Untitled analysis" after an upload.
    project = db.get(Project, project_id)
    if project and project.title == "Untitled analysis":
        from ..services.generation import smart_project_name

        name = smart_project_name(project)
        if name:
            project.title = name
            db.commit()
    return doc


@router.get("/{document_id}/insights")
def document_insights(
    project_id: str,
    document_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Return the precomputed dashboard feed for a document, if tabular."""
    import json as _json

    _owned(db, project_id, user)
    doc = db.get(Document, document_id)
    if not doc or doc.project_id != project_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    raw = getattr(doc, "insights", "") or ""
    if not raw:
        # Compute on demand if it was not stored (older uploads).
        try:
            from ..services.insights import compute_insights

            ins = compute_insights(doc.path, doc.kind)
            if ins:
                doc.insights = _json.dumps(ins)
                db.commit()
                return {"available": True, "insights": ins}
        except Exception:  # noqa: BLE001
            pass
        return {"available": False, "insights": None}
    try:
        return {"available": True, "insights": _json.loads(raw)}
    except (TypeError, ValueError):
        return {"available": False, "insights": None}


@router.get("", response_model=list[DocumentOut])
def list_documents(
    project_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _owned(db, project_id, user)
    return db.query(Document).filter(Document.project_id == project_id).all()


@router.delete("/{document_id}")
def delete_document(
    project_id: str,
    document_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _owned(db, project_id, user)
    doc = db.get(Document, document_id)
    if not doc or doc.project_id != project_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    if doc.path and os.path.exists(doc.path):
        os.remove(doc.path)
    db.delete(doc)
    db.commit()
    return {"ok": True}
