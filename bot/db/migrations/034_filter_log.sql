-- Messages the chat filter stopped, and what the auto mute list did about them.
CREATE TABLE IF NOT EXISTS filter_log (
    id          BIGSERIAL PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    guild_key   TEXT,            -- NULL for a Discord message with no known guild
    player      TEXT NOT NULL,
    source      TEXT NOT NULL,   -- 'game' / 'discord'
    chat        TEXT NOT NULL,   -- 'guild' / 'officer'
    message     TEXT NOT NULL,
    action      TEXT NOT NULL    -- 'blocked' / 'muted' / 'mute_failed' / 'mute_skipped'
);
