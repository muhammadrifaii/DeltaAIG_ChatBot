# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Pemain *Deltarune* (Chapter 1–5):** Mencari panduan mengalahkan 30 bos, solusi 46 puzzle, mekanik rekrut/spare 39 musuh, jalur rute bercabang (*Weird Route*, *Sword*, *Shadow Crystal*, *Normal*, *No-Recruit*), lore ramalan, serta daftar item, spell, dan OST.
- **Dosen & Penguji Akademik Basis Data Graf (Teknik Informatika UIR):** Mengevaluasi integrasi nyata Neo4j Desktop (`584` node, `1.912` relationship, `14` label, `31` tipe relasi), query Cypher terparameterisasi, transparansi pipeline RAG + Knowledge Graph secara real-time, serta keakuratan referensi tanpa halusinasi.

## Product Purpose

**DeltaAIG** adalah aplikasi web AI Chatbot dan penjelajah Knowledge Graph untuk game *Deltarune* (Chapter 1–5) yang menjawab pertanyaan bahasa natural (Bahasa Indonesia & English) langsung dari basis data graf Neo4j Desktop yang terverifikasi, lengkap dengan jejak proses AI 7-tahap (SSE), kartu referensi node, riwayat percakapan persisten (SQLite), dan visualisasi graf interaktif.

## Positioning

Berbeda dari chatbot teks biasa atau wiki statis, DeltaAIG memadukan **Hybrid Retrieval (Vector Search lokal `all-MiniLM-L6-v2` + Parameterized Cypher Multi-Hop Neo4j)** dengan **7-Stage Real-Time Pipeline Trace (SSE)** dan **Interactive Knowledge Graph Explorer** sehingga setiap jawaban dapat ditelusuri langsung ke node, properti, relasi, dan kueri Cypher aktualnya.

## Operating Context

- Berjalan lokal di browser (`http://localhost:5173` / FastAPI `http://127.0.0.1:8000`) terhubung ke **Neo4j Desktop** (`bolt://localhost:7687`, database `neo4j`) dan **Groq Cloud API**.
- Pengguna berpindah antar 4 permukaan utama: **Landing Page** (pengenalan & pintu masuk), **Workspace Chatbot** (sidebar riwayat chat resizable/collapsible + percakapan + SSE Pipeline Trace + panel Knowledge Graph kanan), **Halaman Database Connection** (diagnostik koneksi Neo4j & builder vector index), dan **Halaman Bookmarks**.

## Capabilities and Constraints

- **Fungsionalitas yang Wajib Dipertahankan:**
  - Koneksi real-time ke Neo4j Desktop (`READ_ACCESS`, parameterized Cypher, error handling jika DBMS offline).
  - SSE Pipeline Trace 7 tahap (*Rewriting → Scope Check → Searching → Retrieving Knowledge Graph → Reranking → Preparing Answer → Done*) dengan timer & skor asli.
  - Chat history SQLite (New Chat, Auto-save, Grouping tanggal, Rename, Delete, Delete All konfirmasi, Search, Bookmark, Like/Dislike, Copy, Regenerate, Follow-up questions).
  - Multi-bahasa penuh (**Bahasa Indonesia & English**) mencakup UI, Pipeline Trace, dan bahasa jawaban AI.
  - Knowledge Graph Explorer interaktif (Zoom In/Out, Drag & Move, Freeze/Unfreeze, Pause/Resume, Reset View, Fit to Screen, Node Dragging, Fullscreen, Detail Node, Expand 1-hop, *"Tanya tentang node ini"*).
  - Halaman Database Connection (status, nama DB, total node/relasi, daftar label, relationship types, tombol Build Vector Index).
- **Batasan Data:** Cakupan basis pengetahuan hanya **Deltarune Chapter 1–5**. Pertanyaan di luar cakupan (mis. Chapter 6+) ditolak dengan jujur dan tahap retrieval ditandai `skipped`. Tidak boleh mengarang referensi atau skor palsu.

## Brand Commitments

- Nama aplikasi: **DeltaAIG**.
- Aset visual resmi yang tersedia: logo & key art resmi *Deltarune* dari `deltarune.com` dan screenshot resmi Steam App ID `1671210` (terdokumentasi di `docs/IMAGE_SOURCES.md`). Dilarang menggunakan gambar AI-generated atau placeholder acak.
- Visual lama (`DESIGN.md` / `DESIGN (7).md`) sedang diganti total melalui alur `impeccable` `new-work` atas permintaan pengguna.

## Evidence on Hand

- Neo4j Desktop DBMS `DeltaAIG`: **584 node**, **1.912 relationship**, **14 label unik (16 kombinasi)**, **31 tipe relationship**.
- Screenshot resmi *Deltarune*: `deltarune.com/assets/images/{logo.png, key-art.png, ch5-thumb.png, ss-1-en.png, ss-2-en.png, ss-3-en.png}` dan Steam Store CDN `1671210`.

## Product Principles

1. **Verifiable Truth First:** Setiap klaim jawaban, referensi node, kueri Cypher, durasi tahap, dan skor relevansi berasal dari eksekusi nyata.
2. **Graph Clarity Over Decorative Noise:** Struktur antarmuka menonjolkan hubungan antarentitas, keterbacaan tabel/markdown, dan alur investigasi graf.
3. **Bilingual Parity:** Pengalaman Bahasa Indonesia dan English setara di seluruh kontrol, label status, dan jawaban AI.
4. **Responsive Multi-Panel Ergonomics:** Sidebar, chat stream, pipeline trace, dan panel graf bekerja nyaman di desktop lebar maupun layar mobile.
