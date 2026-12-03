"""Neo4j Desktop driver wrapper with parameterized Cypher, schema inspection, and graph serialization."""
from __future__ import annotations

import re
import threading
import time
from typing import Any

from neo4j import GraphDatabase, READ_ACCESS, unit_of_work
from neo4j.exceptions import AuthError, Neo4jError, ServiceUnavailable

from config import settings


class Neo4jConnectionError(Exception):
    """Raised when Neo4j Desktop is offline, unreachable, or authentication fails."""


class CypherValidationError(Exception):
    """Raised when a generated Cypher query violates read-only safety rules."""


_driver_lock = threading.Lock()
_driver_instance = None
_schema_lock = threading.Lock()
_schema_cache: dict[str, Any] = {"at": 0.0, "value": None}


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


def _map_neo4j_exception(exc: Exception) -> Neo4jConnectionError:
    if isinstance(exc, AuthError):
        return Neo4jConnectionError(
            "Autentikasi Neo4j gagal. Periksa NEO4J_USERNAME dan NEO4J_PASSWORD di file .env."
        )
    if isinstance(exc, ServiceUnavailable):
        return Neo4jConnectionError(
            f"Neo4j Desktop tidak aktif atau tidak dapat dijangkau di {settings.NEO4J_URI}. "
            "Pastikan DBMS 'DeltaAIG' sudah dijalankan (Start) di Neo4j Desktop."
        )
    if isinstance(exc, Neo4jError):
        return Neo4jConnectionError(f"Kesalahan Neo4j ({exc.code}): {exc.message}")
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
    except Neo4jConnectionError:
        raise
    except Exception as exc:
        raise _map_neo4j_exception(exc) from exc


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
    except Neo4jConnectionError:
        raise
    except Exception as exc:
        raise _map_neo4j_exception(exc) from exc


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
        err = exc if isinstance(exc, Neo4jConnectionError) else _map_neo4j_exception(exc)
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


def fetch_subgraph_by_keywords(keywords: list[str], limit_nodes: int = 24) -> dict[str, Any]:
    """Parameterized Cypher search returning real Neo4j nodes + 1-hop neighborhood edges."""
    clean_terms = [t.strip().lower() for t in keywords if len(t.strip()) >= 2][:12]
    if not clean_terms:
        return {"nodes": [], "edges": [], "cypher": ""}

    cypher = """
    MATCH (n)
    WHERE any(term IN $terms WHERE
        toLower(coalesce(n.name, '')) CONTAINS term OR
        toLower(coalesce(n.title, '')) CONTAINS term OR
        toLower(coalesce(n.stage_name, '')) CONTAINS term OR
        toLower(coalesce(n.summary, '')) CONTAINS term OR
        toLower(coalesce(n.lore, '')) CONTAINS term OR
        toLower(coalesce(n.description, '')) CONTAINS term OR
        toLower(coalesce(n.story_summary, '')) CONTAINS term OR
        toLower(coalesce(n.solution, '')) CONTAINS term OR
        toLower(coalesce(n.defeat_guide, '')) CONTAINS term OR
        toLower(coalesce(n.spare_guide, '')) CONTAINS term OR
        toLower(coalesce(n.effect, '')) CONTAINS term
    )
    WITH n,
         reduce(score = 0, term IN $terms |
            score +
            CASE WHEN toLower(coalesce(n.name, '')) = term OR toLower(coalesce(n.title, '')) = term THEN 10 ELSE 0 END +
            CASE WHEN toLower(coalesce(n.name, '')) CONTAINS term OR toLower(coalesce(n.title, '')) CONTAINS term OR toLower(coalesce(n.stage_name, '')) CONTAINS term THEN 5 ELSE 0 END +
            CASE WHEN toLower(coalesce(n.summary, n.lore, n.description, n.story_summary, '')) CONTAINS term THEN 2 ELSE 0 END
         ) AS match_score
    ORDER BY match_score DESC
    LIMIT $node_limit
    OPTIONAL MATCH (n)-[r]-(m)
    RETURN n, r, m, match_score
    LIMIT $edge_limit
    """
    records = run_raw_records(
        cypher,
        {"terms": clean_terms, "node_limit": limit_nodes, "edge_limit": limit_nodes * 5},
        max_rows=limit_nodes * 5,
    )
    return _collect_graph_from_records(records, cypher.strip())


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


def fetch_all_nodes_for_indexing() -> list[dict[str, Any]]:
    """Read all 584 nodes and their immediate relationship labels for local vector indexing."""
    cypher = """
    MATCH (n)
    OPTIONAL MATCH (n)-[r]->(m)
    WITH n, collect(DISTINCT type(r) + ' ' + coalesce(m.name, m.title, m.stage_name, ''))[0..12] AS outgoing
    RETURN elementId(n) AS id, labels(n) AS labels, properties(n) AS props, outgoing
    """
    return run_read_cypher(cypher, max_rows=1000)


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
