"""SQLAlchemy ORM models.

Data model overview:
  User            an account, identified by email
  LoginCode       short lived email verification code
  Project         a workspace grouping documents, conversation, and artifacts
  Document        an uploaded financial file plus its extracted text
  Message         a chat turn (user or assistant) inside a project
  AnalysisRun     one agent execution triggered by a user request
  AgentStep       a single visible step in the agent timeline
  Artifact        a generated output (report, memo, model) tied to a run
"""
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from .database import Base


def _uid() -> str:
    return uuid.uuid4().hex


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=_uid)
    email = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    projects = relationship("Project", back_populates="user", cascade="all, delete-orphan")


class LoginCode(Base):
    __tablename__ = "login_codes"

    id = Column(String, primary_key=True, default=_uid)
    email = Column(String, nullable=False, index=True)
    code_hash = Column(String, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    consumed = Column(Boolean, default=False)
    attempts = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


class Project(Base):
    __tablename__ = "projects"

    id = Column(String, primary_key=True, default=_uid)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String, default="Untitled analysis")
    voice_transcript = Column(Text, default="")  # JSON list of {role, text} turns
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="projects")
    documents = relationship("Document", back_populates="project", cascade="all, delete-orphan")
    messages = relationship("Message", back_populates="project", cascade="all, delete-orphan")
    runs = relationship("AnalysisRun", back_populates="project", cascade="all, delete-orphan")
    artifacts = relationship("Artifact", back_populates="project", cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"

    id = Column(String, primary_key=True, default=_uid)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False, index=True)
    filename = Column(String, nullable=False)
    kind = Column(String, nullable=False)  # pdf, xlsx, csv, pptx
    size_bytes = Column(Integer, default=0)
    path = Column(String, nullable=False)
    status = Column(String, default="processing")  # processing, ready, failed
    extracted_text = Column(Text, default="")
    summary = Column(Text, default="")
    insights = Column(Text, default="")  # JSON dashboard feed, computed at upload
    created_at = Column(DateTime, default=datetime.utcnow)

    project = relationship("Project", back_populates="documents")


class Message(Base):
    __tablename__ = "messages"

    id = Column(String, primary_key=True, default=_uid)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False, index=True)
    role = Column(String, nullable=False)  # user, assistant
    content = Column(Text, default="")
    run_id = Column(String, nullable=True)
    # The Codex generated analysis script and its printed output, kept with the
    # message so the code that produced the answer stays visible in the chat
    # history, not only in the live timeline.
    analysis_code = Column(Text, nullable=True)
    analysis_output = Column(Text, nullable=True)
    # JSON encoded chart payload rendered inline with the answer, when the data
    # supports a meaningful series. Null is normal and expected.
    chart = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    project = relationship("Project", back_populates="messages")


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id = Column(String, primary_key=True, default=_uid)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False, index=True)
    request = Column(Text, default="")
    status = Column(String, default="running")  # running, done, failed
    error = Column(Text, nullable=True)
    chart = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    project = relationship("Project", back_populates="runs")
    steps = relationship("AgentStep", back_populates="run", cascade="all, delete-orphan")


class AgentStep(Base):
    __tablename__ = "agent_steps"

    id = Column(String, primary_key=True, default=_uid)
    run_id = Column(String, ForeignKey("analysis_runs.id"), nullable=False, index=True)
    order_index = Column(Integer, default=0)
    label = Column(String, nullable=False)
    detail = Column(Text, default="")
    status = Column(String, default="running")  # running, done, failed
    created_at = Column(DateTime, default=datetime.utcnow)

    run = relationship("AnalysisRun", back_populates="steps")


class Artifact(Base):
    __tablename__ = "artifacts"

    id = Column(String, primary_key=True, default=_uid)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False, index=True)
    run_id = Column(String, nullable=True)
    title = Column(String, nullable=False)
    kind = Column(String, nullable=False)  # report_pdf, memo_docx, summary
    path = Column(String, nullable=True)
    preview = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)

    project = relationship("Project", back_populates="artifacts")
