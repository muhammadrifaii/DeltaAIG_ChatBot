"""Automated API & Cypher validation tests for DeltaAIG backend (works with pytest or `python backend/tests/test_api.py`)."""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from neo4j.exceptions import AuthError, Neo4jError, ServiceUnavailable

from database import init_db
from main import app
from neo4j_client import (
    BIOGRAPHY_EXCLUDED_RELS,
    COMBAT_PROPERTY_BLACKLIST,
    CORE_15_LABELS,
    NEOVIS_MAX_RELS,
    CypherValidationError,
    Neo4jConnectionError,
    Neo4jQueryError,
    _map_neo4j_exception,
    build_nodes_by_ids_cypher,
    build_search_neovis_cypher,
    filter_biography_properties,
    format_node_properties_by_label,
    is_biography_relationship_allowed,
    sanitize_lucene_query,
    serialize_records_for_neovis,
    validate_read_cypher,
)
from rag_pipeline import (
    _extract_keywords,
    _fallback_resolve_followup,
    _is_likely_deltarune_or_followup,
    _strip_html_br,
    detect_intent,
)
from vector_store import format_e5_passage, format_e5_query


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


def test_neovis_config_never_leaks_credentials():
    resp = client.get("/api/graph/neovis/config")
    assert resp.status_code == 200
    data = resp.json()
    assert "password" not in data
    assert "username" not in data
    assert "serverPassword" not in data
    assert "serverUser" not in data
    assert data["mode"] == "backend-proxy"
    assert "database" in data
    assert "default_cypher" in data
    assert "MATCH" in data["default_cypher"].upper()


def test_neovis_query_blocks_write_cypher():
    for bad_cypher in [
        "CREATE (n:Hacker {name:'x'}) RETURN n",
        "MATCH (n) DETACH DELETE n RETURN count(n)",
        "MATCH (n) SET n.hp = 9999 RETURN n",
    ]:
        resp = client.post("/api/graph/neovis/query", json={"cypher": bad_cypher})
        assert resp.status_code == 400, f"Expected 400 for unsafe Cypher: {bad_cypher}"


def test_neovis_record_serialization_empty():
    payload = serialize_records_for_neovis([], "MATCH (n) RETURN n LIMIT 5")
    assert payload["records"] == []
    assert payload["stats"]["node_count"] == 0
    assert payload["stats"]["edge_count"] == 0
    assert payload["cypher"] == "MATCH (n) RETURN n LIMIT 5"


def test_lucene_sanitization_strips_special_chars():
    dirty = 'dimana lokasi (Door Key) + [Broken Key A/B/C]? "Jevil" && !test: *~^\\{}|-'
    clean = sanitize_lucene_query(dirty)
    for ch in '+&|!(){}[]^"~*?:\\/':
        assert ch not in clean, f"Lucene char {ch!r} leaked into: {clean}"
    assert "Door" in clean and "Jevil" in clean


def test_followup_rewrite_and_scope_guardrail():
    history = [
        {"role": "user", "content": "Bagaimana cara membuka boss rahasia Jevil di Chapter 1?"},
        {
            "role": "assistant",
            "content": "Untuk membuka sel Jevil di Card Castle lantai ??????, kamu memerlukan Door Key.",
            "entities": ["Jevil", "Door Key"],
        },
    ]
    q = "dimana lokasi semua kunci tersebut?"
    resolved = _fallback_resolve_followup(q, q, history)
    for expected in ("Door Key", "Broken Key A", "Broken Key B", "Broken Key C", "Jevil"):
        assert expected in resolved, f"Expected {expected!r} in resolved query: {resolved}"

    # Short follow-ups & item/key/puzzle questions must be classified IN_SCOPE
    assert _is_likely_deltarune_or_followup(q, resolved, history) is True
    assert _is_likely_deltarune_or_followup("bagaimana cara mendapatkan item ini?", "cara mendapatkan item", history) is True
    assert _is_likely_deltarune_or_followup("dimana lokasi Broken Key A?", "lokasi Broken Key A", []) is True

    # Keyword extractor preserves multi-word canonical entities
    kws = _extract_keywords(resolved)
    assert "broken key a" in kws and "door key" in kws

    # <br> sanitizer keeps pure Markdown
    assert "<br" not in _strip_html_br("| A | - Satu <br> - Dua |").lower()


