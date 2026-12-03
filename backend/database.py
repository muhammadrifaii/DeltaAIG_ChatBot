"""SQLite relational storage for chat sessions, messages, references, bookmarks, and feedback."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

from config import settings

DATABASE_URL = f"sqlite:///{settings.SQLITE_DB_PATH.as_posix()}"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False}, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class UserProfile(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(120), default="DeltaAIG Explorer")
    preferred_lang: Mapped[str] = mapped_column(String(8), default="id")
    theme_mode: Mapped[str] = mapped_column(String(16), default="dark")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    sessions: Mapped[list["ChatSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class ChatSession(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), default="default-user")
    title: Mapped[str] = mapped_column(String(200), default="New Chat")
    language: Mapped[str] = mapped_column(String(8), default="id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user: Mapped["UserProfile"] = relationship(back_populates="sessions")
    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="ChatMessage.created_at"
    )


class ChatMessage(Base):
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20))  # "user" | "assistant"
    content: Mapped[str] = mapped_column(Text)
    rewritten_query: Mapped[str | None] = mapped_column(Text, nullable=True)
    cypher_query: Mapped[str | None] = mapped_column(Text, nullable=True)
    pipeline_trace_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    graph_snapshot_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    follow_ups_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    feedback: Mapped[str | None] = mapped_column(String(16), nullable=True)  # "like" | "dislike" | None
    is_bookmarked: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    session: Mapped["ChatSession"] = relationship(back_populates="messages")
    references: Mapped[list["MessageReference"]] = relationship(
        back_populates="message", cascade="all, delete-orphan"
    )


class MessageReference(Base):
    __tablename__ = "message_references"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    message_id: Mapped[str] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), index=True)
    node_id: Mapped[str] = mapped_column(String(120))
    node_label: Mapped[str] = mapped_column(String(80))
    source_name: Mapped[str] = mapped_column(String(200))
    relation_to_question: Mapped[str] = mapped_column(String(255))
    relevant_info: Mapped[str] = mapped_column(Text)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)

    message: Mapped["ChatMessage"] = relationship(back_populates="references")


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        user = db.get(UserProfile, "default-user")
        if user is None:
            db.add(UserProfile(id="default-user", display_name="Player / Researcher", preferred_lang="id", theme_mode="light"))
            db.commit()


def _dt_iso(dt: datetime | None) -> str:
    if dt is None:
        return utcnow().isoformat()
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc).isoformat()
    return dt.isoformat()


def serialize_message(msg: ChatMessage) -> dict[str, Any]:
    return {
        "id": msg.id,
        "session_id": msg.session_id,
        "role": msg.role,
        "content": msg.content,
        "rewritten_query": msg.rewritten_query,
        "cypher_query": msg.cypher_query,
        "pipeline_trace": json.loads(msg.pipeline_trace_json) if msg.pipeline_trace_json else None,
        "graph_snapshot": json.loads(msg.graph_snapshot_json) if msg.graph_snapshot_json else None,
        "follow_ups": json.loads(msg.follow_ups_json) if msg.follow_ups_json else [],
        "feedback": msg.feedback,
        "is_bookmarked": bool(msg.is_bookmarked),
        "created_at": _dt_iso(msg.created_at),
        "references": [
            {
                "id": ref.id,
                "node_id": ref.node_id,
                "node_label": ref.node_label,
                "source_name": ref.source_name,
                "relation_to_question": ref.relation_to_question,
                "relevant_info": ref.relevant_info,
                "score": ref.score,
            }
            for ref in msg.references
        ],
    }


def serialize_session(sess: ChatSession, include_messages: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": sess.id,
        "title": sess.title,
        "language": sess.language,
        "created_at": _dt_iso(sess.created_at),
        "updated_at": _dt_iso(sess.updated_at),
        "message_count": len(sess.messages),
    }
    if include_messages:
        data["messages"] = [serialize_message(m) for m in sess.messages]
    return data


def get_or_create_user(db: Session) -> UserProfile:
    user = db.get(UserProfile, "default-user")
    if not user:
        user = UserProfile(id="default-user")
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def list_sessions(db: Session, search: str = "") -> list[dict[str, Any]]:
    stmt = select(ChatSession).order_by(ChatSession.updated_at.desc())
    sessions = db.scalars(stmt).all()
    if search.strip():
        q = search.strip().lower()
        filtered = []
        for s in sessions:
            if q in s.title.lower() or any(q in m.content.lower() for m in s.messages):
                filtered.append(s)
        sessions = filtered
    return [serialize_session(s) for s in sessions]


def list_bookmarked_messages(db: Session) -> list[dict[str, Any]]:
    stmt = select(ChatMessage).where(ChatMessage.is_bookmarked.is_(True)).order_by(ChatMessage.created_at.desc())
    msgs = db.scalars(stmt).all()
    items = []
    for m in msgs:
        d = serialize_message(m)
        d["session_title"] = m.session.title if m.session else "Chat"
        items.append(d)
    return items
