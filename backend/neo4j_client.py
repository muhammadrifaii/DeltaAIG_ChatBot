"""Neo4j Desktop driver wrapper with parameterized Cypher, schema inspection, and graph serialization."""
from __future__ import annotations

import logging
import re
import threading
import time
import zlib
from typing import Any

from neo4j import GraphDatabase, READ_ACCESS, unit_of_work
from neo4j.exceptions import AuthError, Neo4jError, ServiceUnavailable
from neo4j.graph import Node as Neo4jNode, Path as Neo4jPath, Relationship as Neo4jRelationship

from config import settings

logger = logging.getLogger("deltaaig.neo4j")
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("[%(levelname)s] %(name)s: %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)


class Neo4jConnectionError(Exception):
    """Raised when Neo4j is offline, unreachable, or authentication fails."""


class Neo4jQueryError(Exception):
    """Raised when Neo4j rejects or fails to execute a Cypher query (e.g. Neo.ClientError.*)."""

    def __init__(self, message: str, code: str | None = None, original_message: str | None = None):
        super().__init__(message)
        self.code = code
        self.original_message = original_message or message


class CypherValidationError(Exception):
    """Raised when a generated Cypher query violates read-only safety rules."""


_driver_lock = threading.Lock()
_driver_instance = None
_schema_lock = threading.Lock()
_schema_cache: dict[str, Any] = {"at": 0.0, "value": None}
_fulltext_lock = threading.Lock()
_fulltext_cache: dict[str, Any] = {"at": 0.0, "index_name": None}

# Lucene special characters: + - && || ! ( ) { } [ ] ^ " ~ * ? : \ /
_LUCENE_SPECIAL_RE = re.compile(r'([+\-&|!(){}\[\]^"~*?:\\/])')
_LUCENE_BOOL_RE = re.compile(r"\b(?:AND|OR|NOT)\b")

# ------------------------------------------------------------------
# 15-Label Schema & 4-Mode Intent Filtering Constants
# ------------------------------------------------------------------
CORE_15_LABELS: frozenset[str] = frozenset({
    "Hero",
    "DarkWorldNPC",
    "LightWorldNPC",
    "Boss",
    "Enemy",
    "Chapter",
    "DarkWorld",
    "LightWorld",
    "Lore",
    "Item",
    "Spell",
    "Puzzle",
    "Route",
    "RouteStage",
    "OST",
})

CHARACTER_LABELS: frozenset[str] = frozenset({
    "Hero",
    "DarkWorldNPC",
    "LightWorldNPC",
    "Boss",
    "Enemy",
})

BIOGRAPHY_PROPERTY_WHITELIST: frozenset[str] = frozenset({
    "name",
    "real_name",
    "species",
    "world",
    "role",
    "personality",
    "light_world_form",
    "lore",
    "entered_dark_world",
    "dark_world_status",
    "dark_world_appearance",
    "aliases",
})

# Context fields allowed ONLY on non-character neighbor nodes (Chapter, DarkWorld, LightWorld, Lore, OST)
BIOGRAPHY_NEIGHBOR_EXTRA_FIELDS: frozenset[str] = frozenset({
    "title",
    "number",
    "region",
    "summary",
    "story_summary",
    "description",
    "category",
    "chapter",
})

COMBAT_PROPERTY_BLACKLIST: frozenset[str] = frozenset({
    "hp",
    "attack",
    "defense",
    "combat_guide",
    "pacifist_defeat_guide",
    "violent_defeat_guide",
    "spare_guide",
    "violent_guide",
    "how_to_find_or_unlock",
    "act_commands",
    "attack_patterns",
    "recommended_items",
    "reward",
    "boss_type",
    "defeat_guide",
    "unlock_summary",
})

BIOGRAPHY_ALLOWED_RELS: tuple[str, ...] = (
    "FRIEND_OF",
    "FAMILY_OF",
    "MANIFESTS_AS",
    "ENTERED_DARK_WORLD",
    "APPEARS_IN",
    "LOCATED_IN",
    "HAS_THEME",
)

BIOGRAPHY_EXCLUDED_RELS: tuple[str, ...] = (
    "DROPS",
    "REQUIRES_ITEM",
    "DEFEATS_SECRET_BOSS",
    "CAN_EQUIP",
    "CAN_CAST",
    "CRAFTS",
    "CRAFTED_FROM",
    "SELLS",
    "RECRUITS",
    "REWARDS",
    "GIVES",
)

BOSS_GUIDE_RELS: tuple[str, ...] = (
    "REQUIRES_ITEM",
    "DROPS",
    "RECRUITS",
    "LOCATED_IN",
    "CRAFTED_FROM",
    "REWARDS",
    "APPEARS_IN",
    "HAS_THEME",
)

ITEM_CRAFTING_RELS: tuple[str, ...] = (
    "SELLS",
    "CRAFTS",
    "CRAFTED_FROM",
    "DROPS",
    "GIVES",
    "CAN_EQUIP",
    "REQUIRES_ITEM",
    "REWARDS",
    "LOCATED_IN",
)

BIOGRAPHY_ALLOWED_NEIGHBOR_LABELS: frozenset[str] = frozenset({
    "Hero",
    "DarkWorldNPC",
    "LightWorldNPC",
    "Boss",
    "Enemy",
    "Chapter",
    "DarkWorld",
    "LightWorld",
    "OST",
    "Lore",
})

FULLTEXT_INDEX_CHARACTER = "deltarune_character_ft"
FULLTEXT_INDEX_GUIDE = "deltarune_guide_ft"
NEOVIS_MAX_RELS = 35


HERO_NPC_BIO_FIELDS: frozenset[str] = frozenset({
    "name",
    "real_name",
    "species",
    "world",
    "role",
    "personality",
    "light_world_form",
    "lore",
    "entered_dark_world",
    "dark_world_status",
    "dark_world_appearance",
    "aliases",
})

ITEM_SCHEMA_FIELDS: frozenset[str] = frozenset({
    "name",
    "category",
    "stat_bonus",
    "effect",
    "exact_location",
    "acquisition_method",
    "usage_instruction",
    "crafting_recipe",
    "aliases",
    "chapter",
})

BOSS_ENEMY_GAMEPLAY_FIELDS: frozenset[str] = frozenset({
    "boss_type",
    "enemy_type",
    "hp",
    "attack",
    "defense",
    "how_to_find_or_unlock",
    "pacifist_defeat_guide",
    "violent_defeat_guide",
    "spare_guide",
    "violent_guide",
    "act_commands",
    "attack_patterns",
    "recommended_items",
    "reward",
    "combat_guide",
    "chapter",
})

OTHER_LABEL_SCHEMA_FIELDS: frozenset[str] = frozenset({
    "name",
    "title",
    "number",
    "region",
    "summary",
    "story_summary",
    "lore",
    "description",
    "effect",
    "tp_cost",
    "solution",
    "detailed_steps",
    "navigation_guide",
    "notes",
    "stage_name",
    "step_order",
    "requirement",
    "outcome",
    "composer",
    "category",
    "chapter",
    "aliases",
})


def filter_biography_properties(
    props: dict[str, Any] | None,
    labels: list[str] | set[str] | None = None,
) -> dict[str, Any]:
    """Return ONLY whitelisted biography properties, strictly blocking all combat/stat/unlock fields."""
    if not props:
        return {}
    lbl_set = set(labels or [])
    is_non_char_neighbor = bool(lbl_set) and not bool(lbl_set & CHARACTER_LABELS)
    allowed = (
        BIOGRAPHY_PROPERTY_WHITELIST | BIOGRAPHY_NEIGHBOR_EXTRA_FIELDS
        if is_non_char_neighbor
        else BIOGRAPHY_PROPERTY_WHITELIST
    )
    return {
        k: v
        for k, v in props.items()
        if k in allowed and k not in COMBAT_PROPERTY_BLACKLIST and v not in (None, "", [])
    }


def format_node_properties_by_label(
    props: dict[str, Any] | None,
    labels: list[str] | set[str] | None = None,
    intent: str = "character_biography",
) -> dict[str, Any]:
    """Label-aware property selector so Hero/NPC never lose lore/personality even alongside Item nodes.

    - :Hero / :DarkWorldNPC / :LightWorldNPC -> always keep bio/identity fields (`name`, `real_name`,
      `species`, `world`, `role`, `personality`, `light_world_form`, `lore`, `entered_dark_world`,
      `dark_world_status`, `dark_world_appearance`, `aliases`); add `combat_guide` ONLY in gameplay/general modes.
    - :Boss / :Enemy -> always keep identity/lore fields; add `boss_type`/`enemy_type` + stats & guides
      ONLY when not in strict `character_biography` mode (and combat stats/guides in gameplay/general modes).
    - :Item -> keep `name`, `category`, `stat_bonus`, `effect`, `exact_location`, `acquisition_method`,
      `usage_instruction`, `crafting_recipe`, `aliases`, `chapter`.
    - Other 15-schema labels -> keep clean non-empty schema fields without leaking combat stats in biography mode.
    """
    if not props:
        return {}

    strict_bio = intent == "character_biography"
    if strict_bio:
        return filter_biography_properties(props, labels)

    include_gameplay = intent in ("boss_and_enemy_guide", "general_entity")
    lbl_set = set(labels or [])
    allowed: set[str] = set()

    if lbl_set & {"Hero", "DarkWorldNPC", "LightWorldNPC"}:
        allowed |= set(HERO_NPC_BIO_FIELDS)
        if include_gameplay:
            allowed.add("combat_guide")

    if lbl_set & {"Boss", "Enemy"}:
        allowed |= set(HERO_NPC_BIO_FIELDS)
        allowed |= {"boss_type", "enemy_type", "chapter"}
        if include_gameplay or intent == "route_and_story":
            allowed |= set(BOSS_ENEMY_GAMEPLAY_FIELDS)

    if "Item" in lbl_set:
        allowed |= set(ITEM_SCHEMA_FIELDS)

    if not allowed or (lbl_set - CHARACTER_LABELS - {"Item"}):
        allowed |= set(OTHER_LABEL_SCHEMA_FIELDS)

    return {
        k: v
        for k, v in props.items()
        if k in allowed and v not in (None, "", [])
    }


def is_biography_relationship_allowed(
    rel_type: str,
    src_labels: list[str] | set[str],
    dst_labels: list[str] | set[str],
) -> bool:
    """Allow ONLY social/lore biography relationships: FRIEND_OF, FAMILY_OF, MANIFESTS_AS,
    ENTERED_DARK_WORLD, APPEARS_IN, LOCATED_IN, HAS_THEME, and INVOLVES (connected to :Lore)."""
    rt = str(rel_type or "").upper()
    if rt in BIOGRAPHY_EXCLUDED_RELS:
        return False
    if rt in BIOGRAPHY_ALLOWED_RELS:
        return True
    if rt == "INVOLVES" and ("Lore" in src_labels or "Lore" in dst_labels):
        return True
    return False


def sanitize_lucene_query(raw_query: str) -> str:
    """Sanitize Lucene special characters so Neo4j Full-Text Index never throws syntax errors."""
    if not raw_query:
        return ""
    cleaned = _LUCENE_SPECIAL_RE.sub(" ", str(raw_query))
    cleaned = _LUCENE_BOOL_RE.sub(lambda m: m.group(0).lower(), cleaned)
    tokens = [tok for tok in cleaned.split() if len(tok) >= 1]
    return " ".join(tokens[:16]).strip()


def _discover_fulltext_indexes(refresh: bool = False) -> list[str]:
    """Discover ONLINE node Full-Text Indexes (prioritizing deltarune_character_ft & deltarune_guide_ft)."""
    with _fulltext_lock:
        if not refresh and (time.monotonic() - _fulltext_cache["at"] < 300) and _fulltext_cache.get("index_names") is not None:
            return _fulltext_cache["index_names"]
        found: list[str] = []
        try:
            rows = run_read_cypher(
                "SHOW INDEXES YIELD name, type, entityType, state "
                "WHERE type = 'FULLTEXT' AND entityType = 'NODE' AND state = 'ONLINE' "
                "RETURN name LIMIT 10",
                max_rows=10,
            )
            names = [str(r.get("name") or "") for r in rows if r.get("name")]
            for preferred in (FULLTEXT_INDEX_CHARACTER, FULLTEXT_INDEX_GUIDE):
                if preferred in names:
                    found.append(preferred)
            if not found and names:
                found = names[:2]
        except Exception:
            found = []
        _fulltext_cache.update({"at": time.monotonic(), "index_names": found, "index_name": found[0] if found else None})
        return found


def search_fulltext_seed_ids(
    raw_query: str,
    limit: int = 16,
    intent: str | None = None,
) -> tuple[list[tuple[str, float]], list[str]]:
    """Query Neo4j Full-Text Indexes ('deltarune_character_ft' & 'deltarune_guide_ft') with Lucene sanitization.

    Returns ([(elementId, max_score), ...], [index_names_that_matched]).
    """
    available = _discover_fulltext_indexes()
    if not available:
        return [], []
    lucene_q = sanitize_lucene_query(raw_query)
    if not lucene_q:
        return [], []

    # Select which fulltext indexes to query based on intent
    if intent == "character_biography" and FULLTEXT_INDEX_CHARACTER in available:
        target_indexes = [FULLTEXT_INDEX_CHARACTER]
    else:
        target_indexes = list(available)

    scores_by_id: dict[str, float] = {}
    indexes_hit: list[str] = []
    for idx_name in target_indexes:
        try:
            rows = run_read_cypher(
                "CALL db.index.fulltext.queryNodes($index_name, $q) YIELD node, score "
                "RETURN elementId(node) AS id, score ORDER BY score DESC LIMIT $limit",
                {"index_name": idx_name, "q": lucene_q, "limit": limit},
                max_rows=limit,
            )
            if rows:
                indexes_hit.append(idx_name)
                for r in rows:
                    nid = str(r.get("id") or "")
                    sc = float(r.get("score") or 0.0)
                    if nid:
                        scores_by_id[nid] = max(scores_by_id.get(nid, 0.0), sc)
        except Exception as exc:
            logger.warning("Full-Text index '%s' query skipped: %s", idx_name, exc)

    ranked = sorted(scores_by_id.items(), key=lambda kv: kv[1], reverse=True)[:limit]
    return ranked, indexes_hit


def get_driver():
    global _driver_instance
    if not settings.NEO4J_PASSWORD or settings.NEO4J_PASSWORD == "isi_password_database":
        raise Neo4jConnectionError(
            "NEO4J_PASSWORD belum diisi pada file .env."
        )
    with _driver_lock:
        if _driver_instance is None:
            _driver_instance = GraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(settings.NEO4J_USERNAME, settings.NEO4J_PASSWORD),
                connection_timeout=6.0,
                max_connection_lifetime=600,
            )
        return _driver_instance


