-- Guild mutes mirrored as a Discord role (lib/mutes.py). discord_id/role_id record what was
-- actually handed out, so the role can still be removed after a relink or a settings change.
CREATE TABLE IF NOT EXISTS guild_mutes (
    guild_key   TEXT        NOT NULL,
    ign         CITEXT      NOT NULL,
    uuid        TEXT,
    expires_at  TIMESTAMPTZ NOT NULL,
    discord_id  BIGINT,
    role_id     BIGINT,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (guild_key, ign)
);
