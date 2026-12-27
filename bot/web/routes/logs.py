"""The panel's Logs page. Staff only: it includes officer chat and who did what.
The filter tab also needs Manage Filter."""
import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from db import manager
from lib.botlog import CATEGORIES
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
