"""7-stage real-time Hybrid RAG + Neo4j Knowledge Graph pipeline emitting SSE events."""
from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, Generator

from groq import Groq

from config import settings
from neo4j_client import (
    BIOGRAPHY_ALLOWED_NEIGHBOR_LABELS,
    CHARACTER_LABELS,
    CypherValidationError,
    NEOVIS_MAX_RELS,
    Neo4jConnectionError,
    Neo4jQueryError,
    fetch_boss_and_enemy_enrichment,
    fetch_character_biography_enrichment,
    fetch_general_entity_enrichment,
    fetch_item_and_crafting_enrichment,
    fetch_multihop_enrichment,
    fetch_relevant_subgraph,
    fetch_subgraph_by_keywords,
    filter_biography_properties,
    format_node_properties_by_label,
    inspect_schema,
    run_read_cypher,
    sanitize_lucene_query,
    schema_summary_text,
    validate_read_cypher,
)
from vector_store import search_vectors

logger = logging.getLogger("deltaaig.rag")
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("[%(levelname)s] %(name)s: %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)

RERANK_THRESHOLD = 0.25

STOPWORDS = {
    "apa", "siapa", "dimana", "di", "mana", "kapan", "mengapa", "kenapa", "bagaimana",
    "cara", "untuk", "yang", "dan", "atau", "dari", "ke", "pada", "adalah", "itu", "ini",
    "dalam", "tentang", "berapa", "jumlah", "daftar", "sebutkan", "jelaskan", "tolong",
    "bisa", "ada", "saja", "hubungan", "kaitan", "antara", "dengan", "what", "who", "where",
    "when", "why", "how", "the", "is", "are", "in", "of", "to", "for", "and", "or", "with",
    "about", "tell", "me", "list", "explain", "can", "you", "between", "relationship",
    "connection", "deltarune", "game", "chapter", "bab", "node", "relasi",
}

_HTML_BR_RE = re.compile(r"(?:<br\s*/?>|&lt;br\s*/?&gt;)", re.IGNORECASE)

# ------------------------------------------------------------------
# Lightweight 5-Mode Intent Routing (Zero extra LLM calls)
# Modes: character_biography | general_entity | boss_and_enemy_guide | item_and_crafting | route_and_story
# ------------------------------------------------------------------
_BOSS_ENEMY_GUIDE_RE = re.compile(
    r"(?:"
    r"cara\s+mengalahkan|cara\s+kalahkan|cara\s+melawan|cara\s+buka\s+(?:boss|bos|sel)|"
    r"cara\s+membuka\s+(?:boss|bos|sel|jevil|spamton|gerson|hammer)|"
    r"membuka\s+dan\s+mengalahkan|membuka\s+sel|buka\s+sel|tips\s+menang|"
    r"rekomendasi\s+item|pola\s+serangan|attack\s+pattern|how\s+to\s+(?:beat|defeat|unlock|spare|pacify)|"
    r"\b(?:mengalahkan|kalahkan|lawan|melawan|strategi|unlock|pacify|spare|fight|act|"
    r"defeat|rekruit|recruit|stat|stats|hp|attack|defense|build)\b"
    r")",
    re.IGNORECASE,
)

# STRICT explicit item / shop / crafting / key-location signals ONLY
_ITEM_CRAFTING_RE = re.compile(
    r"(?:"
    r"berapa\s+harga|harga\s+item|efek\s+item|cara\s+dapat\s+item|cara\s+mendapatkan\s+item|"
    r"cara\s+pakai\s+item|lokasi\s+key|lokasi\s+kunci|lokasi\s+item|lokasi\s+broken\s+key|"
    r"stat\s+bonus|resep\s+craft|cara\s+craft|cara\s+fusi|how\s+to\s+(?:craft|buy|obtain\s+item)|"
    r"where\s+to\s+find\s+(?:the\s+)?(?:key|broken\s+key|door\s+key|item|sword|weapon|armor|ring|disk|mantle|crystal)|"
    r"\b(?:harga|price|beli|jual|toko|shop|craft|crafting|fusi|fusion|malius|resep|recipe|"
    r"senjata|weapon|armor|item|broken\s*key|door\s*key|key\s*[abc]|"
    r"spookysword|wood\s*blade|devilsknife|jevilstail|dealmaker|puppetscarf|thornring|"
    r"shadow\s*mantle|shadow\s*crystal|keygen|empty\s*disk|loaded\s*disk|pipis|justiceaxe|"
    r"kris\s*tea|darkburger)\b"
    r")",
    re.IGNORECASE,
)

_GENERAL_ENTITY_CUE_RE = re.compile(
    r"(?:"
    r"info\s+lengkap|informasi\s+lengkap|profil\s+lengkap|detail\s+lengkap|biodata\s+lengkap|"
    r"semua\s+info|seluruh\s+info|semua\s+tentang|peran\s+cerita|peran\s+dalam\s+cerita|"
    r"lengkap\s+tentang|complete\s+info|full\s+info|full\s+profile|everything\s+about|"
    r"\b(?:perlengkapan|equipment)\b"
    r")",
    re.IGNORECASE,
)

_ROUTE_STORY_RE = re.compile(
    r"(?:"
    r"alur\s+cerita|ringkasan\s+cerita|solusi\s+puzzle|cara\s+memicu|syarat\s+memicu|"
    r"\b(?:weird\s+route|sword\s+route|snowgrave|route|rute|puzzle|teka-teki|chapter\s+[1-5]|"
    r"ost|soundtrack|lagu|musik|prophecy)\b"
    r")",
    re.IGNORECASE,
)

_BIOGRAPHY_KEYWORD_RE = re.compile(
    r"(?:"
    r"ceritakan\s+tentang|cerita\s+tentang|latar\s+belakang|asal\s+usul|who\s+is|tell\s+me\s+about|"
    r"siapa\s+itu|siapa\s+sih|info\s+tentang|tentang\s+karakter|"
    r"\b(?:siapa|biografi|biography|profil|profile|kisah|lore|info|karakter|character|"
    r"sifat|kepribadian|personality|hubungan|keluarga|family|manifestasi)\b"
    r")",
    re.IGNORECASE,
)

_CHARACTER_NAME_RE = re.compile(
    r"\b(?:kris|susie|ralsei|noelle|berdly|lancer|jevil|spamton|seam|queen|king|tenna|"
    r"toriel|asgore|rudy|dess|december|gerson|old\s+man|alvin|swatch|rouxls|tasque|clover|"
    r"catti|jockington|undyne|alphys|sans|papyrus|asriel|gaster|ramb|dreemurr|"
    r"roaring\s+knight|hammer\s+of\s+justice)\b",
    re.IGNORECASE,
)


def detect_intent(query: str) -> str:
    """Classify user query into one of 5 modes:
    - 'boss_and_enemy_guide'
    - 'item_and_crafting'
    - 'general_entity'
    - 'character_biography'
    - 'route_and_story'
    """
    text = str(query or "").strip()
    if not text:
        return "route_and_story"
    # 1) Explicit boss/enemy combat, stats, or unlock guide
    if _BOSS_ENEMY_GUIDE_RE.search(text):
        return "boss_and_enemy_guide"
    # 2) Complete/comprehensive info about a named character (incl. equipment / story role)
    has_char = bool(_CHARACTER_NAME_RE.search(text))
    has_item_explicit = bool(_ITEM_CRAFTING_RE.search(text))
    if has_char and _GENERAL_ENTITY_CUE_RE.search(text) and not re.search(
        r"\b(?:harga|price|beli|jual|toko|shop|craft|fusi|resep|broken\s*key|door\s*key|spookysword)\b",
        text,
        re.IGNORECASE,
    ):
        return "general_entity"
    # 3) Explicit item / shopping / crafting / key location queries ONLY
    if has_item_explicit:
        return "item_and_crafting"
    # 4) Named character or general biography / info / lore queries -> character_biography
    if has_char or _BIOGRAPHY_KEYWORD_RE.search(text):
        return "character_biography"
    # 5) Routes, chapters, puzzles, OST, or general story
    if _ROUTE_STORY_RE.search(text):
        return "route_and_story"
    return "route_and_story"


def _strip_html_br(text: str) -> str:
    """Remove raw HTML <br> tags so chatbot replies stay clean pure Markdown."""
    if not text or ("br" not in text.lower()):
        return text
    cleaned_lines: list[str] = []
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith("|") and "|" in stripped[1:]:
            # Inside Markdown table rows, replace <br> (and optional bullet dash) with clean separator
            fixed = re.sub(r"\s*(?:<br\s*/?>|&lt;br\s*/?&gt;)\s*-\s+", "; ", line, flags=re.IGNORECASE)
            fixed = _HTML_BR_RE.sub("; ", fixed)
            fixed = re.sub(r"\s*;\s*;\s*", "; ", fixed)
            cleaned_lines.append(fixed)
        else:
            cleaned_lines.append(_HTML_BR_RE.sub("\n", line))
    return "\n".join(cleaned_lines)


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


_FOLLOWUP_PRONOUN_RE = re.compile(
    r"\b(tersebut|itu|ini|kuncinya|itemnya|lokasinya|bosnya|bossnya|caranya|syaratnya|tahapannya|"
    r"dia|mereka|nya|that|this|those|these|them|it|the\s+key|the\s+keys|the\s+item|the\s+boss)\b",
    re.IGNORECASE,
)

_DELTARUNE_SCOPE_CUES_RE = re.compile(
    r"\b(deltarune|chapter\s*[1-5]|ch\s*[1-5]|bab\s*[1-5]|kris|susie|ralsei|noelle|berdly|lancer|"
    r"king|queen|jevil|spamton|tenna|roaring|knight|titan|gerson|seam|malius|swatch|toriel|asgore|"
    r"kunci|key|door\s*key|broken\s*key|keygen|empty\s*disk|loaded\s*disk|shadow\s*mantle|mantle|"
    r"shadow\s*crystal|thornring|devilsknife|jevilstail|dealmaker|puppetscarf|ice\s*key|shelter\s*key|"
    r"hammer\s*of\s*justice|weird\s*route|snowgrave|sword\s*route|secret\s*boss|bos\s*rahasia|"
    r"boss|bos|puzzle|teka-teki|spell|item|senjata|armor|lokasi|dimana|di\s*mana|cara\s*mendapatkan|"
    r"cara\s*dapat|cara\s*membuka|unlock|obtain|where\s*to\s*find|how\s*to\s*get|dark\s*world|"
    r"light\s*world|card\s*castle|cyber\s*world|trash\s*zone|mansion\s*basement|tv\s*world|"
    r"dark\s*sanctuary|flower\s*kingdom|cliffs|hometown|prophecy|ost|lore|rute|route|neo4j|graph|graf)\b",
    re.IGNORECASE,
)

# Canonical multi-word phrases extracted verbatim for accurate Neo4j CONTAINS & aliases lookup
_KNOWN_ENTITY_PHRASES = (
    "broken key a", "broken key b", "broken key c", "broken key", "key a", "key b", "key c",
    "door key", "kunci pintu", "potongan kunci", "kunci rusak", "kunci penjara",
    "empty disk", "loaded disk", "shadow mantle", "shadow crystal",
    "ice key", "shelter key", "golden piano", "hammer of justice",
    "gerson boom", "old man", "father alvin", "december holiday", "spookysword",
    "wood blade", "pipis", "kris tea", "justiceaxe", "dreemurr",
    "spamton neo", "mr. (ant) tenna", "roaring knight", "weird route",
    "sword route", "shadow crystal route", "card castle", "cyber world",
    "cyber city", "trash zone", "mansion basement", "queen's mansion",
    "tv world", "green room", "tv stage", "dark sanctuary", "old man's study",
    "flower kingdom", "castle town", "field of hopes and dreams", "scarlet forest",
    "bake sale", "dual heal", "red buster", "heal prayer", "iceshock", "snowgrave",
    "thornring", "devilsknife", "jevilstail", "dealmaker", "puppetscarf",
)

# Secret-boss / key component expansion hints when user asks follow-up about keys/items
_COMPONENT_EXPANSION_HINTS: dict[str, list[str]] = {
    "jevil": ["Door Key", "Broken Key A", "Broken Key B", "Broken Key C", "Jevil"],
    "door key": ["Door Key", "Broken Key A", "Broken Key B", "Broken Key C"],
    "broken key": ["Broken Key A", "Broken Key B", "Broken Key C", "Door Key"],
    "spamton": ["Spamton NEO", "Empty Disk", "Loaded Disk", "KeyGen"],
    "spamton neo": ["Spamton NEO", "Empty Disk", "Loaded Disk", "KeyGen"],
    "tenna": ["Mr. (Ant) Tenna", "Shadow Mantle", "Sword Route"],
    "sword route": ["Sword Route", "Shadow Mantle", "Ice Key", "Shelter Key"],
    "shadow mantle": ["Shadow Mantle", "Sword Route", "Ice Key", "Shelter Key"],
    "hammer of justice": ["Hammer of Justice", "Dark Sanctuary", "Golden Piano"],
    "gerson": ["Hammer of Justice", "Gerson", "Dark Sanctuary"],
}


def _collect_history_entities(history: list[dict[str, Any]] | None) -> list[str]:
    if not history:
        return []
    entities: list[str] = []
    for m in reversed(history[-6:]):
        for ent in m.get("entities") or []:
            s = str(ent or "").strip()
            if s and s not in entities:
                entities.append(s)
        # Also mine canonical phrases from recent content & rewritten_query
        blob = f"{m.get('rewritten_query') or ''} {m.get('content') or ''}".lower()
        for phrase in _KNOWN_ENTITY_PHRASES:
            if phrase in blob and phrase.title() not in entities:
                entities.append(phrase.title())
    return entities[:10]


def _format_recent_history(history: list[dict[str, Any]] | None) -> str:
    if not history:
        return ""
    lines: list[str] = []
    for m in history[-6:]:
        role = m.get("role", "user")
        content = str(m.get("content") or "").strip()[:600]
        ents = [str(e) for e in (m.get("entities") or []) if e]
        rw = str(m.get("rewritten_query") or "").strip()
        meta_parts = []
        if rw:
            meta_parts.append(f"rewritten={rw}")
        if ents:
            meta_parts.append(f"entities=[{', '.join(ents[:8])}]")
        meta = f" ({'; '.join(meta_parts)})" if meta_parts else ""
        lines.append(f"{role}{meta}: {content}")
    return "\n".join(lines)


def _fallback_resolve_followup(question: str, rewritten: str, history: list[dict[str, Any]] | None) -> str:
    """Ensure follow-up pronouns/key questions always include explicit entities from recent history."""
    if not history:
        return rewritten
    q_low = question.lower()
    rw_low = rewritten.lower()
    has_pronoun = bool(_FOLLOWUP_PRONOUN_RE.search(question))
    hist_entities = _collect_history_entities(history)
    if not hist_entities:
        return rewritten

    # If rewrite didn't pull in any historical entity while the question used a demonstrative/pronoun
    mentions_any_hist = any(e.lower() in rw_low for e in hist_entities)
    additions: list[str] = []
    if has_pronoun and not mentions_any_hist:
        additions.extend(hist_entities[:5])

    # If asking about keys / items / locations after a secret boss, ensure component item names are present
    asks_key_or_loc = bool(re.search(r"\b(kunci|key|item|lokasi|dimana|di\s*mana|where|dapat|obtain|get|buka|unlock)\b", q_low))
    if asks_key_or_loc:
        combined_ctx = (rw_low + " " + " ".join(e.lower() for e in hist_entities))
        for trigger, comps in _COMPONENT_EXPANSION_HINTS.items():
            if trigger in combined_ctx:
                for comp in comps:
                    if comp.lower() not in rw_low and comp not in additions:
                        additions.append(comp)

    if not additions:
        return rewritten
    return f"{rewritten} ({', '.join(additions[:8])})"


def _is_likely_deltarune_or_followup(question: str, rewritten: str, history: list[dict[str, Any]] | None) -> bool:
    if _DELTARUNE_SCOPE_CUES_RE.search(question) or _DELTARUNE_SCOPE_CUES_RE.search(rewritten):
        return True
    if history and (_FOLLOWUP_PRONOUN_RE.search(question) or len(question.split()) <= 8):
        return True
    return False


def _extract_keywords(question: str) -> list[str]:
    low_q = question.lower()
    keywords: list[str] = []
    # 1) Preserve known multi-word Deltarune entity & item phrases first
    for phrase in _KNOWN_ENTITY_PHRASES:
        if phrase in low_q and phrase not in keywords:
            keywords.append(phrase)

    # 2) Individual meaningful tokens
    tokens = re.findall(r"[A-Za-z0-9_']+", question)
    for tok in tokens:
        low = tok.lower().strip("'")
        if len(low) >= 2 and low not in STOPWORDS and low not in keywords:
            keywords.append(low)

    # 3) Detect chapter numbers like "chapter 2" -> "chapter 2", "ch2"
    ch_match = re.findall(r"(?:chapter|ch|bab)\s*(\d+)", question, re.I)
    for ch in ch_match:
        for alias in (f"chapter {ch}", f"ch{ch}"):
            if alias not in keywords:
                keywords.append(alias)
    return keywords[:16]


def _stage_event(event: str, payload: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"


def _summarize_properties(props: dict[str, Any]) -> str:
    priority = [
        "real_name", "species", "role", "world", "personality", "light_world_form",
        "exact_location", "acquisition_method", "stat_bonus", "crafting_recipe",
        "how_to_find_or_unlock", "pacifist_defeat_guide", "violent_defeat_guide",
        "spare_guide", "violent_guide", "solution", "detailed_steps", "navigation_guide",
        "notes", "summary", "lore", "story_summary", "description", "combat_guide",
        "effect", "usage_instruction", "requirement", "outcome", "reward",
        "boss_type", "category", "region", "step_order", "aliases", "tp_cost", "hp", "attack", "defense",
    ]
    parts = []
    for k in priority:
        if k in props and props[k] not in (None, "", []):
            val = props[k]
            s = ", ".join(str(x) for x in val) if isinstance(val, list) else str(val)
            parts.append(f"{k}: {s}")
    if not parts:
        for k, v in list(props.items())[:6]:
            if v not in (None, "", []):
                parts.append(f"{k}: {v}")
    return " | ".join(parts)[:520]


def _generate_cypher_query(question: str, schema: dict[str, Any]) -> str:
    sys_prompt = (
        "You are a Neo4j Cypher generator for the Deltarune Knowledge Graph (Chapters 1-5, 15-label schema). "
        "Generate ONE read-only Cypher query (MATCH / OPTIONAL MATCH ... RETURN ... LIMIT 25). "
        "Use ONLY labels (`Hero`, `DarkWorldNPC`, `LightWorldNPC`, `Boss`, `Enemy`, `Chapter`, `DarkWorld`, `LightWorld`, `Lore`, `Item`, `Spell`, `Puzzle`, `Route`, `RouteStage`, `OST`), relationship types, and properties present in the schema. "
        "NEVER use deprecated labels `:NPC` or `:Location` or deprecated fields (`biography`, `unlock_summary`, `defeat_guide`, `step_by_step_solution`, `OST.title`, `UNLOCKS_BOSS`). "
        "Important schema rules: "
        "1) OST nodes use `o.name` (NOT `o.title`). Chapters use `c.number` and `c.title`. "
        "2) DarkWorld has two `Cliffs` nodes in different regions (`Card Kingdom` and `Flower Kingdom`), so include `region`. "
        "3) Multi-label nodes exist: e.g. `Boss:DarkWorldNPC` (Jevil, Old Man). "
        "4) Always use TYPE-SAFE case-insensitive matching: for single string properties use `toLower(coalesce(toStringOrNull(n.name), '')) CONTAINS ...`; "
        "for LIST/array properties (`aliases`, `detailed_steps`, `act_commands`, `attack_patterns`) NEVER call `toLower()` directly on the list — ALWAYS use "
        "`CASE WHEN valueType(n.prop) STARTS WITH 'LIST' THEN any(el IN n.prop WHERE toLower(coalesce(toStringOrNull(el), '')) CONTAINS ...) WHEN valueType(n.prop) STARTS WITH 'STRING' THEN toLower(n.prop) CONTAINS ... ELSE false END`. "
        "5) Return ONLY raw Cypher without markdown fences or explanation."
    )
    user_prompt = f"{schema_summary_text(schema)}\n\nQuestion: {question}"
    raw = _llm_json_or_text(sys_prompt, user_prompt, max_tokens=480)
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
    # STAGE 1: Rewriting Your Question (Context-Aware Bilingual Standalone)
    # ------------------------------------------------------------------
    yield emit_stage_start("rewrite", "Rewriting Your Question"), None
    t0 = time.perf_counter()
    rewritten = question
    rw_note: str | None = None
    try:
        recent_ctx = _format_recent_history(history)
        if recent_ctx:
            rw_sys = (
                "You rewrite user questions into clear, explicit standalone search queries for the Deltarune "
                "(Chapters 1-5) Neo4j Knowledge Graph.\n"
                "STRICT RULES:\n"
                "1) Resolve ALL pronouns, demonstratives, and follow-up references ('tersebut', 'itu', 'ini', "
                "'item ini', 'kuncinya', 'semua kunci tersebut', 'lokasinya', 'bos itu', 'that', 'this', 'those', "
                "'the keys', 'it') using the recent conversation history.\n"
                "2) Include EXPLICIT entity names in BOTH English (canonical Neo4j names) and Indonesian terms when "
                "helpful. If the user asks about secret boss keys or crafting components, explicitly list the key/component "
                "names (e.g., after discussing Jevil: 'dimana lokasi semua kunci tersebut' -> "
                "'lokasi Door Key, Broken Key A, Broken Key B, Broken Key C untuk membuka Jevil di Chapter 1'; "
                "after discussing Spamton NEO: 'cara dapat itemnya' -> 'cara mendapatkan Empty Disk, Loaded Disk, KeyGen untuk Spamton NEO').\n"
                "3) Preserve all exact Deltarune names (Kris, Susie, Ralsei, Noelle, Jevil, Spamton NEO, Mr. (Ant) Tenna, "
                "Door Key, Broken Key A/B/C, Empty Disk, Loaded Disk, KeyGen, Shadow Mantle, Weird Route, Sword Route, etc.).\n"
                "4) Return ONLY the single concise standalone rewritten query without quotes or extra explanation."
            )
            rw_user = f"Recent conversation history:\n{recent_ctx}\n\nCurrent user question: {question}"
            candidate_rw = _llm_json_or_text(rw_sys, rw_user, max_tokens=260)
            if candidate_rw:
                rewritten = candidate_rw.strip().strip('"').strip("'")
        else:
            rw_note = "Standalone query (no prior history to resolve)"
    except Exception as exc:
        rewritten = question
        rw_note = f"Fallback to history-assisted rewrite ({type(exc).__name__})"

    rewritten = _fallback_resolve_followup(question, rewritten, history)
    lucene_sanitized = sanitize_lucene_query(rewritten)
    # Detect intent primarily from original question so history rewrites never hijack a character query into item_and_crafting
    intent_orig = detect_intent(question)
    intent_rw = detect_intent(rewritten)
    if intent_orig in ("character_biography", "general_entity") and not _FOLLOWUP_PRONOUN_RE.search(question):
        intent = intent_orig
    elif intent_orig != "route_and_story":
        intent = intent_orig
    else:
        intent = intent_rw

    d1 = (time.perf_counter() - t0) * 1000
    yield emit_stage_end(
        "rewrite",
        "completed",
        d1,
        {
            "original": question,
            "rewritten": rewritten,
            "lucene_query": lucene_sanitized,
            "intent": intent,
            "note": rw_note,
        },
    ), None

    # ------------------------------------------------------------------
    # STAGE 2: Checking Question Scope (Relaxed Guardrail + Deferred Reject)
    # ------------------------------------------------------------------
    yield emit_stage_start("scope", "Checking Question Scope"), None
    t0 = time.perf_counter()
    in_scope = True
    hard_out_of_scope = False
    soft_out_of_scope = False
    scope_reason = ""

    # Explicit Chapter 6+ check per DeltaAIG scope rules (Chapters 1-5 only)
    if re.search(r"\b(?:chapter|ch|bab)\s*(?:6|7|8|9|10)\b", rewritten, re.I):
        in_scope = False
        hard_out_of_scope = True
        scope_reason = (
            "Basis pengetahuan Neo4j DeltaAIG hanya mencakup game Deltarune Chapter 1 hingga Chapter 5."
            if lang_code == "id"
            else "The DeltaAIG Neo4j knowledge base only covers Deltarune Chapter 1 through Chapter 5."
        )
    elif _is_likely_deltarune_or_followup(question, rewritten, history):
        # Gameplay, item location, secret key, puzzle, route, or short follow-up -> always IN_SCOPE
        in_scope = True
        scope_reason = (
            "Pertanyaan termasuk dalam cakupan Deltarune Chapter 1–5 (entitas, lokasi item/kunci, puzzle, rute, atau lanjutan percakapan)."
            if lang_code == "id"
            else "Question is within Deltarune Chapters 1–5 scope (entities, item/key locations, puzzles, routes, or follow-up)."
        )
    else:
        try:
            recent_ctx = _format_recent_history(history)
            sc_sys = (
                "Determine whether the query is IN SCOPE for the DeltaAIG Knowledge Graph "
                "(game Deltarune Chapters 1-5: characters, heroes, NPCs, bosses, secret bosses, enemies, "
                "items, secret keys, key fragments, spells, item locations, how to obtain items/spells, "
                "puzzles & solutions, Dark World & Light World navigation, OST, lore, routes & route stages, "
                "short follow-up questions about prior Deltarune topics, or database statistics). "
                "IMPORTANT: Be permissive for any gameplay/location/item/key/boss/puzzle question or follow-up. "
                "Only mark in_scope=false if the topic is clearly unrelated to Deltarune (e.g. politics, cooking recipes, weather, other games). "
                'Reply strictly in JSON: {"in_scope": true/false, "reason": "short explanation in '
                + ("Indonesian" if lang_code == "id" else "English")
                + '"}'
            )
            sc_user = (f"Recent context:\n{recent_ctx}\n\n" if recent_ctx else "") + f"Query: {rewritten}"
            sc_raw = _llm_json_or_text(sc_sys, sc_user, max_tokens=220)
            parsed = _extract_json_block(sc_raw)
            if parsed is not None and isinstance(parsed.get("in_scope"), bool):
                if not parsed["in_scope"]:
                    # Defer final rejection until Neo4j retrieval confirms empty results
                    soft_out_of_scope = True
                    in_scope = True
                    scope_reason = str(parsed.get("reason") or "")
                else:
                    in_scope = True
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
        {
            "in_scope": in_scope and not soft_out_of_scope,
            "deferred_check": soft_out_of_scope,
            "intent": intent,
            "reason": scope_reason,
        },
    ), None

    # If Hard Out of Scope (e.g. Chapter 6+) -> skip stages 3, 4, 5 honestly and answer politely
    if hard_out_of_scope or not in_scope:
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
    # STAGE 4: Retrieving Knowledge Graph (Live Neo4j Multi-Hop & Component-Aware)
    # ------------------------------------------------------------------
    yield emit_stage_start("graph", "Retrieving Knowledge Graph"), None
    t0 = time.perf_counter()
    neo4j_error: str | None = None
    neo4j_error_kind: str | None = None  # "connection" | "query"
    cypher_query = ""
    cypher_rows: list[dict[str, Any]] = []
    subgraph: dict[str, Any] = {"nodes": [], "edges": []}
    enrichment: dict[str, Any] = {
        "entities": [],
        "semua_item_terkait": [],
        "tahapan_rute": [],
        "extra_nodes": [],
        "extra_edges": [],
        "component_item_ids": [],
        "route_stage_ids": [],
    }

    try:
        is_bio_intent = intent == "character_biography"
        is_general_entity_intent = intent == "general_entity"
        is_boss_intent = intent == "boss_and_enemy_guide"
        is_item_intent = intent == "item_and_crafting"

        # Keep 1 single Groq call per standalone query (skip extra LLM Cypher call)
        # 4b: Hybrid Search — Exact Entity Priority + Dual Neo4j Full-Text Indexes + E5 vector candidates
        combined_terms = list(keywords)
        for vc in vector_candidates[:5]:
            if is_bio_intent and not (set(vc.get("labels") or []) & BIOGRAPHY_ALLOWED_NEIGHBOR_LABELS):
                continue
            vname = str(vc.get("display_name") or "").split("(")[0].strip().lower()
            if len(vname) >= 2 and vname not in combined_terms:
                combined_terms.append(vname)

        subgraph = fetch_subgraph_by_keywords(
            combined_terms,
            limit_nodes=18,
            raw_query=rewritten,
            intent=intent,
        )
        cypher_query = subgraph.get("cypher") or ""
        exact_match_id_set = set(subgraph.get("exact_match_ids") or [])

        # 4c: Intent-Routed Enrichment (1-2 hop max, LIMIT 35 rels for NeoVis)
        ranked_graph_seeds = sorted(
            subgraph.get("nodes") or [],
            key=lambda x: (
                1 if x.get("exact_match") else 0,
                float(x.get("exact_score") or 0.0),
                float(x.get("match_score") or 0.0) + float(x.get("ft_score") or 0.0),
            ),
            reverse=True,
        )

        if is_bio_intent:
            exact_char_ids: list[str] = []
            char_seed_ids: list[str] = []
            bio_fallback_ids: list[str] = []
            for gn in ranked_graph_seeds:
                score = float(gn.get("match_score") or 0.0)
                ft_sc = float(gn.get("ft_score") or 0.0)
                if (score <= 0 and ft_sc <= 0 and not gn.get("exact_match")) or not gn.get("id"):
                    continue
                lbl_set = set(gn.get("labels") or [])
                if lbl_set & CHARACTER_LABELS:
                    if (gn.get("exact_match") or score >= 16 or ft_sc >= 1.5) and gn["id"] not in exact_char_ids:
                        exact_char_ids.append(gn["id"])
                    if gn["id"] not in char_seed_ids:
                        char_seed_ids.append(gn["id"])
                elif lbl_set & BIOGRAPHY_ALLOWED_NEIGHBOR_LABELS:
                    if gn["id"] not in bio_fallback_ids:
                        bio_fallback_ids.append(gn["id"])
            if not exact_char_ids:
                for vc in vector_candidates[:4]:
                    lbl_set = set(vc.get("labels") or [])
                    if vc.get("id") and (lbl_set & CHARACTER_LABELS) and vc["id"] not in char_seed_ids:
                        char_seed_ids.append(vc["id"])

            primary_seed_ids = exact_char_ids[:4] if exact_char_ids else (char_seed_ids[:3] if char_seed_ids else bio_fallback_ids[:4])
            if primary_seed_ids:
                enrichment = fetch_character_biography_enrichment(primary_seed_ids, max_rels=NEOVIS_MAX_RELS)
                if enrichment.get("cypher"):
                    cypher_query = enrichment["cypher"]

        elif is_general_entity_intent:
            exact_ent_ids: list[str] = []
            char_ent_ids: list[str] = []
            for gn in ranked_graph_seeds:
                if not gn.get("id"):
                    continue
                lbl_set = set(gn.get("labels") or [])
                if gn.get("exact_match") and (lbl_set & CHARACTER_LABELS):
                    if gn["id"] not in exact_ent_ids:
                        exact_ent_ids.append(gn["id"])
                elif (float(gn.get("match_score") or 0.0) > 0 or float(gn.get("ft_score") or 0.0) > 0) and (lbl_set & CHARACTER_LABELS):
                    if gn["id"] not in char_ent_ids:
                        char_ent_ids.append(gn["id"])
            for vc in vector_candidates[:4]:
                lbl_set = set(vc.get("labels") or [])
                if vc.get("id") and (lbl_set & CHARACTER_LABELS) and vc["id"] not in char_ent_ids:
                    char_ent_ids.append(vc["id"])
            primary_seed_ids = exact_ent_ids[:3] if exact_ent_ids else char_ent_ids[:3]
            if primary_seed_ids:
                enrichment = fetch_general_entity_enrichment(primary_seed_ids, max_rels=NEOVIS_MAX_RELS)
                if enrichment.get("cypher"):
                    cypher_query = enrichment["cypher"]

        elif is_boss_intent:
            q_boss_low = f"{question} {rewritten}".lower()
            exact_boss_ids: list[str] = []
            boss_seed_ids: list[str] = []
            other_seed_ids: list[str] = []
            for gn in ranked_graph_seeds:
                if (float(gn.get("match_score") or 0.0) <= 0 and float(gn.get("ft_score") or 0.0) <= 0 and not gn.get("exact_match")) or not gn.get("id"):
                    continue
                lbl_set = set(gn.get("labels") or [])
                gname_low = str(gn.get("display_name") or "").strip().lower()
                if lbl_set & {"Boss", "Enemy"}:
                    if gn.get("exact_match") or (gname_low and len(gname_low) >= 3 and re.search(rf"\b{re.escape(gname_low)}\b", q_boss_low)):
                        if gn["id"] not in exact_boss_ids:
                            exact_boss_ids.append(gn["id"])
                    if gn["id"] not in boss_seed_ids:
                        boss_seed_ids.append(gn["id"])
                elif gn["id"] not in other_seed_ids:
                    other_seed_ids.append(gn["id"])
            for vc in vector_candidates[:4]:
                lbl_set = set(vc.get("labels") or [])
                if vc.get("id") and (lbl_set & {"Boss", "Enemy"}) and vc["id"] not in boss_seed_ids:
                    boss_seed_ids.append(vc["id"])
            primary_seed_ids = exact_boss_ids[:4] if exact_boss_ids else (boss_seed_ids[:4] + other_seed_ids[:4])[:8]
            if primary_seed_ids:
                enrichment = fetch_boss_and_enemy_enrichment(primary_seed_ids, max_rels=NEOVIS_MAX_RELS)
                if enrichment.get("cypher"):
                    cypher_query = enrichment["cypher"]

        elif is_item_intent:
            q_item_low = f"{question} {rewritten}".lower()
            exact_item_ids: list[str] = []
            exact_char_with_item_ids: list[str] = []
            item_seed_ids: list[str] = []
            other_seed_ids = []
            for gn in ranked_graph_seeds:
                if (float(gn.get("match_score") or 0.0) <= 0 and float(gn.get("ft_score") or 0.0) <= 0 and not gn.get("exact_match")) or not gn.get("id"):
                    continue
                lbl_set = set(gn.get("labels") or [])
                gname_low = str(gn.get("display_name") or "").strip().lower()
                if "Item" in lbl_set:
                    if gn.get("exact_match") or (gname_low and len(gname_low) >= 3 and gname_low in q_item_low):
                        if gn["id"] not in exact_item_ids:
                            exact_item_ids.append(gn["id"])
                    if gn["id"] not in item_seed_ids:
                        item_seed_ids.append(gn["id"])
                elif gn.get("exact_match") and (lbl_set & CHARACTER_LABELS):
                    if gn["id"] not in exact_char_with_item_ids:
                        exact_char_with_item_ids.append(gn["id"])
                elif gn["id"] not in other_seed_ids:
                    other_seed_ids.append(gn["id"])
            for vc in vector_candidates[:5]:
                lbl_set = set(vc.get("labels") or [])
                vname_low = str(vc.get("display_name") or "").strip().lower()
                if vc.get("id") and ("Item" in lbl_set):
                    if vname_low and len(vname_low) >= 3 and vname_low in q_item_low and vc["id"] not in exact_item_ids:
                        exact_item_ids.append(vc["id"])
                    if vc["id"] not in item_seed_ids:
                        item_seed_ids.append(vc["id"])
            # Preserve exact-matched character/vendor nodes alongside exact item nodes (never discard Hero/NPC!)
            merged_item_seeds = list(dict.fromkeys(exact_item_ids + exact_char_with_item_ids + item_seed_ids))
            primary_seed_ids = merged_item_seeds[:6] if merged_item_seeds else other_seed_ids[:6]
            if primary_seed_ids:
                enrichment = fetch_item_and_crafting_enrichment(primary_seed_ids, max_rels=NEOVIS_MAX_RELS)
                if enrichment.get("cypher"):
                    cypher_query = enrichment["cypher"]

        else:
            # route_and_story
            primary_seed_ids = []
            for gn in ranked_graph_seeds:
                if (float(gn.get("match_score") or 0.0) > 0 or float(gn.get("ft_score") or 0.0) > 0) and gn.get("id") and gn["id"] not in primary_seed_ids:
                    primary_seed_ids.append(gn["id"])
                if len(primary_seed_ids) >= 8:
                    break
            for vc in vector_candidates[:4]:
                if vc.get("id") and vc["id"] not in primary_seed_ids:
                    primary_seed_ids.append(vc["id"])
            if primary_seed_ids:
                enrichment = fetch_multihop_enrichment(primary_seed_ids[:8])
    except Neo4jConnectionError as exc:
        logger.error("Stage 4 Neo4j connection failure: %s", exc)
        neo4j_error = str(exc)
        neo4j_error_kind = "connection"
    except Neo4jQueryError as exc:
        logger.error("Stage 4 Neo4j Cypher query error [%s]: %s", exc.code, exc.original_message)
        neo4j_error = str(exc)
        neo4j_error_kind = "query"

    d4 = (time.perf_counter() - t0) * 1000

    if neo4j_error:
        yield emit_stage_end(
            "graph",
            "failed",
            d4,
            {"error": neo4j_error, "error_type": neo4j_error_kind, "node_count": 0, "relationship_count": 0},
        ), None
        yield emit_stage_start("rerank", "Reranking Results"), None
        yield emit_stage_end("rerank", "skipped", 0.0, {"reason": f"Neo4j {neo4j_error_kind} error."}), None
        yield emit_stage_start("prepare", "Preparing Your Answer"), None

        if neo4j_error_kind == "query":
            err_answer = (
                f"Terjadi kesalahan saat mengeksekusi query Cypher ke Neo4j: **{neo4j_error}**\n\n"
                "Koneksi Neo4j tetap aktif, namun query retrieval gagal dijalankan. Periksa log console backend untuk detail query."
                if lang_code == "id"
                else f"A Cypher query execution error occurred in Neo4j: **{neo4j_error}**\n\n"
                "Neo4j is reachable, but the retrieval query failed. Check the backend console logs for exact details."
            )
        else:
            err_answer = (
                f"Tidak dapat terhubung ke database Neo4j: **{neo4j_error}**\n\n"
                "Silakan pastikan database Neo4j sudah dijalankan dan periksa status pada menu **Database Connection**."
                if lang_code == "id"
                else f"Unable to connect to Neo4j database: **{neo4j_error}**\n\n"
                "Please ensure your Neo4j database is running and check the **Database Connection** page."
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

    # Merge base subgraph + enrichment nodes/edges cleanly
    is_bio_intent = intent == "character_biography"
    is_general_entity_intent = intent == "general_entity"
    is_boss_intent = intent == "boss_and_enemy_guide"
    is_item_intent = intent == "item_and_crafting"
    ft_score_map = subgraph.get("ft_score_map") or {}
    exact_match_id_set = set(subgraph.get("exact_match_ids") or [])
    exact_score_map = subgraph.get("exact_score_map") or {}

    if (is_bio_intent or is_general_entity_intent) and (enrichment.get("extra_nodes") or []):
        orig_scores = {
            n["id"]: float(n.get("match_score") or 0.0)
            for n in (subgraph.get("nodes") or [])
            if n.get("id")
        }
        graph_nodes = []
        for en in enrichment.get("extra_nodes") or []:
            node_copy = dict(en)
            node_copy["properties"] = format_node_properties_by_label(
                node_copy.get("properties"),
                node_copy.get("labels"),
                intent=intent,
            )
            if node_copy["id"] in orig_scores:
                node_copy["match_score"] = orig_scores[node_copy["id"]]
            if node_copy["id"] in exact_match_id_set:
                node_copy["exact_match"] = True
                node_copy["exact_score"] = exact_score_map.get(node_copy["id"], 0.0)
            graph_nodes.append(node_copy)
        graph_edges = list(enrichment.get("extra_edges") or [])
    else:
        nodes_merged_map = {n["id"]: n for n in (subgraph.get("nodes") or []) if n.get("id")}
        edges_merged_map = {e["id"]: e for e in (subgraph.get("edges") or []) if e.get("id")}
        for en in enrichment.get("extra_nodes") or []:
            if en.get("id") and en["id"] not in nodes_merged_map:
                nodes_merged_map[en["id"]] = en
        for ee in enrichment.get("extra_edges") or []:
            if ee.get("id") and ee["id"] not in edges_merged_map:
                edges_merged_map[ee["id"]] = ee

        graph_nodes = list(nodes_merged_map.values())
        graph_edges = list(edges_merged_map.values())
        if is_bio_intent:
            graph_nodes = [
                {**n, "properties": filter_biography_properties(n.get("properties"), n.get("labels"))}
                for n in graph_nodes
                if set(n.get("labels") or []) & BIOGRAPHY_ALLOWED_NEIGHBOR_LABELS
            ]
            allowed_nids = {n["id"] for n in graph_nodes}
            graph_edges = [e for e in graph_edges if e.get("source") in allowed_nids and e.get("target") in allowed_nids]

    component_item_id_set = set(enrichment.get("component_item_ids") or [])
    route_stage_id_set = set(enrichment.get("route_stage_ids") or [])
    bio_node_id_set = set(enrichment.get("biography_node_ids") or [])

    yield emit_stage_end(
        "graph",
        "completed",
        d4,
        {
            "cypher": cypher_query,
            "cypher_row_count": len(cypher_rows),
            "node_count": len(graph_nodes),
            "relationship_count": len(graph_edges),
            "intent": intent,
            "fulltext_used": bool(subgraph.get("fulltext_used")),
            "fulltext_indexes": subgraph.get("fulltext_indexes") or [],
            "related_item_count": len(enrichment.get("semua_item_terkait") or []),
            "route_stage_count": len(enrichment.get("tahapan_rute") or []),
            "sample_nodes": [n["display_name"] for n in graph_nodes[:8]],
        },
    ), None

    # Deferred Scope Rejection: ONLY reject if Neo4j retrieval is genuinely empty AND classifier marked out-of-scope
    if soft_out_of_scope and not cypher_rows and not graph_nodes:
        yield emit_stage_start("rerank", "Reranking Results"), None
        yield emit_stage_end("rerank", "skipped", 0.0, {"reason": "Skipped: Neo4j retrieval empty and topic out of scope."}), None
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
    # STAGE 5: Reranking Results (Hybrid Score + Component-Aware Boost)
    # ------------------------------------------------------------------
    yield emit_stage_start("rerank", "Reranking Results"), None
    t0 = time.perf_counter()

    vec_score_map = {c["id"]: float(c["cosine_score"]) for c in vector_candidates}
    merged_candidates: dict[str, dict[str, Any]] = {}

    for vc in vector_candidates:
        if is_bio_intent and not (set(vc.get("labels") or []) & BIOGRAPHY_ALLOWED_NEIGHBOR_LABELS):
            continue
        vc_props = format_node_properties_by_label(vc["properties"], vc.get("labels"), intent=intent)
        merged_candidates[vc["id"]] = {
            "id": vc["id"],
            "name": vc["display_name"],
            "labels": vc["labels"],
            "properties": vc_props,
            "cosine_score": vc["cosine_score"],
            "graph_match": 0.0,
            "source": "vector",
        }

    for gn in graph_nodes:
        nid = gn["id"]
        raw_match = float(gn.get("match_score") or 0.0)
        ft_sc = float(ft_score_map.get(nid) or gn.get("ft_score") or 0.0)
        if raw_match > 0 or ft_sc > 0:
            norm_graph = min(1.0, max(raw_match / 12.0, min(1.0, ft_sc / 4.0)))
        elif nid in component_item_id_set:
            norm_graph = 0.72
        elif nid in route_stage_id_set:
            norm_graph = 0.56
        elif is_bio_intent and nid in bio_node_id_set:
            norm_graph = 0.52
        else:
            norm_graph = 0.18
        gn_props = format_node_properties_by_label(gn["properties"], gn.get("labels"), intent=intent)
        if nid in merged_candidates:
            merged_candidates[nid]["graph_match"] = max(merged_candidates[nid]["graph_match"], norm_graph)
            merged_candidates[nid]["properties"] = gn_props
            merged_candidates[nid]["source"] = "hybrid"
        else:
            merged_candidates[nid] = {
                "id": nid,
                "name": gn["display_name"],
                "labels": gn["labels"],
                "properties": gn_props,
                "cosine_score": vec_score_map.get(nid),
                "graph_match": norm_graph,
                "source": (
                    "biography"
                    if (is_bio_intent and nid in bio_node_id_set)
                    else "multihop"
                    if (nid in component_item_id_set or nid in route_stage_id_set)
                    else "graph"
                ),
            }

    q_mention_low = f"{question} {rewritten}".lower()
    reranked_list: list[dict[str, Any]] = []
    for item in merged_candidates.values():
        cos = item["cosine_score"]
        g_score = item["graph_match"]
        nid = item["id"]
        lbl_set = set(item.get("labels") or [])
        is_exact = nid in exact_match_id_set
        exact_sc = float(exact_score_map.get(nid) or 0.0)

        # Real transparent scoring: combine cosine similarity (if available) + graph match
        if cos is not None:
            final_score = round(0.55 * max(0.0, cos) + 0.45 * g_score, 4)
            if nid in component_item_id_set:
                final_score = max(final_score, round(g_score, 4))
        else:
            final_score = round(g_score, 4)

        # Boost explicitly named entities so primary targets (:Hero {name:'Kris'}, etc.) ALWAYS outrank incidental mentions
        iname_low = str(item.get("name") or "").strip().lower()
        name_mentioned = bool(iname_low and len(iname_low) >= 3 and re.search(rf"\b{re.escape(iname_low)}\b", q_mention_low))
        if is_exact:
            final_score = round(min(1.0, max(final_score, 0.85) + 0.15), 4)
        elif name_mentioned:
            final_score = round(min(1.0, final_score + 0.20), 4)

        # Priority tier ensures exact primary entities (:Hero, :Boss, :DarkWorldNPC, :LightWorldNPC, :Item) rank #1
        if is_exact and (lbl_set & {"Hero"}):
            entity_tier = 4
        elif is_exact and (lbl_set & {"Boss", "DarkWorldNPC", "LightWorldNPC", "Enemy"}):
            entity_tier = 3
        elif is_exact:
            entity_tier = 2
        elif name_mentioned and (lbl_set & (CHARACTER_LABELS | {"Item"})):
            entity_tier = 1
        else:
            entity_tier = 0

        selected = final_score >= RERANK_THRESHOLD
        reranked_list.append({
            "id": nid,
            "name": item["name"],
            "labels": item["labels"],
            "properties": item["properties"],
            "cosine_score": cos,
            "relevance_score": final_score,
            "exact_match": is_exact,
            "_entity_tier": entity_tier,
            "_exact_score": exact_sc,
            "status": "selected" if selected else "rejected",
            "source": item["source"],
        })

    reranked_list.sort(
        key=lambda x: (x["_entity_tier"], x["_exact_score"], x["relevance_score"]),
        reverse=True,
    )
    selected_items = [x for x in reranked_list if x["status"] == "selected"][:12]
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
    # STAGE 6: Preparing Your Answer (Structured Multi-Hop JSON + Strict Groq Prompt)
    # ------------------------------------------------------------------
    yield emit_stage_start("prepare", "Preparing Your Answer"), None
    t0 = time.perf_counter()

    references: list[dict[str, Any]] = []
    enriched_by_id = {e["node_id"]: e for e in (enrichment.get("entities") or []) if e.get("node_id")}

    # Map 1-hop relationships as fallback when an entity was not in primary seed enrichment
    node_name_map = {n["id"]: n["display_name"] for n in graph_nodes}
    rel_map: dict[str, list[dict[str, Any]]] = {}
    for e in graph_edges:
        s_name = node_name_map.get(e["source"], "")
        t_name = node_name_map.get(e["target"], "")
        if s_name and t_name:
            rel_map.setdefault(e["source"], []).append({"direction": "OUT", "type": e["type"], "neighbor_name": t_name})
            rel_map.setdefault(e["target"], []).append({"direction": "IN", "type": e["type"], "neighbor_name": s_name})

    entitas_utama_payload: list[dict[str, Any]] = []
    for item in selected_items:
        nid = item["id"]
        lbl = ":".join(item["labels"]) if item["labels"] else "Entity"
        # Label-aware property filtering: :Hero/:NPC ALWAYS preserve lore/species/role/personality even alongside :Item
        ent_props = format_node_properties_by_label(item["properties"], item["labels"], intent=intent)
        info = _summarize_properties(ent_props)
        enr = enriched_by_id.get(nid)
        rels_for_ent = (enr.get("relasi_terkait") if enr else None) or rel_map.get(nid, [])[:10]
        rels_preview = "; ".join(
            f"{'->' if r.get('direction') == 'OUT' else '<-'}[:{r.get('type')}] {r.get('neighbor_name')}"
            for r in rels_for_ent[:6]
        )

        if is_bio_intent:
            entitas_utama_payload.append({
                "node_id": nid,
                "labels": item["labels"],
                "name": item["name"],
                "relevance_score": item["relevance_score"],
                "properties": ent_props,
                "relasi_terkait": rels_for_ent[:16],
            })
        elif is_general_entity_intent:
            entry: dict[str, Any] = {
                "node_id": nid,
                "labels": item["labels"],
                "name": item["name"],
                "relevance_score": item["relevance_score"],
                "properties": ent_props,
                "relasi_terkait": rels_for_ent[:16],
            }
            if enr and enr.get("daftar_item_terkait"):
                entry["perlengkapan_terkait"] = enr["daftar_item_terkait"]
            entitas_utama_payload.append(entry)
        elif is_item_intent:
            entry = {
                "node_id": nid,
                "labels": item["labels"],
                "name": item["name"],
                "relevance_score": item["relevance_score"],
                "properties": ent_props,
                "relasi_terkait": rels_for_ent[:10],
            }
            if enr and enr.get("shops_and_prices"):
                entry["shops_and_prices"] = enr["shops_and_prices"]
            if enr and enr.get("daftar_item_terkait"):
                entry["daftar_item_terkait"] = enr["daftar_item_terkait"]
            entitas_utama_payload.append(entry)
        else:
            entry = {
                "node_id": nid,
                "labels": item["labels"],
                "name": item["name"],
                "relevance_score": item["relevance_score"],
                "properties": ent_props,
                "relasi_terkait": rels_for_ent[:14],
            }
            if enr and enr.get("daftar_item_terkait"):
                entry["daftar_item_terkait"] = enr["daftar_item_terkait"]
            if enr and enr.get("tahapan_rute"):
                entry["tahapan_rute"] = enr["tahapan_rute"]
            entitas_utama_payload.append(entry)

        references.append({
            "node_id": nid,
            "node_label": lbl,
            "source_name": item["name"],
            "relation_to_question": (
                f"Entitas {lbl} relevan (skor {item['relevance_score']:.2f})"
                if lang_code == "id"
                else f"Relevant {lbl} entity (score {item['relevance_score']:.2f})"
            ),
            "relevant_info": info or (rels_preview or lbl),
            "score": item["relevance_score"],
        })

    # Structured Neo4j JSON payload tailored to intent (bounded well within Groq TPM limits)
    if is_bio_intent:
        neo4j_payload: dict[str, Any] = {
            "intent": "character_biography",
            "entitas_utama": entitas_utama_payload[:8],
        }
    elif is_general_entity_intent:
        neo4j_payload = {
            "intent": "general_entity",
            "entitas_utama": entitas_utama_payload[:8],
            "perlengkapan_terkait": (enrichment.get("semua_item_terkait") or [])[:12],
        }
    elif is_item_intent:
        neo4j_payload = {
            "intent": "item_and_crafting",
            "entitas_utama": entitas_utama_payload[:8],
            "semua_item_terkait": (enrichment.get("semua_item_terkait") or [])[:15],
        }
    else:
        neo4j_payload = {
            "intent": intent,
            "cypher_query_results": cypher_rows[:15],
            "entitas_utama": entitas_utama_payload[:8],
            "semua_item_terkait": (enrichment.get("semua_item_terkait") or [])[:15],
            "tahapan_rute": (enrichment.get("tahapan_rute") or [])[:12],
        }
    context_block = json.dumps(neo4j_payload, ensure_ascii=False, default=str)[:10500]
    has_evidence = bool(
        cypher_rows
        or selected_items
        or neo4j_payload.get("semua_item_terkait")
        or neo4j_payload.get("perlengkapan_terkait")
        or neo4j_payload.get("tahapan_rute")
    )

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
            "Jawab secara alami, jelas, terstruktur (Markdown rapi), dan mudah dibaca dalam Bahasa Indonesia. "
            "JANGAN gunakan tag HTML mentah seperti <br>, <br/>, <p>, atau <div> di mana pun termasuk di dalam sel tabel Markdown; "
            "pisahkan beberapa poin di dalam sel tabel dengan titik koma ';' atau buat daftar bullet/bernomor di bawah tabel. "
            "DILARANG KERAS mencetak nama properti/field internal database (seperti exact_location, acquisition_method, stat_bonus, "
            "crafting_recipe, combat_guide, pacifist_defeat_guide, violent_defeat_guide, how_to_find_or_unlock, light_world_form, "
            "dark_world_status, atau nilai mentah 'null') di dalam jawaban; gunakan istilah bahasa Indonesia yang wajar "
            "(seperti Lokasi, Cara Mendapatkan, Efek, Bonus Stat, Harga, Kepribadian, Latar Belakang). "
            "Jika informasi tertentu yang ditanyakan pengguna tidak tersedia pada konteks graf, nyatakan secara ringkas dan alami tanpa mendaftar field kosong."
            if lang_code == "id"
            else "Answer naturally, clearly, and accurately in well-structured English (clean Markdown). "
            "DO NOT use raw HTML tags such as <br>, <br/>, <p>, or <div> anywhere including inside Markdown table cells; "
            "separate multiple points in a table cell with '; ' or put detailed lists below the table. "
            "NEVER print raw internal database property names (such as exact_location, acquisition_method, stat_bonus, crafting_recipe, "
            "combat_guide, pacifist_defeat_guide, how_to_find_or_unlock, or raw 'null') in the answer; use natural human labels. "
            "If a specific detail the user asked for is missing from the graph context, state it briefly and naturally without listing empty fields."
        )
        if is_bio_intent:
            ans_sys = (
                f"Anda adalah asisten AI ensiklopedia karakter game Deltarune (DeltaAIG — Mode Biografi Karakter). {ans_lang_instr}\n"
                "ATURAN WAJIB MODE BIOGRAFI KARAKTER:\n"
                "1. Sajikan biografi karakter secara mendalam dan alami berdasarkan konteks graf: identitas, nama asli, julukan/alias, "
                "spesies, dunia asal, peran, kepribadian, wujud di Light World & Dark World, keluarga dan hubungan sosial, manifestasi, "
                "perjalanan ke Dark World, kemunculan chapter, lokasi terkait, tema musik, serta kisah/lore.\n"
                "2. LARANGAN TEGAS: DILARANG KERAS membahas, menyebutkan, atau membocorkan cara mengalahkan karakter/boss, panduan duel/pertarungan "
                "(ACT/FIGHT/Pacify/Spare), statistik tempur (HP, Attack, Defense), daftar skill/spell/equipment tempur, rekomendasi item, "
                "hadiah/drop pertarungan, maupun langkah/kunci membuka boss.\n"
                "3. Gunakan HANYA fakta yang ada pada konteks graf. Dilarang mengarang fakta di luar konteks."
            )
        elif is_general_entity_intent:
            ans_sys = (
                f"Anda adalah asisten AI ensiklopedia lengkap game Deltarune (DeltaAIG — Mode Profil Entitas Lengkap). {ans_lang_instr}\n"
                "ATURAN WAJIB MODE PROFIL ENTITAS LENGKAP:\n"
                "1. Sajikan profil menyeluruh tentang entitas/karakter yang ditanyakan berdasarkan konteks graf: identitas, spesies, dunia asal, "
                "peran dalam cerita, kepribadian, latar belakang/lore, hubungan keluarga & teman, kemunculan chapter & lokasi, tema musik, "
                "serta perlengkapan/senjata/spell atau gaya bertarung yang terhubung di graf.\n"
                "2. Gunakan HANYA fakta yang tersedia pada konteks graf. Jangan mengarang fakta tambahan dan jangan menampilkan nama properti teknis mentah."
            )
        elif is_boss_intent:
            ans_sys = (
                f"Anda adalah asisten AI panduan Boss & Enemy game Deltarune (DeltaAIG — Mode Panduan Bos & Musuh). {ans_lang_instr}\n"
                "ATURAN WAJIB MODE PANDUAN BOS & MUSUH:\n"
                "1. Jabarkan secara lengkap dan terstruktur berdasarkan konteks graf: statistik tempur (HP, Attack, Defense), lokasi, "
                "langkah menemukan/membuka boss beserta seluruh item prasyarat & komponennya (lokasi dan cara mendapatkan tiap komponen), "
                "strategi jalur pasifis/spare, strategi jalur agresif/violent, aksi/pola serangan, rekomendasi item, hadiah/drop, dan urutan tahapan rute.\n"
                "2. Gunakan HANYA fakta dari konteks graf; jangan mengarang angka stat, lokasi, item, atau strategi."
            )
        elif is_item_intent:
            ans_sys = (
                f"Anda adalah asisten AI ensiklopedia Item & Crafting game Deltarune (DeltaAIG — Mode Item & Crafting). {ans_lang_instr}\n"
                "ATURAN WAJIB MODE ITEM & CRAFTING:\n"
                "1. Fokus jawab secara akurat berdasarkan konteks graf mengenai item/perlengkapan yang ditanyakan: lokasi spesifik, cara mendapatkan, "
                "harga & penjual dari toko, bonus stat, efek, cara penggunaan, resep crafting/fusi, serta karakter/boss/puzzle yang terhubung.\n"
                "2. Jika terdapat karakter/NPC dalam konteks graf yang relevan dengan pertanyaan, jelaskan perannya secara alami (misalnya sebagai penjual, pengguna, atau pembuat item).\n"
                "3. Gunakan HANYA fakta dari konteks graf; jangan mengarang harga, nama toko, lokasi, atau bonus stat."
            )
        else:
            ans_sys = (
                f"Anda adalah asisten AI ensiklopedia Cerita, Rute, & Puzzle game Deltarune (DeltaAIG — Mode Rute & Cerita). {ans_lang_instr}\n"
                "ATURAN WAJIB MODE RUTE & CERITA:\n"
                "1. Jabarkan alur cerita, urutan tahapan rute, solusi puzzle, catatan rute, serta entitas/item/lokasi terkait berdasarkan konteks graf.\n"
                "2. Gunakan HANYA fakta yang tercantum pada konteks graf; dilarang mengarang langkah rute, lokasi, atau lore."
            )
        ans_user = (
            f"PERTANYAAN PENGGUNA:\n{question}\n\n"
            f"REWRITTEN STANDALONE QUERY:\n{rewritten}\n\n"
            f"PAYLOAD JSON HASIL QUERY NEO4J:\n{context_block}"
        )

        answer_chunks: list[str] = []
        stream_buf = ""
        try:
            client = _get_groq()
            stream = client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[{"role": "system", "content": ans_sys}, {"role": "user", "content": ans_user}],
                temperature=0.2,
                max_completion_tokens=1600,
                reasoning_effort=settings.GROQ_REASONING_EFFORT,
                stream=True,
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    answer_chunks.append(delta)
                    stream_buf += delta
                    # Hold trailing partial HTML tag like "<", "<b", "<br", "<br/" across chunks
                    hold_idx = stream_buf.rfind("<")
                    if hold_idx != -1 and len(stream_buf) - hold_idx <= 8 and ">" not in stream_buf[hold_idx:]:
                        emit_part = stream_buf[:hold_idx]
                        stream_buf = stream_buf[hold_idx:]
                    else:
                        emit_part = stream_buf
                        stream_buf = ""
                    if emit_part:
                        clean_emit = re.sub(r"\s*(?:<br\s*/?>|&lt;br\s*/?&gt;)\s*", "; ", emit_part, flags=re.IGNORECASE)
                        if clean_emit:
                            yield _stage_event("token", {"delta": clean_emit}), None
            if stream_buf:
                clean_tail = re.sub(r"\s*(?:<br\s*/?>|&lt;br\s*/?&gt;)\s*", "; ", stream_buf, flags=re.IGNORECASE)
                if clean_tail:
                    yield _stage_event("token", {"delta": clean_tail}), None
            answer_text = _strip_html_br("".join(answer_chunks).strip())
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

    # Build focused relevant subgraph (max 1-2 hops, LIMIT 35 rels for clean & fast NeoVis rendering)
    if is_bio_intent:
        bio_ids = enrichment.get("biography_node_ids") or [n["id"] for n in graph_nodes if n.get("id")]
        relevant_graph = {
            "nodes": graph_nodes,
            "edges": graph_edges[:NEOVIS_MAX_RELS],
            "node_ids": bio_ids,
            "cypher": enrichment.get("cypher") or cypher_query,
            "intent": "character_biography",
        }
        selected_ids = bio_ids
    elif (is_boss_intent or is_item_intent or is_general_entity_intent) and enrichment.get("focused_node_ids"):
        focused_ids = enrichment["focused_node_ids"]
        relevant_graph = {
            "nodes": enrichment.get("focused_nodes") or graph_nodes,
            "edges": (enrichment.get("focused_edges") or graph_edges)[:NEOVIS_MAX_RELS],
            "node_ids": focused_ids,
            "cypher": enrichment.get("cypher") or cypher_query,
            "intent": intent,
        }
        selected_ids = focused_ids
    else:
        top_rel_score = selected_items[0]["relevance_score"] if selected_items else 0.0
        graph_score_floor = max(RERANK_THRESHOLD, round(top_rel_score * 0.48, 4)) if top_rel_score >= 0.55 else RERANK_THRESHOLD
        focused_items = [
            item for item in selected_items
            if item.get("relevance_score", 0.0) >= graph_score_floor or item.get("id") in component_item_id_set
        ]
        if not focused_items:
            focused_items = selected_items[:4]
        selected_ids = []
        for item in focused_items:
            if item.get("id") and item["id"] not in selected_ids:
                selected_ids.append(item["id"])
        for cid in enrichment.get("component_item_ids") or []:
            if cid not in selected_ids and len(selected_ids) < 14:
                selected_ids.append(cid)
        relevant_graph = {"nodes": [], "edges": [], "node_ids": [], "cypher": "", "intent": intent}
        if selected_ids:
            try:
                relevant_graph = fetch_relevant_subgraph(selected_ids, max_bridge_nodes=3, single_node_neighbor_limit=8)
                relevant_graph["intent"] = intent
            except Exception:
                sel_set = set(selected_ids)
                filtered_nodes = [n for n in graph_nodes if n.get("id") in sel_set]
                filtered_edges = [
                    e for e in graph_edges if e.get("source") in sel_set and e.get("target") in sel_set
                ][:NEOVIS_MAX_RELS]
                relevant_graph = {
                    "nodes": filtered_nodes,
                    "edges": filtered_edges,
                    "node_ids": [n["id"] for n in filtered_nodes],
                    "cypher": cypher_query,
                    "intent": intent,
                }

    total_ms = round((time.perf_counter() - pipeline_start) * 1000, 1)
    yield emit_stage_end(
        "done",
        "completed",
        0.0,
        {
            "total_duration_ms": total_ms,
            "reference_count": len(references),
            "intent": intent,
            "relevant_graph_nodes": len(relevant_graph.get("nodes") or []),
            "relevant_graph_edges": len(relevant_graph.get("edges") or []),
            "status": "success",
        },
    ), None

    final_payload = {
        "answer": answer_text,
        "intent": intent,
        "rewritten_query": rewritten,
        "cypher_query": cypher_query,
        "pipeline_trace": trace_records,
        "references": references,
        "follow_ups": follow_ups,
        "graph": {
            "nodes": relevant_graph.get("nodes") or [],
            "edges": relevant_graph.get("edges") or [],
            "cypher": relevant_graph.get("cypher") or cypher_query,
            "node_ids": relevant_graph.get("node_ids") or selected_ids,
            "intent": intent,
        },
        "total_duration_ms": total_ms,
    }
    yield _stage_event("final", final_payload), final_payload
