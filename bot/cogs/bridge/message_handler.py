import asyncio
import logging
import re
import aiohttp
import discord
from discord.ext import commands
from javascript import On
from config import GuildConfig
from db import manager
from lib.automute import UnmuteButton
from lib.chat_wait import feed as feed_chat_waiters
from lib.dupe_notice import should_post_duplicate_notice
from lib.get_uuid import get_uuid
from lib.guild_settings import get_rank_requirements
from lib.hypixel import fetch_member_stats
from lib.join_accept import AcceptButton, post_join_request
from lib.mutes import parse_mute, parse_unmute, record_mute, record_unmute, sync_mute_roles
from lib.offload import offload
from lib.rankup import guild_rank_change
from lib.botlog import log
from lib.chat_text import fit_chat
from lib.relay import relay_to_other_guilds
from lib.role_sync import sync_member_roles
from player import skyblock


async def _auto_fetch_and_rank(client, config: GuildConfig, ign: str) -> None:
    """Fetch stats for a newly joined member and auto-rank them."""
    await asyncio.sleep(5)  # brief settle time
    try:
        uuid = await asyncio.to_thread(get_uuid, ign)
        if uuid:
            manager.update_guild_member_uuid(config.key, ign, uuid)
        else:
            logging.warning(f"[{config.short_name}] Auto-fetch: could not resolve UUID for {ign}")
            return

        async with aiohttp.ClientSession() as session:
            stats = await fetch_member_stats(session, uuid)

        manager.update_guild_member_stats(config.key, ign, stats["skyblock_level"], stats["last_login"])

        level = stats["skyblock_level"]
        if level is None:
            return

        ranks = get_rank_requirements(config)
        starting_rank = list(ranks.keys())[0]
        state = client.guilds_state[config.key]
        result = await guild_rank_change(
            starting_rank, state.bot, username=ign, uuid=uuid,
            ranks=ranks, send_msg=False, known_level=level,
        )
        if result:
            logging.info(f"[{config.short_name}] Auto-rank {ign}: {result}")
            # No separate logs embed here — if a promote/demote actually happened,
            # the /g promote|demote command triggers a real Hypixel guild-chat system
            # message ("X was promoted from Y to Z") which this same listener already
            # forwards to logs above; posting our own embed too would duplicate it.
    except Exception as e:
        logging.error(f"[{config.short_name}] Auto-fetch failed for {ign}: {e}")


