# DeltaAIG — Web AI Chatbot Berbasis Neo4j Knowledge Graph (*Deltarune* Chapter 1–5)

**DeltaAIG** adalah aplikasi web AI Chatbot interaktif dengan gaya percakapan modern ala **ChatGPT**, transparansi proses pencarian real-time (SSE), serta **Knowledge Graph Explorer** yang terhubung langsung ke **Neo4j Desktop** maupun **Neo4j AuraDB**. Aplikasi ini dibangun khusus untuk ensiklopedia cerita, panduan bermain (*boss*, *enemy*, *puzzle*, *item*, *spell*), OST, lokasi (*Dark World* / *Light World*), serta jalur rute (*Normal*, *Weird Route*, *Sword*, *Shadow Crystal*, *No-Recruit*) pada game **Deltarune (Chapter 1–5)**.

Seluruh tampilan antarmuka mengikuti *design system* pada [DESIGN.md](DESIGN.md) (**Archival Prophecy Codex**: ground Inkstone `#12151F`, Folio `#191D2B`, aksen Prophecy Gold `#E09F3E` & Graph Teal `#2EC4B6`, serta paduan tipografi *Spectral*, *Figtree*, dan *JetBrains Mono*).

---

## Teknologi yang Digunakan

- **Database Knowledge Graph:** Neo4j Desktop (`bolt://localhost:7687`) atau Neo4j AuraDB (`neo4j+s://...`) dengan Neo4j Python Driver `READ_ACCESS` & *parameterized Cypher*.
- **Backend & API:** Python 3.11+ (teruji di 3.14), FastAPI, Uvicorn, Server-Sent Events (SSE), SQLAlchemy + SQLite (`data/deltaaig_chat.db`) untuk riwayat chat, sesi, bookmark, dan feedback.
- **AI & Hybrid RAG:**
  - **LLM:** Groq Cloud API (`openai/gpt-oss-120b` via `GROQ_API_KEY`).
  - **Vector Search Lokal:** `intfloat/multilingual-e5-small` (menggunakan prefix `passage:` / `query:`) + NumPy *cosine similarity* (`data/vector_index/`).
  - **Reranking:** Penggabungan skor *cosine similarity* + kecocokan entitas graf dan intent routing.
- **Frontend:** React 19, Vite, Tailwind CSS v4 (`@theme` sesuai [DESIGN.md](DESIGN.md)), Lucide Icons, dan **Neovis.js (`neovis.js` v2.1.0)** untuk visualisasi interaktif Graph Database Neo4j.
- **Multi-Bahasa (i18n):** Bahasa Indonesia (`id`) & English (`en`) untuk seluruh UI, Pipeline Trace, dan bahasa jawaban AI.

---

## Struktur Folder

```text
DeltaAIG_ChatBot/
├── .env                          # Konfigurasi lokal (NEO4J & GROQ_API_KEY - jangan di-commit)
├── .env.example                  # Template konfigurasi environment
├── .gitignore
├── DESIGN.md                     # Design system Archival Prophecy Codex
├── PRODUCT.md                    # Kontrak produk & kebutuhan pengguna
├── README.md                     # Panduan proyek & cara menjalankan
├── backend/
│   ├── main.py                   # Entrypoint FastAPI + REST/SSE endpoints + static SPA server
│   ├── config.py                 # Loader .env aman (tanpa bocor ke frontend)
│   ├── neo4j_client.py           # Neo4j Driver, schema inspector, parameterized Cypher
│   ├── database.py               # SQLite ORM (Users, Sessions, Messages, References)
│   ├── vector_store.py           # Indexer & cosine similarity search (multilingual-e5-small)
│   ├── rag_pipeline.py           # 7-Stage Pipeline Trace SSE (Rewrite -> Scope -> Hybrid -> Rerank -> Stream)
│   ├── test_neo4j.py             # CLI uji koneksi Neo4j & Groq API
│   ├── build_vector_index.py     # CLI pembuat vector index lokal dari node Neo4j
│   ├── seed_secret_boss_details.py
│   ├── requirements.txt
│   └── tests/
│       ├── test_api.py           # Pytest suite API, Cypher safety, E5 schema, sesi, & SSE
│       └── test_intent_biography.py
├── frontend/
│   ├── index.html                # Loader Google Fonts (Spectral, Figtree, JetBrains Mono)
│   ├── package.json
│   ├── vite.config.js            # Proxy /api -> http://127.0.0.1:8000
│   └── src/
│       ├── index.css             # Token DESIGN.md (@theme Archival Prophecy Codex)
│       ├── App.jsx
│       ├── i18n/translations.js  # Kamus terjemahan ID & EN
│       ├── utils/
│       │   ├── markdown.jsx
│       │   └── neovisConfig.js   # Konfigurasi Neovis.js v2 (label, relasi, warna, visConfig)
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
```