def reset_driver() -> None:
    global _driver_instance
    with _driver_lock:
        if _driver_instance is not None:
            try:
                _driver_instance.close()
            except Exception:
                pass
            _driver_instance = None


def _map_neo4j_exception(exc: Exception, cypher: str | None = None) -> Exception:
    """Distinguish network/auth errors from Cypher query errors and log exact Neo4j diagnostics."""
    snippet = " ".join((cypher or "").split())[:220]
    if isinstance(exc, AuthError):
        logger.error("Neo4j AuthError (%s): %s", getattr(exc, "code", "AuthError"), exc)
        return Neo4jConnectionError(
            "Autentikasi Neo4j gagal. Periksa NEO4J_USERNAME dan NEO4J_PASSWORD di file .env."
        )
    if isinstance(exc, ServiceUnavailable):
        logger.error("Neo4j ServiceUnavailable at %s: %s", settings.NEO4J_URI, exc)
        return Neo4jConnectionError(
            f"Neo4j tidak aktif atau tidak dapat dijangkau di {settings.NEO4J_URI}. "
            "Pastikan database Neo4j sudah dijalankan dan dapat diakses."
        )
    if isinstance(exc, Neo4jError):
        code = getattr(exc, "code", None) or type(exc).__name__
        raw_msg = getattr(exc, "message", None) or str(exc)
        logger.error("Neo4j Query Error [%s]: %s | Cypher: %s", code, raw_msg, snippet)
        return Neo4jQueryError(
            f"Kesalahan eksekusi Cypher Neo4j ({code}): {raw_msg}",
            code=str(code),
            original_message=str(raw_msg),
        )
    logger.error("Neo4j Unexpected Error (%s): %s | Cypher: %s", type(exc).__name__, exc, snippet)
    return Neo4jConnectionError(f"Koneksi Neo4j gagal ({type(exc).__name__}): {exc}")


def run_read_cypher(cypher: str, params: dict[str, Any] | None = None, max_rows: int | None = None) -> list[dict[str, Any]]:
    cap = max(1, min(1000, max_rows if max_rows is not None else settings.MAX_RESULT_ROWS))

    @unit_of_work(timeout=settings.QUERY_TIMEOUT_SECONDS, metadata={"app": "deltaaig-chatbot", "mode": "read"})
    def _work(tx):
        result = tx.run(cypher, params or {})
        return [record.data() for record in result.fetch(cap)]

    try:
        driver = get_driver()
        with driver.session(database=settings.NEO4J_DATABASE, default_access_mode=READ_ACCESS) as session:
            return session.execute_read(_work)
    except (Neo4jConnectionError, Neo4jQueryError):
        raise
    except Exception as exc:
        raise _map_neo4j_exception(exc, cypher=cypher) from exc


def run_raw_records(cypher: str, params: dict[str, Any] | None = None, max_rows: int = 200) -> list[Any]:
    """Execute read query and return raw Neo4j records so Node/Relationship metadata is preserved."""

    @unit_of_work(timeout=settings.QUERY_TIMEOUT_SECONDS, metadata={"app": "deltaaig-chatbot", "mode": "read"})
    def _work(tx):
        result = tx.run(cypher, params or {})
        return list(result.fetch(max_rows))

    try:
        driver = get_driver()
        with driver.session(database=settings.NEO4J_DATABASE, default_access_mode=READ_ACCESS) as session:
            return session.execute_read(_work)
    except (Neo4jConnectionError, Neo4jQueryError):
        raise
    except Exception as exc:
        raise _map_neo4j_exception(exc, cypher=cypher) from exc


def test_connection() -> dict[str, Any]:
    """Verify Neo4j Desktop connectivity and fetch database statistics without leaking credentials."""
    try:
        driver = get_driver()
        driver.verify_connectivity()

        node_count_rows = run_read_cypher("MATCH (n) RETURN count(n) AS total_nodes", max_rows=1)
        rel_count_rows = run_read_cypher("MATCH ()-[r]->() RETURN count(r) AS total_relationships", max_rows=1)

        label_rows = run_read_cypher(
            "MATCH (n) UNWIND labels(n) AS label RETURN label, count(*) AS count ORDER BY count DESC",
            max_rows=100,
        )
        rel_rows = run_read_cypher(
            "MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS count ORDER BY count DESC",
            max_rows=100,
        )

        indexes: list[dict[str, Any]] = []
        has_vector_index = False
        try:
            idx_rows = run_read_cypher("SHOW INDEXES YIELD name, type, labelsOrTypes, properties, state", max_rows=100)
            for row in idx_rows:
                idx_type = str(row.get("type") or "")
                if "VECTOR" in idx_type.upper():
                    has_vector_index = True
                indexes.append({
                    "name": row.get("name"),
                    "type": idx_type,
                    "labelsOrTypes": row.get("labelsOrTypes"),
                    "properties": row.get("properties"),
                    "state": row.get("state"),
                })
        except Exception:
            indexes = []

        return {
            "connected": True,
            "status": "connected",
            "uri": settings.NEO4J_URI,
            "database": settings.NEO4J_DATABASE,
            "total_nodes": node_count_rows[0]["total_nodes"] if node_count_rows else 0,
            "total_relationships": rel_count_rows[0]["total_relationships"] if rel_count_rows else 0,
            "labels": label_rows,
            "relationship_types": rel_rows,
            "indexes": indexes,
            "has_neo4j_vector_index": has_vector_index,
            "error": None,
        }
    except Exception as exc:
        err = exc if isinstance(exc, (Neo4jConnectionError, Neo4jQueryError)) else _map_neo4j_exception(exc)
        return {
            "connected": False,
            "status": "disconnected",
            "uri": settings.NEO4J_URI,
            "database": settings.NEO4J_DATABASE,
            "total_nodes": 0,
            "total_relationships": 0,
            "labels": [],
            "relationship_types": [],
            "indexes": [],
            "has_neo4j_vector_index": False,
            "error": str(err),
        }


def quote_ident(name: str) -> str:
    return "`" + str(name).replace("`", "``") + "`"


def _field_type(val: Any) -> str:
    if val is None:
        return "null"
    if isinstance(val, bool):
        return "boolean"
    if isinstance(val, int):
        return "integer"
    if isinstance(val, float):
        return "float"
    if isinstance(val, str):
        return "string"
    if isinstance(val, (list, tuple)):
        return "list"
    if isinstance(val, dict):
        return "map"
    return type(val).__name__.lower()


def inspect_schema(refresh: bool = False) -> dict[str, Any]:
    with _schema_lock:
        if not refresh and _schema_cache["value"] and (time.monotonic() - _schema_cache["at"] < 180):
            return _schema_cache["value"]

        labels_rows = run_read_cypher("CALL db.labels() YIELD label RETURN label ORDER BY label", max_rows=100)
        rel_rows = run_read_cypher(
            "CALL db.relationshipTypes() YIELD relationshipType RETURN relationshipType AS rel ORDER BY rel",
            max_rows=100,
        )
        labels = [r["label"] for r in labels_rows if r.get("label")]
        rel_types = [r["rel"] for r in rel_rows if r.get("rel")]

        nodes_schema = []
        for lbl in labels:
            samples = run_read_cypher(f"MATCH (n:{quote_ident(lbl)}) RETURN properties(n) AS props LIMIT 15", max_rows=15)
            prop_map: dict[str, set[str]] = {}
            for s in samples:
                for k, v in (s.get("props") or {}).items():
                    prop_map.setdefault(k, set()).add(_field_type(v))
            nodes_schema.append({
                "label": lbl,
                "properties": {k: ", ".join(sorted(v)) for k, v in sorted(prop_map.items())},
            })

        rels_schema = []
        for rtype in rel_types:
            samples = run_read_cypher(
                f"MATCH (a)-[r:{quote_ident(rtype)}]->(b) RETURN labels(a) AS src, labels(b) AS dst, keys(r) AS keys LIMIT 8",
                max_rows=8,
            )
            patterns: list[str] = []
            rprops: set[str] = set()
            for s in samples:
                rprops.update(s.get("keys") or [])
                for src_lbl in s.get("src") or ["Node"]:
                    for dst_lbl in s.get("dst") or ["Node"]:
                        p = f"(:{quote_ident(src_lbl)})-[:{quote_ident(rtype)}]->(:{quote_ident(dst_lbl)})"
                        if p not in patterns:
                            patterns.append(p)
            rels_schema.append({
                "type": rtype,
                "patterns": patterns[:6],
                "properties": sorted(rprops),
            })

        schema = {
            "database": settings.NEO4J_DATABASE,
            "nodes": nodes_schema,
            "relationships": rels_schema,
        }
        _schema_cache.update({"at": time.monotonic(), "value": schema})
        return schema


def schema_summary_text(schema: dict[str, Any]) -> str:
    lines = ["NEO4J ACTUAL SCHEMA (do not invent labels, relationships, or properties):"]
    for n in schema["nodes"]:
        props = ", ".join(f"{k} ({t})" for k, t in n["properties"].items()) or "none"
        lines.append(f"- Node :{n['label']} | props: {props}")
    for r in schema["relationships"]:
        pats = "; ".join(r["patterns"]) or "-"
        lines.append(f"- Rel :{r['type']} | patterns: {pats}")
    return "\n".join(lines)[:15000]


DISALLOWED_CYPHER = re.compile(
    r"(?i)\b(CREATE|MERGE|SET|DELETE|DETACH|REMOVE|DROP|ALTER|GRANT|DENY|REVOKE|"
    r"LOAD|FOREACH|CALL|APOC|DBMS|SHOW|USE|START|STOP|TERMINATE|"
    r"UNION|PROFILE|EXPLAIN|TRANSACTIONS|PROCEDURE|INDEX|CONSTRAINT)\b"
)


