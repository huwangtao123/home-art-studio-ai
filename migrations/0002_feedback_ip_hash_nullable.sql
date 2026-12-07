-- Allow ip_hash to be cleared after 24 hours. It is only an anonymous
-- rate-limit code; raw IPs are never stored.
-- SQLite cannot drop NOT NULL in place, so the table is rebuilt.
CREATE TABLE feedback_new (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  page       TEXT    NOT NULL CHECK (length(page) BETWEEN 1 AND 200),
  section    TEXT    NOT NULL CHECK (section IN ('home', 'ai-lab', 'portfolio', 'studio', 'game', 'remix', 'work', 'other')),
  lang       TEXT    NOT NULL CHECK (lang IN ('en', 'zh')),
  reaction   TEXT    NOT NULL CHECK (reaction IN ('love', 'like', 'unsure')),
  comment    TEXT             CHECK (comment IS NULL OR length(comment) <= 500),
  ip_hash    TEXT             CHECK (ip_hash IS NULL OR length(ip_hash) = 32)
);
INSERT INTO feedback_new (id, created_at, page, section, lang, reaction, comment, ip_hash)
  SELECT id, created_at, page, section, lang, reaction, comment, ip_hash FROM feedback;
DROP TABLE feedback;
ALTER TABLE feedback_new RENAME TO feedback;
CREATE INDEX IF NOT EXISTS idx_feedback_created ON feedback (created_at);
CREATE INDEX IF NOT EXISTS idx_feedback_rate ON feedback (ip_hash, created_at);
