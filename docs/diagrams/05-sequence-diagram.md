# 5. Sequence Diagram (Alur Tanya Jawab + SSE Pipeline)

```mermaid
sequenceDiagram
    autonumber
    actor User as Pengguna
    participant UI as Frontend React (Chat & KG)
    participant API as Backend FastAPI
    participant SQL as SQLite (Chat History)
    participant Vec as Local Vector (MiniLM)
    participant Neo as Neo4j Desktop
    participant LLM as Groq LLM API

    User->>UI: Kirim pertanyaan (Enter)
    UI->>API: POST /api/chat/stream (SSE)
    API->>SQL: Simpan pesan pengguna (session_id)

    API-->>UI: event: stage_start (1. Rewriting)
    API->>LLM: Rewrite pertanyaan
    LLM-->>API: Pertanyaan hasil rewrite
    API-->>UI: event: stage_end (rewritten_query, duration_ms)

    API-->>UI: event: stage_start (2. Checking Scope)
    API->>LLM: Cek cakupan Deltarune Ch 1-5
    LLM-->>API: In Scope / Out of Scope + alasan
    API-->>UI: event: stage_end (in_scope, reason, duration_ms)

    API-->>UI: event: stage_start (3. Searching Relevant Info)
    API->>Vec: Cosine similarity search (jika indeks aktif)
    Vec-->>API: Kandidat + cosine score
    API-->>UI: event: stage_end (candidates, duration_ms)

    API-->>UI: event: stage_start (4. Retrieving Knowledge Graph)
    API->>Neo: Parameterized Cypher + Subgraph Query
    Neo-->>API: Nodes, Relationships, Properties
    API-->>UI: event: stage_end (node_count, rel_count, graph_data)

    API-->>UI: event: stage_start (5. Reranking Results)
    API-->>UI: event: stage_end (selected/rejected + threshold)

    API-->>UI: event: stage_start (6. Preparing Answer)
    API->>LLM: Stream prompt + konteks terverifikasi (ID/EN)
    loop Token Streaming
        LLM-->>API: Chunk token
        API-->>UI: event: token (delta)
    end
    API-->>UI: event: stage_end (Preparing Answer)

    API->>SQL: Simpan jawaban AI, referensi, & snapshot graf
    API-->>UI: event: done (total_ms, references, follow_ups, graph)
```
