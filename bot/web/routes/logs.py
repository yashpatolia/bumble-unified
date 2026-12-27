"""The panel's Logs page. Staff only: it includes officer chat and who did what.
The filter tab also needs Manage Filter."""
import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from db import manager
from lib.botlog import CATEGORIES
from lib.online_at import MAX_SESSION, online_at
from web.auth import can_manage_filter, can_view_logs, require_auth

router = APIRouter(prefix="/api/logs", tags=["logs"])

_PAGE = 100


def _when(value: str) -> Optional[datetime.datetime]:
    if not value:
        return None
    try:
        return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(status_code=400, detail="That date is not valid")


@router.get("/online-at")
def get_online_at(at: str, claims=Depends(require_auth)):
    if not can_view_logs(claims):
        raise HTTPException(status_code=403, detail="Logs are for staff")
    moment = _when(at)
    if moment is None or moment.tzinfo is None:
        raise HTTPException(status_code=400, detail="That date is not valid")
    players = online_at(*manager.get_presence_window(moment - MAX_SESSION, moment))
    first = manager.get_log_starts(include_imported=True).get("online")
    return {
        # An imported notice has no guild, so fill it in from the current roster where possible.
        "players": [{**p, "since": p["since"].isoformat(),
                     "guild": p["guild"] or manager.get_guild_key_for_ign(p["name"])} for p in players],
        "records_start": first.isoformat() if first else None,
    }


@router.get("")
def get_logs(category: str = "", guild: str = "", source: str = "", kind: str = "", q: str = "",
             since: str = "", until: str = "", before: int = 0, claims=Depends(require_auth)):
    if not can_view_logs(claims):
        raise HTTPException(status_code=403, detail="Logs are for staff")
    allowed = [c for c in CATEGORIES if c != "filter" or can_manage_filter(claims)]
    if category and category not in allowed:
        raise HTTPException(status_code=403, detail="You can't view that log")
    categories = [category] if category else allowed
    entries = manager.get_logs(categories, guild, source, kind, q.strip()[:100], _when(since), _when(until),
                               before, _PAGE + 1)
    return {
        "entries": [{**e, "created_at": e["created_at"].isoformat()} for e in entries[:_PAGE]],
        "more": len(entries) > _PAGE,
        "kinds": sorted({k for _, k in manager.get_log_kinds(categories)}),
    }
