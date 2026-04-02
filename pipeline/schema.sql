-- Persona Builder Schema (KakaoTalk Chat)

CREATE TABLE IF NOT EXISTS chat_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_name TEXT NOT NULL,
    chat_name TEXT,
    imported_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    message_count INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    display_name TEXT NOT NULL UNIQUE,
    message_count INTEGER DEFAULT 0,
    first_seen DATETIME,
    last_seen DATETIME,
    persona_updated_at DATETIME
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER REFERENCES chat_sources(id),
    user_id INTEGER REFERENCES users(id),
    content TEXT NOT NULL,
    sent_at DATETIME,
    is_system BOOLEAN DEFAULT 0
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_messages_user ON messages(user_id);
CREATE INDEX IF NOT EXISTS idx_messages_sent_at ON messages(sent_at);
CREATE INDEX IF NOT EXISTS idx_messages_source ON messages(source_id);
CREATE INDEX IF NOT EXISTS idx_users_message_count ON users(message_count DESC);
