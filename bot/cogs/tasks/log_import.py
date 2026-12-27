"""Fills the panel's Logs page with the history in the unified bridge channel, once. Only that
channel is read (not the message logs one), so nothing is imported twice. Progress is saved in
bot_settings `log_import`, so a restart carries on where it stopped."""
import asyncio
import datetime
import logging

import discord
from discord.ext import commands

from db import manager
from lib.botlog import log
from lib.log_import import parse_message

_CHANNEL_ID = 1298393105824743424  # unified bridge
_SETTING = "log_import"
_BATCH = 500
_CHAT_DAYS = 90  # chat and online notices are pruned after this, so older ones are not imported


class LogImport(commands.Cog):
    def __init__(self, client):
        self.client = client
        self._task = None

    async def cog_load(self):
        self._task = asyncio.create_task(self._run())

    async def cog_unload(self):
        if self._task:
            self._task.cancel()

    async def _run(self):
        await self.client.wait_until_ready()
        try:
            await self._import()
        except discord.Forbidden:
            logging.warning("Log import: the bot needs View Channel and Read Message History on the bridge channel")
        except Exception:
            logging.exception("Log import failed, it will carry on at the next start")

    async def _import(self):
        saved = manager.get_setting(_SETTING)
        state = saved["value"] if saved else {}
        if state.get("done"):
            return
        now = datetime.datetime.now(datetime.timezone.utc)
        if "before" not in state:
            # Each log stops being imported where its own recording began.
            starts = manager.get_log_starts()
            state = {"before": {c: t.isoformat() for c, t in starts.items()}, "started": now.isoformat(),
                     "after": 0, "count": 0}
        started = datetime.datetime.fromisoformat(state["started"])
        before = {c: datetime.datetime.fromisoformat(t) for c, t in state["before"].items()}
        oldest_chat = started - datetime.timedelta(days=_CHAT_DAYS)

        channel = self.client.get_channel(_CHANNEL_ID) or await self.client.fetch_channel(_CHANNEL_ID)
        after = discord.Object(id=state["after"]) if state["after"] else None
        rows, last, seen = [], state["after"], 0
        async for message in channel.history(limit=None, after=after, before=started, oldest_first=True):
            embeds = [{"title": e.title, "description": e.description,
                       "colour": e.colour.value if e.colour else None} for e in message.embeds]
            entries = parse_message(message.webhook_id is not None, message.author.bot,
                                    message.author.display_name, message.clean_content, embeds)
            for index, entry in enumerate(entries):
                if message.created_at >= before.get(entry["category"], started):
                    continue
                if entry["category"] in ("chat", "online") and message.created_at < oldest_chat:
                    continue
                rows.append({**entry, "created_at": message.created_at, "import_id": f"{message.id}:{index}"})
            last, seen = message.id, seen + 1
            if seen % _BATCH == 0:
                state = await self._save(state, rows, last)
                rows = []
        state = await self._save(state, rows, last, done=True)
        log("system", "import", f"Imported {state['count']:,} entries from the unified bridge channel")

    async def _save(self, state: dict, rows: list, last: int, done: bool = False) -> dict:
        await asyncio.to_thread(manager.add_imported_logs, rows)
        state = {**state, "after": last, "count": state["count"] + len(rows), "done": done}
        await asyncio.to_thread(manager.set_setting, _SETTING, state, "bot")
        return state


async def setup(client):
    await client.add_cog(LogImport(client))