---

## Persyaratan Instalasi

1. **Python 3.11+** (teruji berjalan di Python `3.14.2`).
2. **Node.js 18+** & **npm**.
3. **Database Neo4j** yang sudah berisi dataset Knowledge Graph *Deltarune* (Chapter 1–5) pada **15 label inti**:
   - **Neo4j Desktop** (`bolt://localhost:7687`), **atau**
   - **Neo4j AuraDB** (`neo4j+s://<instance-id>.databases.neo4j.io`).
4. **Groq API Key** yang aktif untuk inference & streaming LLM.

---

## Konfigurasi Environment (`.env`)

Jika belum ada file `.env`, salin `.env.example` menjadi `.env` di folder root `DeltaAIG_ChatBot`:

```powershell
Copy-Item .env.example .env
```

Lalu sesuaikan isinya dengan kredensial **Neo4j AuraDB** (atau **Neo4j Desktop**) dan **Groq API Key** Anda:

```env
# --- Pilihan 1: Neo4j AuraDB (Disarankan / Cloud) ---
# Salin URI, USERNAME, PASSWORD, dan DATABASE persis dari file .txt unduhan AuraDB Anda
NEO4J_URI=neo4j+s://<instance-id>.databases.neo4j.io
NEO4J_USERNAME=<instance-id-atau-neo4j>
NEO4J_PASSWORD=<password-dari-file-kredensial-aura>
NEO4J_DATABASE=<instance-id-atau-neo4j>

# --- Pilihan 2: Neo4j Desktop (Lokal) ---
# NEO4J_URI=bolt://localhost:7687
# NEO4J_USERNAME=neo4j
# NEO4J_PASSWORD=<password-dbms-neo4j-desktop>
# NEO4J_DATABASE=neo4j

GROQ_API_KEY=gsk_isi_api_key_groq_anda
GROQ_MODEL=openai/gpt-oss-120b
GROQ_REASONING_EFFORT=low

BACKEND_HOST=127.0.0.1
BACKEND_PORT=8000
SQLITE_DB_PATH=data/deltaaig_chat.db
VECTOR_INDEX_DIR=data/vector_index
EMBEDDING_MODEL=intfloat/multilingual-e5-small
QUERY_TIMEOUT_SECONDS=12
MAX_RESULT_ROWS=30
```

> **Penting (Neo4j AuraDB):** Pada instance AuraDB terbaru, `NEO4J_USERNAME` dan `NEO4J_DATABASE` sering menggunakan **Instance ID** (bukan `neo4j`), dan `NEO4J_PASSWORD` memakai password panjang bawaan dari file `Neo4j-<instance-id>-Created-*.txt`. Jika salah satu tidak cocok, akan muncul `Neo.ClientError.Security.Unauthorized`.
>
> **Keamanan:** `NEO4J_PASSWORD` dan `GROQ_API_KEY` hanya dibaca di backend dan tidak pernah dikirim ke frontend maupun disimpan ke Git.

---

## Persiapan Awal (Cukup Sekali / Saat Update Dependensi)

1. **Pastikan database Neo4j aktif:**
   - **Neo4j AuraDB:** buka Neo4j Aura Console dan pastikan status instance Anda **Running** (bukan *Paused*).
   - **Neo4j Desktop (jika memakai lokal):** klik **Start** pada DBMS hingga statusnya **Running** (`bolt://localhost:7687`).
2. **Install dependensi Backend & Frontend:**
   ```powershell
   cd C:\Users\muham\OneDrive\Documents\BDG\teori\DeltaAIG_ChatBot
   pip install -r backend/requirements.txt

   cd frontend
   npm install
   cd ..
   ```
