# DeltaAIG — Web AI Chatbot Berbasis Neo4j Knowledge Graph (*Deltarune* Chapter 1–5)

**DeltaAIG** adalah aplikasi web AI Chatbot interaktif dengan gaya percakapan modern ala **ChatGPT**, transparansi proses pencarian real-time (SSE), serta **Knowledge Graph Explorer** yang terhubung langsung ke **Neo4j Desktop**. Aplikasi ini dibangun khusus untuk ensiklopedia cerita, panduan bermain (*boss*, *enemy*, *puzzle*, *item*, *spell*), OST, lokasi (*Dark World* / *Light World*), serta jalur rute (*Normal*, *Weird Route*, *Sword*, *Shadow Crystal*, *No-Recruit*) pada game **Deltarune (Chapter 1–5)**.

Seluruh tampilan antarmuka mengikuti *design system* pada [DESIGN.md](DESIGN.md) (**Archival Prophecy Codex**: ground Inkstone `#12151F`, Folio `#191D2B`, aksen Prophecy Gold `#E09F3E` & Graph Teal `#2EC4B6`, serta paduan tipografi *Spectral*, *Figtree*, dan *JetBrains Mono*).

---

## Teknologi yang Digunakan

- **Database Knowledge Graph:** Neo4j Desktop (`bolt://localhost:7687`, Neo4j Python Driver `READ_ACCESS`, *parameterized Cypher*).
- **Backend & API:** Python 3.14, FastAPI, Uvicorn, Server-Sent Events (SSE), SQLAlchemy + SQLite (`data/deltaaig_chat.db`) untuk riwayat chat, sesi, bookmark, dan feedback.
- **AI & Hybrid RAG:**
  - **LLM:** Groq Cloud API (`openai/gpt-oss-120b` via `GROQ_API_KEY`).
  - **Vector Search Lokal:** `sentence-transformers/all-MiniLM-L6-v2` + NumPy cosine similarity (`data/vector_index/`).
  - **Reranking:** Penggabungan skor *cosine similarity* + kecocokan entitas graf dengan *threshold* terukur.
- **Frontend:** React 19, Vite, Tailwind CSS v4 (`@theme` sesuai [DESIGN.md](DESIGN.md)), Lucide Icons, dan **Neovis.js (`neovis.js` v2.1.0)** untuk visualisasi interaktif Graph Database Neo4j.
- **Multi-Bahasa (i18n):** Bahasa Indonesia (`id`) & English (`en`) untuk seluruh UI, Pipeline Trace, dan bahasa jawaban AI.

---

## Struktur Folder

```text
DeltaAIG_ChatBot/
├── .env                          # Konfigurasi lokal (NEO4J & GROQ_API_KEY - jangan di-commit)
├── .env.example                  # Template konfigurasi environment
├── .gitignore
├── DESIGN.md                     # Design system acuan utama UI/UX
├── README.md                     # Panduan proyek & cara menjalankan
├── backend/
│   ├── main.py                   # Entrypoint FastAPI + REST & SSE endpoints
│   ├── config.py                 # Loader .env aman (tanpa bocor ke frontend)
│   ├── neo4j_client.py           # Neo4j Driver, schema inspector, parameterized Cypher
│   ├── database.py               # SQLite ORM (Users, Sessions, Messages, References)
│   ├── vector_store.py           # Indexer & cosine similarity search (all-MiniLM-L6-v2)
│   ├── rag_pipeline.py           # 7-Stage Pipeline Trace SSE (Rewrite -> Scope -> Hybrid -> Rerank -> Stream)
│   ├── test_neo4j.py             # CLI uji koneksi Neo4j Desktop & Groq API
│   ├── build_vector_index.py     # CLI pembuat vector index lokal dari node Neo4j
│   ├── requirements.txt
│   └── tests/
│       └── test_api.py           # Pytest suite API, Cypher safety, sesi, & SSE
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js            # Proxy /api -> http://127.0.0.1:8000
│   └── src/
│       ├── index.css             # Token DESIGN.md (@theme, Tiempos/Source Serif 4, Inter)
│       ├── App.jsx
│       ├── i18n/translations.js  # Kamus terjemahan ID & EN
│       ├── utils/
│       │   ├── markdown.jsx
│       │   └── neovisConfig.js   # Konfigurasi Neovis.js v2 (label, relasi, warna, ukuran, visConfig)
│       └── components/
│           ├── LandingPage.jsx
│           ├── Sidebar.jsx
│           ├── ChatPanel.jsx
│           ├── PipelineTrace.jsx
│           ├── KnowledgeGraphPanel.jsx  # Visualisasi Graph Neo4j berbasis Neovis.js
│           ├── DatabasePage.jsx
│           ├── BookmarksView.jsx
│           └── SettingsModal.jsx
└── docs/
    ├── IMAGE_SOURCES.md          # Sumber resmi aset gambar Deltarune
    └── diagrams/                 # 8 Diagram Mermaid (Flowchart, Use Case, Sequence, ERD, Arsitektur)
        ├── 01-user-flow.md
        ├── 02-chatbot-process-flow.md
        ├── 03-rag-kg-pipeline.md
        ├── 04-use-case.md
        ├── 05-sequence-diagram.md
        ├── 06-erd-chat-history.md
        ├── 07-system-architecture.md
        └── 08-connection-diagram.md
```