def _mask_literals(query: str) -> str:
    buf: list[str] = []
    i = 0
    n = len(query)
    while i < n:
        c = query[i]
        if c in ("'", '"', "`"):
            q = c
            buf.append(" ")
            i += 1
            closed = False
            while i < n:
                if query[i] == "\\" and q != "`":
                    i += 2
                    continue
                if query[i] == q:
                    if i + 1 < n and query[i + 1] == q:
                        i += 2
                        continue
                    i += 1
                    closed = True
                    break
                i += 1
            if not closed:
                raise CypherValidationError("Unterminated string or identifier literal in Cypher.")
        elif query.startswith("//", i) or query.startswith("/*", i):
            raise CypherValidationError("Comments are not allowed in generated Cypher.")
        else:
            buf.append(c)
            i += 1
    return "".join(buf)


def validate_read_cypher(query: str) -> str:
    q = query.strip()
    if q.startswith("```"):
        q = re.sub(r"^```(?:cypher|text)?\s*", "", q, flags=re.IGNORECASE).strip()
        q = re.sub(r"\s*```$", "", q).strip()
    if q.endswith(";"):
        q = q[:-1].strip()
    if len(q) > 5000:
        raise CypherValidationError("Cypher query exceeds maximum allowed length.")
    masked = _mask_literals(q)
    if ";" in masked or DISALLOWED_CYPHER.search(masked):
        raise CypherValidationError("Only read-only MATCH/RETURN queries are permitted.")
    if not re.match(r"^\s*(?:OPTIONAL\s+)?MATCH\b", masked, re.IGNORECASE):
        raise CypherValidationError("Cypher query must start with MATCH or OPTIONAL MATCH.")
    if not re.search(r"\bRETURN\b", masked, re.IGNORECASE):
        raise CypherValidationError("Cypher query must end with a RETURN clause.")
    return q


def _node_display_name(labels: list[str], props: dict[str, Any]) -> str:
    if "Chapter" in labels and props.get("number") is not None:
        title = props.get("title") or ""
        return f"Chapter {props.get('number')}: {title}".strip(": ")
    for key in ("name", "title", "stage_name"):
        val = props.get(key)
        if val:
            if "DarkWorld" in labels and props.get("region") and str(val) == "Cliffs":
                return f"{val} ({props['region']})"
            return str(val)
    return ":".join(labels) if labels else "Node"


def serialize_node(node: Any) -> dict[str, Any]:
    props = dict(node.items()) if hasattr(node, "items") else {}
    labels = list(getattr(node, "labels", []))
    elem_id = str(getattr(node, "element_id", getattr(node, "id", "")))
    return {
        "id": elem_id,
        "labels": labels,
        "primary_label": labels[0] if labels else "Node",
        "display_name": _node_display_name(labels, props),
        "properties": props,
    }


def serialize_rel(rel: Any) -> dict[str, Any]:
    props = dict(rel.items()) if hasattr(rel, "items") else {}
    elem_id = str(getattr(rel, "element_id", getattr(rel, "id", "")))
    start_node = getattr(rel, "start_node", None)
    end_node = getattr(rel, "end_node", None)
    source = str(getattr(start_node, "element_id", getattr(start_node, "id", ""))) if start_node else ""
    target = str(getattr(end_node, "element_id", getattr(end_node, "id", ""))) if end_node else ""
    return {
        "id": elem_id,
        "type": getattr(rel, "type", "RELATED"),
        "source": source,
        "target": target,
        "properties": props,
    }


def fetch_exact_entity_matches(
    terms: list[str],
    raw_query: str = "",
    limit: int = 8,
    intent: str | None = None,
) -> list[tuple[str, float]]:
    """Direct exact case-insensitive lookup on name / real_name / aliases so primary entities
    (e.g. :Hero {name: 'Kris'}, :LightWorldNPC {name: 'Gerson Boom'}, :Item {name: 'Broken Key B'})
    always rank #1 and never get buried under incidental description mentions."""
    candidates: list[str] = []
    for t in terms:
        clean = str(t or "").strip().lower()
        if len(clean) >= 2 and clean not in candidates:
            candidates.append(clean)
    if raw_query:
        clean_raw = re.sub(r"[^\w\s'.-]", " ", raw_query).strip().lower()
        if 2 <= len(clean_raw) <= 60 and clean_raw not in candidates:
            candidates.append(clean_raw)
    if not candidates:
        return []

    label_clause = ""
    if intent == "character_biography":
        label_clause = (
            "AND any(l IN labels(n) WHERE l IN "
            "['Hero', 'DarkWorldNPC', 'LightWorldNPC', 'Boss', 'Enemy', 'Chapter', 'DarkWorld', 'LightWorld', 'OST', 'Lore'])\n"
        )

    cypher = f"""
    MATCH (n)
    WHERE (
        toLower(coalesce(toStringOrNull(n.name), '')) IN $terms
        OR toLower(coalesce(toStringOrNull(n.real_name), '')) IN $terms
        OR (
            n.aliases IS NOT NULL AND (
                CASE
                    WHEN valueType(n.aliases) STARTS WITH 'LIST'
                        THEN any(a IN n.aliases WHERE toLower(coalesce(toStringOrNull(a), '')) IN $terms)
                    WHEN valueType(n.aliases) STARTS WITH 'STRING'
                        THEN toLower(n.aliases) IN $terms
                    ELSE false
                END
            )
        )
    )
    {label_clause}
    WITH n,
         (CASE
             WHEN toLower(coalesce(toStringOrNull(n.name), '')) IN $terms THEN 30
             WHEN toLower(coalesce(toStringOrNull(n.real_name), '')) IN $terms THEN 26
             ELSE 18
         END) +
         (CASE
             WHEN n:Hero THEN 30
             WHEN n:Boss THEN 24
             WHEN n:DarkWorldNPC OR n:LightWorldNPC THEN 22
             WHEN n:Enemy THEN 18
             WHEN n:Item OR n:Spell OR n:Puzzle OR n:DarkWorld OR n:LightWorld OR n:Route THEN 14
             ELSE 6
         END) AS exact_score
    ORDER BY exact_score DESC
    RETURN elementId(n) AS id, exact_score
    LIMIT $limit
    """
    try:
        rows = run_read_cypher(cypher, {"terms": candidates[:18], "limit": max(1, min(16, int(limit)))}, max_rows=16)
        return [(str(r["id"]), float(r["exact_score"])) for r in rows if r.get("id")]
    except Exception as exc:
        logger.warning("Exact entity lookup skipped: %s", exc)
        return []


def fetch_subgraph_by_keywords(
    keywords: list[str],
    limit_nodes: int = 24,
    raw_query: str = "",
    intent: str | None = None,
) -> dict[str, Any]:
    """Hybrid Cypher search using Exact Entity Priority + dual Neo4j Full-Text Indexes + type-safe fallback (15-label schema)."""
    clean_terms = [t.strip().lower() for t in keywords if len(t.strip()) >= 2][:16]
    exact_hits = fetch_exact_entity_matches(clean_terms, raw_query=raw_query, limit=8, intent=intent)
    exact_ids = [nid for nid, _ in exact_hits]
    exact_score_map = dict(exact_hits)

    ft_query = " ".join(clean_terms) if clean_terms else raw_query
    ft_hits, ft_indexes_hit = search_fulltext_seed_ids(ft_query, limit=min(18, limit_nodes), intent=intent)
    ft_ids = [nid for nid, _ in ft_hits]
    ft_score_map = dict(ft_hits)

    if not clean_terms and not ft_ids and not exact_ids:
        return {"nodes": [], "edges": [], "cypher": "", "fulltext_used": False, "fulltext_indexes": [], "exact_match_ids": []}

    cypher = """
    MATCH (n)
    WHERE elementId(n) IN $exact_ids OR elementId(n) IN $ft_ids OR any(term IN $terms WHERE
        any(val IN [
            n.name, n.real_name, n.title, n.stage_name, n.summary, n.lore, n.description,
            n.story_summary, n.exact_location, n.acquisition_method,
            n.usage_instruction, n.navigation_guide, n.how_to_find_or_unlock,
            n.solution, n.pacifist_defeat_guide, n.violent_defeat_guide,
            n.spare_guide, n.violent_guide, n.effect, n.personality,
            n.light_world_form, n.notes, n.crafting_recipe
        ] WHERE val IS NOT NULL AND (
            CASE
                WHEN valueType(val) STARTS WITH 'STRING' THEN toLower(val) CONTAINS term
                WHEN valueType(val) STARTS WITH 'LIST' THEN any(el IN val WHERE toLower(coalesce(toStringOrNull(el), '')) CONTAINS term)
                ELSE toLower(coalesce(toStringOrNull(val), '')) CONTAINS term
            END
        ))
        OR any(arr IN [n.aliases, n.detailed_steps, n.act_commands, n.attack_patterns] WHERE arr IS NOT NULL AND (
            CASE
                WHEN valueType(arr) STARTS WITH 'LIST' THEN any(el IN arr WHERE toLower(coalesce(toStringOrNull(el), '')) CONTAINS term)
                WHEN valueType(arr) STARTS WITH 'STRING' THEN toLower(arr) CONTAINS term
                ELSE false
            END
        ))
    )
    WITH n,
         (CASE WHEN elementId(n) IN $exact_ids THEN 40 ELSE 0 END) +
         (CASE WHEN elementId(n) IN $exact_ids AND n:Hero THEN 20
               WHEN elementId(n) IN $exact_ids AND (n:DarkWorldNPC OR n:LightWorldNPC OR n:Boss) THEN 14
               WHEN elementId(n) IN $exact_ids AND (n:Enemy OR n:Item) THEN 10
               ELSE 0 END) +
         (CASE WHEN elementId(n) IN $ft_ids THEN 6 ELSE 0 END) +
         reduce(score = 0, term IN $terms |
            score +
            CASE
                WHEN toLower(coalesce(toStringOrNull(n.name), '')) = term
                  OR toLower(coalesce(toStringOrNull(n.real_name), '')) = term
                  OR toLower(coalesce(toStringOrNull(n.title), '')) = term
                  OR (n.aliases IS NOT NULL AND valueType(n.aliases) STARTS WITH 'LIST'
                      AND any(a IN n.aliases WHERE toLower(coalesce(toStringOrNull(a), '')) = term))
                THEN 16 ELSE 0
            END +
            CASE
                WHEN toLower(coalesce(toStringOrNull(n.name), '')) CONTAINS term
                  OR toLower(coalesce(toStringOrNull(n.real_name), '')) CONTAINS term
                  OR toLower(coalesce(toStringOrNull(n.title), '')) CONTAINS term
                  OR toLower(coalesce(toStringOrNull(n.stage_name), '')) CONTAINS term
                  OR (n.aliases IS NOT NULL AND valueType(n.aliases) STARTS WITH 'LIST'
                      AND any(a IN n.aliases WHERE toLower(coalesce(toStringOrNull(a), '')) CONTAINS term))
                THEN 6 ELSE 0
            END +
            CASE
                WHEN any(val IN [
                    n.summary, n.lore, n.description, n.story_summary,
                    n.exact_location, n.acquisition_method, n.usage_instruction,
                    n.navigation_guide, n.how_to_find_or_unlock, n.notes
                ] WHERE val IS NOT NULL AND (
                    CASE
                        WHEN valueType(val) STARTS WITH 'STRING' THEN toLower(val) CONTAINS term
                        WHEN valueType(val) STARTS WITH 'LIST' THEN any(el IN val WHERE toLower(coalesce(toStringOrNull(el), '')) CONTAINS term)
                        ELSE false
                    END
                ))
                OR any(arr IN [n.detailed_steps, n.act_commands] WHERE arr IS NOT NULL AND (
                    CASE
                        WHEN valueType(arr) STARTS WITH 'LIST' THEN any(el IN arr WHERE toLower(coalesce(toStringOrNull(el), '')) CONTAINS term)
                        WHEN valueType(arr) STARTS WITH 'STRING' THEN toLower(arr) CONTAINS term
                        ELSE false
                    END
                ))
                THEN 2 ELSE 0
            END
         ) AS match_score
    ORDER BY match_score DESC
    LIMIT $node_limit
    OPTIONAL MATCH (n)-[r]-(m)
    RETURN n, r, m, match_score
    LIMIT $edge_limit
    """
    records = run_raw_records(
        cypher,
        {
            "terms": clean_terms,
            "exact_ids": exact_ids,
            "ft_ids": ft_ids,
            "node_limit": limit_nodes,
            "edge_limit": limit_nodes * 4,
        },
        max_rows=limit_nodes * 4,
    )
    res = _collect_graph_from_records(records, cypher.strip())
    for node in res["nodes"]:
        if node["id"] in ft_score_map:
            node["ft_score"] = round(ft_score_map[node["id"]], 4)
        if node["id"] in exact_score_map:
            node["exact_match"] = True
            node["exact_score"] = round(exact_score_map[node["id"]], 2)
    res["fulltext_used"] = bool(ft_ids)
    res["fulltext_indexes"] = ft_indexes_hit
    res["ft_score_map"] = ft_score_map
    res["exact_match_ids"] = exact_ids
    res["exact_score_map"] = exact_score_map
    return res


