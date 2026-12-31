import asyncio
import logging
import re
from datetime import datetime
import discord
import emoji
from asyncio import run_coroutine_threadsafe
from discord.ext import commands
from javascript import On
from config import PANEL_ADMIN_DISCORD_ID, GuildConfig
from db import manager
from lib import relay_to_other_guilds
from lib.automute import auto_mute
from lib.botlog import log
from lib.censor import is_automute, is_filtered
from lib.avatar import mc_avatar_url
from lib.chat_text import one_line
from lib.filter_log import record_filtered
from lib.mentions import allowed_mentions_for, resolve_mentions
from lib.offload import offload
from lib.owner import is_owner_ign
from lib.presence import presence
from utils.command_handler import bridge_commands
from utils.roll_dye import roll_dye


class GuildBridge(commands.Cog):
    """
    Handles message bridging for one Minecraft guild.

    Minecraft → Discord: forwards guild/officer chat to the shared bridge webhook.
    Discord → Minecraft: only active when config.bridge_channel_id is set (i.e. BK).
                         Messages from that Discord channel are sent to ALL guild bots.
    """

    def __init__(self, client, config: GuildConfig):
        self.__cog_name__ = f"{config.key}_bridge"
        super().__init__()
        self.client = client
        self.config = config
        self._loop = asyncio.get_event_loop()
        state = self.client.guilds_state[config.key]

        def process_minecraft_message(username, message):
            # Runs on this guild's offload lane, not the Mineflayer callback thread: it
            # does blocking webhook, DB and Hypixel work (see lib/offload.py).
            try:
                # Online/offline join-leave system messages (no colon, not bot itself)
                if (
                    message.split(" ")[-1] in ("joined.", "left.")
                    and ":" not in message.lower()
                    and config.mc_username.lower() not in message.lower()
                ):
                    player, action = message.rsplit(" ", 1)
                    presence.add(self.client.bridge, config.key, player, action == "joined.")
                    log("online", action.rstrip("."), message.rstrip("."), guild=config.key, actor=player, source="game")
                    return

                logging.debug(f"[MC/{config.short_name}] {username}: {message}")
                chat_type = username  # "Guild" or "Officer"

                match = re.search(
                    r"^(?:\[(?P<rank>.+?)\])?\s?(?P<player>.+?)\s?(?:\[(?P<guild_rank>.+?)\])?: (?P<message>.*)$",
                    message,
                )
                if not match:
                    return

                msg_text = re.sub("@", "", match.group("message")).strip()
                sender = match.group("player")
                guild_rank = match.group("guild_rank")

                all_bot_usernames = {cfg.mc_username for cfg in self.client.guild_configs.values()}
                if sender in all_bot_usernames:
                    return

                log("chat", chat_type.lower(), match.group("message").strip(), guild=config.key, actor=sender, source="game")

                webhook = self.client.officer if chat_type == "Officer" else self.client.bridge
                discord_text, ping_ids = resolve_mentions(self.client, match.group("message").strip())
                webhook.send(
                    discord_text,
                    username=f"[{config.short_name}] {sender}",
                    avatar_url=mc_avatar_url(sender),
                    allowed_mentions=allowed_mentions_for(ping_ids),
                )
                self.client.message_logs.send(
                    f"{sender} | {msg_text}",
                    username=sender,
                    avatar_url=mc_avatar_url(sender),
                    allowed_mentions=allowed_mentions_for([]),
                )

                if chat_type == "Guild":
                    state.recent_chat.appendleft({
                        "time": datetime.utcnow().strftime("%H:%M"),
                        "player": sender,
                        "message": msg_text,
                    })

                try:
                    manager.increment_message_count(config.key, sender)
                except Exception:
                    pass

                roll_dye(sender, self.client)

                # Relay to all other guild bots, unless the chat filter blocks it (Discord already has
                # it). Checked before "@" is stripped, so look-alikes such as a@s are still seen.
                raw_message = match.group("message")
                exempt = is_owner_ign(sender)
                filtered = not exempt and is_filtered(raw_message)
                if not filtered:
                    relay_state = "/oc" if chat_type == "Officer" else "/gc"
                    relay_to_other_guilds(self.client, config, f"{relay_state} [{config.short_name}] {sender}: {msg_text}")

                # Officer chat is exempt: staff quote offending words there when reporting them.
                automuted = not exempt and chat_type == "Guild" and is_automute(raw_message)
                if automuted:
                    run_coroutine_threadsafe(auto_mute(self.client, config.key, sender, raw_message), self._loop)
                elif filtered:  # auto_mute() logs the ones it handles
                    record_filtered(config.key, sender, "game", chat_type.lower(), raw_message)

                if msg_text.startswith((".", "?")) and not automuted:
                    run_coroutine_threadsafe(
                        bridge_commands(self.client, msg_text, sender, guild_rank, chat_type, config=config),
                        self._loop,
                    )
            except Exception as e:
                logging.exception(e)

        @On(state.bot, "chat")
        def handle_minecraft_message(this, username, message, *args):
            if username not in ("Guild", "Officer"):
                return
            offload(f"chat-{config.key}", process_minecraft_message, username, message)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        # Only the guild with a configured bridge_channel_id handles Discord → Minecraft
        if self.config.bridge_channel_id is None:
            return
        if (
            not (message.content or message.attachments)
            or message.author.bot
            or message.channel.id not in (self.config.bridge_channel_id, self.config.officer_channel_id)
        ):
            return

        logging.debug(f"[Discord/{message.channel.name}] {message.author.display_name}: {message.content}")

        chat_state = "oc" if message.channel.id == self.config.officer_channel_id else "gc"
        webhook = self.client.officer if chat_state == "oc" else self.client.bridge

        content = emoji.demojize(message.clean_content)
        content = re.sub(r"<[^:]*(:[^:]+:)\d+>", r"\1", content)
        # ||spoilered|| text stays in Discord and is never sent to Minecraft.
        content = one_line(re.sub(r"\|\|.*?\|\|", "", content, flags=re.DOTALL))
        if not content and not message.attachments:
            return
        command_check = content

        # Resolve IGN for author and (if reply) the replied-to user
        resolved_ign = manager.get_ign(message.author.id)
        ign = resolved_ign or message.author.display_name
        if message.type == discord.MessageType.reply:
            reply_msg = await message.channel.fetch_message(message.reference.message_id)
            reply_ign = manager.get_ign(reply_msg.author.id) or reply_msg.author.display_name
            content = f"{ign} ➜ {reply_ign}: {content}"
        else:
            content = f"{ign}: {content}"

        if message.attachments:
            content += f" [{len(message.attachments)} img(s)]"
        content = one_line(content)  # names are user-controlled too

        if len(content) > 250:
            embed = discord.Embed(description="Message too long to send!", colour=discord.Color.dark_red())
            webhook.send(embed=embed)
            return

        log("chat", "officer" if chat_state == "oc" else "guild", command_check or "(attachment)",
            actor=ign, source="discord")

        # Send to all guild bots, unless the chat filter blocks it (it stays in Discord)
        exempt = message.author.id == PANEL_ADMIN_DISCORD_ID
        filtered = not exempt and is_filtered(command_check)
        if not filtered:
            for state in self.client.guilds_state.values():
                if state.bot:
                    state.bot.chat(f"/{chat_state} {content}")

        automuted = not exempt and chat_state == "gc" and is_automute(command_check)
        if automuted:
            guild_key = manager.get_guild_key_for_ign(resolved_ign) if resolved_ign else None
            asyncio.create_task(auto_mute(self.client, guild_key, ign, command_check, source="discord"))
        elif filtered:
            record_filtered(None, ign, "discord", "officer" if chat_state == "oc" else "guild", command_check)

        if resolved_ign:
            try:
                guild_key = manager.get_guild_key_for_ign(resolved_ign) or self.config.key
                manager.increment_message_count(guild_key, resolved_ign)
            except Exception:
                pass

            asyncio.create_task(asyncio.to_thread(roll_dye, resolved_ign, self.client))

        if command_check.startswith((".", "?")) and not automuted:
            run_coroutine_threadsafe(
                # `ign` is the linked Minecraft name when there is one, so a bare `.lvl` from
                # Discord targets the author's account, not their display name.
                bridge_commands(self.client, command_check, ign, "None", chat_state, config=self.config),
                self._loop,
            )


async def setup(client):
    for config in client.guild_configs.values():
        await client.add_cog(GuildBridge(client, config))
