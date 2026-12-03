"""7-stage real-time Hybrid RAG + Neo4j Knowledge Graph pipeline emitting SSE events."""
from __future__ import annotations

import json
import re
import time
from typing import Any, Generator

from groq import Groq

from config import settings
from neo4j_client import (
    CypherValidationError,
    Neo4jConnectionError,
    fetch_subgraph_by_keywords,
    inspect_schema,
    run_read_cypher,
    schema_summary_text,
    validate_read_cypher,
)
from vector_store import search_vectors

RERANK_THRESHOLD = 0.25

STOPWORDS = {
    "apa", "siapa", "dimana", "di", "mana", "kapan", "mengapa", "kenapa", "bagaimana",
    "cara", "untuk", "yang", "dan", "atau", "dari", "ke", "pada", "adalah", "itu", "ini",
    "dalam", "tentang", "berapa", "jumlah", "daftar", "sebutkan", "jelaskan", "tolong",
    "bisa", "ada", "saja", "what", "who", "where", "when", "why", "how", "the", "is",
    "are", "in", "of", "to", "for", "and", "or", "with", "about", "tell", "me", "list",
    "explain", "can", "you", "deltarune", "game", "chapter", "bab", "node", "relasi",
}


def _get_groq() -> Groq:
    if not settings.GROQ_API_KEY or "replace" in settings.GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY belum dikonfigurasi pada file .env.")
    return Groq(api_key=settings.GROQ_API_KEY, timeout=45.0, max_retries=1)


def _llm_json_or_text(system: str, user: str, max_tokens: int = 350) -> str:
    client = _get_groq()
    resp = client.chat.completions.create(
        model=settings.GROQ_MODEL,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        temperature=0.2,
        max_completion_tokens=max_tokens,
        reasoning_effort=settings.GROQ_REASONING_EFFORT,
        stream=False,
    )
    return (resp.choices[0].message.content or "").strip()


def _extract_json_block(text: str) -> dict[str, Any] | None:
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except Exception:
        return None


def _extract_keywords(question: str) -> list[str]:
    tokens = re.findall(r"[A-Za-z0-9_']+", question)
    keywords = []
    for tok in tokens:
        low = tok.lower().strip("'")
        if len(low) >= 2 and low not in STOPWORDS and low not in keywords:
            keywords.append(low)
    # Also detect chapter numbers like "chapter 2" -> "2"
    ch_match = re.findall(r"(?:chapter|ch|bab)\s*(\d+)", question, re.I)
    for ch in ch_match:
        for alias in (f"chapter {ch}", f"ch{ch}"):
            if alias not in keywords:
                keywords.append(alias)
    return keywords[:10]


