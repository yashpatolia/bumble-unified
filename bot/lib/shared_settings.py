"""Shared (not per-guild) panel-editable settings, merged over built-in defaults.

Stored in `bot_settings` (one JSON value per key). Both processes read through a short cache,
so a change made on the panel's Config page reaches the bot within CACHE_SECONDS without a
restart. Per-guild settings live in lib/guild_settings.py instead."""
import re
import time

from db import manager

CACHE_SECONDS = 20

CENSOR_DEFAULTS = {"words": []}  # extra words on top of lib/censor.py's built-in list

_WORD_RE = re.compile(r"^[a-z0-9]{2,30}$")
_cache: dict = {}


def _stored(key: str) -> dict:
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]
    row = manager.get_setting(key)
    value = row["value"] if row else {}
    _cache[key] = (time.time(), value)
    return value


def invalidate(key: str) -> None:
    _cache.pop(key, None)


def get_censor_words() -> list[str]:
    return list(_stored("censor").get("words", CENSOR_DEFAULTS["words"]))


def validate_censor(words) -> dict:
    if not isinstance(words, list):
        raise ValueError("Censored words must be a list")
    cleaned = []
    for w in words:
        w = str(w).strip().lower()
        if not w:
            continue
        if not _WORD_RE.match(w):
            raise ValueError(f"'{w}': censored words are 2-30 letters or digits, one word each")
        if w not in cleaned:
            cleaned.append(w)
    if len(cleaned) > 200:
        raise ValueError("At most 200 extra censored words")
    return {"words": cleaned}
