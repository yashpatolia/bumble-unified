"""Per-guild settings: rank level requirements (drive auto promote/demote) and the
thresholds behind the overview's "Needs attention" list. Anyone signed in can read
them (the panel needs the attention thresholds to build the list); editing needs
Manage Config (or admin)."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from config import GUILD_CONFIGS, VERSION
from db import manager
from lib.botlog import panel_action
from lib import guild_settings
from web.auth import require_auth, require_manage_config
from web.ipc_client import ipc_post_json

router = APIRouter(prefix="/api/bots", tags=["guild-config"])


class ConfigBody(BaseModel):
    ranks: dict[str, int] = {}
    attention: dict[str, int] = {}
    activity: dict[str, dict[str, int]] = {}
    minecraft_version: Optional[str] = None  # None = leave unchanged
    rank_roles: Optional[dict[str, str]] = None  # {rank: Discord role id or ""}; None = leave unchanged
    member_role: Optional[str] = None  # the guild's membership role id or ""; None = leave unchanged


# The values shown on each tab of the Config page (?tab=), to tell which tabs a save changed.
TAB_FIELDS = {
    "ranks": ("ranks", "attention", "member_role_id"),
    "activity": ("activity",),
    "bot": ("minecraft_version",),
}


def _guild(key: str):
    if key not in GUILD_CONFIGS:
        raise HTTPException(status_code=404, detail="Unknown guild key")
    return GUILD_CONFIGS[key]


def _view(key: str) -> dict:
    config = _guild(key)
    stored = manager.get_guild_config(key) or {}
    overrides = stored.get("rank_requirements", {})
    reverse = {bot_rank: hypixel_rank for hypixel_rank, bot_rank in config.discord_rank_map.items()}
    ranks = []
    for rank, default_level in config.ranks.items():
        ranks.append({
            "key": rank,
            "label": reverse.get(rank, rank),
            "level": int(overrides.get(rank, default_level)),
            "default_level": default_level,
            "editable": True,
            "role_id": str(stored.get("rank_roles", {}).get(rank) or "") or None,
        })
    attention = {k: stored.get("attention", {}).get(k, d) for k, d in guild_settings.ATTENTION_DEFAULTS.items()}
    activity = {
        period: {k: stored.get("activity_tiers", {}).get(period, {}).get(k, d) for k, d in defaults.items()}
        for period, defaults in guild_settings.ACTIVITY_DEFAULTS.items()
    }
    return {
        "ranks": ranks,
        "attention": attention,
        "attention_defaults": guild_settings.ATTENTION_DEFAULTS,
        "activity": activity,
        "activity_defaults": guild_settings.ACTIVITY_DEFAULTS,
        "member_role_id": str(stored.get("member_role") or "") or None,
        "guild_role_name": config.display_name,
        "minecraft_version": guild_settings.get_minecraft_version(config),
        "minecraft_version_default": VERSION,
        "minecraft_versions": list(guild_settings.MINECRAFT_VERSIONS),
        "tab_updates": stored.get("tab_updates", {}),
    }


@router.get("/{key}/config")
async def get_config(key: str, _=Depends(require_auth)):
    return _view(key)


@router.put("/{key}/config")
async def update_config(key: str, body: ConfigBody, claims=Depends(require_manage_config)):
    config = _guild(key)
    try:
        ranks = guild_settings.validate_ranks(config, body.ranks)
        attention = guild_settings.validate_attention(body.attention)
        activity = guild_settings.validate_activity(body.activity)
        version = None if body.minecraft_version is None else guild_settings.validate_minecraft_version(body.minecraft_version)
        rank_roles = None if body.rank_roles is None else guild_settings.validate_rank_roles(config, body.rank_roles)
        member_role = None if body.member_role is None else guild_settings.validate_member_role(body.member_role)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    guild_settings.invalidate(key)
    old_view = _view(key)
    manager.set_guild_config(key, ranks, attention, activity, claims.get("name", "unknown"))
    if version is not None:
        # Takes effect the next time the bot is restarted (panel restart or deploy).
        manager.set_minecraft_version(key, version, claims.get("name", "unknown"))
    roles_changed = False
    before = manager.get_guild_config(key) or {}
    if rank_roles is not None:
        roles_changed = rank_roles != before.get("rank_roles", {})
        manager.set_rank_roles(key, rank_roles, claims.get("name", "unknown"))
    if body.member_role is not None:
        roles_changed = roles_changed or member_role != before.get("member_role")
        manager.set_member_role(key, member_role, claims.get("name", "unknown"))
    guild_settings.invalidate(key)
    new_view = _view(key)
    changed = [tab for tab, fields in TAB_FIELDS.items() if any(old_view[f] != new_view[f] for f in fields)]
    if changed:
        manager.set_tab_updates(key, changed, claims.get("name", "unknown"))
        panel_action(claims, "config", f"Changed the {', '.join(changed)} settings", guild=key)
    if roles_changed:
        try:
            await ipc_post_json("/sync-roles", {"guild_key": key})  # apply the new mapping to linked members now
        except HTTPException:
            pass  # bot offline: the background refresh applies it as it reaches each member
    return _view(key)
