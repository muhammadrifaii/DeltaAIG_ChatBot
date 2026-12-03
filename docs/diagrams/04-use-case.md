# 4. Use Case Diagram

```mermaid
flowchart LR
    User(["Pengguna / Pemain Deltarune"])
    Neo4j[("Neo4j Desktop DBMS")]
    Groq(["Groq LLM API"])

    subgraph DeltaAIG["Sistem Web AI Chatbot DeltaAIG"]
        UC1["Mengelola Sesi Chat<br/>(New, Rename, Delete, Search)"]
        UC2["Mengajukan Pertanyaan<br/>(Natural Language ID / EN)"]
        UC3["Memantau Pipeline Trace SSE<br/>(7 Tahap Real-Time)"]
        UC4["Melihat Referensi Sumber<br/>& Pertanyaan Lanjutan"]
        UC5["Eksplorasi Knowledge Graph<br/>(Klik Node, Zoom, Tanya Node)"]
        UC6["Bookmark & Feedback<br/>(Like / Dislike / Copy / Regenerate)"]
        UC7["Memeriksa Status Koneksi Neo4j<br/>(Node, Relasi, Label, Types)"]
        UC8["Mengatur Bahasa & Tema UI<br/>(Indonesia / English, Light/Dark)"]
    end

    User --- UC1
    User --- UC2
    User --- UC3
    User --- UC4
    User --- UC5
    User --- UC6
    User --- UC7
    User --- UC8

    UC2 -.->|"Query Cypher & Subgraf"| Neo4j
    UC5 -.->|"Detail Node & Tetangga"| Neo4j
    UC7 -.->|"Uji Koneksi & Statistik"| Neo4j
    UC2 -.->|"Rewrite, Scope & Streaming"| Groq
```
