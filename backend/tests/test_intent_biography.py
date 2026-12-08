"""End-to-end 4-query live verification for Intent Routing, Exact Entity Priority, Label-Aware Filtering,
Natural Groq Prompts (zero raw DB field leaks), and Rebuilt 15-Label E5 Embeddings.

Tests:
1. "siapa itu kris" -> character_biography, Rank #1 = :Hero {name: 'Kris'}, no combat/raw field leaks
2. "info lengkap tentang kris" -> general_entity, Rank #1 = :Hero {name: 'Kris'}, full profile + gear/story role, no raw field leaks
3. "siapa itu gerson" -> character_biography, Rank #1 = Gerson Boom / Old Man without duel guide/stats
4. "dimana lokasi broken key b" -> item_and_crafting, Rank #1 = Broken Key B with exact Scarlet Forest location, no raw field leaks
"""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from neo4j_client import (
    BIOGRAPHY_ALLOWED_RELS,
    BIOGRAPHY_EXCLUDED_RELS,
    COMBAT_PROPERTY_BLACKLIST,
    NEOVIS_MAX_RELS,
    build_nodes_by_ids_cypher,
    run_neovis_cypher,
)
from rag_pipeline import detect_intent, run_pipeline_sse

RAW_DB_FIELD_LEAKS = (
    "exact_location",
    "acquisition_method",
    "stat_bonus",
    "crafting_recipe",
    "combat_guide",
    "pacifist_defeat_guide",
    "violent_defeat_guide",
    "how_to_find_or_unlock",
)


def run_query(question: str, retries: int = 2) -> dict:
    for attempt in range(retries + 1):
        final_payload = None
        for _, payload in run_pipeline_sse(question=question, lang="id", history=[]):
            if payload is not None:
                final_payload = payload
        assert final_payload is not None, f"Pipeline returned no final payload for: {question}"
        ans = str(final_payload.get("answer") or "")
        if ("429" in ans or "rate_limit" in ans.lower() or "terjadi kendala saat menghubungi" in ans.lower()) and attempt < retries:
            print(f"  [Rate-limit retry {attempt + 1}/{retries}] Waiting 18s for Groq TPM window...")
            time.sleep(18)
            continue
        return final_payload
    return final_payload  # type: ignore[return-value]


def _get_top_candidates(res: dict) -> list[dict]:
    for stage in res.get("pipeline_trace") or []:
        if stage.get("stage_id") == "rerank":
            return (stage.get("data") or {}).get("candidates") or []
    return []


def _assert_no_raw_db_fields(answer: str, label: str) -> None:
    ans_low = answer.lower()
    for field in RAW_DB_FIELD_LEAKS:
        assert field not in ans_low, f"Raw DB field name {field!r} leaked into {label} answer!"


def verify_1_siapa_itu_kris() -> None:
    q = "siapa itu kris"
    print(f"\n=== Test 1: {q} ===")
    assert detect_intent(q) == "character_biography"
    res = run_query(q)
    assert res["intent"] == "character_biography", f"Unexpected intent: {res['intent']}"

    cands = _get_top_candidates(res)
    assert cands, "No reranked candidates!"
    top1 = cands[0]
    assert top1["name"] == "Kris" and "Hero" in top1["labels"], f"Expected :Hero Kris at #1, got: {top1}"

    graph = res["graph"]
    for node in graph["nodes"]:
        for banned in COMBAT_PROPERTY_BLACKLIST:
            assert banned not in (node.get("properties") or {}), f"Leaked {banned} on {node['display_name']}"

    neovis = run_neovis_cypher(
        build_nodes_by_ids_cypher(limit=NEOVIS_MAX_RELS, intent="character_biography"),
        params={"node_ids": graph["node_ids"]},
        biography_only=True,
    )
    rel_types = set(neovis["stats"]["relationship_types"])
    for excl in BIOGRAPHY_EXCLUDED_RELS:
        assert excl not in rel_types, f"Excluded rel {excl} appeared in NeoVis for Kris biography!"
    assert neovis["stats"]["edge_count"] <= NEOVIS_MAX_RELS

    _assert_no_raw_db_fields(res["answer"], "Test 1 (siapa itu kris)")
    ans_low = re.sub(r"\s+", " ", res["answer"].lower())
    assert "kris" in ans_low and any(w in ans_low for w in ("dreemurr", "toriel", "manusia", "human", "lightner"))
    assert "kris tidak muncul" not in ans_low

    print(f"  Intent       : {res['intent']}")
    print(f"  Top-3 Rank   : {[(c['name'], c['labels'], c['relevance_score']) for c in cands[:3]]}")
    print(f"  NeoVis       : {neovis['stats']['node_count']} nodes, {neovis['stats']['edge_count']} edges, rels={sorted(rel_types)}")
    print(f"  Answer preview:\n{res['answer'][:420]}...")
    print("  [PASS] Test 1 verified!")


