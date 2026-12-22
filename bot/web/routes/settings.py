"""Shared, not per-guild, settings on the Global settings page: the extra censored chat
words. Anyone signed in can read them; changing them needs Manage Config (or admin).
Per-guild settings are in web/routes/guild_config.py."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from config import GUILD_CONFIGS
from db import manager
from lib import shared_settings
from web.auth import require_auth, require_manage_config
from web.ipc_client import ipc_get

router = APIRouter(prefix="/api/settings", tags=["settings"])


class SettingsBody(BaseModel):
    censor_words: Optional[list[str]] = None
    muted_role_id: Optional[str] = None  # "" turns the muted role off


def _view() -> dict:
    latest = manager.get_setting("censor")
    muted = manager.get_setting("muted_role")
    role = shared_settings.get_muted_role()
    return {
        "censor_words": shared_settings.get_censor_words(),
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


@router.get("")
async def get_settings(_=Depends(require_auth)):
    return _view()


@router.put("")
async def update_settings(body: SettingsBody, claims=Depends(require_manage_config)):
    try:
        censor = None if body.censor_words is None else shared_settings.validate_censor(body.censor_words)
        muted = None if body.muted_role_id is None else shared_settings.validate_muted_role(body.muted_role_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    name = claims.get("name", "unknown")
    if censor is not None:
        manager.set_setting("censor", censor, name)
        shared_settings.invalidate("censor")
    if muted is not None:
        manager.set_setting("muted_role", muted, name)
        shared_settings.invalidate("muted_role")
    return _view()
