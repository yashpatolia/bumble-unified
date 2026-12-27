"""Shared, not per-guild, settings on the Global settings page: the extra censored chat
and auto mute words, and the muted role. Anyone signed in can read them. Changing the word lists needs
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


class SettingsBody(BaseModel):
    censor_words: Optional[list[str]] = None
    automute_words: Optional[list[str]] = None
    muted_role_id: Optional[str] = None  # "" turns the muted role off


def _view() -> dict:
    changes = [row for row in (manager.get_setting("censor"), manager.get_setting("automute")) if row]
    latest = max(changes, key=lambda row: row["updated_at"], default=None)
    muted = manager.get_setting("muted_role")
    role = shared_settings.get_muted_role()
    return {
        "censor_words": shared_settings.get_censor_words(),
        "automute_words": shared_settings.get_automute_words(),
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


@router.get("")
async def get_settings(_=Depends(require_auth)):
    return _view()


@router.put("")
async def update_settings(body: SettingsBody, claims=Depends(require_auth)):
    if (body.censor_words is not None or body.automute_words is not None) and not can_manage_filter(claims):
        raise HTTPException(status_code=403, detail="Manage filter access not permitted")
    if body.muted_role_id is not None and not can_manage_config(claims):
        raise HTTPException(status_code=403, detail="Manage config access not permitted")
    try:
        censor = None if body.censor_words is None else shared_settings.validate_censor(body.censor_words)
        automute = None if body.automute_words is None else shared_settings.validate_censor(body.automute_words)
        muted = None if body.muted_role_id is None else shared_settings.validate_muted_role(body.muted_role_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    name = claims.get("name", "unknown")
    for label, key, new in (("censored words", "censor", censor), ("auto mute list", "automute", automute)):
        if new is not None:
            old = set(shared_settings.get_censor_words() if key == "censor" else shared_settings.get_automute_words())
            added, removed = sorted(set(new["words"]) - old), sorted(old - set(new["words"]))
            if added or removed:
                changes = [f"{verb} {', '.join(words)}" for verb, words in (("added", added), ("removed", removed)) if words]
                panel_action(claims, "word list", f"Changed the {label}: {'; '.join(changes)}")
    if muted is not None:
        panel_action(claims, "muted role", f"Set the muted role to {muted['role_id'] or 'off'}")
    if censor is not None:
        manager.set_setting("censor", censor, name)
        shared_settings.invalidate("censor")
    if automute is not None:
        manager.set_setting("automute", automute, name)
        shared_settings.invalidate("automute")
    if muted is not None:
        manager.set_setting("muted_role", muted, name)
        shared_settings.invalidate("muted_role")
    return _view()
