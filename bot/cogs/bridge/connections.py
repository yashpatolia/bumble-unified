import asyncio
import logging
import threading
import time
import discord
import requests as _requests
from asyncio import run_coroutine_threadsafe
from discord.ext import commands
from javascript import Once, On
from config import GuildConfig, API_KEY, FALLBACK_VERSION
from db import manager
from lib.botlog import log
from lib.get_username import get_username
from lib.mutes import sync_from_api as sync_mutes_from_api
from lib.offload import offload


# A modern protocol version that drops this many times inside the window gets swapped for
# FALLBACK_VERSION until the next manual restart (bot_ipc.py resets it to the panel's choice).
_FALLBACK_DISCONNECTS = 3
_FALLBACK_WINDOW_SECONDS = 10 * 60


def _sync_guild_members_from_api(config: GuildConfig) -> None:
    """Fetch guild members from Hypixel API and sync to DB. Runs in a background thread."""
    try:
        resp = _requests.get(
            "https://api.hypixel.net/v2/guild",
            params={"name": config.guild_name},
            headers={"API-Key": API_KEY},
            timeout=15,
        )
        data = resp.json()
        if not data.get("success") or not data.get("guild"):
            logging.warning(f"[{config.short_name}] Hypixel guild API returned no data")
            return
        raw_members = data["guild"].get("members", [])
        members = []
        mutes = []
        # The roster's own name wins over the name cache, which never refreshes and would
        # otherwise turn a renamed member back into their old name on every reconnect.
        roster_names = {u.replace("-", ""): i for i, u in manager.get_guild_members_with_uuid(config.key) if u}
        for m in raw_members:
            uuid = m.get("uuid", "")
            rank = m.get("rank", "")
            if not uuid:
                continue
            ign = roster_names.get(uuid.replace("-", "")) or get_username(uuid)
            if ign:
                members.append({"ign": ign, "uuid": uuid, "rank": rank})
                mutes.append((ign, uuid, m.get("mutedTill")))
        if members:
            manager.sync_guild_members(config.key, members)
            logging.info(f"[{config.short_name}] Synced {len(members)} members from Hypixel API")
        sync_mutes_from_api(config.key, mutes)
    except Exception as e:
        logging.error(f"[{config.short_name}] Hypixel guild sync failed: {e}")


async def reload_bridge_cogs(client, config: GuildConfig) -> None:
    """Re-register the connections/bridge/message_handler cogs for one guild
    against a freshly (re)created Mineflayer bot instance. The old cogs' event
    bindings are tied to the dead bot object and must be replaced, not reused.
    Called after client.start_mineflayer(account=config.key) on both a
    disconnect-triggered reconnect and a manual restart from the web panel."""
    from cogs.bridge.bridge import GuildBridge
    from cogs.bridge.message_handler import GuildMessageHandler

    for suffix in ("connections", "bridge", "message_handler"):
        await client.remove_cog(f"{config.key}_{suffix}")
    await client.add_cog(GuildConnections(client, config))
    await client.add_cog(GuildBridge(client, config))
    await client.add_cog(GuildMessageHandler(client, config))


class GuildConnections(commands.Cog):
    """Handles Mineflayer spawn/disconnect events for one guild."""

    def __init__(self, client, config: GuildConfig):
        self.__cog_name__ = f"{config.key}_connections"
        super().__init__()
        self.client = client
        self.config = config
        state = self.client.guilds_state[config.key]

        @Once(state.bot, "spawn")
        def on_spawn(this):
            state.connected = True
            logging.info(f"[{config.short_name}] Connected to {config.mc_options['host']} on {state.version}")
            threading.Thread(target=_sync_guild_members_from_api, args=(config,), daemon=True).start()
            embed = discord.Embed(
                description=f"**{config.short_name} Bridge Connected to:** `{config.mc_options['host']}` ({state.version})",
                color=discord.Color.dark_green(),
            )
            offload(f"sys-{config.key}", self.client.bridge.send, embed=embed)
            offload(f"sys-{config.key}", log, "system", "connected",
                    f"Bot connected to {config.mc_options['host']} ({state.version})", guild=config.key)

        @On(state.bot, "end")
        def on_end(this, event) -> None:
            state.connected = False
            if state.manual_stop:
                state.manual_stop = False
                logging.info(f"[{config.short_name}] Manually stopped — not reconnecting")
                embed = discord.Embed(
                    description=f"**{config.short_name} Bridge stopped manually.**",
                    color=discord.Color.dark_gray(),
                )
                offload(f"sys-{config.key}", self.client.bridge.send, embed=embed)
                offload(f"sys-{config.key}", log, "system", "stopped", "Bot stopped manually", guild=config.key)
                return

            now = time.time()
            state.recent_disconnects.append(now)
            recent = [t for t in state.recent_disconnects if now - t < _FALLBACK_WINDOW_SECONDS]
            fell_back = state.version != FALLBACK_VERSION and len(recent) >= _FALLBACK_DISCONNECTS
            if fell_back:
                logging.warning(
                    f"[{config.short_name}] {len(recent)} disconnects on {state.version} in "
                    f"{_FALLBACK_WINDOW_SECONDS // 60} min, falling back to {FALLBACK_VERSION}"
                )
                state.version = FALLBACK_VERSION
                state.recent_disconnects.clear()

            logging.info(f"[{config.short_name}] Disconnected ({event}), reconnecting in 5s")
            description = (
                f"**{config.short_name} Bridge Disconnected from:** `{config.mc_options['host']}`\n"
                f"Reconnecting in 5 seconds..."
            )
            if fell_back:
                description += f"\nKept disconnecting, so reconnecting on **{FALLBACK_VERSION}** instead."
            embed = discord.Embed(description=description, color=discord.Color.orange())
            offload(f"sys-{config.key}", self.client.bridge.send, embed=embed)
            note = f", falling back to {FALLBACK_VERSION}" if fell_back else ""
            offload(f"sys-{config.key}", log, "system", "disconnected",
                    f"Bot disconnected ({event}){note}", guild=config.key)

            async def reconnect():
                await asyncio.sleep(5)
                await self.client.start_mineflayer(account=config.key)
                await reload_bridge_cogs(self.client, config)

            run_coroutine_threadsafe(reconnect(), self.client.loop)


async def setup(client):
    for config in client.guild_configs.values():
        await client.add_cog(GuildConnections(client, config))
