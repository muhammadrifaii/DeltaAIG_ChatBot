"""FastAPI application for DeltaAIG Web AI Chatbot with Neo4j Knowledge Graph and SSE Pipeline Trace."""
from __future__ import annotations

import json
import sys
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import ROOT_DIR, settings
from database import (
    ChatMessage,
    ChatSession,
    MessageReference,
    SessionLocal,
    get_or_create_user,
    init_db,
    list_bookmarked_messages,
    list_sessions,
    serialize_message,
    serialize_session,
    utcnow,
)
from neo4j_client import (
    CypherValidationError,
    DEFAULT_NEOVIS_OVERVIEW_CYPHER,
    Neo4jConnectionError,
    Neo4jQueryError,
    build_label_filter_cypher,
    build_node_neighborhood_cypher,
    build_nodes_by_ids_cypher,
    build_relationship_filter_cypher,
    build_search_neovis_cypher,
    fetch_node_neighborhood,
    fetch_overview_graph,
    fetch_subgraph_by_keywords,
    inspect_schema,
    run_neovis_cypher,
    test_connection,
)
from rag_pipeline import run_pipeline_sse
from vector_store import build_vector_index_from_neo4j, vector_status


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="DeltaAIG Knowledge Graph Chatbot API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ------------------------------------------------------------------
# Pydantic Schemas
# ------------------------------------------------------------------
class ProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=120)
    preferred_lang: str | None = Field(default=None, pattern="^(id|en)$")
    theme_mode: str | None = Field(default=None, pattern="^(light|dark)$")


class SessionCreate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    language: str = Field(default="id", pattern="^(id|en)$")


class SessionPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    language: str | None = Field(default=None, pattern="^(id|en)$")


class ChatRequest(BaseModel):
    session_id: str | None = None
    question: str = Field(..., min_length=1, max_length=1000)
    language: str = Field(default="id", pattern="^(id|en)$")
    regenerate_message_id: str | None = None


class FeedbackBody(BaseModel):
    feedback: str | None = Field(default=None, pattern="^(like|dislike)$")


class NeovisQueryRequest(BaseModel):
    cypher: str = Field(..., min_length=6, max_length=5000)
    params: dict[str, Any] | None = None
    limit: int = Field(default=120, ge=1, le=400)


class NeovisNodesRequest(BaseModel):
    node_ids: list[str] = Field(default_factory=list, max_length=150)
    limit: int = Field(default=35, ge=1, le=35)
    intent: str | None = Field(default=None, max_length=40)


# ------------------------------------------------------------------
# Health & Neo4j Database Diagnostics
# ------------------------------------------------------------------
@app.get("/api/health")
def health():
    return {
        "ok": True,
        "service": "DeltaAIG Chatbot API",
        "model": settings.GROQ_MODEL,
        "vector": vector_status(),
    }


@app.get("/api/db/status")
def db_status():
    status = test_connection()
    status["vector_local"] = vector_status()
    return status


@app.post("/api/db/test")
def db_test():
    status = test_connection()
    status["vector_local"] = vector_status()
    return status


@app.get("/api/db/schema")
def db_schema(refresh: bool = False):
    try:
        return inspect_schema(refresh=refresh)
    except Neo4jConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/vector/build")
def vector_build():
    try:
        return build_vector_index_from_neo4j()
    except Neo4jConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Gagal membangun vector index: {exc}") from exc


# ------------------------------------------------------------------
# Knowledge Graph Explorer Endpoints (Real Neo4j)
# ------------------------------------------------------------------
@app.get("/api/graph/overview")
def graph_overview(limit: int = Query(default=60, ge=5, le=150)):
    try:
        return fetch_overview_graph(limit=limit)
    except Neo4jConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/graph/search")
def graph_search(q: str = Query(..., min_length=1, max_length=120)):
    try:
        terms = [t.strip().lower() for t in q.split() if len(t.strip()) >= 2] or [q.strip().lower()]
        return fetch_subgraph_by_keywords(terms, limit_nodes=24)
    except Neo4jQueryError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Neo4jConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/graph/node/{node_id:path}")
