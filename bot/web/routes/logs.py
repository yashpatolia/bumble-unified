"""The panel's Logs page. Staff only: it includes officer chat and who did what.
The filter tab also needs Manage Filter."""
import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from db import manager
from lib.botlog import CATEGORIES
from lib.online_at import MAX_SESSION, online_between
from web.auth import can_manage_filter, can_view_logs, require_auth

router = APIRouter(prefix="/api/logs", tags=["logs"])
MAX_RANGE = datetime.timedelta(days=7)

_PAGE = 100


def _when(value: str) -> Optional[datetime.datetime]:
    if not value:
        return None
    try:
        return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(status_code=400, detail="That date is not valid")


@router.get("/online-at")
def get_online_at(at: str, until: str = "", claims=Depends(require_auth)):
    """Who was online at `at`, or at any point from `at` to `until`."""
    if not can_view_logs(claims):
        raise HTTPException(status_code=403, detail="Logs are for staff")
    start = _when(at)
    end = _when(until) if until else start
    if start is None or end is None or start.tzinfo is None or end.tzinfo is None:
        raise HTTPException(status_code=400, detail="That date is not valid")
    if not datetime.timedelta() <= end - start <= MAX_RANGE:
        raise HTTPException(status_code=400, detail="The second time must be after the first, within 7 days")
    players = online_between(*manager.get_presence_window(start - MAX_SESSION, end), start, end)
    first = manager.get_log_starts(include_imported=True).get("online")
    return {
        # An imported notice has no guild, so fill it in from the current roster where possible.
        "players": [{**p, "since": p["since"] and p["since"].isoformat(), "left": p["left"] and p["left"].isoformat(),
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
