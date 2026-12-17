"""Batches "X joined." / "X left." notices into one Discord message.

The first event opens a window. Anything arriving inside it joins the same message, and a
player who joins and then leaves (or the reverse) within it cancels out. The module-level
`presence` instance survives the bridge cog reloads on reconnect."""
import logging
import threading

import discord

WINDOW_SECONDS = 15


class PresenceBatcher:
    def __init__(self, window: float = WINDOW_SECONDS):
        self._window = window
        self._lock = threading.Lock()
        self._pending: dict = {}  # (guild_key, player) -> True if joined, False if left
        self._timer = None

    def add(self, webhook, guild_key: str, player: str, joined: bool) -> None:
        with self._lock:
            key = (guild_key, player)
            if self._pending.get(key, joined) != joined:
                del self._pending[key]  # flapped back: nothing changed overall
            else:
                self._pending[key] = joined
            if self._timer is None:
                self._timer = threading.Timer(self._window, self._flush, args=(webhook,))
                self._timer.daemon = True
                self._timer.start()

    def _flush(self, webhook) -> None:
        with self._lock:
            pending, self._pending, self._timer = self._pending, {}, None
        joined = [player for (_, player), is_join in pending.items() if is_join]
        left = [player for (_, player), is_join in pending.items() if not is_join]
        if not joined and not left:
            return
        # Circles only disambiguate a mixed message; a single-kind one is already colour coded.
        mixed = bool(joined and left)
        parts = []
        if joined:
            parts.append(("\N{LARGE GREEN CIRCLE} " if mixed else "")
                         + discord.utils.escape_markdown(", ".join(joined)))
        if left:
            parts.append(("\N{LARGE RED CIRCLE} " if mixed else "")
                         + discord.utils.escape_markdown(", ".join(left)))
        colour = (discord.Color.green() if not left else
                  discord.Color.red() if not joined else discord.Color.light_grey())
        try:
            webhook.send(embed=discord.Embed(description=" \N{MIDDLE DOT} ".join(parts), colour=colour))
        except Exception as e:
            logging.exception(e)


presence = PresenceBatcher()
