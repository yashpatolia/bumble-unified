"""The Accept button on join-request messages. Webhooks cannot carry working buttons, so the
bot posts these itself. The button's custom_id holds the guild and name, so it still works
after a restart."""

import asyncio
import logging

import discord

from config import EXEC_ROLE, GUILD_CONFIGS, OFFICER_CHANNEL_ID
from db import manager
from lib.botlog import log

_CONFIRM_SECONDS = 6
_in_flight: set = set()


class AcceptButton(discord.ui.DynamicItem[discord.ui.Button],
                   template=r"guild_accept:(?P<key>[a-z]+):(?P<ign>\w{1,16})"):
    def __init__(self, key: str, ign: str):
        self.key = key
        self.ign = ign
        super().__init__(discord.ui.Button(
            label="Accept", style=discord.ButtonStyle.success, custom_id=f"guild_accept:{key}:{ign}"))

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["key"], match["ign"])

    async def callback(self, interaction: discord.Interaction) -> None:
        config = GUILD_CONFIGS[self.key]
        role_ids = {role.id for role in getattr(interaction.user, "roles", [])}
        if not role_ids & {config.staff_role_id, EXEC_ROLE}:
            await interaction.response.send_message(f"Only {config.short_name} staff can accept requests.", ephemeral=True)
            return

        state = interaction.client.guilds_state[self.key]
        if not state.connected:
            await interaction.response.send_message(f"The {config.short_name} bot is offline right now.", ephemeral=True)
            return

        request = (self.key, self.ign.lower())
        if request in _in_flight:
            await interaction.response.send_message("Already accepting that request.", ephemeral=True)
            return

        _in_flight.add(request)
        try:
            await interaction.response.defer()
            state.bot.chat(f"/guild accept {self.ign}")
            if not await _joined(self.key, self.ign):
                await interaction.followup.send(
                    f"Sent `/guild accept {self.ign}`, but no join was seen. Hypixel requests expire after "
                    "5 minutes, or the guild may be full. They may need to request again.", ephemeral=True)
                return
            embed = interaction.message.embeds[0]
            embed.set_footer(text=f"Accepted by {interaction.user.display_name}")
            await interaction.message.edit(embed=embed, view=None)
            await asyncio.to_thread(log, "actions", "accept button", f"Accepted {self.ign} into {config.short_name}",
                                    guild=self.key, actor=interaction.user.name, target=self.ign, source="discord")
            if state.logs:
                audit = discord.Embed(colour=discord.Colour.dark_green(),
                                      description=f"{interaction.user.mention} accepted `{self.ign}` into {config.short_name}")
                await asyncio.to_thread(state.logs.send, embed=audit)
        finally:
            _in_flight.discard(request)


async def _joined(key: str, ign: str) -> bool:
    """Waits for the "joined the guild!" line to put the name on the roster."""
    for _ in range(_CONFIRM_SECONDS):
        await asyncio.sleep(1)
        if await asyncio.to_thread(manager.get_guild_key_for_ign, ign) == key:
            return True
    return False


async def post_join_request(client, key: str, ign: str, embed: discord.Embed) -> None:
    """Posts a join request with its Accept button to the officer channel, falling back to
    the plain officer webhook if the bot cannot post there."""
    try:
        channel = client.get_channel(OFFICER_CHANNEL_ID) or await client.fetch_channel(OFFICER_CHANNEL_ID)
        view = discord.ui.View(timeout=None)
        view.add_item(AcceptButton(key, ign))
        await channel.send(embed=embed, view=view)
    except discord.DiscordException as e:
        logging.warning(f"Could not post join request with a button: {e}")
        await asyncio.to_thread(client.officer.send, embed=embed)