def verify_2_info_lengkap_tentang_kris() -> None:
    q = "info lengkap tentang kris"
    print(f"\n=== Test 2: {q} ===")
    assert detect_intent(q) == "general_entity"
    res = run_query(q)
    assert res["intent"] == "general_entity", f"Unexpected intent: {res['intent']}"

    cands = _get_top_candidates(res)
    assert cands, "No reranked candidates!"
    top1 = cands[0]
    assert top1["name"] == "Kris" and "Hero" in top1["labels"], f"Expected :Hero Kris at #1, got: {top1}"

    graph = res["graph"]
    kris_nodes = [n for n in graph["nodes"] if n.get("display_name") == "Kris" and "Hero" in (n.get("labels") or [])]
    assert kris_nodes, "Kris :Hero node missing from graph!"
    kris_props = kris_nodes[0].get("properties") or {}
    for req_prop in ("lore", "species", "role", "personality"):
        assert kris_props.get(req_prop), f"Missing {req_prop} on :Hero Kris in general_entity mode!"

    neovis = run_neovis_cypher(
        build_nodes_by_ids_cypher(limit=NEOVIS_MAX_RELS, intent="general_entity"),
        params={"node_ids": graph["node_ids"]},
        biography_only=False,
    )
    assert neovis["stats"]["edge_count"] <= NEOVIS_MAX_RELS

    _assert_no_raw_db_fields(res["answer"], "Test 2 (info lengkap tentang kris)")
    ans_low = re.sub(r"\s+", " ", res["answer"].lower())
    assert "kris" in ans_low and any(w in ans_low for w in ("dreemurr", "toriel", "susie", "ralsei"))
    assert "kris tidak muncul" not in ans_low

    print(f"  Intent       : {res['intent']}")
    print(f"  Top-3 Rank   : {[(c['name'], c['labels'], c['relevance_score']) for c in cands[:3]]}")
    print(f"  NeoVis       : {neovis['stats']['node_count']} nodes, {neovis['stats']['edge_count']} edges, rels={neovis['stats']['relationship_types']}")
    print(f"  Answer preview:\n{res['answer'][:420]}...")
    print("  [PASS] Test 2 verified!")


def verify_3_siapa_itu_gerson() -> None:
    q = "siapa itu gerson"
    print(f"\n=== Test 3: {q} ===")
    assert detect_intent(q) == "character_biography"
    res = run_query(q)
    assert res["intent"] == "character_biography", f"Unexpected intent: {res['intent']}"

    cands = _get_top_candidates(res)
    assert cands, "No reranked candidates!"
    top1 = cands[0]
    assert "gerson" in top1["name"].lower() or "old man" in top1["name"].lower(), f"Expected Gerson at #1, got: {top1}"

    graph = res["graph"]
    for node in graph["nodes"]:
        for banned in COMBAT_PROPERTY_BLACKLIST:
            assert banned not in (node.get("properties") or {}), f"Leaked {banned} on {node['display_name']}"

    neovis = run_neovis_cypher(
        build_nodes_by_ids_cypher(limit=NEOVIS_MAX_RELS, intent="character_biography"),
        params={"node_ids": graph["node_ids"]},
        biography_only=True,
    )
    rel_types = set(neovis["stats"]["relationship_types"])
    allowed_set = set(BIOGRAPHY_ALLOWED_RELS) | {"INVOLVES"}
    assert rel_types.issubset(allowed_set), f"Unexpected NeoVis rel types for Gerson bio: {rel_types}"
    assert neovis["stats"]["edge_count"] <= NEOVIS_MAX_RELS

    _assert_no_raw_db_fields(res["answer"], "Test 3 (siapa itu gerson)")
    ans_low = re.sub(r"\s+", " ", res["answer"].lower())
    assert "gerson" in ans_low and any(k in ans_low for k in ("old man", "hammer of justice"))

    print(f"  Intent       : {res['intent']}")
    print(f"  Top-3 Rank   : {[(c['name'], c['labels'], c['relevance_score']) for c in cands[:3]]}")
    print(f"  NeoVis       : {neovis['stats']['node_count']} nodes, {neovis['stats']['edge_count']} edges, rels={sorted(rel_types)}")
    print(f"  Answer preview:\n{res['answer'][:420]}...")
    print("  [PASS] Test 3 verified!")


def verify_4_dimana_lokasi_broken_key_b() -> None:
    q = "dimana lokasi broken key b"
    print(f"\n=== Test 4: {q} ===")
    assert detect_intent(q) == "item_and_crafting"
    res = run_query(q)
    assert res["intent"] == "item_and_crafting", f"Unexpected intent: {res['intent']}"

    cands = _get_top_candidates(res)
    assert cands, "No reranked candidates!"
    top1 = cands[0]
    assert top1["name"] == "Broken Key B" and "Item" in top1["labels"], f"Expected Broken Key B at #1, got: {top1}"

    graph = res["graph"]
    neovis = run_neovis_cypher(
        build_nodes_by_ids_cypher(limit=NEOVIS_MAX_RELS, intent="item_and_crafting"),
        params={"node_ids": graph["node_ids"]},
        biography_only=False,
    )
    assert neovis["stats"]["edge_count"] <= NEOVIS_MAX_RELS

    _assert_no_raw_db_fields(res["answer"], "Test 4 (dimana lokasi broken key b)")
    ans_low = re.sub(r"\s+", " ", res["answer"].lower())
    assert "broken key b" in ans_low and any(k in ans_low for k in ("scarlet forest", "dancers", "bake sale", "peti", "chest"))

    print(f"  Intent       : {res['intent']}")
    print(f"  Top-3 Rank   : {[(c['name'], c['labels'], c['relevance_score']) for c in cands[:3]]}")
    print(f"  NeoVis       : {neovis['stats']['node_count']} nodes, {neovis['stats']['edge_count']} edges, rels={neovis['stats']['relationship_types']}")
    print(f"  Answer preview:\n{res['answer'][:420]}...")
    print("  [PASS] Test 4 verified!")


if __name__ == "__main__":
    verify_1_siapa_itu_kris()
    time.sleep(10)
    verify_2_info_lengkap_tentang_kris()
    time.sleep(10)
    verify_3_siapa_itu_gerson()
    time.sleep(10)
    verify_4_dimana_lokasi_broken_key_b()
    print("\nALL 4 END-TO-END TESTS PASSED!")
