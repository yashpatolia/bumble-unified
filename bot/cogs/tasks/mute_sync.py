import logging

from discord.ext import commands, tasks

from lib.mutes import sync_mute_roles


class MuteSyncTask(commands.Cog):
    """Keeps the Discord muted role in step with the recorded guild mutes (lib/mutes.py)."""

    def __init__(self, client):
        self.__cog_name__ = "mute_sync"
        super().__init__()
        self.client = client
        self._loop.start()

    def cog_unload(self):
        self._loop.cancel()

    @tasks.loop(seconds=30)
    async def _loop(self):
        try:
            await sync_mute_roles(self.client)
        except Exception as e:
            logging.warning(f"[mute_sync] Failed: {e}")

    @_loop.before_loop
    async def _before(self):
        await self.client.wait_until_ready()


async def setup(client):
    await client.add_cog(MuteSyncTask(client))
