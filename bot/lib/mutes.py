"""Gives a muted guild member the Discord "Muted" role for as long as their guild mute lasts.

Mutes are stored in `guild_mutes` with their real expiry, so a restart forgets nothing. They come
from the guild chat mute/unmute lines, and from the Hypixel guild API (`mutedTill`) on every
connect, which covers mutes made while the bot was offline. `sync_mute_roles` compares the table
with Discord; it runs on every mute line and every 30s (cogs/tasks/mute_sync.py), so an expiry,
a later /link or a changed role setting is picked up."""
import asyncio
import datetime
import logging
import re

import discord

from db import manager
from lib.shared_settings import get_muted_role

_UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}
_RANK = r"(?:\[[^\]]+\]\s*)?"

# Anchored to the whole line, so a private or public message quoting a mute cannot grant the role.
# "has muted the guild chat for ..." (guild-wide) does not match.
_MUTE_RE = re.compile(
    rf"^{_RANK}\w+(?:\s*\[[^\]]+\])?\s+has muted\s+{_RANK}(\w+)(?:\s*\[[^\]]+\])?\s+for\s+((?:\d+\s*[smhd]\s*)+)[.!]?$",
    re.IGNORECASE,
)
_UNMUTE_RE = re.compile(
    rf"^{_RANK}\w+(?:\s*\[[^\]]+\])?\s+has unmuted\s+{_RANK}(\w+)(?:\s*\[[^\]]+\])?\s*[.!]?$",
    re.IGNORECASE,
)
# A mute only just seen in chat may not be in the (cached) Hypixel API yet.
_API_LAG = datetime.timedelta(minutes=5)

_lock = asyncio.Lock()


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def parse_mute(message: str):
    """(ign, timedelta) for an "X has muted Y for 1d" line, else None."""
    m = _MUTE_RE.match(message.strip())
    if not m:
        return None
    seconds = sum(int(n) * _UNITS[u.lower()] for n, u in re.findall(r"(\d+)\s*([smhdSMHD])", m.group(2)))
    return m.group(1), datetime.timedelta(seconds=seconds)


def parse_unmute(message: str):
    """The ign from an "X has unmuted Y" line, else None."""
    m = _UNMUTE_RE.match(message.strip())
    return m.group(1) if m else None


def record_mute(guild_key: str, ign: str, duration: datetime.timedelta) -> None:
    manager.record_mute(guild_key, ign, manager.get_member_uuid(guild_key, ign), _now() + duration)


def record_unmute(guild_key: str, ign: str) -> None:
    manager.end_mute(guild_key, ign, manager.get_member_uuid(guild_key, ign))


def sync_from_api(guild_key: str, members: list) -> None:
    """`members` is [(ign, uuid, mutedTill_ms or None)] from the Hypixel guild API."""
    now = _now()
    stored = {(row[2] or "").replace("-", ""): row for row in manager.get_mutes() if row[0] == guild_key}
    for ign, uuid, muted_till in members:
        row = stored.get(uuid.replace("-", ""))
        until = datetime.datetime.fromtimestamp(muted_till / 1000, datetime.timezone.utc) if muted_till else None
        if until and until > now:
            manager.record_mute(guild_key, row[1] if row else ign, uuid, until)
        elif row and row[3] > now and now - row[6] > _API_LAG:
            manager.end_mute(guild_key, row[1], uuid)  # unmuted while the bot was not looking


def _discord_id_for(guild_key: str, ign: str, uuid):
    uuid = uuid or manager.get_member_uuid(guild_key, ign)
    if not uuid:
        found = manager.get_user_by_ign(ign)
        uuid = found[2] if found else None
    user = manager.get_user_by_uuid(uuid) if uuid else None
    return int(user[1]) if user and user[1] else None


async def _set_role(client, discord_id: int, role_id: int, muted: bool) -> bool:
    """Adds or removes the role. False means it should be retried later."""
    ok = True
    for server in client.guilds:
        role = server.get_role(role_id)
        if role is None:
            continue
        try:
            member = server.get_member(discord_id) or await server.fetch_member(discord_id)
            if (role in member.roles) == muted:
                continue
            if muted:
                await member.add_roles(role, reason="Guild mute")
            else:
                await member.remove_roles(role, reason="Guild mute ended")
        except discord.NotFound:
            continue  # not in this server
        except discord.Forbidden:
            logging.warning(f"[mute] Cannot change the muted role in {server.name} "
                            f"(the bot needs Manage Roles and a role above it)")
            ok = False
        except discord.HTTPException as e:
            logging.warning(f"[mute] Could not change the muted role: {e}")
            ok = False
    return ok


async def sync_mute_roles(client) -> None:
    async with _lock:
        rows = await asyncio.to_thread(manager.get_mutes)
        if not rows:
            return
        role_id = await asyncio.to_thread(get_muted_role)
        now = _now()
        targets = {}
        for guild_key, ign, uuid, expires_at, *_ in rows:
            if expires_at > now and role_id:
                discord_id = await asyncio.to_thread(_discord_id_for, guild_key, ign, uuid)
                if discord_id:
                    targets[(guild_key, ign)] = (discord_id, role_id)
        wanted = set(targets.values())  # someone muted in both guilds keeps the role until both end

        for guild_key, ign, _uuid, expires_at, old_id, old_role, _updated in rows:
            target = targets.get((guild_key, ign))
            applied = (old_id, old_role) if old_id and old_role else None
            if applied and applied != target and applied not in wanted:
                if not await _set_role(client, *applied, muted=False):
                    continue
            if target:
                # Recorded before adding, so a crash in between can't leave an untracked role.
                if target != applied:
                    await asyncio.to_thread(manager.set_mute_applied, guild_key, ign, *target)
                await _set_role(client, *target, muted=True)
            else:
                if applied:
                    await asyncio.to_thread(manager.set_mute_applied, guild_key, ign, None, None)
                if expires_at <= now:
                    await asyncio.to_thread(manager.delete_ended_mute, guild_key, ign)