def fetch_character_biography_enrichment(seed_node_ids: list[str], max_rels: int = NEOVIS_MAX_RELS) -> dict[str, Any]:
    """Fetch biography-only properties and social/lore relationships (15-label schema, LIMIT 35 rels).

    - Whitelist properties ONLY (strips hp, attack, defense, combat_guide, pacifist/violent_defeat_guide,
      spare_guide, how_to_find_or_unlock, reward, etc.)
    - Allowed relationships ONLY: FRIEND_OF, FAMILY_OF, MANIFESTS_AS, ENTERED_DARK_WORLD,
      APPEARS_IN, LOCATED_IN, HAS_THEME, and INVOLVES (when connected to :Lore).
    """
    clean_ids: list[str] = []
    for nid in seed_node_ids:
        s = str(nid or "").strip()
        if s and s not in clean_ids:
            clean_ids.append(s)

    if not clean_ids:
        return {
            "entities": [],
            "semua_item_terkait": [],
            "tahapan_rute": [],
            "extra_nodes": [],
            "extra_edges": [],
            "component_item_ids": [],
            "route_stage_ids": [],
            "biography_node_ids": [],
            "cypher": "",
        }

    cap = max(5, min(35, int(max_rels)))
    bio_cypher = f"""
    MATCH (n)
    WHERE elementId(n) IN $seed_ids
    OPTIONAL MATCH (n)-[r]-(neighbor)
    WHERE (
        type(r) IN ['FRIEND_OF', 'FAMILY_OF', 'MANIFESTS_AS', 'ENTERED_DARK_WORLD', 'APPEARS_IN', 'LOCATED_IN', 'HAS_THEME']
        OR (type(r) = 'INVOLVES' AND (n:Lore OR neighbor:Lore))
    )
    AND NOT type(r) IN ['DROPS', 'REQUIRES_ITEM', 'DEFEATS_SECRET_BOSS', 'CAN_EQUIP', 'CAN_CAST', 'CRAFTS', 'CRAFTED_FROM', 'SELLS', 'RECRUITS', 'REWARDS', 'GIVES']
    WITH n, r, neighbor,
         CASE
             WHEN r IS NULL THEN 99
             WHEN type(r) = 'FAMILY_OF' THEN 1
             WHEN type(r) = 'MANIFESTS_AS' THEN 2
             WHEN type(r) = 'FRIEND_OF' THEN 3
             WHEN type(r) = 'HAS_THEME' THEN 4
             WHEN type(r) = 'ENTERED_DARK_WORLD' THEN 5
             WHEN type(r) = 'LOCATED_IN' THEN 6
             WHEN type(r) = 'APPEARS_IN' THEN 7
             WHEN type(r) = 'INVOLVES' THEN 8
             ELSE 9
         END AS rel_prio
    ORDER BY rel_prio ASC
    LIMIT {cap}
    RETURN n, r, neighbor, (r IS NOT NULL AND startNode(r) = n) AS is_outgoing
    """

    records = run_raw_records(bio_cypher, {"seed_ids": clean_ids}, max_rows=cap)
    entities_by_id: dict[str, dict[str, Any]] = {}
    nodes_by_id: dict[str, dict[str, Any]] = {}
    edges_by_id: dict[str, dict[str, Any]] = {}
    bio_node_ids: list[str] = []

    for rec in records:
        n_obj = rec["n"]
        if n_obj is None:
            continue
        sn = serialize_node(n_obj)
        sn["properties"] = filter_biography_properties(sn["properties"], sn["labels"])
        nid = sn["id"]
        if not nid:
            continue
        nodes_by_id[nid] = sn
        if nid not in bio_node_ids:
            bio_node_ids.append(nid)

        if nid not in entities_by_id:
            entities_by_id[nid] = {
                "node_id": nid,
                "name": sn["display_name"],
                "labels": sn["labels"],
                "properties": sn["properties"],
                "relasi_terkait": [],
                "_rel_keys": set(),
            }
        ent = entities_by_id[nid]

        r_obj = rec["r"]
        nb_obj = rec["neighbor"]
        if r_obj is None or nb_obj is None:
            continue

        sr = serialize_rel(r_obj)
        snb = serialize_node(nb_obj)
        if not is_biography_relationship_allowed(sr["type"], sn["labels"], snb["labels"]):
            continue

        snb["properties"] = filter_biography_properties(snb["properties"], snb["labels"])
        if snb["id"]:
            nodes_by_id[snb["id"]] = snb
            if snb["id"] not in bio_node_ids:
                bio_node_ids.append(snb["id"])
        if sr["id"] and sr["source"] and sr["target"]:
            edges_by_id[sr["id"]] = sr

        rel_key = f"{sr['id']}:{snb['id']}"
        if rel_key not in ent["_rel_keys"]:
            ent["_rel_keys"].add(rel_key)
            ent["relasi_terkait"].append({
                "direction": "OUT" if rec["is_outgoing"] else "IN",
                "type": sr["type"],
                "neighbor_id": snb["id"],
                "neighbor_name": snb["display_name"],
                "neighbor_labels": snb["labels"],
                "neighbor_properties": snb["properties"],
            })

    cleaned_entities = []
    for eid in clean_ids:
        ent = entities_by_id.get(eid)
        if ent:
            cleaned_entities.append({
                "node_id": ent["node_id"],
                "name": ent["name"],
                "labels": ent["labels"],
                "properties": ent["properties"],
                "relasi_terkait": ent["relasi_terkait"][:20],
            })

    return {
        "entities": cleaned_entities,
        "semua_item_terkait": [],
        "tahapan_rute": [],
        "extra_nodes": list(nodes_by_id.values()),
        "extra_edges": list(edges_by_id.values()),
        "component_item_ids": [],
        "route_stage_ids": [],
        "biography_node_ids": bio_node_ids,
        "cypher": bio_cypher.strip(),
    }


def fetch_boss_and_enemy_enrichment(seed_node_ids: list[str], max_rels: int = NEOVIS_MAX_RELS) -> dict[str, Any]:
    """Fetch Boss/Enemy combat guide, unlock steps, stats, REQUIRES_ITEM (1-2 hop w/ CRAFTED_FROM),
    DROPS, RECRUITS, LOCATED_IN, and ordered RouteStage + Puzzle.solution (LIMIT 35 rels)."""
    clean_ids = list(dict.fromkeys(str(nid).strip() for nid in seed_node_ids if str(nid).strip()))
    if not clean_ids:
        return {
            "entities": [],
            "semua_item_terkait": [],
            "tahapan_rute": [],
            "extra_nodes": [],
            "extra_edges": [],
            "component_item_ids": [],
            "route_stage_ids": [],
            "focused_node_ids": [],
            "cypher": "",
        }

    base = fetch_multihop_enrichment(clean_ids)
    # Focused boss/enemy 1-2 hop graph (capped at LIMIT 35 rels for clean NeoVis rendering)
    cap = max(5, min(35, int(max_rels)))
    boss_graph_cypher = f"""
    MATCH (n)
    WHERE elementId(n) IN $seed_ids
    OPTIONAL MATCH p = (n)-[:REQUIRES_ITEM|CRAFTED_FROM|DROPS|RECRUITS|LOCATED_IN|REWARDS|HAS_THEME*1..2]-(m)
    WHERE m IS NULL OR (NOT m:Hero AND NOT m:Chapter)
    RETURN n, p
    LIMIT {cap}
    """
    nodes_by_id: dict[str, dict[str, Any]] = {}
    edges_by_id: dict[str, dict[str, Any]] = {}
    focused_ids: list[str] = []
    try:
        recs = run_raw_records(boss_graph_cypher, {"seed_ids": clean_ids}, max_rows=cap)
        for rec in recs:
            n_obj = rec["n"]
            if n_obj is not None:
                sn = serialize_node(n_obj)
                if sn["id"]:
                    nodes_by_id[sn["id"]] = sn
                    if sn["id"] not in focused_ids:
                        focused_ids.append(sn["id"])
            p_obj = rec["p"]
            if p_obj is not None and isinstance(p_obj, Neo4jPath):
                for pn in p_obj.nodes:
                    spn = serialize_node(pn)
                    if spn["id"]:
                        nodes_by_id[spn["id"]] = spn
                        if spn["id"] not in focused_ids:
                            focused_ids.append(spn["id"])
                for pr in p_obj.relationships:
                    spr = serialize_rel(pr)
                    if spr["id"] and spr["source"] and spr["target"]:
                        edges_by_id[spr["id"]] = spr
    except Exception as exc:
        logger.warning("Boss/Enemy focused graph query fallback: %s", exc)

    if nodes_by_id:
        base["focused_nodes"] = list(nodes_by_id.values())
        base["focused_edges"] = list(edges_by_id.values())
        base["focused_node_ids"] = focused_ids
        base["cypher"] = boss_graph_cypher.strip()
    return base


