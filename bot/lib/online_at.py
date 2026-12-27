"""Who was online at a moment, worked out from the logged join and leave notices."""
import datetime

# A join with no leave after this long is assumed to be a missed leave, not a day-long session.
MAX_SESSION = datetime.timedelta(hours=24)


def online_at(events: list, disconnects: list) -> list:
    """`events` is [(name, kind, guild_key, time), ...] for the MAX_SESSION before the moment,
    oldest first; `disconnects` is [(guild_key, time), ...] for the same window. A player is
    online if their last notice was a join. `uncertain` marks a join followed by a bot
    disconnect, since a leave during the gap would have been missed."""
    last = {}
    for name, kind, guild, when in events:
        last[name.lower()] = (name, kind, guild, when)
    players = []
    for name, kind, guild, when in last.values():
        if kind != "joined":
            continue
        # Imported notices don't say which guild, so any bot's disconnect counts for them.
        uncertain = any(t > when and (guild is None or g == guild) for g, t in disconnects)
        players.append({"name": name, "guild": guild, "since": when, "uncertain": uncertain})
    return sorted(players, key=lambda p: p["name"].lower())