def graph_node_detail(node_id: str):
    try:
        return fetch_node_neighborhood(node_id, limit=40)
    except Neo4jQueryError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Neo4jConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


# ------------------------------------------------------------------
# Neovis.js (NeoVis.js v2) Secure Backend Proxy Endpoints
# ------------------------------------------------------------------
@app.get("/api/graph/neovis/config")
def neovis_config():
    """Return safe, credential-free Neo4j metadata & default Cypher presets for Neovis.js."""
    status = test_connection()
    return {
        "mode": "backend-proxy",
        "connected": status["connected"],
        "uri": status["uri"],
        "database": status["database"],
        "total_nodes": status["total_nodes"],
        "total_relationships": status["total_relationships"],
        "labels": status["labels"],
        "relationship_types": status["relationship_types"],
        "default_cypher": DEFAULT_NEOVIS_OVERVIEW_CYPHER,
        "error": status["error"],
    }


@app.post("/api/graph/neovis/query")
def neovis_query(body: NeovisQueryRequest):
    """Execute a validated read-only Cypher query and return Neovis.js v2 native records."""
    try:
        return run_neovis_cypher(body.cypher, params=body.params or {}, limit=body.limit)
    except (CypherValidationError, Neo4jQueryError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Neo4jConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/graph/neovis/overview")
def neovis_overview(limit: int = Query(default=65, ge=5, le=250)):
    cypher = (
        "MATCH (a)-[r]->(b)\n"
        "WHERE (a:Hero OR a:Chapter OR a:Route OR a:Boss)\n"
        "  AND (b:Chapter OR b:Hero OR b:Boss OR b:Spell OR b:RouteStage)\n"
        "RETURN a, r, b\n"
        f"LIMIT {limit}"
    )
    try:
        return run_neovis_cypher(cypher, limit=limit)
    except Neo4jConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/graph/neovis/label/{label}")
def neovis_by_label(label: str, limit: int = Query(default=80, ge=5, le=300)):
    try:
        cypher = build_label_filter_cypher(label, limit=limit)
        return run_neovis_cypher(cypher, limit=limit)
    except CypherValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Neo4jConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/graph/neovis/relationship/{rel_type}")
def neovis_by_relationship(rel_type: str, limit: int = Query(default=80, ge=5, le=300)):
    try:
        cypher = build_relationship_filter_cypher(rel_type, limit=limit)
        return run_neovis_cypher(cypher, limit=limit)
    except CypherValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Neo4jConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/graph/neovis/search")
def neovis_search(q: str = Query(..., min_length=1, max_length=120), limit: int = Query(default=100, ge=5, le=300)):
    try:
        terms = [t.strip().lower() for t in q.split() if len(t.strip()) >= 2] or [q.strip().lower()]
        cypher = build_search_neovis_cypher(limit_nodes=24, limit_edges=limit)
        return run_neovis_cypher(cypher, params={"terms": terms}, limit=limit)
    except Neo4jQueryError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Neo4jConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/graph/neovis/node/{node_id:path}")
def neovis_node_neighborhood(node_id: str, limit: int = Query(default=45, ge=5, le=200)):
    try:
        cypher = build_node_neighborhood_cypher(limit=limit)
        return run_neovis_cypher(cypher, params={"node_id": node_id}, limit=limit)
    except Neo4jQueryError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Neo4jConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/graph/neovis/nodes")
def neovis_nodes_by_ids(body: NeovisNodesRequest):
    clean_ids = [str(nid).strip() for nid in body.node_ids if str(nid).strip()]
    if not clean_ids:
        return {
            "records": [],
            "element_id_map": {"nodes": {}, "edges": {}, "by_element_id": {}},
            "stats": {"record_count": 0, "node_count": 0, "edge_count": 0, "labels": [], "relationship_types": []},
            "cypher": "",
            "database": settings.NEO4J_DATABASE,
        }
    try:
        is_bio = body.intent == "character_biography"
        cypher = build_nodes_by_ids_cypher(limit=body.limit, intent=body.intent)
        return run_neovis_cypher(
            cypher,
            params={"node_ids": clean_ids},
            limit=body.limit,
            biography_only=is_bio,
        )
    except Neo4jQueryError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Neo4jConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


# ------------------------------------------------------------------
# Profile & Settings
# ------------------------------------------------------------------
@app.get("/api/profile")
def get_profile(db: Session = Depends(get_db)):
    user = get_or_create_user(db)
    return {
        "id": user.id,
        "display_name": user.display_name,
        "preferred_lang": user.preferred_lang,
        "theme_mode": user.theme_mode,
    }


@app.put("/api/profile")
def update_profile(body: ProfileUpdate, db: Session = Depends(get_db)):
    user = get_or_create_user(db)
    if body.display_name is not None:
        user.display_name = body.display_name.strip() or user.display_name
    if body.preferred_lang is not None:
        user.preferred_lang = body.preferred_lang
    if body.theme_mode is not None:
        user.theme_mode = body.theme_mode
    db.commit()
    db.refresh(user)
    return {
        "id": user.id,
        "display_name": user.display_name,
        "preferred_lang": user.preferred_lang,
        "theme_mode": user.theme_mode,
    }


# ------------------------------------------------------------------
# Chat Sessions & History Management
# ------------------------------------------------------------------
@app.get("/api/sessions")
def api_list_sessions(q: str = "", db: Session = Depends(get_db)):
    return {"sessions": list_sessions(db, search=q)}


@app.post("/api/sessions")
def api_create_session(body: SessionCreate, db: Session = Depends(get_db)):
    get_or_create_user(db)
    title = (body.title or ("Percakapan Baru" if body.language == "id" else "New Chat")).strip()
    sess = ChatSession(id=str(uuid.uuid4()), user_id="default-user", title=title, language=body.language)
    db.add(sess)
    db.commit()
    db.refresh(sess)
    return serialize_session(sess, include_messages=True)


@app.get("/api/sessions/{session_id}")
def api_get_session(session_id: str, db: Session = Depends(get_db)):
    sess = db.get(ChatSession, session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    return serialize_session(sess, include_messages=True)


@app.patch("/api/sessions/{session_id}")
def api_patch_session(session_id: str, body: SessionPatch, db: Session = Depends(get_db)):
    sess = db.get(ChatSession, session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    if body.title is not None:
        sess.title = body.title.strip()[:200]
    if body.language is not None:
        sess.language = body.language
    sess.updated_at = utcnow()
    db.commit()
    db.refresh(sess)
    return serialize_session(sess)


@app.delete("/api/sessions/{session_id}")
def api_delete_session(session_id: str, db: Session = Depends(get_db)):
    sess = db.get(ChatSession, session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    db.delete(sess)
    db.commit()
    return {"deleted": True, "id": session_id}


@app.delete("/api/sessions")
def api_delete_all_sessions(db: Session = Depends(get_db)):
    db.execute(delete(ChatSession))
    db.commit()
    return {"deleted_all": True}


# ------------------------------------------------------------------
# Bookmarks & Feedback
# ------------------------------------------------------------------
@app.get("/api/bookmarks")
def api_bookmarks(db: Session = Depends(get_db)):
    return {"bookmarks": list_bookmarked_messages(db)}


@app.post("/api/messages/{message_id}/bookmark")
def api_toggle_bookmark(message_id: str, db: Session = Depends(get_db)):
    msg = db.get(ChatMessage, message_id)
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")
    msg.is_bookmarked = not msg.is_bookmarked
    db.commit()
    return {"id": msg.id, "is_bookmarked": msg.is_bookmarked}


@app.post("/api/messages/{message_id}/feedback")
def api_set_feedback(message_id: str, body: FeedbackBody, db: Session = Depends(get_db)):
    msg = db.get(ChatMessage, message_id)
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")
    msg.feedback = body.feedback
    db.commit()
    return {"id": msg.id, "feedback": msg.feedback}


# ------------------------------------------------------------------
# SSE Streaming Chat Endpoint
# ------------------------------------------------------------------
@app.post("/api/chat/stream")
def chat_stream(req: ChatRequest, db: Session = Depends(get_db)):
    get_or_create_user(db)
    question = req.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Pertanyaan tidak boleh kosong.")

    # Create or load session
    if req.session_id:
        sess = db.get(ChatSession, req.session_id)
        if not sess:
            sess = ChatSession(id=req.session_id, user_id="default-user", title=question[:60], language=req.language)
            db.add(sess)
            db.commit()
    else:
        sess = ChatSession(id=str(uuid.uuid4()), user_id="default-user", title=question[:60], language=req.language)
        db.add(sess)
        db.commit()

    # If regenerating an existing assistant message, remove the old assistant message instead of duplicating user prompt
    if req.regenerate_message_id:
        old_msg = db.get(ChatMessage, req.regenerate_message_id)
        if old_msg and old_msg.session_id == sess.id and old_msg.role == "assistant":
            db.delete(old_msg)
            db.commit()
    else:
        # Auto-title if session still has default title
        if sess.title in ("New Chat", "Percakapan Baru") and len(sess.messages) == 0:
            sess.title = question[:64] + ("..." if len(question) > 64 else "")
        user_msg = ChatMessage(
            id=str(uuid.uuid4()),
            session_id=sess.id,
            role="user",
            content=question,
        )
        db.add(user_msg)
        sess.language = req.language
        sess.updated_at = utcnow()
        db.commit()

    # Pass prior conversation turns (excluding the just-added current user question) with referenced entities
    prior_messages = sess.messages[:-1] if (not req.regenerate_message_id and sess.messages) else sess.messages
    history_ctx = [
        {
            "role": m.role,
            "content": m.content,
            "rewritten_query": m.rewritten_query,
            "entities": [ref.source_name for ref in (m.references or []) if ref.source_name],
        }
        for m in prior_messages[-6:]
    ]
    session_id = sess.id
    session_title = sess.title

    def event_generator():
        yield (
            f"event: session\ndata: {json.dumps({'session_id': session_id, 'title': session_title, 'language': req.language})}\n\n"
        )
        final_data: dict[str, Any] | None = None
        for sse_chunk, payload in run_pipeline_sse(question=question, lang=req.language, history=history_ctx):
            if payload is not None:
                final_data = payload
                # Persist assistant message before emitting final payload with real message_id
                with SessionLocal() as save_db:
                    ai_msg = ChatMessage(
                        id=str(uuid.uuid4()),
                        session_id=session_id,
                        role="assistant",
                        content=final_data["answer"],
                        rewritten_query=final_data.get("rewritten_query"),
                        cypher_query=final_data.get("cypher_query"),
                        pipeline_trace_json=json.dumps(final_data.get("pipeline_trace") or [], ensure_ascii=False),
                        graph_snapshot_json=json.dumps(final_data.get("graph") or {"nodes": [], "edges": []}, ensure_ascii=False),
                        follow_ups_json=json.dumps(final_data.get("follow_ups") or [], ensure_ascii=False),
                    )
                    save_db.add(ai_msg)
                    save_db.flush()
                    for ref in final_data.get("references") or []:
                        save_db.add(
                            MessageReference(
                                id=str(uuid.uuid4()),
                                message_id=ai_msg.id,
                                node_id=str(ref.get("node_id") or ""),
                                node_label=str(ref.get("node_label") or ""),
                                source_name=str(ref.get("source_name") or ""),
                                relation_to_question=str(ref.get("relation_to_question") or ""),
                                relevant_info=str(ref.get("relevant_info") or ""),
                                score=ref.get("score"),
                            )
                        )
                    target_sess = save_db.get(ChatSession, session_id)
                    if target_sess:
                        target_sess.updated_at = utcnow()
                    save_db.commit()
                    save_db.refresh(ai_msg)
                    final_data["message"] = serialize_message(ai_msg)
                yield f"event: final\ndata: {json.dumps(final_data, ensure_ascii=False, default=str)}\n\n"
            else:
                yield sse_chunk

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# Serve built frontend if available (production convenience)
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        target = FRONTEND_DIST / full_path
        if target.is_file():
            return FileResponse(target)
        return FileResponse(FRONTEND_DIST / "index.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=settings.BACKEND_HOST, port=settings.BACKEND_PORT, reload=False)
