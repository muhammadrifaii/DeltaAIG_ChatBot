# 3. Flowchart Pipeline RAG + Knowledge Graph

```mermaid
flowchart LR
    subgraph Input["1. Pra-Pemrosesan Kueri"]
        U["Pertanyaan Asli"] --> RW["Query Rewriter (Groq LLM)"]
        RW --> SC["Scope Checker:<br/>Deltarune Ch 1-5"]
    end

    subgraph Retrieval["2. Hybrid Retrieval"]
        SC -->|"In Scope"| VEC["Local Vector Search<br/>(all-MiniLM-L6-v2 + FAISS/Cosine)"]
        SC -->|"In Scope"| ENT["Entity & Intent Resolver<br/>(Disambiguasi Cliffs, OST name/title)"]
        ENT --> CYP["Parameterized Cypher &<br/>Read-Only Text2Cypher"]
        CYP --> NEO[("Neo4j Desktop<br/>584 Node, 1.912 Relasi")]
        NEO --> SUB["Ekstraksi Subgraf<br/>(Nodes, Edges, Properties)"]
    end

    subgraph RankGen["3. Reranking & Grounded Generation"]
        VEC --> RR["Reranker:<br/>Selected vs Rejected (Threshold)"]
        SUB --> RR
        RR --> CTX["Context Builder +<br/>Source Reference Extractor"]
        CTX --> LLM["Groq LLM Streaming<br/>(Grounded, Anti-Halusinasi, ID/EN)"]
        LLM --> OUT["Jawaban + Referensi +<br/>Follow-up Questions + Graf"]
    end
```
