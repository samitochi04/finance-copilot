"""Project (workspace) CRUD and the project detail bundle."""
import json

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Project, User
from ..schemas import (
    ArtifactOut,
    DocumentOut,
    MessageOut,
    ProjectIn,
    ProjectOut,
)

router = APIRouter(prefix="/projects", tags=["projects"])


def _owned(db: Session, project_id: str, user: User) -> Project:
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    return project


@router.get("", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return (
        db.query(Project)
        .filter(Project.user_id == user.id)
        .order_by(Project.updated_at.desc())
        .all()
    )


@router.post("", response_model=ProjectOut)
def create_project(
    payload: ProjectIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = Project(user_id=user.id, title=payload.title or "Untitled analysis")
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("/{project_id}")
def get_project(
    project_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = _owned(db, project_id, user)
    try:
        transcript = json.loads(project.voice_transcript) if project.voice_transcript else []
    except (TypeError, ValueError):
        transcript = []
    return {
        "project": ProjectOut.model_validate(project),
        "voice_transcript": transcript if isinstance(transcript, list) else [],
        "documents": [DocumentOut.model_validate(d) for d in project.documents],
        "messages": [
            MessageOut.model_validate(m)
            for m in sorted(project.messages, key=lambda x: x.created_at)
        ],
        "artifacts": [
            ArtifactOut.model_validate(a)
            for a in sorted(project.artifacts, key=lambda x: x.created_at, reverse=True)
        ],
    }


@router.delete("/{project_id}")
def delete_project(
    project_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = _owned(db, project_id, user)
    db.delete(project)
    db.commit()
    return {"ok": True}


class TranscriptIn(BaseModel):
    turns: list[dict] = []


@router.put("/{project_id}/voice-transcript")
def save_voice_transcript(
    project_id: str,
    payload: TranscriptIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Persist the voice transcript so it can be read back later or by a colleague."""
    project = _owned(db, project_id, user)
    # Keep only the fields we need and cap length so the record stays small.
    clean = [
        {"role": str(t.get("role", "")), "text": str(t.get("text", ""))[:2000]}
        for t in (payload.turns or [])
        if t.get("text")
    ][-300:]
    project.voice_transcript = json.dumps(clean)
    db.commit()
    return {"ok": True, "turns": len(clean)}


class RenameIn(BaseModel):
    title: str


@router.patch("/{project_id}")
def rename_project(
    project_id: str,
    payload: RenameIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = _owned(db, project_id, user)
    title = (payload.title or "").strip()[:80]
    if title:
        project.title = title
        db.commit()
    return {"ok": True, "title": project.title}
