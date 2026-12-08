"""Local semantic vector index built from live Neo4j nodes using E5 embeddings (passage:/query: prefixes)."""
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


def _index_paths() -> tuple[Path, Path, Path]:
    return (
        settings.VECTOR_INDEX_DIR / "embeddings.npy",
        settings.VECTOR_INDEX_DIR / "documents.json",
        settings.VECTOR_INDEX_DIR / "meta.json",
    )


def _uses_e5_prefixes(model_name: str | None = None) -> bool:
    name = (model_name or settings.EMBEDDING_MODEL or "").lower()
    return "e5" in name


def format_e5_passage(text: str) -> str:
    """Apply official E5 'passage: ' prefix for document embeddings."""
    clean = str(text or "").strip()
    if _uses_e5_prefixes() and not clean.lower().startswith("passage:"):
        return f"passage: {clean}"
    return clean


def format_e5_query(query: str) -> str:
    """Apply official E5 'query: ' prefix for user query embeddings."""
    clean = str(query or "").strip()
    if _uses_e5_prefixes() and not clean.lower().startswith("query:"):
        return f"query: {clean}"
    return clean


def get_embedding_model():
    global _model_instance
    with _model_lock:
        if _model_instance is None:
            from sentence_transformers import SentenceTransformer
            _model_instance = SentenceTransformer(settings.EMBEDDING_MODEL, local_files_only=False)
        return _model_instance


def vector_status() -> dict[str, Any]:
    emb_path, doc_path, meta_path = _index_paths()
    if emb_path.exists() and doc_path.exists():
        try:
            docs = json.loads(doc_path.read_text(encoding="utf-8"))
            meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
            return {
                "ready": True,
                "model": meta.get("model") or settings.EMBEDDING_MODEL,
                "e5_prefixes": bool(meta.get("e5_prefixes", _uses_e5_prefixes())),
                "document_count": len(docs),
                "index_dir": str(settings.VECTOR_INDEX_DIR),
            }
        except Exception:
            pass
    return {
        "ready": False,
        "model": settings.EMBEDDING_MODEL,
        "e5_prefixes": _uses_e5_prefixes(),
        "document_count": 0,
        "index_dir": str(settings.VECTOR_INDEX_DIR),
    }


def _node_to_text(row: dict[str, Any]) -> tuple[str, str]:
    """Build rich searchable passage text synced to the 15-label Deltarune Neo4j schema."""
    labels = row.get("labels") or []
    props = row.get("props") or {}
    relations = row.get("outgoing") or []

    if "Chapter" in labels and props.get("number") is not None:
        name = f"Chapter {props.get('number')}: {props.get('title', '')}".strip(": ")
    elif "OST" in labels and props.get("name"):
        name = str(props["name"])
    else:
        name = str(props.get("name") or props.get("stage_name") or props.get("title") or "")

    if "DarkWorld" in labels and props.get("region") and name == "Cliffs":
        name = f"Cliffs ({props['region']})"

    # Prioritize identity fields (name, real_name, aliases) at the front so E5 matches Gerson/Dess/Gaster/Key B/Pipis accurately
    priority_keys = (
        "name",
        "real_name",
        "aliases",
        "role",
        "species",
        "world",
        "personality",
        "light_world_form",
        "dark_world_status",
        "lore",
        "summary",
        "story_summary",
        "description",
        "exact_location",
        "acquisition_method",
        "stat_bonus",
        "effect",
        "usage_instruction",
        "crafting_recipe",
        "how_to_find_or_unlock",
        "pacifist_defeat_guide",
        "violent_defeat_guide",
        "spare_guide",
        "violent_guide",
        "solution",
        "notes",
        "detailed_steps",
        "navigation_guide",
        "region",
        "chapter",
    )

    seen_keys: set[str] = set()
    prop_parts: list[str] = []
    for k in priority_keys:
        if k in props and props[k] not in (None, "", []):
            v = props[k]
            val_str = ", ".join(str(x) for x in v) if isinstance(v, list) else str(v)
            prop_parts.append(f"{k}: {val_str}")
            seen_keys.add(k)
    for k, v in props.items():
        if k in seen_keys or v in (None, "", []):
            continue
        val_str = ", ".join(str(x) for x in v) if isinstance(v, list) else str(v)
        prop_parts.append(f"{k}: {val_str}")

    clean_rels = [str(r).strip() for r in relations if str(r or "").strip()]
    rel_part = f"Relations: {'; '.join(clean_rels)}" if clean_rels else ""
    header = f"[{':'.join(labels)}] {name}"
    if props.get("real_name") and str(props["real_name"]).lower() not in name.lower():
        header += f" ({props['real_name']})"
    full_text = f"{header}. " + " | ".join(prop_parts)
    if rel_part:
        full_text += f" | {rel_part}"
    return name or ":".join(labels), full_text.strip()


