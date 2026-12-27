-- The import now brings in all chat and online history, not just 90 days, so it starts over.
-- Entries already imported are not added again (bot_logs.import_id).
DELETE FROM bot_settings WHERE key = 'log_import';
