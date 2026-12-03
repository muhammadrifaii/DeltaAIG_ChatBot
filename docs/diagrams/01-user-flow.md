# 1. Flowchart Alur Pengguna (User Flow)

```mermaid
flowchart TD
    Start(["Pengguna Membuka Aplikasi DeltaAIG"]) --> Landing["Halaman Landing Page Editorial"]
    Landing -->|"Klik Mulai Chat / Buka Chatbot"| ChatPage["Halaman Utama Chatbot"]
    Landing -->|"Klik Cek Koneksi Neo4j"| DbPage["Halaman Database Connection"]
    Landing -->|"Klik Pengaturan Bahasa"| LangSwitch["Pilih Bahasa: ID / EN"]

    ChatPage --> SessionCheck{"Pilih Sesi atau Chat Baru?"}
    SessionCheck -->|"New Chat"| NewSession["Buat Sesi Baru (UUID) di SQLite"]
    SessionCheck -->|"Riwayat Chat"| LoadSession["Muat Riwayat Pesan, Referensi & Graf"]
    SessionCheck -->|"Search / Bookmark"| FilterHistory["Cari Riwayat / Buka Jawaban Tersimpan"]

    NewSession --> InputQ["Input Pertanyaan Bahasa Natural<br/>(Enter kirim, Shift+Enter baris baru)"]
    LoadSession --> InputQ

    InputQ --> StreamSSE["Terima Event SSE Real-Time:<br/>7 Tahap Pipeline Trace + Token Jawaban"]
    StreamSSE --> ViewAnswer["Lihat Jawaban Streaming,<br/>Kartu Referensi & Pertanyaan Lanjutan"]
    ViewAnswer --> Interact{"Aksi Pengguna"}
    Interact -->|"Buka Knowledge Graph Panel"| KGPanel["Eksplorasi Graf Neo4j:<br/>Klik Node, Zoom, Drag, Reset"]
    KGPanel -->|"Klik 'Tanya tentang node ini'"| InputQ
    Interact -->|"Copy / Like / Dislike / Bookmark"| SaveFeedback["Simpan Feedback & Bookmark ke SQLite"]
    Interact -->|"Regenerate Answer"| StreamSSE
    Interact -->|"Rename / Delete Chat"| ManageChat["Perbarui / Hapus Sesi di SQLite"]
```
