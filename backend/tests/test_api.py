"""Automated API & Cypher validation tests for DeltaAIG backend (works with pytest or `python backend/tests/test_api.py`)."""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database import init_db
from main import app
from neo4j_client import CypherValidationError, validate_read_cypher


init_db()
client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert "model" in data
    assert "vector" in data


def test_db_status_never_leaks_password():
    resp = client.get("/api/db/status")
    assert resp.status_code == 200
    raw = resp.text.lower()
    assert "password" not in raw
    data = resp.json()
    assert "connected" in data
    assert "database" in data
    assert "total_nodes" in data
    assert "total_relationships" in data


def test_cypher_validator_allows_read_only():
    q = validate_read_cypher("MATCH (h:Hero)-[:CAN_CAST]->(s:Spell) RETURN h.name, s.name LIMIT 10")
    assert q.startswith("MATCH")


def test_cypher_validator_blocks_write_and_procedures():
    for bad in [
        "CREATE (n:Test {name:'x'}) RETURN n",
        "MATCH (n) DETACH DELETE n RETURN count(n)",
        "CALL dbms.procedures() YIELD name RETURN name",
        "MATCH (n) SET n.x = 1 RETURN n",
    ]:
        raised = False
        try:
            validate_read_cypher(bad)
        except CypherValidationError:
            raised = True
        assert raised, f"Expected CypherValidationError for: {bad}"


def test_sessions_crud_and_profile():
    # Profile update ID -> EN -> ID
    r_prof = client.put("/api/profile", json={"preferred_lang": "en", "display_name": "Tester"})
    assert r_prof.status_code == 200
    assert r_prof.json()["preferred_lang"] == "en"

    # Create session
    r_create = client.post("/api/sessions", json={"title": "Test Jevil Session", "language": "en"})
    assert r_create.status_code == 200
    sid = r_create.json()["id"]

    # List & search
    r_list = client.get("/api/sessions?q=Jevil")
    assert r_list.status_code == 200
    assert any(s["id"] == sid for s in r_list.json()["sessions"])

    # Rename
    r_patch = client.patch(f"/api/sessions/{sid}", json={"title": "Renamed Jevil Session"})
    assert r_patch.status_code == 200
    assert r_patch.json()["title"] == "Renamed Jevil Session"

    # Delete
    r_del = client.delete(f"/api/sessions/{sid}")
    assert r_del.status_code == 200
    assert r_del.json()["deleted"] is True

    # Restore profile lang to id
    client.put("/api/profile", json={"preferred_lang": "id"})


def test_chat_stream_out_of_scope_sse():
    # Out-of-scope Chapter 7 query exercises Stages 1, 2, skipped 3/4/5, 6, 7 & SQLite persistence
    with client.stream(
        "POST",
        "/api/chat/stream",
        json={"question": "Ceritakan boss rahasia di Deltarune Chapter 7!", "language": "id"},
    ) as resp:
        assert resp.status_code == 200
        body = "".join(resp.iter_text())
    assert "event: session" in body
    assert "event: stage_start" in body
    assert "event: stage_end" in body
    assert '"status": "skipped"' in body
    assert "event: final" in body

    # Clean up test session created by stream
    sessions = client.get("/api/sessions?q=Chapter%207").json()["sessions"]
    for s in sessions:
        client.delete(f"/api/sessions/{s['id']}")


if __name__ == "__main__":
    tests = [
        test_health_endpoint,
        test_db_status_never_leaks_password,
        test_cypher_validator_allows_read_only,
        test_cypher_validator_blocks_write_and_procedures,
        test_sessions_crud_and_profile,
        test_chat_stream_out_of_scope_sse,
    ]
    for fn in tests:
        fn()
        print(f"[PASS] {fn.__name__}")
    print(f"All {len(tests)} backend tests passed.")
