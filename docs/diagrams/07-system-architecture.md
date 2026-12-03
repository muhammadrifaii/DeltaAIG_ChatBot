# 7. Arsitektur Sistem DeltaAIG

```mermaid
flowchart TB
    subgraph Client["Presentation Layer (Frontend React + Vite + Tailwind v4)"]
        LP["Landing Page<br/>(DESIGN.md Editorial + Aset Deltarune)"]
        SB["Sidebar Kiri<br/>(History, Search, Bookmark, Settings, Profil)"]
        CP["Panel Chat Utama<br/>(ChatGPT UI + SSE Pipeline Trace + Referensi)"]
        KGE["Panel Knowledge Graph<br/>(Force-Graph Interaktif, Detail Node, Zoom/Reset)"]
        DBC["Halaman Database Connection<br/>(Status, Total Node/Relasi, Label, Types)"]
    end

    subgraph Server["Application & AI Layer (Backend FastAPI)"]
        REST["REST API<br/>(/api/sessions, /api/db/status, /api/graph)"]
        SSE["SSE Streaming Endpoint<br/>(/api/chat/stream)"]
        PIPE["7-Stage RAG + KG Orchestrator<br/>(Rewrite -> Scope -> Hybrid -> Rerank -> Stream)"]
        I18N["Backend Language Prompting (ID / EN)"]
    end

    subgraph Data["Data & Model Layer"]
        SQL[("SQLite Database<br/>(Sessions, Messages, Bookmarks, Feedback)")]
        VEC[("Local Vector Index<br/>(all-MiniLM-L6-v2 + FAISS/NumPy)")]
        NEO[("Neo4j Desktop<br/>(bolt://localhost:7687 · 584 Node, 1.912 Relasi)")]
        GROQ(["Groq Cloud API<br/>(LLM Reasoning & Streaming)"])
    end

    LP & SB & CP & KGE & DBC <-->|"HTTP JSON / EventSource SSE"| REST & SSE
    REST --> SQL
    REST --> NEO
    SSE --> PIPE
    PIPE --> I18N
    PIPE <--> SQL
    PIPE <--> VEC
    PIPE <-->|"Parameterized Read-Only Cypher"| NEO
    PIPE <-->|"Chat Completions Stream"| GROQ
```
