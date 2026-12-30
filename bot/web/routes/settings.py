"""Shared, not per-guild, settings on the Global settings page: the extra censored chat,
auto mute and green light words, and the muted role. Anyone signed in can read them. Changing the word lists needs
Manage Filter, changing the muted role needs Manage Config (admins can do both).
Per-guild settings are in web/routes/guild_config.py."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from config import GUILD_CONFIGS
from db import manager
from lib import shared_settings
from lib.botlog import panel_action
from web.auth import can_manage_config, can_manage_filter, require_auth
from web.ipc_client import ipc_get

router = APIRouter(prefix="/api/settings", tags=["settings"])

# bot_settings key -> (name in the panel log, current words)
_WORD_LISTS = {
    "censor": ("censored words", shared_settings.get_censor_words),
    "automute": ("auto mute list", shared_settings.get_automute_words),
    "greenlight": ("green light words", shared_settings.get_greenlight_words),
}


class SettingsBody(BaseModel):
    censor_words: Optional[list[str]] = None
    automute_words: Optional[list[str]] = None
    greenlight_words: Optional[list[str]] = None
    muted_role_id: Optional[str] = None  # "" turns the muted role off


def _view() -> dict:
    changes = [row for row in map(manager.get_setting, _WORD_LISTS) if row]
    latest = max(changes, key=lambda row: row["updated_at"], default=None)
    muted = manager.get_setting("muted_role")
    role = shared_settings.get_muted_role()
    return {
        "censor_words": shared_settings.get_censor_words(),
        "automute_words": shared_settings.get_automute_words(),
        "greenlight_words": shared_settings.get_greenlight_words(),
        "muted_role_id": str(role) if role else "",
        "muted_role_updated_by": muted["updated_by"] if muted else None,
        "muted_role_updated_at": muted["updated_at"].isoformat() if muted else None,
        "guilds": [{"key": c.key, "name": c.display_name} for c in GUILD_CONFIGS.values()],
        "updated_by": latest["updated_by"] if latest else None,
        "updated_at": latest["updated_at"].isoformat() if latest else None,
    }


@router.get("/discord-roles")
async def discord_roles(_=Depends(require_auth)):
    """The Discord server's roles (from the bot), for the rank-role pickers on each guild's Config page."""
    data = await ipc_get("/roles")
    return data if data is not None else {"roles": [], "offline": True}


@router.get("/filter-log")
async def filter_log(claims=Depends(require_auth)):
    """The last 50 filtered and auto-muted messages, newest first. Needs Manage Filter."""
    if not can_manage_filter(claims):
        raise HTTPException(status_code=403, detail="Manage filter access not permitted")
    return {"entries": [{**e, "created_at": e["created_at"].isoformat()} for e in manager.get_filter_log(50)]}


class GreenlightBody(BaseModel):
    word: str


@router.post("/greenlight")
async def add_greenlight(body: GreenlightBody, claims=Depends(require_auth)):
    """Adds one entry to the green light list (the filter log's button). Needs Manage Filter."""
    if not can_manage_filter(claims):
        raise HTTPException(status_code=403, detail="Manage filter access not permitted")
    old = shared_settings.get_greenlight_words()
    try:
        new = shared_settings.validate_censor(old + [body.word])
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    added = sorted(set(new["words"]) - set(old))
    if added:
        manager.set_setting("greenlight", new, claims.get("name", "unknown"))
        shared_settings.invalidate("greenlight")
        panel_action(claims, "word list", f"Changed the green light words: added {', '.join(added)}")
    return _view()


@router.get("")
async def get_settings(_=Depends(require_auth)):
    return _view()


@router.put("")
async def update_settings(body: SettingsBody, claims=Depends(require_auth)):
    sent = {key: words for key, words in (("censor", body.censor_words), ("automute", body.automute_words),
                                          ("greenlight", body.greenlight_words)) if words is not None}
    if sent and not can_manage_filter(claims):
        raise HTTPException(status_code=403, detail="Manage filter access not permitted")
    if body.muted_role_id is not None and not can_manage_config(claims):
        raise HTTPException(status_code=403, detail="Manage config access not permitted")
    try:
        lists = {key: shared_settings.validate_censor(words) for key, words in sent.items()}
        muted = None if body.muted_role_id is None else shared_settings.validate_muted_role(body.muted_role_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    name = claims.get("name", "unknown")
    for key, new in lists.items():
        label, current = _WORD_LISTS[key]
        old = set(current())
        added, removed = sorted(set(new["words"]) - old), sorted(old - set(new["words"]))
        if added or removed:
            changes = [f"{verb} {', '.join(words)}" for verb, words in (("added", added), ("removed", removed)) if words]
            panel_action(claims, "word list", f"Changed the {label}: {'; '.join(changes)}")
    if muted is not None:
        panel_action(claims, "muted role", f"Set the muted role to {muted['role_id'] or 'off'}")
    for key, new in lists.items():
        manager.set_setting(key, new, name)
        shared_settings.invalidate(key)
    if muted is not None:
        manager.set_setting("muted_role", muted, name)
        shared_settings.invalidate("muted_role")
    return _view()