class GuildMessageHandler(commands.Cog):
    """Parses Minecraft system messages for one guild and forwards relevant events to Discord."""

    def __init__(self, client, config: GuildConfig):
        self.__cog_name__ = f"{config.key}_message_handler"
        super().__init__()
        self.client = client
        self.config = config
        self._loop = asyncio.get_event_loop()
        state = self.client.guilds_state[config.key]

        @On(state.bot, "messagestr")
        def on_messagestr(this, message, *args) -> None:
            # Runs on the Mineflayer callback thread, so only cheap, non-blocking work
            # happens here; webhooks, DB and Hypixel calls go to an offload lane (lib/offload.py).
            if not message:
                return

            feed_chat_waiters(state, message, self.client.loop)

            logging.debug(f"[MC/{config.short_name}] {message}")

            # Accumulate /guild list output. The response ends with a plain
            # dash-only footer line (after "Total/Online/Offline Members:");
            # stop right after capturing it so unrelated chat/join messages
            # that happen to arrive next don't get swept into the buffer.
            if state.save_guild_list:
                state.guild_list.append(message)
                if re.fullmatch(r"-{5,}", message.strip()):
                    state.save_guild_list = False
            if f"Guild Name: {config.guild_name}" in message:
                state.save_guild_list = True

            # Accumulate /guild online output (flag set externally by IPC)
            if state.save_guild_online:
                state.guild_online.append(message)

            # Ignore regular guild/officer chat (handled by bridge.py)
            if message.split(" ")[0] in ("Guild", "Officer"):
                return

            offload(f"sys-{config.key}", self._process_system_message, message)

    def _process_system_message(self, message: str) -> None:
        """Reacts to one system message (join/leave/kick/mute/invite/promote...). Runs on the
        guild's offload lane, where blocking webhook, DB and Hypixel calls are safe."""
        config = self.config
        state = self.client.guilds_state[config.key]
        logs = state.logs

        def panel(category: str, kind: str, target: str = None, text: str = message) -> None:
            log(category, kind, text, guild=config.key, target=target, source="game")

        if message.lower().startswith("you cannot say the same message twice!"):
            # Both bots report the same dupe, and a repeated command's reply is assumed to be
            # a dupe too, so Discord only gets one notice (see lib/dupe_notice.py).
            should_post = should_post_duplicate_notice()
            if should_post:
                embed = discord.Embed(colour=discord.Colour.dark_red(), description="Duplicate message!")
                self.client.bridge.send(embed=embed)

        if message.lower().endswith("not found."):
            embed = discord.Embed(colour=discord.Colour.red(), description=message)
            self.client.bridge.send(embed=embed)
            logs.send(embed=embed)
            panel("system", "not found")

        if "was promoted from" in message.lower() or "was demoted from" in message.lower():
            embed = discord.Embed(colour=discord.Colour.dark_teal(), description=message)
            self.client.bridge.send(embed=embed)
            logs.send(embed=embed)
            m = re.search(r"(?:\[[\w+]+\]\s+)?(\w+)\s+was (promoted|demoted) from (.+?) to ([A-Za-z ]+?)(?:[!.]|$)", message, re.IGNORECASE)
            if m:
                manager.upsert_guild_member(config.key, m.group(1), m.group(4))
                manager.record_member_event(config.key, m.group(1), m.group(2).lower(), detail={"from": m.group(3), "to": m.group(4)})
                panel("members", m.group(2).lower(), m.group(1))
                # Move the member's Discord rank role to match (no-op if unlinked or unmapped).
                asyncio.run_coroutine_threadsafe(sync_member_roles(self.client, manager.get_member_uuid(config.key, m.group(1))), self.client.loop)

        # Invite result messages
        invite_errors = [
            "is already in another guild!",
            "cannot invite this player to your guild!",
            "can't find a player by the name of",
        ]
        for phrase in invite_errors:
            if phrase in message.lower():
                state.guild_invite = message
                embed = discord.Embed(colour=discord.Colour.dark_red(), description=message)
                logs.send(embed=embed)
                panel("members", "invite failed")
                break

        invite_ok = [
            "was invited to the",
            "to your guild",
            "you sent an offline invite",
        ]
        if any(p in message.lower() for p in invite_ok):
            state.guild_invite = message
            embed = discord.Embed(colour=discord.Colour.orange(), description=message)
            logs.send(embed=embed)
            panel("members", "invited")

        if "joined the guild!" in message.lower():
            embed = discord.Embed(colour=discord.Colour.dark_green(), description=f"[{config.short_name}] {message}")
            self.client.officer.send(embed=embed)
            self.client.bridge.send(embed=embed)
            logs.send(embed=embed)
            relay_to_other_guilds(self.client, config, f"/gc [{config.short_name}] {message}")
            m = re.search(r"(?:\[[\w+]+\]\s+)?(\w+)\s+joined the guild", message, re.IGNORECASE)
            if m:
                ign = m.group(1)
                manager.upsert_guild_member(config.key, ign, '')
                manager.record_member_event(config.key, ign, "joined")
                panel("members", "joined", ign)
                asyncio.run_coroutine_threadsafe(
                    _auto_fetch_and_rank(self.client, config, ign),
                    self._loop,
                )

        if "left the guild!" in message.lower():
            embed = discord.Embed(colour=discord.Colour.red(), description=f"[{config.short_name}] {message}")
            self.client.bridge.send(embed=embed)
            self.client.officer.send(embed=embed)
            logs.send(embed=embed)
            m = re.search(r"(?:\[[\w+]+\]\s+)?(\w+)\s+left the guild", message, re.IGNORECASE)
            if m:
                manager.record_member_event(config.key, m.group(1), "left")
                panel("members", "left", m.group(1))
                manager.remove_guild_member(config.key, m.group(1))

        if "has muted" in message.lower() and "for" in message.lower():
            embed = discord.Embed(colour=discord.Colour.dark_purple(), description=message)
            self.client.bridge.send(embed=embed)
            logs.send(embed=embed)
            panel("moderation", "muted")

        muted = parse_mute(message)
        if muted:
            record_mute(config.key, *muted)
            asyncio.run_coroutine_threadsafe(sync_mute_roles(self.client), self._loop)

        unmuted = parse_unmute(message)
        if unmuted:
            record_unmute(config.key, unmuted)
            asyncio.run_coroutine_threadsafe(sync_mute_roles(self.client), self._loop)

        if "has unmuted" in message.lower():
            embed = discord.Embed(colour=discord.Colour.dark_magenta(), description=message)
            self.client.bridge.send(embed=embed)
            logs.send(embed=embed)
            panel("moderation", "unmuted")

        if "was kicked from the guild" in message.lower():
            embed = discord.Embed(colour=discord.Colour.dark_red(), description=f"[{config.short_name}] {message}")
            self.client.bridge.send(embed=embed)
            self.client.officer.send(embed=embed)
            logs.send(embed=embed)
            m = re.search(r"(?:\[[\w+]+\]\s+)?(\w+)\s+was kicked from the guild", message, re.IGNORECASE)
            if m:
                manager.record_member_event(config.key, m.group(1), "kicked")
                panel("members", "kicked", m.group(1))
                manager.remove_guild_member(config.key, m.group(1))

        if "has requested to join the guild!" in message.lower():
            match = re.search(r"(?:\[(?P<rank>\w+)\]\s+)?(?P<player>\w+)\s+has requested to join the Guild!", message)
            if match:
                username = match.group("player")
                try:
                    player = skyblock.Player(username=username)
                    skyblock_level, gamemode = player.level.highest
                    embed = discord.Embed(
                        colour=discord.Colour.dark_blue(),
                        description=f"{gamemode}`{player.username}` requested to join [{config.short_name}]! [Level: {skyblock_level:.2f}]",
                    )
                    asyncio.run_coroutine_threadsafe(
                        post_join_request(self.client, config.key, player.username, embed), self._loop)
                    logs.send(embed=embed)
                    panel("members", "join request", player.username,
                          f"{player.username} requested to join [Level: {skyblock_level:.2f}]")
                    # Both guilds' officer chat in game, tagged with the guild being applied to.
                    # The game mode icon is left out: it is an emoji Minecraft chat cannot show.
                    text = fit_chat(f"/oc [{config.short_name}] {player.username} requested to join! [Level: {skyblock_level:.2f}]")
                    for other in self.client.guilds_state.values():
                        if other.bot:
                            other.bot.chat(text)
                except Exception as e:
                    logging.error(e)


async def setup(client):
    client.add_dynamic_items(AcceptButton, UnmuteButton)
    for config in client.guild_configs.values():
        await client.add_cog(GuildMessageHandler(client, config))