def build_vector_index_from_neo4j() -> dict[str, Any]:
    """Fetch all nodes from Neo4j, compute E5 'passage: ' embeddings, and persist locally."""
    t0 = time.perf_counter()
    rows = fetch_all_nodes_for_indexing()
    if not rows:
        raise ValueError("Tidak ada node yang dikembalikan oleh Neo4j untuk diindeks.")

    docs: list[dict[str, Any]] = []
    passage_texts: list[str] = []
    for row in rows:
        display_name, text = _node_to_text(row)
        trimmed = text[:1500]
        docs.append({
            "id": str(row.get("id")),
            "labels": row.get("labels") or [],
            "display_name": display_name,
            "properties": row.get("props") or {},
            "text": trimmed,
        })
        passage_texts.append(format_e5_passage(trimmed))

    model = get_embedding_model()
    embeddings = model.encode(passage_texts, normalize_embeddings=True, show_progress_bar=False)
    embeddings = np.asarray(embeddings, dtype=np.float32)

    label_counts: dict[str, int] = {}
    for d in docs:
        for lbl in d.get("labels") or []:
            label_counts[lbl] = label_counts.get(lbl, 0) + 1

    emb_path, doc_path, meta_path = _index_paths()
    np.save(emb_path, embeddings)
    doc_path.write_text(json.dumps(docs, ensure_ascii=False), encoding="utf-8")
    meta_path.write_text(
        json.dumps(
            {
                "model": settings.EMBEDDING_MODEL,
                "e5_prefixes": _uses_e5_prefixes(),
                "document_count": len(docs),
                "label_count": len(label_counts),
                "labels": dict(sorted(label_counts.items())),
                "embedding_dim": int(embeddings.shape[1]) if embeddings.ndim == 2 else 0,
                "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
    return {
        "ready": True,
        "model": settings.EMBEDDING_MODEL,
        "e5_prefixes": _uses_e5_prefixes(),
        "document_count": len(docs),
        "duration_ms": elapsed_ms,
    }


def search_vectors(query: str, top_k: int = 12) -> dict[str, Any]:
    """Run cosine similarity search using official E5 'query: ' prefix."""
    emb_path, doc_path, _ = _index_paths()
    if not (emb_path.exists() and doc_path.exists()):
        return {"ready": False, "results": [], "reason": "Vector index E5 belum dibangun dari Neo4j."}

    docs = json.loads(doc_path.read_text(encoding="utf-8"))
    embeddings = np.load(emb_path)
    if len(docs) == 0 or embeddings.shape[0] != len(docs):
        return {"ready": False, "results": [], "reason": "Vector index korup atau kosong."}

    model = get_embedding_model()
    formatted_query = format_e5_query(query)
    q_vec = model.encode([formatted_query], normalize_embeddings=True, show_progress_bar=False)[0]
    q_vec = np.asarray(q_vec, dtype=np.float32)

    if embeddings.shape[1] != q_vec.shape[0]:
        return {
            "ready": False,
            "results": [],
            "reason": f"Dimensi vector index ({embeddings.shape[1]}) tidak cocok dengan model {settings.EMBEDDING_MODEL} ({q_vec.shape[0]}). Jalankan build_vector_index.py.",
        }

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
