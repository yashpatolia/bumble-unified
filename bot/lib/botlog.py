"""Writes to the panel's Logs page (`bot_logs`). Both processes use it."""
import logging
from typing import Optional

from db import manager

CATEGORIES = ("chat", "online", "members", "moderation", "actions", "filter", "dyes", "system")


def log(category: str, kind: str, message: str, *, guild: Optional[str] = None,
        actor: Optional[str] = None, target: Optional[str] = None, source: str = "bot") -> None:
    """Never raises: a failed log entry must not stop the bridge or a panel action.
    `source` is where it happened: game, discord, panel or bot."""
    try:
        manager.add_log(category, kind, str(message)[:2000], guild, source, actor, target)
    except Exception:
        logging.exception("Could not write to the panel log")


def panel_action(claims: dict, kind: str, message: str, *, guild: Optional[str] = None,
                 target: Optional[str] = None) -> None:
    """Something a signed-in person did on the panel."""
    log("actions", kind, message, guild=guild, actor=claims.get("name", "unknown"), target=target, source="panel")
