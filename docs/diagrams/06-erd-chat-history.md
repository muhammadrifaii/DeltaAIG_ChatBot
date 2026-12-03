# 6. ERD Penyimpanan Riwayat Chat (SQLite)

```mermaid
erDiagram
    USERS {
        string id PK
        string display_name
        string preferred_lang
        string theme_mode
        datetime created_at
    }

    SESSIONS {
        string id PK
        string user_id FK
        string title
        string language
        datetime created_at
        datetime updated_at
    }

    MESSAGES {
        string id PK
        string session_id FK
        string role
        text content
        text rewritten_query
        text cypher_query
        text pipeline_trace_json
        text graph_snapshot_json
        text follow_ups_json
        string feedback
        boolean is_bookmarked
        datetime created_at
    }

    MESSAGE_REFERENCES {
        string id PK
        string message_id FK
        string node_id
        string node_label
        string source_name
        string relation_to_question
        text relevant_info
        float score
    }

    USERS ||--o{ SESSIONS : "memiliki"
    SESSIONS ||--o{ MESSAGES : "berisi"
    MESSAGES ||--o{ MESSAGE_REFERENCES : "menyertakan"
```
