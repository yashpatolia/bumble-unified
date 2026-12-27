-- The censor words that were built into lib/censor.py become ordinary entries of the panel's
-- censored words list, so they can be removed there. Merged with whatever is already saved.
INSERT INTO bot_settings (key, value)
VALUES ('censor', jsonb_build_object('words', '["asshole", "bastard", "bitch", "chink", "cock", "coon", "cunt", "dick", "dyke", "fag", "faggot", "fuck", "kike", "nigga", "nigger", "piss", "prick", "retard", "shit", "slut", "spic", "tranny", "twat", "wanker", "whore"]'::jsonb))
ON CONFLICT (key) DO UPDATE SET value = jsonb_set(bot_settings.value, '{words}', (
    SELECT jsonb_agg(w ORDER BY w COLLATE "C") FROM (
        SELECT jsonb_array_elements_text(COALESCE(bot_settings.value->'words', '[]'::jsonb)) AS w
        UNION
        SELECT jsonb_array_elements_text(EXCLUDED.value->'words')
    ) AS merged
));
