-- The /guild list parser used to read other chat lines ("X slid into the lobby!") as member
-- names. Each such name "joined" at one roster sync and "left" at a later one. Real joins and
-- leaves are recorded from guild chat, so remove those sync-only pairs from the history and logs.
CREATE TEMP TABLE false_events ON COMMIT DROP AS
SELECT e.id, e.guild_key, e.ign, e.occurred_at
FROM member_events j
JOIN member_events l
  ON l.guild_key = j.guild_key AND LOWER(l.ign) = LOWER(j.ign) AND l.kind = 'left'
 AND l.detail->>'seen' = 'roster sync'
 AND l.occurred_at > j.occurred_at AND l.occurred_at < j.occurred_at + INTERVAL '24 hours'
JOIN member_events e ON e.id IN (j.id, l.id)
WHERE j.kind = 'joined' AND j.detail->>'seen' = 'roster sync';

DELETE FROM bot_logs b USING false_events f
WHERE b.category = 'members' AND b.guild_key = f.guild_key AND b.target = f.ign AND b.created_at = f.occurred_at;

DELETE FROM member_events WHERE id IN (SELECT id FROM false_events);
