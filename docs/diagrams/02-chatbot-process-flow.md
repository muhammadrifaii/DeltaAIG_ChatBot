# 2. Flowchart Proses AI Chatbot

```mermaid
flowchart TD
    Q["Pertanyaan Pengguna + Bahasa Aktif (ID/EN) + Session ID"] --> SaveUser["Simpan Pesan Pengguna ke SQLite"]
    SaveUser --> S1["Tahap 1: Rewriting Your Question<br/>LLM menyusun ulang kueri agar eksplisit & bebas ambigu"]
    S1 --> S2{"Tahap 2: Checking Question Scope<br/>Apakah terkait Deltarune Chapter 1-5?"}

    S2 -->|"Out of Scope"| SkipRest["Tahap 3, 4, 5 ditandai 'skipped'"]
    SkipRest --> OutScopeAns["Tahap 6: Susun Penjelasan Batas Pengetahuan<br/>sesuai bahasa aktif (ID/EN)"]
    OutScopeAns --> SaveAI["Simpan Jawaban ke SQLite"]

    S2 -->|"In Scope"| S3["Tahap 3: Searching Relevant Information<br/>Hybrid Vector Search (all-MiniLM-L6-v2) jika indeks siap<br/>atau Keyword/Entity Extraction"]
    S3 --> S4["Tahap 4: Retrieving Knowledge Graph<br/>Parameterized Cypher + Text2Cypher Read-Only ke Neo4j"]
    S4 --> DBCheck{"Neo4j Aktif & Data Ditemukan?"}

    DBCheck -->|"Koneksi Neo4j Gagal"| ErrNode["Emit Error State ke SSE<br/>Tampilkan panduan aktifkan Neo4j Desktop"]
    DBCheck -->|"Node/Relasi Ditemukan atau Kosong"| S5["Tahap 5: Reranking Results<br/>Skor gabungan Cosine + Graph Match + Threshold"]

    S5 --> S6["Tahap 6: Preparing Your Answer<br/>Susun konteks terverifikasi -> Stream token dari Groq LLM"]
    S6 --> S7["Tahap 7: Done<br/>Kirim ringkasan waktu total, referensi, & subgraf Neo4j"]
    S7 --> SaveAI
```
