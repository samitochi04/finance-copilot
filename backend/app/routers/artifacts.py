"""Generate and download deliverables (executive report PDF, memo DOCX).

Downloads are authenticated two ways: a normal Authorization header (used by the
app, which fetches the file as a blob) and a short lived signed token in the
query string (so a file can also be opened directly in a browser tab, where
custom headers are impossible). Both resolve to the same ownership check.
"""
import logging
import os

from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Artifact, Project, User
from ..schemas import ArtifactOut
from ..security import create_download_token, decode_download_token
from ..services import generation

logger = logging.getLogger("finance_copilot.artifacts")

router = APIRouter(prefix="/projects/{project_id}/artifacts", tags=["artifacts"])

KIND_EXTENSIONS = {
    "report_pdf": "pdf",
    "memo_docx": "docx",
    "model_xlsx": "xlsx",
    "data_csv": "csv",
}
MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv",
}




class GenerateIn(BaseModel):
    kind: str = "report_pdf"  # report_pdf, memo_docx, model_xlsx, or data_csv
    title: str | None = None
    instruction: str | None = None
    scope: str | None = None  # e.g. "Germany" for a filtered report
    subject: str | None = None  # the user's phrasing, used to name the file


class PackIn(BaseModel):
    kinds: list[str] | None = None  # defaults to all four formats
    title: str | None = None
    instruction: str | None = None
    scope: str | None = None
    subject: str | None = None


def _owned(db: Session, project_id: str, user_id: str) -> Project:
    project = db.get(Project, project_id)
    if not project or project.user_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    return project


@router.post("", response_model=ArtifactOut)
def generate_artifact(
    project_id: str,
    payload: GenerateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = _owned(db, project_id, user.id)
    try:
        artifacts, _ = generation.generate(
            db, project, [payload.kind],
            instruction=payload.instruction, scope=payload.scope,
            title=payload.title, subject=payload.subject or payload.instruction, post_message=False,
        )
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.exception("Document generation failed")
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, f"Could not build the document: {exc}"
        ) from exc
    return artifacts[0]


@router.post("/pack", response_model=list[ArtifactOut])
def generate_pack(
    project_id: str,
    payload: PackIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Generate several formats from a single analysis, with one summary message."""
    project = _owned(db, project_id, user.id)
    kinds = payload.kinds or ["report_pdf", "memo_docx", "model_xlsx", "data_csv"]
    try:
        artifacts, _ = generation.generate(
            db, project, kinds,
            instruction=payload.instruction, scope=payload.scope,
            title=payload.title, subject=payload.subject or payload.instruction, post_message=False,
        )
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.exception("Pack generation failed")
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, f"Could not build the package: {exc}"
        ) from exc
    return artifacts



@router.get("/{artifact_id}/token")
def create_link_token(
    project_id: str,
    artifact_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Mint a short lived token for opening this file directly in a tab."""
    _owned(db, project_id, user.id)
    artifact = db.get(Artifact, artifact_id)
    if not artifact or artifact.project_id != project_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Artifact not found")
    return {"token": create_download_token(user.id, artifact_id)}


@router.get("/{artifact_id}/download")
def download_artifact(
    project_id: str,
    artifact_id: str,
    token: str | None = None,
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
):
    """Serve the file for a header authenticated call or a signed link token."""
    user_id: str | None = None

    if token:
        payload = decode_download_token(token)
        if not payload or payload.get("artifact") != artifact_id:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired download link")
        user_id = payload.get("sub")
    else:
        # Fall back to the standard bearer flow.
        from ..security import decode_session_token

        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing credentials")
        session = decode_session_token(authorization.split(" ", 1)[1].strip())
        if not session:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired")
        user_id = session.get("sub")

    if not user_id or not db.get(User, user_id):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account not found")

    _owned(db, project_id, user_id)
    artifact = db.get(Artifact, artifact_id)
    if not artifact or artifact.project_id != project_id or not artifact.path:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Artifact not found")
    if not os.path.exists(artifact.path):
        raise HTTPException(status.HTTP_410_GONE, "File no longer available")

    filename = os.path.basename(artifact.path)
    ext = filename.rsplit(".", 1)[-1].lower()
    return FileResponse(
        artifact.path,
        filename=filename,
        media_type=MEDIA_TYPES.get(ext, "application/octet-stream"),
    )
