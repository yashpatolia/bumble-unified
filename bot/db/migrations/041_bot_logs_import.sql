-- Imported Discord history carries the message it came from, so it is never added twice. It
-- arrives after newer rows, so the Logs page now orders by time rather than by id.
ALTER TABLE bot_logs ADD COLUMN IF NOT EXISTS import_id TEXT UNIQUE;
CREATE INDEX IF NOT EXISTS bot_logs_time_idx ON bot_logs (created_at DESC, id DESC);