def fetch_item_and_crafting_enrichment(seed_node_ids: list[str], max_rels: int = NEOVIS_MAX_RELS) -> dict[str, Any]:
    """Fetch Item/Crafting details: exact_location, acquisition_method, stat_bonus, effect,
    usage_instruction, crafting_recipe + SELLS (with r.price!), CRAFTS, CRAFTED_FROM, DROPS,
    GIVES, CAN_EQUIP, REQUIRES_ITEM, REWARDS, LOCATED_IN (1-2 hop, LIMIT 35 rels)."""
    clean_ids = list(dict.fromkeys(str(nid).strip() for nid in seed_node_ids if str(nid).strip()))
    if not clean_ids:
        return {
            "entities": [],
            "semua_item_terkait": [],
            "tahapan_rute": [],
            "extra_nodes": [],
            "extra_edges": [],
            "component_item_ids": [],
            "route_stage_ids": [],
            "focused_node_ids": [],
            "cypher": "",
        }

    cap = max(5, min(35, int(max_rels)))
    item_cypher = f"""
    MATCH (n)
    WHERE elementId(n) IN $seed_ids
    OPTIONAL MATCH (n)-[r:SELLS|CRAFTS|CRAFTED_FROM|DROPS|GIVES|CAN_EQUIP|REQUIRES_ITEM|REWARDS|LOCATED_IN]-(m)
    WITH n, r, m,
         CASE
             WHEN r IS NULL THEN 99
             WHEN type(r) = 'SELLS' THEN 1
             WHEN type(r) = 'CRAFTED_FROM' THEN 2
             WHEN type(r) = 'CRAFTS' THEN 3
             WHEN type(r) = 'REWARDS' THEN 4
             WHEN type(r) = 'DROPS' THEN 5
             WHEN type(r) = 'GIVES' THEN 6
             WHEN type(r) = 'REQUIRES_ITEM' THEN 7
             WHEN type(r) = 'LOCATED_IN' THEN 8
             WHEN type(r) = 'CAN_EQUIP' THEN 9
             ELSE 10
         END AS rel_prio
    ORDER BY rel_prio ASC
    LIMIT {cap}
    RETURN n, r, m, (r IS NOT NULL AND startNode(r) = n) AS is_outgoing
    """

    entities_by_id: dict[str, dict[str, Any]] = {}
    all_items_by_id: dict[str, dict[str, Any]] = {}
    nodes_by_id: dict[str, dict[str, Any]] = {}
    edges_by_id: dict[str, dict[str, Any]] = {}
    focused_ids: list[str] = []
    comp_item_ids: list[str] = []

    def _ensure_item_entity(sn: dict[str, Any]) -> dict[str, Any]:
        eid = sn["id"]
        if eid not in entities_by_id:
            props = sn["properties"]
            entities_by_id[eid] = {
                "node_id": eid,
                "name": sn["display_name"],
                "labels": sn["labels"],
                "properties": props,
                "exact_location": props.get("exact_location"),
                "acquisition_method": props.get("acquisition_method"),
                "stat_bonus": props.get("stat_bonus"),
                "effect": props.get("effect"),
                "usage_instruction": props.get("usage_instruction"),
                "crafting_recipe": props.get("crafting_recipe"),
                "shops_and_prices": [],
                "daftar_item_terkait": [],
                "relasi_terkait": [],
                "_rel_keys": set(),
                "_item_ids": set(),
            }
        return entities_by_id[eid]

    records = run_raw_records(item_cypher, {"seed_ids": clean_ids}, max_rows=cap)
    for rec in records:
        n_obj = rec["n"]
        if n_obj is None:
            continue
        sn = serialize_node(n_obj)
        if not sn["id"]:
            continue
        nodes_by_id[sn["id"]] = sn
        if sn["id"] not in focused_ids:
            focused_ids.append(sn["id"])
        ent = _ensure_item_entity(sn)
        if "Item" in sn["labels"]:
            all_items_by_id.setdefault(sn["id"], _format_item_entry(sn, []))

        r_obj = rec["r"]
        m_obj = rec["m"]
        if r_obj is None or m_obj is None:
            continue
        sr = serialize_rel(r_obj)
        sm = serialize_node(m_obj)
        if sm["id"]:
            nodes_by_id[sm["id"]] = sm
            if sm["id"] not in focused_ids:
                focused_ids.append(sm["id"])
        if sr["id"] and sr["source"] and sr["target"]:
            edges_by_id[sr["id"]] = sr

        rel_key = f"{sr['id']}:{sm['id']}"
        if rel_key not in ent["_rel_keys"]:
            ent["_rel_keys"].add(rel_key)
            r_props = sr.get("properties") or {}
            rel_entry: dict[str, Any] = {
                "direction": "OUT" if rec["is_outgoing"] else "IN",
                "type": sr["type"],
                "neighbor_name": sm["display_name"],
                "neighbor_labels": sm["labels"],
            }
            if r_props.get("price") is not None:
                rel_entry["price"] = r_props["price"]
            if r_props:
                rel_entry["rel_properties"] = r_props
            for k_src, k_dst in (
                ("exact_location", "neighbor_exact_location"),
                ("acquisition_method", "neighbor_acquisition_method"),
                ("solution", "neighbor_solution"),
                ("navigation_guide", "neighbor_navigation_guide"),
            ):
                if sm["properties"].get(k_src):
                    rel_entry[k_dst] = sm["properties"][k_src]
            ent["relasi_terkait"].append(rel_entry)
            if sr["type"] == "SELLS":
                shop_entry: dict[str, Any] = {
                    "seller": sm["display_name"],
                    "price": r_props.get("price"),
                }
                if sm["properties"].get("exact_location"):
                    shop_entry["seller_location"] = sm["properties"]["exact_location"]
                ent["shops_and_prices"].append(shop_entry)
            if "Item" in sm["labels"] and sm["id"]:
                item_entry = _format_item_entry(sm, [sr["type"]])
                all_items_by_id.setdefault(sm["id"], item_entry)
                if sm["id"] not in comp_item_ids:
                    comp_item_ids.append(sm["id"])
                if sm["id"] not in ent["_item_ids"]:
                    ent["_item_ids"].add(sm["id"])
                    ent["daftar_item_terkait"].append(item_entry)

    cleaned_entities = []
    for eid in clean_ids:
        ent = entities_by_id.get(eid)
        if ent:
            cleaned_entities.append({k: v for k, v in ent.items() if not k.startswith("_")})

    return {
        "entities": cleaned_entities,
        "semua_item_terkait": list(all_items_by_id.values()),
        "tahapan_rute": [],
        "extra_nodes": list(nodes_by_id.values()),
        "extra_edges": list(edges_by_id.values()),
        "focused_nodes": list(nodes_by_id.values()),
        "focused_edges": list(edges_by_id.values()),
        "focused_node_ids": focused_ids,
        "component_item_ids": comp_item_ids,
        "route_stage_ids": [],
        "cypher": item_cypher.strip(),
    }


def _format_item_entry(item_node: dict[str, Any], via_rels: list[str] | None = None) -> dict[str, Any]:
    props = item_node.get("properties") or {}
    return {
        "node_id": item_node.get("id", ""),
        "name": item_node.get("display_name", ""),
        "labels": item_node.get("labels") or ["Item"],
        "aliases": props.get("aliases") or [],
        "exact_location": props.get("exact_location"),
        "acquisition_method": props.get("acquisition_method"),
        "stat_bonus": props.get("stat_bonus"),
        "effect": props.get("effect"),
        "usage_instruction": props.get("usage_instruction"),
        "crafting_recipe": props.get("crafting_recipe"),
        "description": props.get("description") or props.get("summary") or props.get("effect"),
        "via_relationships": via_rels or [],
        "properties": props,
    }


def fetch_multihop_enrichment(seed_node_ids: list[str]) -> dict[str, Any]:
    """Component-aware multi-hop enrichment for matched Neo4j nodes.

    Pulls:
    1) Full properties(n) for every seed node.
    2) Multi-hop component/prerequisite items via [:CRAFTED_FROM|REQUIRES_ITEM|...*1..2]
       including exact_location and acquisition_method (explicitly preserving None/null).
    3) Full ordered RouteStage sequence (step_order ASC) for same Route & chapter,
       plus linked Puzzle (step_by_step_solution) and Location/DarkWorld/LightWorld (navigation_guide).
    4) Incoming & outgoing 1-hop relationships with neighbor properties.
    """
    clean_ids: list[str] = []
    for nid in seed_node_ids:
        s = str(nid or "").strip()
        if s and s not in clean_ids:
            clean_ids.append(s)

    if not clean_ids:
        return {
            "entities": [],
            "semua_item_terkait": [],
            "tahapan_rute": [],
            "extra_nodes": [],
            "extra_edges": [],
            "component_item_ids": [],
            "route_stage_ids": [],
        }

    entities_by_id: dict[str, dict[str, Any]] = {}
    all_items_by_id: dict[str, dict[str, Any]] = {}
    all_stages_by_id: dict[str, dict[str, Any]] = {}
    extra_nodes_by_id: dict[str, dict[str, Any]] = {}
    extra_edges_by_id: dict[str, dict[str, Any]] = {}
    component_item_ids: list[str] = []
    route_stage_ids: list[str] = []

    def _ensure_entity(sn: dict[str, Any]) -> dict[str, Any]:
        eid = sn["id"]
        if eid not in entities_by_id:
            entities_by_id[eid] = {
                "node_id": eid,
                "name": sn["display_name"],
                "labels": sn["labels"],
                "properties": sn["properties"],
                "daftar_item_terkait": [],
                "tahapan_rute": [],
                "relasi_terkait": [],
                "_item_ids": set(),
                "_stage_ids": set(),
                "_rel_keys": set(),
            }
        return entities_by_id[eid]

    # 1) Multi-hop component & prerequisite items (CRAFTED_FROM | REQUIRES_ITEM | DROPS *1..2)
    comp_cypher = """
    MATCH (n)
    WHERE elementId(n) IN $seed_ids
    OPTIONAL MATCH p = (n)-[:CRAFTED_FROM|REQUIRES_ITEM|DROPS*1..2]-(comp_item:Item)
    RETURN n, comp_item,
           CASE WHEN p IS NOT NULL THEN [rel IN relationships(p) | type(rel)] ELSE [] END AS via_rels,
           CASE WHEN p IS NOT NULL THEN relationships(p) ELSE [] END AS path_rels,
           CASE WHEN p IS NOT NULL THEN nodes(p) ELSE [] END AS path_nodes
    LIMIT 200
    """
    try:
        comp_records = run_raw_records(comp_cypher, {"seed_ids": clean_ids}, max_rows=200)
        for rec in comp_records:
            n_obj = rec["n"]
            if n_obj is None:
                continue
            sn = serialize_node(n_obj)
            ent = _ensure_entity(sn)
            extra_nodes_by_id[sn["id"]] = sn
            if "Item" in sn["labels"]:
                item_entry = _format_item_entry(sn, [])
                all_items_by_id.setdefault(sn["id"], item_entry)

            for pn in rec["path_nodes"] or []:
                spn = serialize_node(pn)
                if spn["id"]:
                    extra_nodes_by_id[spn["id"]] = spn
            for pr in rec["path_rels"] or []:
                spr = serialize_rel(pr)
                if spr["id"] and spr["source"] and spr["target"]:
                    extra_edges_by_id[spr["id"]] = spr

            comp = rec["comp_item"]
            if comp is not None:
                sc = serialize_node(comp)
                if sc["id"]:
                    extra_nodes_by_id[sc["id"]] = sc
                    if sc["id"] not in component_item_ids:
                        component_item_ids.append(sc["id"])
                    via = list(rec["via_rels"] or [])
                    entry = _format_item_entry(sc, via)
                    all_items_by_id[sc["id"]] = entry
                    if sc["id"] not in ent["_item_ids"]:
                        ent["_item_ids"].add(sc["id"])
                        ent["daftar_item_terkait"].append(entry)
    except Exception:
        pass

    # 2) RouteStage sequence in the same Route & Chapter + linked Puzzle + DarkWorld/LightWorld + Stage Items
    stage_cypher = """
    MATCH (n)
    WHERE elementId(n) IN $seed_ids
    OPTIONAL MATCH (n)-[*0..2]-(rs0:RouteStage)
    WITH n, collect(DISTINCT rs0) AS direct_stages
    UNWIND CASE WHEN size(direct_stages) = 0 THEN [null] ELSE direct_stages END AS rs0
    OPTIONAL MATCH (route:Route)--(rs0)
    OPTIONAL MATCH (route)--(rs:RouteStage)
    WHERE rs0 IS NOT NULL AND (rs.chapter = rs0.chapter OR rs0.chapter IS NULL OR rs.chapter IS NULL)
    WITH n, route, coalesce(rs, rs0) AS stage
    WHERE stage IS NOT NULL
    OPTIONAL MATCH (stage)--(pz:Puzzle)
    OPTIONAL MATCH (stage)--(loc)
    WHERE loc:DarkWorld OR loc:LightWorld
    OPTIONAL MATCH (stage)--(st_item:Item)
    RETURN n, route, stage, pz, loc, st_item
    ORDER BY coalesce(stage.step_order, 999) ASC
    LIMIT 180
    """
    try:
        stage_records = run_raw_records(stage_cypher, {"seed_ids": clean_ids}, max_rows=180)
        for rec in stage_records:
            n_obj = rec["n"]
            stage_obj = rec["stage"]
            if n_obj is None or stage_obj is None:
                continue
            sn = serialize_node(n_obj)
            ent = _ensure_entity(sn)
            ss = serialize_node(stage_obj)
            sid = ss["id"]
            if not sid:
                continue
            extra_nodes_by_id[sid] = ss
            if sid not in route_stage_ids:
                route_stage_ids.append(sid)

            route_obj = rec["route"]
            route_ser = serialize_node(route_obj) if route_obj is not None else None
            route_name = route_ser["display_name"] if route_ser else None
            route_notes = (route_ser["properties"] or {}).get("notes") if route_ser else None
            sprops = ss["properties"]
            step_order = sprops.get("step_order")

            stage_entry = all_stages_by_id.get(sid)
            if stage_entry is None:
                stage_entry = {
                    "node_id": sid,
                    "route": route_name,
                    "route_notes": route_notes,
                    "chapter": sprops.get("chapter"),
                    "step_order": step_order,
                    "stage_name": ss["display_name"],
                    "detailed_steps": sprops.get("detailed_steps") or sprops.get("description") or sprops.get("summary"),
                    "requirement": sprops.get("requirement"),
                    "outcome": sprops.get("outcome"),
                    "puzzles": [],
                    "locations": [],
                    "items": [],
                    "_puzzle_ids": set(),
                    "_loc_ids": set(),
                    "_item_ids": set(),
                }
                all_stages_by_id[sid] = stage_entry

            pz_obj = rec["pz"]
            if pz_obj is not None:
                spz = serialize_node(pz_obj)
                if spz["id"] and spz["id"] not in stage_entry["_puzzle_ids"]:
                    stage_entry["_puzzle_ids"].add(spz["id"])
                    extra_nodes_by_id[spz["id"]] = spz
                    pprops = spz["properties"]
                    stage_entry["puzzles"].append({
                        "node_id": spz["id"],
                        "name": spz["display_name"],
                        "solution": pprops.get("solution"),
                        "exact_location": pprops.get("exact_location"),
                    })

            loc_obj = rec["loc"]
            if loc_obj is not None:
                sloc = serialize_node(loc_obj)
                if sloc["id"] and sloc["id"] not in stage_entry["_loc_ids"]:
                    stage_entry["_loc_ids"].add(sloc["id"])
                    extra_nodes_by_id[sloc["id"]] = sloc
                    lprops = sloc["properties"]
                    stage_entry["locations"].append({
                        "node_id": sloc["id"],
                        "name": sloc["display_name"],
                        "labels": sloc["labels"],
                        "region": lprops.get("region"),
                        "navigation_guide": lprops.get("navigation_guide") or lprops.get("description"),
                    })

            st_item_obj = rec["st_item"]
            if st_item_obj is not None:
                si = serialize_node(st_item_obj)
                if si["id"]:
                    extra_nodes_by_id[si["id"]] = si
                    if si["id"] not in component_item_ids:
                        component_item_ids.append(si["id"])
                    item_entry = _format_item_entry(si, ["ROUTE_STAGE_ITEM"])
                    all_items_by_id.setdefault(si["id"], item_entry)
                    if si["id"] not in stage_entry["_item_ids"]:
                        stage_entry["_item_ids"].add(si["id"])
                        stage_entry["items"].append({
                            "name": si["display_name"],
                            "exact_location": item_entry["exact_location"],
                            "acquisition_method": item_entry["acquisition_method"],
                        })
                    if si["id"] not in ent["_item_ids"]:
                        ent["_item_ids"].add(si["id"])
                        ent["daftar_item_terkait"].append(item_entry)

            if sid not in ent["_stage_ids"]:
                ent["_stage_ids"].add(sid)
                ent["tahapan_rute"].append(stage_entry)
    except Exception:
        pass

    # 3) 1-Hop incoming and outgoing relationships with neighbor properties
    rel_cypher = """
    MATCH (n)
    WHERE elementId(n) IN $seed_ids
    OPTIONAL MATCH (n)-[r]-(neighbor)
    RETURN n, r, neighbor, (r IS NOT NULL AND startNode(r) = n) AS is_outgoing
    LIMIT 200
    """
    try:
        rel_records = run_raw_records(rel_cypher, {"seed_ids": clean_ids}, max_rows=200)
        for rec in rel_records:
            n_obj = rec["n"]
            if n_obj is None:
                continue
            sn = serialize_node(n_obj)
            ent = _ensure_entity(sn)
            r_obj = rec["r"]
            nb_obj = rec["neighbor"]
            if r_obj is None or nb_obj is None:
                continue
            sr = serialize_rel(r_obj)
            snb = serialize_node(nb_obj)
            if sr["id"] and sr["source"] and sr["target"]:
                extra_edges_by_id[sr["id"]] = sr
            if snb["id"]:
                extra_nodes_by_id[snb["id"]] = snb
            rel_key = f"{sr['id']}:{snb['id']}"
            if rel_key not in ent["_rel_keys"]:
                ent["_rel_keys"].add(rel_key)
                nb_props = snb["properties"]
                ent["relasi_terkait"].append({
                    "direction": "OUT" if rec["is_outgoing"] else "IN",
                    "type": sr["type"],
                    "rel_properties": sr["properties"],
                    "neighbor_id": snb["id"],
                    "neighbor_name": snb["display_name"],
                    "neighbor_labels": snb["labels"],
                    "neighbor_exact_location": nb_props.get("exact_location"),
                    "neighbor_acquisition_method": nb_props.get("acquisition_method"),
                    "neighbor_navigation_guide": nb_props.get("navigation_guide"),
                    "neighbor_solution": nb_props.get("solution"),
                })
            # Also capture directly connected Item nodes into daftar_item_terkait & semua_item_terkait
            if "Item" in snb["labels"] and snb["id"]:
                item_entry = _format_item_entry(snb, [sr["type"]])
                all_items_by_id.setdefault(snb["id"], item_entry)
                if snb["id"] not in ent["_item_ids"]:
                    ent["_item_ids"].add(snb["id"])
                    ent["daftar_item_terkait"].append(item_entry)
    except Exception:
        pass

    def _clean_stage(st: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in st.items() if not k.startswith("_")}

    def _stage_sort_key(st: dict[str, Any]) -> tuple[int, int, str]:
        ch = st.get("chapter")
        so = st.get("step_order")
        ch_num = int(ch) if isinstance(ch, (int, float)) else 99
        so_num = int(so) if isinstance(so, (int, float)) else 999
        return (ch_num, so_num, str(st.get("stage_name") or ""))

    cleaned_entities: list[dict[str, Any]] = []
    for eid in clean_ids:
        ent = entities_by_id.get(eid)
        if not ent:
            continue
        cleaned_stages = sorted((_clean_stage(s) for s in ent["tahapan_rute"]), key=_stage_sort_key)
        cleaned_entities.append({
            "node_id": ent["node_id"],
            "name": ent["name"],
            "labels": ent["labels"],
            "properties": ent["properties"],
            "daftar_item_terkait": ent["daftar_item_terkait"],
            "tahapan_rute": cleaned_stages,
            "relasi_terkait": ent["relasi_terkait"][:18],
        })

    ordered_all_stages = sorted((_clean_stage(s) for s in all_stages_by_id.values()), key=_stage_sort_key)

    return {
        "entities": cleaned_entities,
        "semua_item_terkait": list(all_items_by_id.values()),
        "tahapan_rute": ordered_all_stages,
        "extra_nodes": list(extra_nodes_by_id.values()),
        "extra_edges": list(extra_edges_by_id.values()),
        "component_item_ids": component_item_ids,
        "route_stage_ids": route_stage_ids,
    }


