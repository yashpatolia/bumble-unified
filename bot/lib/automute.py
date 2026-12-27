"""Auto mute: a guild chat message containing a word from the panel's auto mute list gets its
sender guild-muted for an hour. The normal mute line then hands out the muted role
(lib/mutes.py). Each auto mute is logged to the officer channel with an Unmute button for
false positives; the button's custom_id holds the guild and name, so it survives restarts."""
import asyncio
import datetime
import logging

import discord

from config import EXEC_ROLE, GUILD_CONFIGS, OFFICER_CHANNEL_ID
from db import manager
from lib.botlog import log as panel_log
from lib.filter_log import record_filtered

_DURATION = "1h"
_CONFIRM_SECONDS = 6
_in_flight: set = set()


def _is_muted(guild_key: str, ign: str) -> bool:
    now = datetime.datetime.now(datetime.timezone.utc)
    return any(row[0] == guild_key and row[1].lower() == ign.lower() and row[3] > now
               for row in manager.get_mutes())


async def _wait_until_muted(guild_key: str, ign: str, muted: bool) -> bool:
    """Waits for the mute or unmute line from Hypixel to reach `guild_mutes`."""
    for _ in range(_CONFIRM_SECONDS):
        await asyncio.sleep(1)
        if await asyncio.to_thread(_is_muted, guild_key, ign) == muted:
            return True
    return False


class UnmuteButton(discord.ui.DynamicItem[discord.ui.Button],
                   template=r"automute_undo:(?P<key>[a-z]+):(?P<ign>\w{1,16})"):
    def __init__(self, key: str, ign: str):
        self.key = key
        self.ign = ign
        super().__init__(discord.ui.Button(
            label="Unmute", style=discord.ButtonStyle.danger, custom_id=f"automute_undo:{key}:{ign}"))

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["key"], match["ign"])

    async def callback(self, interaction: discord.Interaction) -> None:
        config = GUILD_CONFIGS[self.key]
        role_ids = {role.id for role in getattr(interaction.user, "roles", [])}
        if not role_ids & {config.staff_role_id, EXEC_ROLE}:
            await interaction.response.send_message(f"Only {config.short_name} staff can undo this.", ephemeral=True)
            return

        state = interaction.client.guilds_state[self.key]
        if not state.connected:
            await interaction.response.send_message(f"The {config.short_name} bot is offline right now.", ephemeral=True)
            return

        await interaction.response.defer()
        state.bot.chat(f"/guild unmute {self.ign}")
        if not await _wait_until_muted(self.key, self.ign, False):
            await interaction.followup.send(
                f"Sent `/guild unmute {self.ign}`, but no unmute was seen. Check in game and try again.",
                ephemeral=True)
            return
        embed = interaction.message.embeds[0]
        embed.colour = discord.Colour.dark_grey()
        embed.set_footer(text=f"Unmuted by {interaction.user.display_name}")
        await asyncio.to_thread(panel_log, "actions", "unmute button", f"Undid the auto mute of {self.ign}",
                                guild=self.key, actor=interaction.user.name, target=self.ign, source="discord")
        await interaction.message.edit(embed=embed, view=None)
        if state.logs:
            audit = discord.Embed(colour=discord.Colour.dark_magenta(),
                                  description=f"{interaction.user.mention} undid the auto mute of `{self.ign}`")
            await asyncio.to_thread(state.logs.send, embed=audit)


async def _post_log(client, embed: discord.Embed, button: UnmuteButton = None) -> None:
    """Posts to the officer channel, falling back to the plain officer webhook (no button)."""
    try:
        channel = client.get_channel(OFFICER_CHANNEL_ID) or await client.fetch_channel(OFFICER_CHANNEL_ID)
        if button is None:
            await channel.send(embed=embed)
        else:
            view = discord.ui.View(timeout=None)
            view.add_item(button)
            await channel.send(embed=embed, view=view)
    except discord.DiscordException as e:
        logging.warning(f"[automute] Could not post to the officer channel: {e}")
        await asyncio.to_thread(client.officer.send, embed=embed)


async def auto_mute(client, guild_key: str, ign: str, message: str, source: str = "game") -> None:
    """Guild-mutes `ign` for the message and logs it. `guild_key` is None for a Discord sender
    who is not a linked guild member: there is nobody to mute, so it is only logged."""
    quoted = discord.utils.escape_mentions(discord.utils.escape_markdown(message))
    async def log(action: str) -> None:
        await asyncio.to_thread(record_filtered, guild_key, ign, source, "guild", message, action)

    if guild_key is None:
        await log("mute_skipped")
        await _post_log(client, discord.Embed(
            colour=discord.Colour.orange(), title="Auto mute skipped",
            description=f"`{ign}` is not a linked guild member.\n> {quoted}"))
        return

    request = (guild_key, ign.lower())
    if request in _in_flight:
        await log("blocked")
        return
    _in_flight.add(request)
    try:
        # Never replace a running mute, which may be longer than this one.
        if await asyncio.to_thread(_is_muted, guild_key, ign):
            await log("blocked")
            return
        config = GUILD_CONFIGS[guild_key]
        state = client.guilds_state[guild_key]
        confirmed = False
        if state.connected:
            state.bot.chat(f"/guild mute {ign} {_DURATION}")
            confirmed = await _wait_until_muted(guild_key, ign, True)
        await log("muted" if confirmed else "mute_failed")

        if confirmed:
            embed = discord.Embed(colour=discord.Colour.dark_purple(), title="Auto muted",
                                  description=f"`{ign}` [{config.short_name}] for {_DURATION}\n> {quoted}")
            await _post_log(client, embed, UnmuteButton(guild_key, ign))
        else:
            why = "no mute was seen (check the bot's guild rank)" if state.connected else "the bot is offline"
            embed = discord.Embed(colour=discord.Colour.orange(), title="Auto mute failed",
                                  description=f"`{ign}` [{config.short_name}]: {why}.\n> {quoted}")
            await _post_log(client, embed, UnmuteButton(guild_key, ign) if state.connected else None)
    finally:
        _in_flight.discard(request)