def test_neo4j_error_distinction_and_type_safe_search_cypher():
    # 1) Network/Auth errors map to Neo4jConnectionError
    conn_err = _map_neo4j_exception(ServiceUnavailable("Unable to connect"))
    assert isinstance(conn_err, Neo4jConnectionError)
    auth_err = _map_neo4j_exception(AuthError("Invalid credentials"))
    assert isinstance(auth_err, Neo4jConnectionError)

    # 2) Cypher client errors (e.g. TypeError) map to Neo4jQueryError (NOT Neo4jConnectionError)
    cypher_err = Neo4jError._hydrate_neo4j(
        code="Neo.ClientError.Statement.TypeError",
        message="Expected a string value for 'toLower', but got: StringArray[...]",
    )
    mapped = _map_neo4j_exception(cypher_err, cypher="MATCH (n) RETURN n")
    assert isinstance(mapped, Neo4jQueryError)
    assert not isinstance(mapped, Neo4jConnectionError)
    assert mapped.code == "Neo.ClientError.Statement.TypeError"
    assert "StringArray" in mapped.original_message

    # 3) Search Cypher validates read-only AND guards LIST/StringArray properties with valueType
    search_cypher = build_search_neovis_cypher(limit_nodes=24, limit_edges=NEOVIS_MAX_RELS)
    validated = validate_read_cypher(search_cypher)
    assert "valueType(" in validated
    assert "STARTS WITH 'LIST'" in validated
    assert "n.detailed_steps" in validated
    assert "n.solution" in validated
    assert "n.real_name" in validated
    assert "n.aliases" in validated
    assert "n.step_by_step_solution" not in validated
    assert "n.unlock_summary" not in validated
    assert "toLower(coalesce(n.detailed_steps" not in validated


def test_e5_prefixes_and_15_label_schema():
    assert len(CORE_15_LABELS) == 15
    assert "Hero" in CORE_15_LABELS
    assert "DarkWorldNPC" in CORE_15_LABELS
    assert "LightWorldNPC" in CORE_15_LABELS
    assert "NPC" not in CORE_15_LABELS
    assert "Location" not in CORE_15_LABELS

    assert format_e5_passage("Gerson Boom") == "passage: Gerson Boom"
    assert format_e5_passage("passage: Gerson Boom") == "passage: Gerson Boom"
    assert format_e5_query("siapa itu gerson") == "query: siapa itu gerson"
    assert format_e5_query("query: siapa itu gerson") == "query: siapa itu gerson"