def fetch_node_neighborhood(element_id: str, limit: int = 40) -> dict[str, Any]:
    """Parameterized query for a specific clicked node and its 1-hop neighbors."""
    cypher = """
    MATCH (n)
    WHERE elementId(n) = $node_id
    OPTIONAL MATCH (n)-[r]-(m)
    RETURN n, r, m
    LIMIT $limit
    """
    records = run_raw_records(cypher, {"node_id": element_id, "limit": limit}, max_rows=limit)
    return _collect_graph_from_records(records, cypher.strip())


def fetch_overview_graph(limit: int = 60) -> dict[str, Any]:
    """Parameterized query returning core Chapter/Hero/Route/Boss hub subgraph from Neo4j."""
    cypher = """
    MATCH (a)-[r]->(b)
    WHERE (a:Hero OR a:Chapter OR a:Route OR a:Boss) AND (b:Chapter OR b:Hero OR b:Boss OR b:Spell OR b:RouteStage)
    RETURN a AS n, r, b AS m
    LIMIT $limit
    """
    records = run_raw_records(cypher, {"limit": limit}, max_rows=limit)
    return _collect_graph_from_records(records, cypher.strip())


def fetch_general_entity_enrichment(seed_node_ids: list[str], max_rels: int = NEOVIS_MAX_RELS) -> dict[str, Any]:
    """Fetch complete entity profile (biography + family/friends + equipment/spells + story role)
    with label-aware property formatting and LIMIT 35 relationships for NeoVis."""
    clean_ids = list(dict.fromkeys(str(nid).strip() for nid in seed_node_ids if str(nid).strip()))
    if not clean_ids:
        return {
            "entities": [],
            "semua_item_terkait": [],
            "tahapan_rute": [],
            "extra_nodes": [],
            "extra_edges": [],
            "component_item_ids": [],
            "route_stage_ids": [],
            "focused_node_ids": [],
            "cypher": "",
        }

    cap = max(5, min(35, int(max_rels)))
    gen_cypher = f"""
    MATCH (n)
    WHERE elementId(n) IN $seed_ids
    OPTIONAL MATCH (n)-[r]-(neighbor)
    WITH n, r, neighbor,
         CASE
             WHEN r IS NULL THEN 99
             WHEN type(r) = 'FAMILY_OF' THEN 1
             WHEN type(r) = 'MANIFESTS_AS' THEN 2
             WHEN type(r) = 'FRIEND_OF' THEN 3
             WHEN type(r) = 'HAS_THEME' THEN 4
             WHEN type(r) = 'ENTERED_DARK_WORLD' THEN 5
             WHEN type(r) = 'LOCATED_IN' THEN 6
             WHEN type(r) = 'CAN_CAST' THEN 7
             WHEN type(r) = 'CAN_EQUIP' THEN 8
             WHEN type(r) = 'APPEARS_IN' THEN 9
             WHEN type(r) = 'INVOLVES' AND (n:Lore OR neighbor:Lore) THEN 10
             ELSE 11
         END AS rel_prio
    ORDER BY rel_prio ASC
    LIMIT {cap}
    RETURN n, r, neighbor, (r IS NOT NULL AND startNode(r) = n) AS is_outgoing
    """
    records = run_raw_records(gen_cypher, {"seed_ids": clean_ids}, max_rows=cap)
    entities_by_id: dict[str, dict[str, Any]] = {}
    items_by_id: dict[str, dict[str, Any]] = {}
    nodes_by_id: dict[str, dict[str, Any]] = {}
    edges_by_id: dict[str, dict[str, Any]] = {}
    focused_ids: list[str] = []

    for rec in records:
        n_obj = rec["n"]
        if n_obj is None:
            continue
        sn = serialize_node(n_obj)
        sn["properties"] = format_node_properties_by_label(sn["properties"], sn["labels"], intent="general_entity")
        nid = sn["id"]
        if not nid:
            continue
        nodes_by_id[nid] = sn
        if nid not in focused_ids:
            focused_ids.append(nid)
        if nid not in entities_by_id:
            entities_by_id[nid] = {
                "node_id": nid,
                "name": sn["display_name"],
                "labels": sn["labels"],
                "properties": sn["properties"],
                "daftar_item_terkait": [],
                "relasi_terkait": [],
                "_rel_keys": set(),
                "_item_ids": set(),
            }
        ent = entities_by_id[nid]

        r_obj = rec["r"]
        nb_obj = rec["neighbor"]
        if r_obj is None or nb_obj is None:
            continue
        sr = serialize_rel(r_obj)
        snb = serialize_node(nb_obj)
        snb["properties"] = format_node_properties_by_label(snb["properties"], snb["labels"], intent="general_entity")
        if snb["id"]:
            nodes_by_id[snb["id"]] = snb
            if snb["id"] not in focused_ids:
                focused_ids.append(snb["id"])
        if sr["id"] and sr["source"] and sr["target"]:
            edges_by_id[sr["id"]] = sr

        rel_key = f"{sr['id']}:{snb['id']}"
        if rel_key not in ent["_rel_keys"]:
            ent["_rel_keys"].add(rel_key)
            rel_entry: dict[str, Any] = {
                "direction": "OUT" if rec["is_outgoing"] else "IN",
                "type": sr["type"],
                "neighbor_name": snb["display_name"],
                "neighbor_labels": snb["labels"],
            }
            for field in ("role", "species", "stat_bonus", "effect", "summary", "lore"):
                if snb["properties"].get(field):
                    rel_entry[f"neighbor_{field}"] = snb["properties"][field]
                    break
            ent["relasi_terkait"].append(rel_entry)

        if "Item" in snb["labels"] and snb["id"] and snb["id"] not in ent["_item_ids"]:
            ent["_item_ids"].add(snb["id"])
            item_entry = {
                "name": snb["display_name"],
                "relation": sr["type"],
                **{k: v for k, v in snb["properties"].items() if k in ("category", "stat_bonus", "effect", "exact_location") and v},
            }
            ent["daftar_item_terkait"].append(item_entry)
            items_by_id.setdefault(snb["id"], item_entry)

    cleaned_entities: list[dict[str, Any]] = []
    for ent in entities_by_id.values():
        cleaned_entities.append({
            "node_id": ent["node_id"],
            "name": ent["name"],
            "labels": ent["labels"],
            "properties": ent["properties"],
            "daftar_item_terkait": ent["daftar_item_terkait"][:10],
            "relasi_terkait": ent["relasi_terkait"][:20],
        })

    return {
        "entities": cleaned_entities,
        "semua_item_terkait": list(items_by_id.values())[:12],
        "tahapan_rute": [],
        "extra_nodes": list(nodes_by_id.values()),
        "extra_edges": list(edges_by_id.values()),
        "focused_nodes": list(nodes_by_id.values()),
        "focused_edges": list(edges_by_id.values()),
        "component_item_ids": [],
        "route_stage_ids": [],
        "focused_node_ids": focused_ids,
        "cypher": gen_cypher.strip(),
    }


