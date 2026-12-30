"""Shared (not per-guild) panel-editable settings, merged over built-in defaults.

Stored in `bot_settings` (one JSON value per key). Both processes read through a short cache,
so a change made on the panel's Config page reaches the bot within CACHE_SECONDS without a
restart. Per-guild settings live in lib/guild_settings.py instead."""
import re
import time

from db import manager

CACHE_SECONDS = 20

CENSOR_DEFAULTS = {"words": []}  # migration 038 seeds the starting words
MUTED_ROLE_DEFAULT = "1584685023477633214"  # Discord role for guild-muted members

_WORD_RE = re.compile(r"^(?=.{2,50}$)[a-z0-9]+(?: [a-z0-9]+)*$")  # a word or a phrase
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


def get_automute_words() -> list[str]:
    return list(_stored("automute").get("words", []))


def get_greenlight_words() -> list[str]:
    """Words the filter and auto mute never stop (lib/censor.py)."""
    return list(_stored("greenlight").get("words", []))


def get_muted_role():
    """The Discord role id given to guild-muted members, or None if turned off on the panel."""
    role_id = _stored("muted_role").get("role_id", MUTED_ROLE_DEFAULT)
    return int(role_id) if role_id else None


def validate_muted_role(raw) -> dict:
    raw = str(raw).strip()
    if raw and not (raw.isdigit() and 17 <= len(raw) <= 20):
        raise ValueError("The muted role must be a Discord role ID (17-20 digits)")
    return {"role_id": raw}


def validate_censor(words) -> dict:
    if not isinstance(words, list):
        raise ValueError("The word list must be a list")
    cleaned = []
    for w in words:
        w = " ".join(str(w).split()).lower()
        if not w:
            continue
        if not _WORD_RE.match(w):
            raise ValueError(f"'{w}': entries are 2-50 letters, digits and spaces")
        if w not in cleaned:
            cleaned.append(w)
    if len(cleaned) > 250:
        raise ValueError("At most 250 entries per list")
    return {"words": sorted(cleaned)}  # plain order: a phrase's spaces count, so "a b" sorts before "ab"
