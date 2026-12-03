"""CLI script to verify Neo4j Desktop connection, database schema, and Groq API without exposing secrets."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import settings
from neo4j_client import test_connection
from groq import Groq


def main() -> int:
    print("=== DeltaAIG Connection Diagnostic ===")
    print(f"Neo4j URI      : {settings.NEO4J_URI}")
    print(f"Neo4j Database : {settings.NEO4J_DATABASE}")
    print(f"Neo4j User     : {settings.NEO4J_USERNAME}")

    neo = test_connection()
    if neo["connected"]:
        print(f"[OK] Neo4j Connected! Nodes={neo['total_nodes']}, Relationships={neo['total_relationships']}")
        print(f"     Labels ({len(neo['labels'])}): " + ", ".join(f"{x['label']}({x['count']})" for x in neo["labels"]))
        print(f"     Rel Types ({len(neo['relationship_types'])}): " + ", ".join(x["type"] for x in neo["relationship_types"][:12]))
        print(f"     Neo4j Vector Index: {'Yes' if neo['has_neo4j_vector_index'] else 'No (will use local MiniLM vector index)'}")
    else:
        print(f"[FAIL] Neo4j: {neo['error']}")

    print(f"\nGroq Model     : {settings.GROQ_MODEL}")
    if not settings.GROQ_API_KEY or "replace" in settings.GROQ_API_KEY:
        print("[FAIL] GROQ_API_KEY belum diisi di .env")
        return 1

    try:
        client = Groq(api_key=settings.GROQ_API_KEY, timeout=20.0)
        resp = client.chat.completions.create(
            model=settings.GROQ_MODEL,
            messages=[{"role": "user", "content": "Reply with exactly: OK"}],
            max_completion_tokens=120,
            reasoning_effort=settings.GROQ_REASONING_EFFORT,
        )
        text = (resp.choices[0].message.content or "").strip()
        print(f"[OK] Groq API responded: {text[:80]!r}")
    except Exception as exc:
        print(f"[FAIL] Groq API error: {type(exc).__name__}: {exc}")
        return 1

    return 0 if neo["connected"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