def fetch_all_nodes_for_indexing() -> list[dict[str, Any]]:
    """Read all nodes across all 15 core labels and their immediate relations (incl. SELLS price) for E5 indexing."""
    cypher = """
    MATCH (n)
    WHERE any(l IN labels(n) WHERE l IN $core_labels)
    OPTIONAL MATCH (n)-[r]-(m)
    WITH n,
         collect(DISTINCT
             type(r) + ' ' +
             coalesce(toStringOrNull(m.name), toStringOrNull(m.title), toStringOrNull(m.stage_name), '') +
             CASE WHEN r.price IS NOT NULL THEN ' (price: ' + toString(r.price) + ')' ELSE '' END
         )[0..16] AS relations
    RETURN elementId(n) AS id, labels(n) AS labels, properties(n) AS props, relations AS outgoing
    """
    return run_read_cypher(cypher, {"core_labels": sorted(CORE_15_LABELS)}, max_rows=1500)


def _collect_graph_from_records(records: list[Any], cypher: str) -> dict[str, Any]:
    nodes_by_id: dict[str, dict[str, Any]] = {}
    edges_by_id: dict[str, dict[str, Any]] = {}
    scores: dict[str, float] = {}

    for rec in records:
        if "match_score" in rec.keys() and rec["n"] is not None:
            nid = str(getattr(rec["n"], "element_id", ""))
            scores[nid] = max(scores.get(nid, 0.0), float(rec["match_score"] or 0.0))
        for key in ("n", "m"):
            if key in rec.keys() and rec[key] is not None:
                sn = serialize_node(rec[key])
                if sn["id"]:
                    if sn["id"] in scores:
                        sn["match_score"] = scores[sn["id"]]
                    nodes_by_id[sn["id"]] = sn
        if "r" in rec.keys() and rec["r"] is not None:
            sr = serialize_rel(rec["r"])
            if sr["id"] and sr["source"] and sr["target"]:
                edges_by_id[sr["id"]] = sr

    return {
        "nodes": list(nodes_by_id.values()),
        "edges": list(edges_by_id.values()),
        "cypher": cypher,
    }


# ------------------------------------------------------------------
# Neovis.js (NeoVis.js v2) Native Record Serialization & Cypher Runner
# ------------------------------------------------------------------
DEFAULT_NEOVIS_OVERVIEW_CYPHER = (
    "MATCH (a)-[r]->(b)\n"
    "WHERE (a:Hero OR a:Chapter OR a:Route OR a:Boss)\n"
    "  AND (b:Chapter OR b:Hero OR b:Boss OR b:Spell OR b:RouteStage)\n"
    "RETURN a, r, b\n"
    "LIMIT 65"
)


def _entity_int_id(entity: Any) -> tuple[int, str]:
    """Derive a stable integer identity (for Neovis.js/vis-network) and Neo4j 5 elementId."""
    elem_id = str(getattr(entity, "element_id", "") or "")
    if elem_id:
        tail = elem_id.rsplit(":", 1)[-1]
        if tail.lstrip("-").isdigit():
            try:
                return int(tail), elem_id
            except ValueError:
                pass
    legacy_id = getattr(entity, "id", None)
    if isinstance(legacy_id, int):
        return legacy_id, elem_id or str(legacy_id)
    seed = elem_id or repr(entity)
    return int(zlib.crc32(seed.encode("utf-8")) & 0x7FFFFFFF), elem_id or seed


def _to_neo4j_int_dict(val: int) -> dict[str, int]:
    """Encode an integer into neo4j-driver JS Integer {low, high} shape expected by neovis.js."""
    low = val & 0xFFFFFFFF
    if low >= 0x80000000:
        low -= 0x100000000
    high = (val >> 32) & 0xFFFFFFFF
    if high >= 0x80000000:
        high -= 0x100000000
    return {"low": int(low), "high": int(high)}


def _sanitize_neovis_value(val: Any) -> Any:
    """Convert Neo4j Python property values into clean JSON values compatible with Neovis.js."""
    if val is None or isinstance(val, (bool, int, float, str)):
        return val
    if isinstance(val, (list, tuple)):
        return [_sanitize_neovis_value(x) for x in val]
    if isinstance(val, dict):
        return {str(k): _sanitize_neovis_value(v) for k, v in val.items()}
    if hasattr(val, "isoformat"):
        try:
            return val.isoformat()
        except Exception:
            pass
    return str(val)


def _serialize_neovis_node(
    node: Neo4jNode,
    node_elem_map: dict[str, str],
    seen_labels: set[str],
    biography_only: bool = False,
) -> dict[str, Any]:
    nid, elem_id = _entity_int_id(node)
    labels = list(getattr(node, "labels", []))
    props = {str(k): _sanitize_neovis_value(v) for k, v in node.items()}
    if biography_only:
        props = filter_biography_properties(props, labels)
    node_elem_map[str(nid)] = elem_id
    for lbl in labels:
        seen_labels.add(lbl)
    return {
        "identity": _to_neo4j_int_dict(nid),
        "labels": labels,
        "properties": props,
        "elementId": elem_id,
    }


def _serialize_neovis_rel(
    rel: Neo4jRelationship,
    edge_elem_map: dict[str, str],
    seen_rel_types: set[str],
) -> dict[str, Any]:
    rid, elem_id = _entity_int_id(rel)
    start_node = getattr(rel, "start_node", None)
    end_node = getattr(rel, "end_node", None)
    start_id, start_elem = _entity_int_id(start_node) if start_node is not None else (0, "")
    end_id, end_elem = _entity_int_id(end_node) if end_node is not None else (0, "")
    rel_type = str(getattr(rel, "type", "RELATED"))
    props = {str(k): _sanitize_neovis_value(v) for k, v in rel.items()}
    edge_elem_map[str(rid)] = elem_id
    seen_rel_types.add(rel_type)
    return {
        "identity": _to_neo4j_int_dict(rid),
        "start": _to_neo4j_int_dict(start_id),
        "end": _to_neo4j_int_dict(end_id),
        "type": rel_type,
        "properties": props,
        "elementId": elem_id,
        "startNodeElementId": start_elem,
        "endNodeElementId": end_elem,
    }


def _serialize_neovis_path(
    path: Neo4jPath,
    node_elem_map: dict[str, str],
    edge_elem_map: dict[str, str],
    seen_labels: set[str],
    seen_rel_types: set[str],
    biography_only: bool = False,
) -> dict[str, Any]:
    segments = []
    for rel in path.relationships:
        seg_start = _serialize_neovis_node(rel.start_node, node_elem_map, seen_labels, biography_only=biography_only)
        seg_end = _serialize_neovis_node(rel.end_node, node_elem_map, seen_labels, biography_only=biography_only)
        seg_rel = _serialize_neovis_rel(rel, edge_elem_map, seen_rel_types)
        segments.append({"start": seg_start, "relationship": seg_rel, "end": seg_end})
    return {
        "start": _serialize_neovis_node(path.start_node, node_elem_map, seen_labels, biography_only=biography_only),
        "end": _serialize_neovis_node(path.end_node, node_elem_map, seen_labels, biography_only=biography_only),
        "segments": segments,
        "length": len(segments),
    }


def serialize_records_for_neovis(
    records: list[Any],
    cypher: str,
    biography_only: bool = False,
) -> dict[str, Any]:
    """Serialize raw Neo4j driver records into Neovis.js v2 dataFunction record format."""
    neovis_records: list[dict[str, Any]] = []
    node_elem_map: dict[str, str] = {}
    edge_elem_map: dict[str, str] = {}
    seen_labels: set[str] = set()
    seen_rel_types: set[str] = set()

    for rec in records:
        rec_keys: list[str] = []
        rec_fields: list[Any] = []
        rec_lookup: dict[str, int] = {}

        for key in rec.keys():
            val = rec[key]
            if val is None:
                continue

            serialized: Any = None
            if isinstance(val, Neo4jNode):
                serialized = _serialize_neovis_node(val, node_elem_map, seen_labels, biography_only=biography_only)
            elif isinstance(val, Neo4jRelationship):
                serialized = _serialize_neovis_rel(val, edge_elem_map, seen_rel_types)
            elif isinstance(val, Neo4jPath):
                serialized = _serialize_neovis_path(
                    val, node_elem_map, edge_elem_map, seen_labels, seen_rel_types, biography_only=biography_only
                )
            elif isinstance(val, (list, tuple)):
                for item_idx, item in enumerate(val):
                    item_ser = None
                    if isinstance(item, Neo4jNode):
                        item_ser = _serialize_neovis_node(item, node_elem_map, seen_labels, biography_only=biography_only)
                    elif isinstance(item, Neo4jRelationship):
                        item_ser = _serialize_neovis_rel(item, edge_elem_map, seen_rel_types)
                    elif isinstance(item, Neo4jPath):
                        item_ser = _serialize_neovis_path(
                            item, node_elem_map, edge_elem_map, seen_labels, seen_rel_types, biography_only=biography_only
                        )
                    if item_ser is not None:
                        flat_key = f"{key}_{item_idx}"
                        idx = len(rec_fields)
                        rec_keys.append(flat_key)
                        rec_fields.append(item_ser)
                        rec_lookup[flat_key] = idx
                continue

            if serialized is not None:
                idx = len(rec_fields)
                rec_keys.append(str(key))
                rec_fields.append(serialized)
                rec_lookup[str(key)] = idx

        if rec_fields:
            neovis_records.append({
                "keys": rec_keys,
                "length": len(rec_fields),
                "_fields": rec_fields,
                "_fieldLookup": rec_lookup,
            })

    reverse_node_map = {elem_id: nid for nid, elem_id in node_elem_map.items()}

    return {
        "records": neovis_records,
        "element_id_map": {
            "nodes": node_elem_map,
            "edges": edge_elem_map,
            "by_element_id": reverse_node_map,
        },
        "stats": {
            "record_count": len(neovis_records),
            "node_count": len(node_elem_map),
            "edge_count": len(edge_elem_map),
            "labels": sorted(seen_labels),
            "relationship_types": sorted(seen_rel_types),
        },
        "cypher": cypher,
        "database": settings.NEO4J_DATABASE,
    }


def run_neovis_cypher(
    cypher: str,
    params: dict[str, Any] | None = None,
    limit: int = 120,
    biography_only: bool = False,
) -> dict[str, Any]:
    """Validate and execute a read-only Cypher query against Neo4j and return Neovis.js v2 records."""
    validated = validate_read_cypher(cypher)
    cap = max(1, min(400, int(limit)))
    raw_records = run_raw_records(validated, params or {}, max_rows=cap)
    return serialize_records_for_neovis(raw_records, validated, biography_only=biography_only)


def build_label_filter_cypher(label: str, limit: int = 80) -> str:
    clean = label.strip()
    if not clean:
        return DEFAULT_NEOVIS_OVERVIEW_CYPHER
    cap = max(5, min(300, int(limit)))
    return (
        f"MATCH (n:{quote_ident(clean)})\n"
        "OPTIONAL MATCH (n)-[r]-(m)\n"
        "RETURN n, r, m\n"
        f"LIMIT {cap}"
    )


def build_relationship_filter_cypher(rel_type: str, limit: int = 80) -> str:
    clean = rel_type.strip()
    if not clean:
        return DEFAULT_NEOVIS_OVERVIEW_CYPHER
    cap = max(5, min(300, int(limit)))
    return (
        f"MATCH (n)-[r:{quote_ident(clean)}]->(m)\n"
        "RETURN n, r, m\n"
        f"LIMIT {cap}"
    )


