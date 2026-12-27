-- One searchable log of everything the bot and panel do, for the panel's Logs page.
CREATE TABLE IF NOT EXISTS bot_logs (
    id          BIGSERIAL PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    category    TEXT NOT NULL,
    kind        TEXT NOT NULL,
    guild_key   TEXT,
    source      TEXT NOT NULL,
    actor       TEXT,
    target      TEXT,
    message     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS bot_logs_category_idx ON bot_logs (category, id DESC);

-- Start with the history already recorded elsewhere, oldest first so ids stay in time order.
INSERT INTO bot_logs (created_at, category, kind, guild_key, source, actor, target, message)
SELECT * FROM (
    SELECT occurred_at, 'members', kind, guild_key, 'game', NULL::TEXT, ign,
           ign || CASE kind
               WHEN 'joined' THEN ' joined the guild'
               WHEN 'left' THEN ' left the guild'
               WHEN 'kicked' THEN ' was kicked from the guild'
               WHEN 'renamed' THEN ' changed their name from ' || COALESCE(detail->>'from', '?')
               ELSE ' was ' || kind || ' from ' || COALESCE(detail->>'from', '?') || ' to ' || COALESCE(detail->>'to', '?')
           END
    FROM member_events
    UNION ALL
    SELECT created_at, 'filter', action, guild_key, source, player, NULL, message FROM filter_log
) AS history
ORDER BY 1;
