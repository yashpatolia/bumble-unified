"""The panel owner (PANEL_ADMIN_DISCORD_ID) is exempt from the chat filter and auto mute.
In game they are recognised by the Minecraft name linked to that Discord account."""
import logging

from config import PANEL_ADMIN_DISCORD_ID
from db import manager


def is_owner_ign(ign: str) -> bool:
    """False if the owner is not linked, or the lookup fails (the filter then applies)."""
    if not PANEL_ADMIN_DISCORD_ID or not ign:
        return False
    try:
        own = manager.get_ign(PANEL_ADMIN_DISCORD_ID)
    except Exception:
        logging.exception("Could not look up the owner's Minecraft name")
        return False
    return bool(own) and own.lower() == ign.lower()
