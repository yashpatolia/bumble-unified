"""Records what the chat filter and auto mute list stopped, for the panel's filter log."""
import logging
from typing import Optional

from db import manager
from lib.botlog import log
from lib.censor import find_matches


def record_filtered(guild_key: Optional[str], player: str, source: str, chat: str,
                    message: str, action: str = "blocked") -> None:
    """Never raises: a failed log entry must not stop the bridge or a mute."""
    try:
        matches = find_matches(message)
        manager.add_filter_log(guild_key, player, source, chat, message, action, matches)
        words = ", ".join(f"{m['typed']} = {m['word']}" for m in matches)
        log("filter", action, f"{message} (matched: {words})" if words else message,
            guild=guild_key, actor=player, source=source)
    except Exception:
        logging.exception("Could not write the filter log")
