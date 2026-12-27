-- Who last changed each tab of a guild's Config page: {"<tab>": {"by": name, "at": ISO time}}.
ALTER TABLE guild_config ADD COLUMN IF NOT EXISTS tab_updates JSONB NOT NULL DEFAULT '{}'::jsonb;