def _stage_event(event: str, payload: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"


def _summarize_properties(props: dict[str, Any]) -> str:
    priority = [
        "summary", "lore", "story_summary", "description", "defeat_guide",
        "spare_guide", "solution", "combat_guide", "effect", "requirement",
        "outcome", "trigger_condition", "consequence", "reward", "role",
        "boss_type", "category", "region", "tp_cost", "hp", "attack", "defense",
    ]
    parts = []
    for k in priority:
        if k in props and props[k] not in (None, "", []):
            val = props[k]
            s = ", ".join(str(x) for x in val) if isinstance(val, list) else str(val)
            parts.append(f"{k}: {s}")
    if not parts:
        for k, v in list(props.items())[:5]:
            if v not in (None, "", []):
                parts.append(f"{k}: {v}")
    return " | ".join(parts)[:420]


def _generate_cypher_query(question: str, schema: dict[str, Any]) -> str:
    sys_prompt = (
        "You are a Neo4j Cypher generator for the Deltarune Knowledge Graph (Chapters 1-5). "
        "Generate ONE read-only Cypher query (MATCH / OPTIONAL MATCH ... RETURN ... LIMIT 25). "
        "Use ONLY labels, relationship types, and properties present in the schema. "
        "Important schema rules: "
        "1) OST nodes have EITHER `name` (location OST) OR `title` (battle/character theme OST), so use coalesce(o.name, o.title). "
        "2) DarkWorld has two `Cliffs` nodes in different regions (`Card Kingdom` and `Flower Kingdom`), so include `region` when returning DarkWorld/LightWorld. "
        "3) Multi-label nodes exist: `Noelle` is Hero:NPC, and 21 bosses are Boss:NPC. "
        "4) Always use case-insensitive matching (`toLower(...) CONTAINS ...`) for entity names. "
        "5) Return ONLY raw Cypher without markdown fences or explanation."
    )
    user_prompt = f"{schema_summary_text(schema)}\n\nQuestion: {question}"
    raw = _llm_json_or_text(sys_prompt, user_prompt, max_tokens=450)
    raw = re.sub(r"^```(?:cypher)?\s*|\s*```$", "", raw, flags=re.I | re.S).strip()
    return validate_read_cypher(raw)


def run_pipeline_sse(
    question: str,
    lang: str = "id",
    history: list[dict[str, str]] | None = None,
) -> Generator[tuple[str, dict[str, Any] | None], None, None]:
    """
    Yields (sse_formatted_chunk, final_persistence_payload_or_None).
    Emits real timings, real scores, and explicit 'skipped' stages when applicable.
    """
    pipeline_start = time.perf_counter()
    trace_records: list[dict[str, Any]] = []
    lang_code = "en" if lang == "en" else "id"

    def emit_stage_start(stage_id: str, title: str) -> str:
        return _stage_event("stage_start", {"stage_id": stage_id, "title": title})

    def emit_stage_end(stage_id: str, status: str, duration_ms: float, data: dict[str, Any]) -> str:
        rec = {
            "stage_id": stage_id,
            "status": status,
            "duration_ms": round(duration_ms, 1),
            "data": data,
        }
        trace_records.append(rec)
        return _stage_event("stage_end", rec)

    # ------------------------------------------------------------------
    # STAGE 1: Rewriting Your Question
    # ------------------------------------------------------------------
    yield emit_stage_start("rewrite", "Rewriting Your Question"), None
    t0 = time.perf_counter()
    rewritten = question
    try:
        recent_ctx = ""
        if history:
            tail = history[-4:]
            recent_ctx = "\n".join(f"{m['role']}: {m['content'][:160]}" for m in tail)
        rw_sys = (
            "Rewrite the user's question into a clear, standalone search query for the Deltarune "
            "(Chapters 1-5) Knowledge Graph. Resolve pronouns using recent context if provided. "
            "Preserve entity names (Kris, Susie, Ralsei, Noelle, Jevil, Spamton NEO, Weird Route, etc.). "
            "Return ONLY the rewritten question in one concise sentence, in the same language."
        )
        rw_user = (f"Recent context:\n{recent_ctx}\n\n" if recent_ctx else "") + f"Original question: {question}"
        candidate_rw = _llm_json_or_text(rw_sys, rw_user, max_tokens=220)
        if candidate_rw:
            rewritten = candidate_rw.strip().strip('"')
    except Exception as exc:
        rewritten = question
        rw_note = f"Fallback to original query ({type(exc).__name__})"
    else:
        rw_note = None

    d1 = (time.perf_counter() - t0) * 1000
    yield emit_stage_end(
        "rewrite",
        "completed",
        d1,
        {"original": question, "rewritten": rewritten, "note": rw_note},
    ), None

    # ------------------------------------------------------------------
    # STAGE 2: Checking Question Scope
    # ------------------------------------------------------------------
    yield emit_stage_start("scope", "Checking Question Scope"), None
    t0 = time.perf_counter()
    in_scope = True
    scope_reason = ""

    # Explicit Chapter 6 / 7 check per DeltaAIG scope rules
    if re.search(r"\b(?:chapter|ch|bab)\s*(?:6|7|8|9|10)\b", rewritten, re.I):
        in_scope = False
        scope_reason = (
            "Basis pengetahuan Neo4j DeltaAIG hanya mencakup game Deltarune Chapter 1 hingga Chapter 5."
            if lang_code == "id"
            else "The DeltaAIG Neo4j knowledge base only covers Deltarune Chapter 1 through Chapter 5."
        )
    else:
        try:
            sc_sys = (
                "Determine whether the query is IN SCOPE for the DeltaAIG Knowledge Graph "
                "(game Deltarune Chapters 1-5: characters, heroes, NPCs, bosses, enemies, items, spells, "
                "puzzles, Dark World, Light World, OST, lore, routes, or database statistics/nodes/relationships). "
                'Reply strictly in JSON: {"in_scope": true/false, "reason": "short explanation in '
                + ("Indonesian" if lang_code == "id" else "English")
                + '"}'
            )
            sc_raw = _llm_json_or_text(sc_sys, f"Query: {rewritten}", max_tokens=220)
            parsed = _extract_json_block(sc_raw)
            if parsed is not None and isinstance(parsed.get("in_scope"), bool):
                in_scope = parsed["in_scope"]
                scope_reason = str(parsed.get("reason") or "")
            else:
                scope_reason = (
                    "Pertanyaan terdeteksi relevan dengan basis pengetahuan Deltarune / graf DeltaAIG."
                    if lang_code == "id"
                    else "Question is relevant to the Deltarune / DeltaAIG knowledge graph."
                )
        except Exception as exc:
            in_scope = True
            scope_reason = f"Scope fallback accepted ({type(exc).__name__})"

    d2 = (time.perf_counter() - t0) * 1000
    yield emit_stage_end(
        "scope",
        "completed",
        d2,
        {"in_scope": in_scope, "reason": scope_reason},
    ), None

    # If Out of Scope -> skip stages 3, 4, 5 honestly and answer politely
    if not in_scope:
        for sid in ("search", "graph", "rerank"):
            yield emit_stage_start(sid, sid.title()), None
            yield emit_stage_end(
                sid,
                "skipped",
                0.0,
                {"reason": "Skipped because question is out of scope."},
            ), None

        yield emit_stage_start("prepare", "Preparing Your Answer"), None
        t0 = time.perf_counter()
        out_msg = (
            f"Maaf, pertanyaan tersebut berada di luar cakupan basis pengetahuan **DeltaAIG** (*Deltarune* Chapter 1–5). {scope_reason}"
            if lang_code == "id"
            else f"Sorry, that question is outside the scope of the **DeltaAIG** knowledge base (*Deltarune* Chapters 1–5). {scope_reason}"
        )
        for chunk in [out_msg[i : i + 24] for i in range(0, len(out_msg), 24)]:
            yield _stage_event("token", {"delta": chunk}), None
        d6 = (time.perf_counter() - t0) * 1000
        yield emit_stage_end("prepare", "completed", d6, {"context_nodes": 0}), None

        total_ms = round((time.perf_counter() - pipeline_start) * 1000, 1)
        yield emit_stage_end(
            "done",
            "completed",
            0.0,
            {"total_duration_ms": total_ms, "reference_count": 0, "status": "out_of_scope"},
        ), None

        payload = {
            "answer": out_msg,
            "rewritten_query": rewritten,
            "cypher_query": None,
            "pipeline_trace": trace_records,
            "references": [],
            "follow_ups": (
                [
                    "Siapa saja Hero yang bisa dimainkan di Deltarune?",
                    "Bagaimana cara mengalahkan Jevil di Chapter 1?",
                    "Apa syarat memicu Weird Route di Chapter 2?",
                ]
                if lang_code == "id"
                else [
                    "Who are the playable Heroes in Deltarune?",
                    "How do I defeat Jevil in Chapter 1?",
                    "What triggers the Weird Route in Chapter 2?",
                ]
            ),
            "graph": {"nodes": [], "edges": []},
            "total_duration_ms": total_ms,
        }
        yield _stage_event("final", payload), payload
        return

    # ------------------------------------------------------------------
    # STAGE 3: Searching Relevant Information (Local Vector + Keyword Extraction)
    # ------------------------------------------------------------------
    yield emit_stage_start("search", "Searching Relevant Information"), None
    t0 = time.perf_counter()
    keywords = _extract_keywords(rewritten)
    vec_resp = search_vectors(rewritten, top_k=8)
    vector_candidates = vec_resp.get("results") or []
    d3 = (time.perf_counter() - t0) * 1000

    yield emit_stage_end(
        "search",
        "completed",
        d3,
        {
            "keywords": keywords,
            "vector_search_active": bool(vec_resp.get("ready")),
            "vector_note": vec_resp.get("reason"),
            "candidates": [
                {
                    "id": c["id"],
                    "name": c["display_name"],
                    "labels": c["labels"],
                    "cosine_score": c["cosine_score"],
                }
                for c in vector_candidates
            ],
        },
    ), None

    # ------------------------------------------------------------------
    # STAGE 4: Retrieving Knowledge Graph (Live Neo4j Desktop)
    # ------------------------------------------------------------------
    yield emit_stage_start("graph", "Retrieving Knowledge Graph"), None
    t0 = time.perf_counter()
    neo4j_error: str | None = None
    cypher_query = ""
    cypher_rows: list[dict[str, Any]] = []
    subgraph: dict[str, Any] = {"nodes": [], "edges": []}

    try:
        schema = inspect_schema()
        # 4a: Generate read-only Cypher via LLM for precise/aggregate queries
        try:
            cypher_query = _generate_cypher_query(rewritten, schema)
            cypher_rows = run_read_cypher(cypher_query, max_rows=25)
        except (CypherValidationError, Exception):
            cypher_query = ""
            cypher_rows = []

        # 4b: Parameterized keyword/entity + 1-hop neighborhood subgraph from Neo4j
        combined_terms = list(keywords)
        for vc in vector_candidates[:4]:
            vname = str(vc.get("display_name") or "").split("(")[0].strip().lower()
            if len(vname) >= 2 and vname not in combined_terms:
                combined_terms.append(vname)

        subgraph = fetch_subgraph_by_keywords(combined_terms, limit_nodes=18)
        if not cypher_query:
            cypher_query = subgraph.get("cypher") or ""
    except Neo4jConnectionError as exc:
        neo4j_error = str(exc)

    d4 = (time.perf_counter() - t0) * 1000

    if neo4j_error:
        yield emit_stage_end(
            "graph",
            "failed",
            d4,
            {"error": neo4j_error, "node_count": 0, "relationship_count": 0},
        ), None
        yield emit_stage_start("rerank", "Reranking Results"), None
        yield emit_stage_end("rerank", "skipped", 0.0, {"reason": "Neo4j connection failed."}), None
        yield emit_stage_start("prepare", "Preparing Your Answer"), None

        err_answer = (
            f"Tidak dapat terhubung ke database Neo4j Desktop: **{neo4j_error}**\n\n"
            "Silakan buka **Neo4j Desktop**, jalankan (**Start**) DBMS **DeltaAIG**, lalu periksa status pada menu **Database Connection**."
            if lang_code == "id"
            else f"Unable to connect to Neo4j Desktop database: **{neo4j_error}**\n\n"
            "Please open **Neo4j Desktop**, **Start** the **DeltaAIG** DBMS, and check the **Database Connection** page."
        )
        yield _stage_event("token", {"delta": err_answer}), None
        yield emit_stage_end("prepare", "failed", 0.0, {"error": neo4j_error}), None
        total_ms = round((time.perf_counter() - pipeline_start) * 1000, 1)
        yield emit_stage_end(
            "done",
            "failed",
            0.0,
            {"total_duration_ms": total_ms, "reference_count": 0, "status": "failed"},
        ), None

        payload = {
            "answer": err_answer,
            "rewritten_query": rewritten,
            "cypher_query": None,
            "pipeline_trace": trace_records,
            "references": [],
            "follow_ups": [],
            "graph": {"nodes": [], "edges": []},
            "total_duration_ms": total_ms,
        }
        yield _stage_event("final", payload), payload
        return

    graph_nodes = subgraph.get("nodes") or []
    graph_edges = subgraph.get("edges") or []
    yield emit_stage_end(
        "graph",
        "completed",
        d4,
        {
            "cypher": cypher_query,
            "cypher_row_count": len(cypher_rows),
            "node_count": len(graph_nodes),
            "relationship_count": len(graph_edges),
            "sample_nodes": [n["display_name"] for n in graph_nodes[:8]],
        },
    ), None

    # ------------------------------------------------------------------
    # STAGE 5: Reranking Results (Real Hybrid Score + Threshold)
    # ------------------------------------------------------------------
    yield emit_stage_start("rerank", "Reranking Results"), None
    t0 = time.perf_counter()

    vec_score_map = {c["id"]: float(c["cosine_score"]) for c in vector_candidates}
    merged_candidates: dict[str, dict[str, Any]] = {}

    for vc in vector_candidates:
        merged_candidates[vc["id"]] = {
            "id": vc["id"],
            "name": vc["display_name"],
            "labels": vc["labels"],
            "properties": vc["properties"],
            "cosine_score": vc["cosine_score"],
            "graph_match": 0.0,
            "source": "vector",
        }

    for gn in graph_nodes:
        nid = gn["id"]
        raw_match = float(gn.get("match_score") or 0.0)
        norm_graph = min(1.0, raw_match / 12.0) if raw_match > 0 else 0.18
        if nid in merged_candidates:
            merged_candidates[nid]["graph_match"] = max(merged_candidates[nid]["graph_match"], norm_graph)
            merged_candidates[nid]["source"] = "hybrid"
        else:
            merged_candidates[nid] = {
                "id": nid,
                "name": gn["display_name"],
                "labels": gn["labels"],
                "properties": gn["properties"],
                "cosine_score": vec_score_map.get(nid),
                "graph_match": norm_graph,
                "source": "graph",
            }

    reranked_list: list[dict[str, Any]] = []
    for item in merged_candidates.values():
        cos = item["cosine_score"]
        g_score = item["graph_match"]
        # Real transparent scoring: combine cosine similarity (if available) + graph match
        if cos is not None:
            final_score = round(0.55 * max(0.0, cos) + 0.45 * g_score, 4)
        else:
            final_score = round(g_score, 4)
        selected = final_score >= RERANK_THRESHOLD
        reranked_list.append({
            "id": item["id"],
            "name": item["name"],
            "labels": item["labels"],
            "properties": item["properties"],
            "cosine_score": cos,
            "relevance_score": final_score,
            "status": "selected" if selected else "rejected",
            "source": item["source"],
        })

    reranked_list.sort(key=lambda x: x["relevance_score"], reverse=True)
    selected_items = [x for x in reranked_list if x["status"] == "selected"][:10]
    if not selected_items and reranked_list:
        # Keep top 3 if all scored below threshold but Cypher returned nodes
        for x in reranked_list[:3]:
            x["status"] = "selected"
        selected_items = reranked_list[:3]

    d5 = (time.perf_counter() - t0) * 1000
    yield emit_stage_end(
        "rerank",
        "completed",
        d5,
        {
            "threshold": RERANK_THRESHOLD,
            "selected_count": len(selected_items),
            "rejected_count": sum(1 for x in reranked_list if x["status"] == "rejected"),
            "candidates": [
                {
                    "name": x["name"],
                    "labels": x["labels"],
                    "relevance_score": x["relevance_score"],
                    "cosine_score": x["cosine_score"],
                    "status": x["status"],
                }
                for x in reranked_list[:14]
            ],
        },
    ), None

    # ------------------------------------------------------------------
    # STAGE 6: Preparing Your Answer (Context Assembly + Groq Streaming)
    # ------------------------------------------------------------------
    yield emit_stage_start("prepare", "Preparing Your Answer"), None
    t0 = time.perf_counter()

    references: list[dict[str, Any]] = []
    context_lines: list[str] = []

    if cypher_rows:
        context_lines.append("CYPHER QUERY RESULTS:")
        context_lines.append(json.dumps(cypher_rows[:20], ensure_ascii=False, default=str)[:4500])

    # Map relationships for context & reference relation description
    node_name_map = {n["id"]: n["display_name"] for n in graph_nodes}
    rel_map: dict[str, list[str]] = {}
    for e in graph_edges:
        s_name = node_name_map.get(e["source"], "")
        t_name = node_name_map.get(e["target"], "")
        if s_name and t_name:
            rel_map.setdefault(e["source"], []).append(f"-[:{e['type']}]-> {t_name}")
            rel_map.setdefault(e["target"], []).append(f"<-[:{e['type']}]- {s_name}")

    context_lines.append("\nSELECTED KNOWLEDGE GRAPH ENTITIES:")
    for item in selected_items:
        nid = item["id"]
        lbl = ":".join(item["labels"]) if item["labels"] else "Entity"
        info = _summarize_properties(item["properties"])
        rels_txt = "; ".join(rel_map.get(nid, [])[:6])
        context_lines.append(f"- [{lbl}] {item['name']} (id={nid}) | {info}" + (f" | Relasi: {rels_txt}" if rels_txt else ""))
        references.append({
            "node_id": nid,
            "node_label": lbl,
            "source_name": item["name"],
            "relation_to_question": (
                f"Entitas {lbl} relevan (skor {item['relevance_score']:.2f})"
                if lang_code == "id"
                else f"Relevant {lbl} entity (score {item['relevance_score']:.2f})"
            ),
            "relevant_info": info or (rels_txt or lbl),
            "score": item["relevance_score"],
        })

    context_block = "\n".join(context_lines)[:12000]
    has_evidence = bool(cypher_rows or selected_items)

    if not has_evidence:
        no_data_msg = (
            "Data yang dicari tidak tersedia dalam basis pengetahuan Neo4j DeltaAIG saat ini."
            if lang_code == "id"
            else "The requested information is not available in the DeltaAIG Neo4j knowledge base."
        )
        yield _stage_event("token", {"delta": no_data_msg}), None
        answer_text = no_data_msg
    else:
        ans_lang_instr = (
            "Jawab dalam Bahasa Indonesia yang jelas, ramah, terstruktur (Markdown rapi), dan akurat."
            if lang_code == "id"
            else "Answer in clear, helpful, well-structured English (clean Markdown), staying strictly accurate."
        )
        ans_sys = (
            f"Anda adalah asisten AI ensiklopedia game Deltarune (DeltaAIG). {ans_lang_instr} "
            "ATURAN WAJIB: Gunakan HANYA fakta dari konteks Neo4j yang diberikan di bawah ini. "
            "Jangan mengarang fakta, angka HP/ATK, lokasi, atau lore yang tidak ada di konteks. "
            "Jika informasi spesifik tidak ditemukan di konteks, nyatakan dengan jujur bahwa data tersebut tidak tersedia di basis pengetahuan."
        )
        ans_user = f"PERTANYAAN PENGGUNA:\n{question}\n\nREWRITTEN QUERY:\n{rewritten}\n\nKONTEKS NEO4J:\n{context_block}"

        answer_chunks: list[str] = []
        try:
            client = _get_groq()
            stream = client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[{"role": "system", "content": ans_sys}, {"role": "user", "content": ans_user}],
                temperature=0.4,
                max_completion_tokens=1400,
                reasoning_effort=settings.GROQ_REASONING_EFFORT,
                stream=True,
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    answer_chunks.append(delta)
                    yield _stage_event("token", {"delta": delta}), None
            answer_text = "".join(answer_chunks).strip()
            if not answer_text:
                answer_text = (
                    "Maaf, model AI tidak menghasilkan teks jawaban. Silakan coba lagi."
                    if lang_code == "id"
                    else "Sorry, the AI model returned an empty response. Please try again."
                )
                yield _stage_event("token", {"delta": answer_text}), None
        except Exception as exc:
            answer_text = f"Error Groq API ({type(exc).__name__}): {exc}"
            yield _stage_event("token", {"delta": answer_text}), None

    d6 = (time.perf_counter() - t0) * 1000
    yield emit_stage_end(
        "prepare",
        "completed",
        d6,
        {"context_entities": len(selected_items), "cypher_rows": len(cypher_rows)},
    ), None

    # ------------------------------------------------------------------
    # STAGE 7: Done + Contextual Follow-Up Suggestions
    # ------------------------------------------------------------------
    follow_ups: list[str] = []
    if selected_items:
        names = [x["name"] for x in selected_items[:3]]
        if lang_code == "id":
            follow_ups = [
                f"Apa relasi dan peran {names[0]} di Deltarune?",
                f"Item, spell, atau chapter apa saja yang terhubung dengan {names[0]}?",
                f"Bagaimana tips atau strategi terkait {names[-1]}?",
            ]
        else:
            follow_ups = [
                f"What are the relationships and role of {names[0]} in Deltarune?",
                f"Which items, spells, or chapters are connected to {names[0]}?",
                f"What tips or strategies are related to {names[-1]}?",
            ]

    total_ms = round((time.perf_counter() - pipeline_start) * 1000, 1)
    yield emit_stage_end(
        "done",
        "completed",
        0.0,
        {
            "total_duration_ms": total_ms,
            "reference_count": len(references),
            "status": "success",
        },
    ), None

    final_payload = {
        "answer": answer_text,
        "rewritten_query": rewritten,
        "cypher_query": cypher_query,
        "pipeline_trace": trace_records,
        "references": references,
        "follow_ups": follow_ups,
        "graph": {
            "nodes": graph_nodes,
            "edges": graph_edges,
        },
        "total_duration_ms": total_ms,
    }
    yield _stage_event("final", final_payload), final_payload
