# 8. Diagram Koneksi Frontend, Backend, AI, dan Neo4j

```mermaid
flowchart LR
    FE["Frontend Web App<br/>React + Vite<br/>http://localhost:5173"]
    BE["Backend FastAPI + Uvicorn<br/>Python 3.14<br/>http://127.0.0.1:8000"]
    SQL[("SQLite File<br/>data/deltaaig_chat.db")]
    VEC[("Vector Cache<br/>data/vector_index.npz<br/>all-MiniLM-L6-v2")]
    NEO[("Neo4j Desktop DBMS 'DeltaAIG'<br/>bolt://localhost:7687<br/>Database: neo4j")]
    AI(["Groq API Endpoint<br/>https://api.groq.com"])

    FE <-->|"REST JSON & SSE<br/>(Vite Proxy /api -> :8000)"| BE
    BE <-->|"SQLAlchemy ORM<br/>(Read/Write History)"| SQL
    BE <-->|"Cosine Similarity<br/>(Read Local Embeddings)"| VEC
    BE <-->|"Neo4j Python Driver 6.x<br/>(READ_ACCESS, Parameterized Cypher)"| NEO
    BE <-->|"HTTPS Bearer GROQ_API_KEY<br/>(.env server-side only)"| AI
```
