"""Local semantic vector index built from live Neo4j nodes using sentence-transformers/all-MiniLM-L6-v2."""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np

from config import settings
from neo4j_client import fetch_all_nodes_for_indexing

_model_lock = threading.Lock()
_model_instance = None


def _index_paths() -> tuple[Path, Path]:
    return (
        settings.VECTOR_INDEX_DIR / "embeddings.npy",
        settings.VECTOR_INDEX_DIR / "documents.json",
    )


def get_embedding_model():
    global _model_instance
    with _model_lock:
        if _model_instance is None:
            from sentence_transformers import SentenceTransformer
            _model_instance = SentenceTransformer(settings.EMBEDDING_MODEL, local_files_only=False)
        return _model_instance


def vector_status() -> dict[str, Any]:
    emb_path, doc_path = _index_paths()
    if emb_path.exists() and doc_path.exists():
        try:
            docs = json.loads(doc_path.read_text(encoding="utf-8"))
            return {
                "ready": True,
                "model": settings.EMBEDDING_MODEL,
                "document_count": len(docs),
                "index_dir": str(settings.VECTOR_INDEX_DIR),
            }
        except Exception:
            pass
    return {
        "ready": False,
        "model": settings.EMBEDDING_MODEL,
        "document_count": 0,
        "index_dir": str(settings.VECTOR_INDEX_DIR),
    }


def _node_to_text(row: dict[str, Any]) -> tuple[str, str]:
    labels = row.get("labels") or []
    props = row.get("props") or {}
    outgoing = row.get("outgoing") or []

    name = props.get("name") or props.get("title") or props.get("stage_name") or ""
    if "Chapter" in labels and props.get("number") is not None:
        name = f"Chapter {props.get('number')}: {props.get('title', '')}".strip(": ")
    if "DarkWorld" in labels and props.get("region") and name == "Cliffs":
        name = f"Cliffs ({props['region']})"

    prop_parts = []
    for k, v in props.items():
        if v is None or v == "":
            continue
        val_str = ", ".join(str(x) for x in v) if isinstance(v, list) else str(v)
        prop_parts.append(f"{k}: {val_str}")
    rel_part = f"Relations: {'; '.join(outgoing)}" if outgoing else ""
    full_text = f"[{':'.join(labels)}] {name}. " + " | ".join(prop_parts)
    if rel_part:
        full_text += f" | {rel_part}"
    return name or ":".join(labels), full_text.strip()


def build_vector_index_from_neo4j() -> dict[str, Any]:
    """Fetch all nodes directly from Neo4j Desktop, compute embeddings, and persist locally."""
    t0 = time.perf_counter()
    rows = fetch_all_nodes_for_indexing()
    if not rows:
        raise ValueError("Tidak ada node yang dikembalikan oleh Neo4j untuk diindeks.")

    docs: list[dict[str, Any]] = []
    texts: list[str] = []
    for row in rows:
        display_name, text = _node_to_text(row)
        docs.append({
            "id": str(row.get("id")),
            "labels": row.get("labels") or [],
            "display_name": display_name,
            "properties": row.get("props") or {},
            "text": text[:1500],
        })
        texts.append(text[:1500])

    model = get_embedding_model()
    embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    embeddings = np.asarray(embeddings, dtype=np.float32)

    emb_path, doc_path = _index_paths()
    np.save(emb_path, embeddings)
    doc_path.write_text(json.dumps(docs, ensure_ascii=False), encoding="utf-8")

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
    return {
        "ready": True,
        "model": settings.EMBEDDING_MODEL,
        "document_count": len(docs),
        "duration_ms": elapsed_ms,
    }


def search_vectors(query: str, top_k: int = 10) -> dict[str, Any]:
    """Run cosine similarity search against local embeddings if index is built."""
    emb_path, doc_path = _index_paths()
    if not (emb_path.exists() and doc_path.exists()):
        return {"ready": False, "results": [], "reason": "Vector index belum dibangun dari Neo4j."}

    docs = json.loads(doc_path.read_text(encoding="utf-8"))
    embeddings = np.load(emb_path)
    if len(docs) == 0 or embeddings.shape[0] != len(docs):
        return {"ready": False, "results": [], "reason": "Vector index korup atau kosong."}

    model = get_embedding_model()
    q_vec = model.encode([query], normalize_embeddings=True, show_progress_bar=False)[0]
    q_vec = np.asarray(q_vec, dtype=np.float32)

    # Cosine similarity (embeddings & q_vec are L2-normalized)
    sims = np.dot(embeddings, q_vec)
    k = min(top_k, len(docs))
    top_idx = np.argpartition(-sims, k - 1)[:k]
    top_idx = top_idx[np.argsort(-sims[top_idx])]

    results = []
    for idx in top_idx:
        doc = docs[int(idx)]
        score = float(sims[int(idx)])
        results.append({
            "id": doc["id"],
            "labels": doc["labels"],
            "display_name": doc["display_name"],
            "properties": doc["properties"],
            "snippet": doc["text"][:320],
            "cosine_score": round(score, 4),
        })

    return {"ready": True, "results": results, "reason": None}
