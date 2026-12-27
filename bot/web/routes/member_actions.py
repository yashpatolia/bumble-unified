"""In-game guild actions triggered from the panel: kick a member, invite a player.
The panel process never touches Minecraft; it forwards to the bot process's IPC API,
which validates the input and sends the /guild command."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from config import GUILD_CONFIGS
from lib.botlog import panel_action
from web.auth import require_manage_members
from web.ipc_client import ipc_post_json

router = APIRouter(prefix="/api/bots", tags=["member-actions"])


class KickBody(BaseModel):
    reason: str = ""


class InviteBody(BaseModel):
    ign: str


def _check_key(key: str) -> None:
    if key not in GUILD_CONFIGS:
        raise HTTPException(status_code=404, detail="Unknown guild key")


@router.post("/{key}/members/{ign}/kick")
async def kick_member(key: str, ign: str, body: KickBody, claims=Depends(require_manage_members)):
    _check_key(key)
    result = await ipc_post_json(f"/guild/{key}/kick", {"ign": ign, "reason": body.reason, "actor": claims.get("name", "unknown")})
    panel_action(claims, "kick", f"Kicked {ign}: {body.reason or 'no reason given'}", guild=key, target=ign)
    return result


@router.post("/{key}/invite")
async def invite_player(key: str, body: InviteBody, claims=Depends(require_manage_members)):
    _check_key(key)
    result = await ipc_post_json(f"/guild/{key}/invite", {"ign": body.ign, "actor": claims.get("name", "unknown")})
    panel_action(claims, "invite", f"Invited {body.ign}", guild=key, target=body.ign)
    return result
