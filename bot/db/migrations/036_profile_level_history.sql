-- Skyblock level per profile per UTC day, for the member page's profile picker. Keyed by uuid,
-- so a rename or a move between the guilds keeps it. guild_member_level_history stays the
-- highest-profile level that the guild average and ranks use.
CREATE TABLE IF NOT EXISTS profile_level_history (
    uuid         TEXT NOT NULL,
    profile_id   TEXT NOT NULL,
    day          DATE NOT NULL,
    profile_name TEXT NOT NULL,
    level        REAL NOT NULL,
    PRIMARY KEY (uuid, profile_id, day)
);