---

## Persyaratan Instalasi

1. **Python 3.11+** (terverifikasi berjalan di Python `3.14.2`).
2. **Node.js 18+** & **npm** (terverifikasi berjalan di Node `v24.15.0`).
3. **Neo4j Desktop** yang berisi DBMS **`DeltaAIG`** (584 node & 1.912 relationship pada database `neo4j`).
4. **Groq API Key** yang aktif untuk inference & streaming LLM.

---

## Konfigurasi Neo4j Desktop

1. Buka aplikasi **Neo4j Desktop** di komputer Anda.
2. Pilih proyek yang memiliki DBMS **`DeltaAIG`** (database `neo4j`).
3. Klik tombol **Start** pada DBMS **`DeltaAIG`** hingga statusnya berubah menjadi **Running / Active** dan port Bolt **`7687`** aktif.
4. Pastikan kredensial (`neo4j` dan password DBMS) sesuai dengan yang diisi pada file `.env`.

---

## Konfigurasi Environment (`.env`)

Jika belum ada, salin `.env.example` menjadi `.env` di folder root `DeltaAIG_ChatBot`:

```env
NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=isi_password_database
NEO4J_DATABASE=neo4j

GROQ_API_KEY=gsk_isi_api_key_groq_anda
GROQ_MODEL=openai/gpt-oss-120b
GROQ_REASONING_EFFORT=low

BACKEND_HOST=127.0.0.1
BACKEND_PORT=8000
SQLITE_DB_PATH=data/deltaaig_chat.db
VECTOR_INDEX_DIR=data/vector_index
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
QUERY_TIMEOUT_SECONDS=12
MAX_RESULT_ROWS=30
```

> **Keamanan:** Password Neo4j dan `GROQ_API_KEY` hanya dibaca di sisi backend dan tidak pernah dikirim ke frontend.

---

## Cara Menguji Koneksi Database (Sebelum Menjalankan Web)

Pastikan DBMS `DeltaAIG` di Neo4j Desktop sudah **Running**, lalu jalankan di terminal:

```powershell
cd c:\Users\muham\OneDrive\Documents\BDG\teori\DeltaAIG_ChatBot
python backend/test_neo4j.py
```

Jika berhasil, terminal akan menampilkan:
- `[OK] Neo4j Connected! Nodes=584, Relationships=1912`
- Daftar 14 label dan relationship types
- `[OK] Groq API responded: 'OK'`

*(Opsional tapi sangat disarankan untuk Hybrid Vector Search)* Bangun vector index lokal dari seluruh node Neo4j (atau bisa juga lewat tombol di menu **Database Connection** pada web):

```powershell
python backend/build_vector_index.py
```

---

## Cara Menjalankan Backend

Dari folder root `DeltaAIG_ChatBot` (instalasi dependensi cukup sekali jika belum terpasang):

```powershell
pip install -r backend/requirements.txt
python backend/main.py
```

Backend FastAPI akan berjalan di **`http://127.0.0.1:8000`**.

---

## Cara Menjalankan Frontend

Buka terminal baru, masuk ke folder `frontend/`:

```powershell
cd c:\Users\muham\OneDrive\Documents\BDG\teori\DeltaAIG_ChatBot\frontend
npm install
npm run dev
```

Frontend akan berjalan di **`http://localhost:5173`** (otomatis mem-proxy seluruh request `/api` ke backend `127.0.0.1:8000`).

---

## Cara Menggunakan Chatbot

1. Buka browser ke **`http://localhost:5173`**.
2. Pada **Landing Page**, klik **Buka Chatbot** (*Open Chatbot*) atau **Cek Koneksi Neo4j**.
3. Masuk ke menu **Koneksi Database** di sidebar kiri untuk memastikan status Neo4j **Terhubung** (`584` Node, `1.912` Relasi). Di halaman ini Anda juga bisa menekan **Bangun / Perbarui Vector Index dari Neo4j** untuk mengaktifkan pencarian semantik *cosine similarity*.
4. Kembali ke **Percakapan (Chatbot)**:
   - Ketik pertanyaan bahasa natural tentang *Deltarune* Chapter 1–5 (tekan **Enter** untuk mengirim, **Shift + Enter** untuk baris baru).
   - Pantau panel **Proses Pencarian AI** secara real-time melalui 7 tahap SSE (*Rewriting → Checking Scope → Searching → Retrieving Knowledge Graph → Reranking → Preparing Answer → Done*).
   - Klik **Kartu Referensi** di bawah jawaban untuk melihat detail node, atau gunakan **Panel Knowledge Graph** di sisi kanan untuk *zoom*, *drag*, klik node, memperluas relasi 1-hop, dan bertanya langsung tentang node yang dipilih.
   - Gunakan ikon **Pengaturan** di pojok kiri bawah untuk mengganti bahasa (**Bahasa Indonesia / English**), nama profil, atau tema (**Light / Dark**).

---

## Pengujian Otomatis

Untuk menjalankan unit & API tests backend:

```powershell
python backend/tests/test_api.py
```

Atau menggunakan `pytest`:

```powershell
pytest backend/tests/test_api.py -v
```
