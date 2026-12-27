"""Posts what changed to the officer channel the first time the bot starts on new code."""
import asyncio
import logging
import re
import subprocess
from pathlib import Path
from typing import Optional

import discord
from discord.ext import commands

from db import manager
from lib.botlog import log

_SETTING = "update_log"  # bot_settings: {"commit": "<last announced commit>"}
_REPO = Path(__file__).resolve().parents[3]
# Commit types that change nothing officers would notice.
_SKIPPED = ("build", "chore", "ci", "docs", "refactor", "style", "test")
_PREFIX = re.compile(r"^(\w+)(\([^)]*\))?!?:\s*")
_MAX_LENGTH = 4000  # an embed description holds 4096


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=_REPO, capture_output=True, text=True, encoding="utf-8", check=True, timeout=30,
    ).stdout.strip()


def format_bullets(subjects: list[str]) -> str:
    """One bullet per commit subject, without the "feat:" style prefix. Empty if nothing is worth posting."""
    lines = []
    for subject in subjects:
        match = _PREFIX.match(subject)
        if match:
            if match.group(1).lower() in _SKIPPED:
                continue
            subject = subject[match.end():]
        if subject:
            lines.append(f"- {discord.utils.escape_markdown(subject[0].upper() + subject[1:])}")

    text = ""
    for index, line in enumerate(lines):
        if len(text) + len(line) > _MAX_LENGTH:
            return f"{text}- and {len(lines) - index} more"
        text += line + "\n"
    return text.strip()


def changes_since(last: Optional[str]) -> tuple[str, list[str]]:
    """(current commit, subjects of the commits since `last`, oldest first). With no usable
    `last` (first run, or history was rewritten) only the current commit is listed."""
    head = _git("rev-parse", "HEAD")
    if last == head:
        return head, []
    args = ["log", "--no-merges", "--reverse", "--format=%s"]
    if last:
        try:
            return head, _git(*args, f"{last}..{head}").splitlines()
        except subprocess.CalledProcessError:
            logging.warning(f"Update log: commit {last} is not in this repository")
    return head, _git(*args, "-1", head).splitlines()


class UpdateLog(commands.Cog):
    def __init__(self, client):
        self.client = client
        self._task = None

    async def cog_load(self):
        self._task = asyncio.create_task(self._announce())

    async def cog_unload(self):
        if self._task:
            self._task.cancel()

    async def _announce(self):
        await self.client.wait_until_ready()
        try:
            saved = manager.get_setting(_SETTING)
            last = saved["value"].get("commit") if saved else None
            head, subjects = await asyncio.to_thread(changes_since, last)
            if head == last:
                return

            bullets = format_bullets(subjects)
            if bullets:
                embed = discord.Embed(title="Bot updated", description=bullets, color=discord.Color.blurple())
                embed.set_footer(text=head[:7])
                await asyncio.to_thread(self.client.officer.send, embed=embed)
                await asyncio.to_thread(log, "system", "update", bullets)
            # Saved only after a successful send, so a failed post is retried on the next start.
            manager.set_setting(_SETTING, {"commit": head}, "bot")
        except Exception:
            logging.exception("Update log: could not post the changes")


async def setup(client):
    await client.add_cog(UpdateLog(client))
