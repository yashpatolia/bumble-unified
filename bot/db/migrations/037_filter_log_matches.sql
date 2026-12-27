-- What was typed and which filter word it matched, as [{"typed": ..., "word": ...}]. NULL for
-- entries logged before this.
ALTER TABLE filter_log ADD COLUMN IF NOT EXISTS matches JSONB;
