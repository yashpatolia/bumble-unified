"""Who was online at a moment or during a stretch of time, worked out from the logged join and
leave notices."""
import datetime

# A join with no leave after this long is assumed to be a missed leave, not a day-long session.
MAX_SESSION = datetime.timedelta(hours=24)


def online_between(events: list, disconnects: list, start, end) -> list:
    """Everyone online at any point from `start` to `end` (the same time twice asks about one
    moment). `events` is [(name, kind, guild_key, time), ...] from MAX_SESSION before `start` up
    to `end`, oldest first; `disconnects` is [(guild_key, time), ...] for the same window.

    `whole` means online from start to end without leaving. `since` is None when only the leave
    was recorded. `uncertain` marks a join followed by a bot disconnect, since a leave during the
    gap would have been missed."""
    history = {}
    for event in events:
        history.setdefault(event[0].lower(), []).append(event)
    players = []
    for notices in history.values():
        before = [n for n in notices if n[3] <= start]
        during = [n for n in notices if n[3] > start]
        prior = before[-1] if before else None
        # On at the start: they had joined, or the next thing they did was leave.
        joined_earlier = prior is not None and prior[1] == "joined" and start - prior[3] <= MAX_SESSION
        leaves_first = bool(during) and during[0][1] == "left" and (prior is None or prior[1] == "joined")
        at_start = joined_earlier or leaves_first
        joins = [n for n in during if n[1] == "joined"]
        if not at_start and not joins:
            continue
        first_join = prior if prior is not None and prior[1] == "joined" and at_start else (None if at_start else joins[0])
        name, last_kind, guild, last_time = notices[-1]
        left = last_time if during and last_kind == "left" else None
        since = first_join[3] if first_join else None
        # Imported notices don't say which guild, so any bot's disconnect counts for them.
        seen = max((n[3] for n in notices if n[1] == "joined"), default=None)
        uncertain = left is None and seen is not None and any(
            t > seen and (guild is None or g == guild) for g, t in disconnects)
        players.append({"name": name, "guild": guild, "since": since, "left": left, "uncertain": uncertain,
                        "whole": at_start and not any(n[1] == "left" for n in during)})
    return sorted(players, key=lambda p: p["name"].lower())
