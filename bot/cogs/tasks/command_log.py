"""Puts every Discord slash command that ran into the panel's Logs page."""
import asyncio

import discord
from discord.ext import commands

from lib.botlog import log


class CommandLog(commands.Cog):
    def __init__(self, client):
        self.client = client

    @commands.Cog.listener()
    async def on_app_command_completion(self, interaction: discord.Interaction, command) -> None:
        options = {name: str(value) for name, value in interaction.namespace}
        name = command.qualified_name
        guild = next((key for key in self.client.guild_configs if name.startswith(f"{key}-")), None)
        text = " ".join([f"/{name}"] + [f"{k}:{v}" for k, v in options.items()])
        await asyncio.to_thread(log, "actions", "command", text, guild=guild, actor=interaction.user.name,
                                target=options.get("ign") or options.get("member"), source="discord")


async def setup(client):
    await client.add_cog(CommandLog(client))