3. **Uji koneksi Neo4j & Groq API:**
   ```powershell
   python backend/test_neo4j.py
   ```
   Output jika koneksi berhasil:
   - `[OK] Neo4j Connected! Nodes=704, Relationships=2967` (`Labels (15)`, `Rel Types (30)`)
   - `[OK] Groq API responded: 'OK'`
4. **Bangun Vector Index lokal** *(wajib jika folder `data/vector_index/` belum ada; bisa juga dijalankan dari menu **Koneksi Database** di web)*:
   ```powershell
   python backend/build_vector_index.py
   ```

---

## Cara Menjalankan Aplikasi

Anda dapat memilih salah satu dari dua mode berikut:

### Opsi A — Mode Praktis / 1 Terminal (`http://127.0.0.1:8000`, Disarankan)

Build frontend sekali (atau setiap kali mengubah file di `frontend/`), lalu jalankan backend FastAPI yang otomatis menyajikan tampilan webnya:

```powershell
cd C:\Users\muham\OneDrive\Documents\BDG\teori\DeltaAIG_ChatBot\frontend
npm run build
cd ..
python backend/main.py
```

Setelah Uvicorn aktif di port `8000`, buka **`http://127.0.0.1:8000`** di browser.

> **Jika sudah pernah menjalankan `npm run build` sebelumnya:** cukup jalankan `python backend/main.py` dari folder root `DeltaAIG_ChatBot`.

### Opsi B — Mode Development (2 Terminal, Hot Reload Frontend)

- **Terminal 1 (Backend FastAPI di `http://127.0.0.1:8000`):**
  ```powershell
  cd C:\Users\muham\OneDrive\Documents\BDG\teori\DeltaAIG_ChatBot
  python backend/main.py
  ```
- **Terminal 2 (Frontend Vite di `http://localhost:5173`):**
  ```powershell
  cd C:\Users\muham\OneDrive\Documents\BDG\teori\DeltaAIG_ChatBot\frontend
  npm run dev
  ```
Buka browser ke **`http://localhost:5173`** (Vite otomatis mem-proxy `/api` ke backend `127.0.0.1:8000`).

### Catatan Troubleshooting Cepat

- **Mengubah `.env`:** Setiap kali mengubah `.env`, hentikan server backend (`Ctrl + C`) lalu jalankan ulang `python backend/main.py` karena `.env` hanya dibaca saat startup.
- **Port `8000` sudah terpakai:** Jika server lama masih berjalan di latar belakang, cek dan hentikan lewat PowerShell sebelum menyalakan ulang:
  ```powershell
  Get-NetTCPConnection -LocalPort 8000 -State Listen | Select-Object OwningProcess
  Stop-Process -Id <PID_DARI_ATAS> -Force
  ```

---

## Cara Menggunakan Chatbot

1. Buka aplikasi di browser (`http://localhost:5173` atau `http://127.0.0.1:8000`).
2. Pada **Landing Page**, ketik pertanyaan langsung di form utama atau klik **Buka Chatbot** (*Open Chatbot*) / **Cek Koneksi Neo4j**.
3. Masuk ke menu **Koneksi Database** di sidebar kiri untuk memeriksa status Neo4j, jumlah node & relasi, daftar label, serta membangun/memperbarui **Vector Index** lokal.
4. Di halaman **Chatbot**:
   - Kirim pertanyaan bahasa natural (*Enter* untuk mengirim, *Shift + Enter* untuk baris baru).
   - Pantau panel **Proses Pencarian AI** secara real-time melalui 7 tahap SSE (*Rewriting → Checking Scope → Searching → Retrieving Knowledge Graph → Reranking → Preparing Answer → Done*).
   - Klik **Kartu Referensi** di bawah jawaban untuk melihat detail node, atau gunakan **Panel Knowledge Graph** (berbasis **Neovis.js**) di sisi kanan untuk *zoom*, *drag*, *freeze*, klik node, memperluas relasi, dan bertanya langsung tentang node tersebut.
   - Buka **Pengaturan** di pojok kiri bawah sidebar untuk mengganti nama profil dan bahasa (**Bahasa Indonesia / English**).

---

## Pengujian Otomatis

Menjalankan seluruh unit & API tests backend:

```powershell
python -m pytest backend/tests -v
```

Menjalankan skrip verifikasi end-to-end 4 kueri biografi & intent routing (membutuhkan koneksi Neo4j & Groq aktif):

```powershell
python backend/tests/test_intent_biography.py
```
