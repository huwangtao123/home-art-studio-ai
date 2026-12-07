-- D1 database: home-art-studio-feedback (bound to the PREVIEW Worker only, as DB).
-- Anonymous site feedback. No names, emails, raw IPs or other personal data are stored:
-- ip_hash is a salted SHA-256 (salt = Worker secret FEEDBACK_SALT), used only for the rate limit.
CREATE TABLE IF NOT EXISTS feedback (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  page       TEXT    NOT NULL CHECK (length(page) BETWEEN 1 AND 200),
  section    TEXT    NOT NULL CHECK (section IN ('home', 'ai-lab', 'portfolio', 'studio', 'game', 'remix', 'work', 'other')),
  lang       TEXT    NOT NULL CHECK (lang IN ('en', 'zh')),
  reaction   TEXT    NOT NULL CHECK (reaction IN ('love', 'like', 'unsure')),
  comment    TEXT             CHECK (comment IS NULL OR length(comment) <= 500),
  ip_hash    TEXT    NOT NULL CHECK (length(ip_hash) = 32)
);
CREATE INDEX IF NOT EXISTS idx_feedback_created ON feedback (created_at);
CREATE INDEX IF NOT EXISTS idx_feedback_rate ON feedback (ip_hash, created_at);
