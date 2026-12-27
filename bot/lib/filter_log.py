"""Records what the chat filter and auto mute list stopped, for the panel's filter log."""
import logging
from typing import Optional

from db import manager


def record_filtered(guild_key: Optional[str], player: str, source: str, chat: str,
                    message: str, action: str = "blocked") -> None:
    """Never raises: a failed log entry must not stop the bridge or a mute."""
    try:
        manager.add_filter_log(guild_key, player, source, chat, message, action)
    except Exception:
        logging.exception("Could not write the filter log")
