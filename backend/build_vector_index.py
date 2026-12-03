"""CLI script to build the local MiniLM vector index from live Neo4j Desktop nodes."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from vector_store import build_vector_index_from_neo4j


def main() -> int:
    print("Building local vector index from live Neo4j nodes...")
    try:
        res = build_vector_index_from_neo4j()
        print(
            f"[OK] Indexed {res['document_count']} nodes using {res['model']} "
            f"in {res['duration_ms']} ms."
        )
        return 0
    except Exception as exc:
        print(f"[FAIL] Could not build vector index: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