def test_intent_routing_and_biography_filters():
    # 1) 5-mode Intent routing accuracy: NEVER misroute character queries into item_and_crafting
    assert detect_intent("kris") == "character_biography"
    assert detect_intent("siapa itu kris") == "character_biography"
    assert detect_intent("ceritakan tentang kris") == "character_biography"
    assert detect_intent("info kris") == "character_biography"
    assert detect_intent("lore kris") == "character_biography"
    assert detect_intent("siapa itu kris dan bagaimana biografinya") == "character_biography"
    assert detect_intent("siapa itu gerson") == "character_biography"
    assert detect_intent("Ceritakan tentang Jevil") == "character_biography"
    assert detect_intent("Apa karakter utama Deltarune?") == "character_biography"

    # Complete/comprehensive character queries -> general_entity (NOT item_and_crafting!)
    assert detect_intent("info lengkap tentang kris") == "general_entity"
    assert detect_intent("info lengkap kris termasuk perlengkapan dan peran cerita") == "general_entity"

    assert detect_intent("bagaimana cara membuka dan mengalahkan jevil") == "boss_and_enemy_guide"
    assert detect_intent("Berapa HP dan attack Spamton NEO?") == "boss_and_enemy_guide"
    assert detect_intent("Bagaimana cara spare enemy Rudinn?") == "boss_and_enemy_guide"

    # Explicit item/shop/crafting/key queries -> item_and_crafting
    assert detect_intent("dimana lokasi broken key b") == "item_and_crafting"
    assert detect_intent("dimana lokasi broken key b dan berapa harga spookysword") == "item_and_crafting"
    assert detect_intent("Item apa yang dijual Seam dan bagaimana fusi di Malius?") == "item_and_crafting"

    assert detect_intent("Jelaskan alur Snowgrave Route dan Dark World di Chapter 2") == "route_and_story"
    assert detect_intent("Ringkas cerita Chapter 1 Deltarune") == "route_and_story"

    # 2) Label-aware property formatter: Hero NEVER loses lore/species/role/personality even in item_and_crafting or general_entity
    kris_raw = {
        "name": "Kris",
        "real_name": "Kris Dreemurr",
        "species": "Human",
        "world": "Light World",
        "role": "Protagonist",
        "personality": "Quiet, mischievous, caring",
        "light_world_form": "Human child",
        "lore": "Adopted human child of the Dreemurr family.",
        "entered_dark_world": True,
        "dark_world_status": "Leader",
        "dark_world_appearance": "Blue-skinned knight",
        "combat_guide": "Commands party ACTs and fights with sword.",
    }
    kris_in_bio = format_node_properties_by_label(kris_raw, ["Hero"], intent="character_biography")
    assert kris_in_bio["lore"] == "Adopted human child of the Dreemurr family."
    assert kris_in_bio["personality"] == "Quiet, mischievous, caring"
    assert "combat_guide" not in kris_in_bio

    kris_in_general = format_node_properties_by_label(kris_raw, ["Hero"], intent="general_entity")
    assert kris_in_general["lore"] == "Adopted human child of the Dreemurr family."
    assert kris_in_general["combat_guide"] == "Commands party ACTs and fights with sword."

    kris_in_item = format_node_properties_by_label(kris_raw, ["Hero"], intent="item_and_crafting")
    assert kris_in_item["lore"] == "Adopted human child of the Dreemurr family."
    assert kris_in_item["species"] == "Human"
    assert kris_in_item["role"] == "Protagonist"
    assert kris_in_item["personality"] == "Quiet, mischievous, caring"
    assert "exact_location" not in kris_in_item

    item_raw = {
        "name": "Spookysword",
        "category": "Weapon",
        "stat_bonus": "AT +2",
        "effect": "Halloween sword",
        "exact_location": "Toko Seam",
        "acquisition_method": "Beli 200 D$",
        "usage_instruction": "Equip on Kris",
        "crafting_recipe": None,
    }
    item_fmt = format_node_properties_by_label(item_raw, ["Item"], intent="item_and_crafting")
    assert item_fmt["stat_bonus"] == "AT +2"
    assert item_fmt["exact_location"] == "Toko Seam"
    assert "crafting_recipe" not in item_fmt  # Never emit None values

    # 2b) Property whitelist strictly blocks all combat/guide/stat fields in character_biography
    gerson_raw = {
        "name": "Old Man (Hammer of Justice)",
        "real_name": "Gerson Boom",
        "species": "Turtle Monster",
        "world": "Dark World",
        "role": "Mentor & Legendary Hero",
        "personality": "Wise, jovial, encouraging",
        "light_world_form": "Ashes / Hammer memento",
        "lore": "Manifestation of the late author Gerson Boom.",
        "entered_dark_world": True,
        "dark_world_status": "Darkner manifestation",
        "dark_world_appearance": "Armored old turtle",
        "aliases": ["Hammer of Justice", "Gerson"],
        "combat_guide": "Defend green soul attacks",
        "pacifist_defeat_guide": "Survive and ACT",
        "violent_defeat_guide": "Cannot be defeated violently",
        "spare_guide": "Survive duel",
        "how_to_find_or_unlock": "Play piano puzzle in Church",
        "recommended_items": ["TensionMax"],
        "reward": "JusticeAxe / Shadow Crystal",
        "hp": 4500,
        "attack": 14,
        "defense": 4,
        "boss_type": "Secret Boss",
    }
    filtered = filter_biography_properties(gerson_raw)
    assert filtered["name"] == "Old Man (Hammer of Justice)"
    assert filtered["real_name"] == "Gerson Boom"
    assert filtered["personality"] == "Wise, jovial, encouraging"
    assert filtered["light_world_form"] == "Ashes / Hammer memento"
    assert filtered["lore"] == "Manifestation of the late author Gerson Boom."
    for banned in COMBAT_PROPERTY_BLACKLIST:
        assert banned not in filtered, f"Banned property {banned!r} leaked into biography props!"

    # 3) Relationship whitelist allows FRIEND_OF, FAMILY_OF, MANIFESTS_AS, ENTERED_DARK_WORLD, APPEARS_IN, LOCATED_IN, HAS_THEME, and Lore INVOLVES only
    assert is_biography_relationship_allowed("FRIEND_OF", ["Hero"], ["Hero"]) is True
    assert is_biography_relationship_allowed("FAMILY_OF", ["LightWorldNPC"], ["LightWorldNPC"]) is True
    assert is_biography_relationship_allowed("MANIFESTS_AS", ["LightWorldNPC"], ["Boss", "DarkWorldNPC"]) is True
    assert is_biography_relationship_allowed("ENTERED_DARK_WORLD", ["Hero"], ["DarkWorld"]) is True
    assert is_biography_relationship_allowed("APPEARS_IN", ["Boss"], ["Chapter"]) is True
    assert is_biography_relationship_allowed("LOCATED_IN", ["Boss"], ["DarkWorld"]) is True
    assert is_biography_relationship_allowed("HAS_THEME", ["Boss"], ["OST"]) is True
    assert is_biography_relationship_allowed("INVOLVES", ["Lore"], ["Boss"]) is True
    assert is_biography_relationship_allowed("INVOLVES", ["RouteStage"], ["Boss"]) is False
    for excluded in BIOGRAPHY_EXCLUDED_RELS:
        assert is_biography_relationship_allowed(excluded, ["Boss"], ["Item"]) is False

    # 4) NeoVis Cypher in all modes enforces LIMIT <= 35 and intent-specific edge filters
    bio_neovis_cypher = build_nodes_by_ids_cypher(limit=80, intent="character_biography")
    validate_read_cypher(bio_neovis_cypher)
    assert "LIMIT 35" in bio_neovis_cypher
    assert "FAMILY_OF" in bio_neovis_cypher
    assert "MANIFESTS_AS" in bio_neovis_cypher
    assert "DROPS" in bio_neovis_cypher and "NOT type(r) IN" in bio_neovis_cypher

    boss_neovis_cypher = build_nodes_by_ids_cypher(limit=35, intent="boss_and_enemy_guide")
    validate_read_cypher(boss_neovis_cypher)
    assert "REQUIRES_ITEM" in boss_neovis_cypher
    assert "UNLOCKS_BOSS" not in boss_neovis_cypher
    assert "LIMIT 35" in boss_neovis_cypher

    item_neovis_cypher = build_nodes_by_ids_cypher(limit=35, intent="item_and_crafting")
    validate_read_cypher(item_neovis_cypher)
    assert "SELLS" in item_neovis_cypher
    assert "CRAFTED_FROM" in item_neovis_cypher
    assert "LIMIT 35" in item_neovis_cypher


if __name__ == "__main__":
    tests = [
        test_health_endpoint,
        test_db_status_never_leaks_password,
        test_cypher_validator_allows_read_only,
        test_cypher_validator_blocks_write_and_procedures,
        test_sessions_crud_and_profile,
        test_chat_stream_out_of_scope_sse,
        test_neovis_config_never_leaks_credentials,
        test_neovis_query_blocks_write_cypher,
        test_neovis_record_serialization_empty,
        test_lucene_sanitization_strips_special_chars,
        test_followup_rewrite_and_scope_guardrail,
        test_neo4j_error_distinction_and_type_safe_search_cypher,
        test_e5_prefixes_and_15_label_schema,
        test_intent_routing_and_biography_filters,
    ]
    for fn in tests:
        fn()
        print(f"[PASS] {fn.__name__}")
    print(f"All {len(tests)} backend tests passed.")