def build_search_neovis_cypher(limit_nodes: int = 24, limit_edges: int = NEOVIS_MAX_RELS) -> str:
    return (
        "MATCH (n)\n"
        "WHERE any(term IN $terms WHERE\n"
        "    any(val IN [\n"
        "        n.name, n.real_name, n.title, n.stage_name, n.summary, n.lore, n.description,\n"
        "        n.story_summary, n.exact_location, n.acquisition_method,\n"
        "        n.usage_instruction, n.navigation_guide, n.how_to_find_or_unlock,\n"
        "        n.solution, n.crafting_recipe, n.notes\n"
        "    ] WHERE val IS NOT NULL AND (\n"
        "        CASE\n"
        "            WHEN valueType(val) STARTS WITH 'STRING' THEN toLower(val) CONTAINS term\n"
        "            WHEN valueType(val) STARTS WITH 'LIST' THEN any(el IN val WHERE toLower(coalesce(toStringOrNull(el), '')) CONTAINS term)\n"
        "            ELSE toLower(coalesce(toStringOrNull(val), '')) CONTAINS term\n"
        "        END\n"
        "    ))\n"
        "    OR any(arr IN [n.aliases, n.detailed_steps, n.act_commands] WHERE arr IS NOT NULL AND (\n"
        "        CASE\n"
        "            WHEN valueType(arr) STARTS WITH 'LIST' THEN any(el IN arr WHERE toLower(coalesce(toStringOrNull(el), '')) CONTAINS term)\n"
        "            WHEN valueType(arr) STARTS WITH 'STRING' THEN toLower(arr) CONTAINS term\n"
        "            ELSE false\n"
        "        END\n"
        "    ))\n"
        ")\n"
        f"WITH n LIMIT {max(1, min(100, int(limit_nodes)))}\n"
        "OPTIONAL MATCH (n)-[r]-(m)\n"
        "RETURN n, r, m\n"
        f"LIMIT {max(5, min(300, int(limit_edges)))}"
    )


def build_nodes_by_ids_cypher(limit: int = NEOVIS_MAX_RELS, intent: str | None = None) -> str:
    cap = max(5, min(35, int(limit)))
    if intent == "character_biography":
        return (
            "MATCH (n)\n"
            "WHERE elementId(n) IN $node_ids\n"
            "OPTIONAL MATCH (n)-[r]->(m)\n"
            "WHERE elementId(m) IN $node_ids\n"
            "  AND (\n"
            "      type(r) IN ['FRIEND_OF', 'FAMILY_OF', 'MANIFESTS_AS', 'ENTERED_DARK_WORLD', 'APPEARS_IN', 'LOCATED_IN', 'HAS_THEME']\n"
            "      OR (type(r) = 'INVOLVES' AND (n:Lore OR m:Lore))\n"
            "  )\n"
            "  AND NOT type(r) IN ['DROPS', 'REQUIRES_ITEM', 'DEFEATS_SECRET_BOSS', 'CAN_EQUIP', 'CAN_CAST', 'CRAFTS', 'CRAFTED_FROM', 'SELLS', 'RECRUITS', 'REWARDS', 'GIVES']\n"
            "WITH n, r, m,\n"
            "  CASE\n"
            "      WHEN r IS NULL THEN 99\n"
            "      WHEN type(r) = 'FAMILY_OF' THEN 1\n"
            "      WHEN type(r) = 'MANIFESTS_AS' THEN 2\n"
            "      WHEN type(r) = 'FRIEND_OF' THEN 3\n"
            "      WHEN type(r) = 'HAS_THEME' THEN 4\n"
            "      WHEN type(r) = 'ENTERED_DARK_WORLD' THEN 5\n"
            "      WHEN type(r) = 'LOCATED_IN' THEN 6\n"
            "      WHEN type(r) = 'APPEARS_IN' THEN 7\n"
            "      WHEN type(r) = 'INVOLVES' THEN 8\n"
            "      ELSE 9\n"
            "  END AS rel_prio\n"
            "ORDER BY rel_prio ASC\n"
            "RETURN n, r, m\n"
            f"LIMIT {cap}"
        )
    if intent == "boss_and_enemy_guide":
        return (
            "MATCH (n)\n"
            "WHERE elementId(n) IN $node_ids\n"
            "OPTIONAL MATCH (n)-[r]->(m)\n"
            "WHERE elementId(m) IN $node_ids\n"
            "  AND type(r) IN ['REQUIRES_ITEM', 'CRAFTED_FROM', 'DROPS', 'RECRUITS', 'LOCATED_IN', 'REWARDS', 'HAS_THEME', 'INVOLVES', 'HAS_STAGE', 'NEXT_STAGE', 'APPEARS_IN']\n"
            "WITH n, r, m,\n"
            "  CASE\n"
            "      WHEN r IS NULL THEN 99\n"
            "      WHEN type(r) = 'REQUIRES_ITEM' THEN 1\n"
            "      WHEN type(r) = 'CRAFTED_FROM' THEN 2\n"
            "      WHEN type(r) = 'DROPS' THEN 3\n"
            "      WHEN type(r) = 'REWARDS' THEN 4\n"
            "      WHEN type(r) = 'LOCATED_IN' THEN 5\n"
            "      WHEN type(r) = 'HAS_THEME' THEN 6\n"
            "      WHEN type(r) = 'RECRUITS' THEN 7\n"
            "      WHEN type(r) IN ['HAS_STAGE', 'NEXT_STAGE'] THEN 8\n"
            "      WHEN type(r) = 'INVOLVES' THEN 9\n"
            "      WHEN type(r) = 'APPEARS_IN' THEN 10\n"
            "      ELSE 11\n"
            "  END AS rel_prio\n"
            "ORDER BY rel_prio ASC\n"
            "RETURN n, r, m\n"
            f"LIMIT {cap}"
        )
    if intent == "item_and_crafting":
        return (
            "MATCH (n)\n"
            "WHERE elementId(n) IN $node_ids\n"
            "OPTIONAL MATCH (n)-[r]->(m)\n"
            "WHERE elementId(m) IN $node_ids\n"
            "  AND type(r) IN ['SELLS', 'CRAFTS', 'CRAFTED_FROM', 'DROPS', 'GIVES', 'CAN_EQUIP', 'REQUIRES_ITEM', 'REWARDS', 'LOCATED_IN', 'APPEARS_IN']\n"
            "WITH n, r, m,\n"
            "  CASE\n"
            "      WHEN r IS NULL THEN 99\n"
            "      WHEN type(r) = 'SELLS' THEN 1\n"
            "      WHEN type(r) = 'CRAFTED_FROM' THEN 2\n"
            "      WHEN type(r) = 'CRAFTS' THEN 3\n"
            "      WHEN type(r) = 'REWARDS' THEN 4\n"
            "      WHEN type(r) = 'DROPS' THEN 5\n"
            "      WHEN type(r) = 'GIVES' THEN 6\n"
            "      WHEN type(r) = 'REQUIRES_ITEM' THEN 7\n"
            "      WHEN type(r) = 'CAN_EQUIP' THEN 8\n"
            "      WHEN type(r) = 'LOCATED_IN' THEN 9\n"
            "      WHEN type(r) = 'APPEARS_IN' THEN 10\n"
            "      ELSE 11\n"
            "  END AS rel_prio\n"
            "ORDER BY rel_prio ASC\n"
            "RETURN n, r, m\n"
            f"LIMIT {cap}"
        )
    if intent == "general_entity":
        return (
            "MATCH (n)\n"
            "WHERE elementId(n) IN $node_ids\n"
            "OPTIONAL MATCH (n)-[r]->(m)\n"
            "WHERE elementId(m) IN $node_ids\n"
            "WITH n, r, m,\n"
            "  CASE\n"
            "      WHEN r IS NULL THEN 99\n"
            "      WHEN type(r) = 'FAMILY_OF' THEN 1\n"
            "      WHEN type(r) = 'MANIFESTS_AS' THEN 2\n"
            "      WHEN type(r) = 'FRIEND_OF' THEN 3\n"
            "      WHEN type(r) = 'HAS_THEME' THEN 4\n"
            "      WHEN type(r) = 'ENTERED_DARK_WORLD' THEN 5\n"
            "      WHEN type(r) = 'LOCATED_IN' THEN 6\n"
            "      WHEN type(r) = 'CAN_CAST' THEN 7\n"
            "      WHEN type(r) = 'CAN_EQUIP' THEN 8\n"
            "      WHEN type(r) = 'APPEARS_IN' THEN 9\n"
            "      WHEN type(r) = 'INVOLVES' THEN 10\n"
            "      ELSE 11\n"
            "  END AS rel_prio\n"
            "ORDER BY rel_prio ASC\n"
            "RETURN n, r, m\n"
            f"LIMIT {cap}"
        )
    return (
        "MATCH (n)\n"
        "WHERE elementId(n) IN $node_ids\n"
        "OPTIONAL MATCH (n)-[r]->(m)\n"
        "WHERE elementId(m) IN $node_ids\n"
        "RETURN n, r, m\n"
        f"LIMIT {cap}"
    )


def fetch_relevant_subgraph(
    selected_node_ids: list[str],
    max_bridge_nodes: int = 3,
    single_node_neighbor_limit: int = 8,
) -> dict[str, Any]:
    """Fetch ONLY the question-relevant nodes and the relationships connecting them.

    - For >= 2 selected nodes: keeps the selected nodes plus at most `max_bridge_nodes`
      shared non-Chapter bridge nodes that directly connect >= 2 selected nodes, and
      returns ONLY edges whose start AND end nodes are within that focused set.
    - For a single selected node: returns that node plus up to `single_node_neighbor_limit`
      immediate 1-hop neighbors so the visualization stays informative yet focused.
    """
    clean_ids: list[str] = []
    for nid in selected_node_ids:
        s = str(nid or "").strip()
        if s and s not in clean_ids:
            clean_ids.append(s)

    if not clean_ids:
        return {"nodes": [], "edges": [], "node_ids": [], "cypher": ""}

    if len(clean_ids) == 1:
        cypher = (
            "MATCH (n)\n"
            "WHERE elementId(n) = $node_id\n"
            "OPTIONAL MATCH (n)-[r]-(m)\n"
            "RETURN n, r, m\n"
            f"LIMIT {max(2, min(15, int(single_node_neighbor_limit)))}"
        )
        records = run_raw_records(
            cypher,
            {"node_id": clean_ids[0]},
            max_rows=max(2, min(15, int(single_node_neighbor_limit))),
        )
        sub = _collect_graph_from_records(records, cypher)
        sub["node_ids"] = [n["id"] for n in sub["nodes"] if n.get("id")]
        return sub

    # Find optional shared bridge nodes connecting >= 2 selected relevant entities
    focused_ids = list(clean_ids)
    if max_bridge_nodes > 0:
        bridge_cypher = (
            "MATCH (a)-[]-(b)-[]-(c)\n"
            "WHERE elementId(a) IN $ids AND elementId(c) IN $ids AND elementId(a) < elementId(c)\n"
            "  AND NOT elementId(b) IN $ids\n"
            "  AND NOT 'Chapter' IN labels(b)\n"
            "WITH b, count(DISTINCT a) + count(DISTINCT c) AS conn_score\n"
            "ORDER BY conn_score DESC\n"
            "RETURN elementId(b) AS id\n"
            "LIMIT $max_bridges"
        )
        try:
            bridge_rows = run_read_cypher(
                bridge_cypher,
                {"ids": clean_ids, "max_bridges": max_bridge_nodes},
                max_rows=max_bridge_nodes,
            )
            for row in bridge_rows:
                bid = str(row.get("id") or "").strip()
                if bid and bid not in focused_ids:
                    focused_ids.append(bid)
        except Exception:
            pass

    cypher = build_nodes_by_ids_cypher(limit=NEOVIS_MAX_RELS)
    records = run_raw_records(cypher, {"node_ids": focused_ids}, max_rows=NEOVIS_MAX_RELS)
    sub = _collect_graph_from_records(records, cypher)
    sub["node_ids"] = [n["id"] for n in sub["nodes"] if n.get("id")]
    return sub


def build_node_neighborhood_cypher(limit: int = 45) -> str:
    return (
        "MATCH (n)\n"
        "WHERE elementId(n) = $node_id\n"
        "OPTIONAL MATCH (n)-[r]-(m)\n"
        "RETURN n, r, m\n"
        f"LIMIT {max(5, min(200, int(limit)))}"
    )
