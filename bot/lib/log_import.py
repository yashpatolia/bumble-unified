"""Reads one old message from the unified bridge channel back into log entries. The formats are
the ones bridge.py, message_handler.py, connections.py, presence.py and roll_dye.py post."""
import re

_CHAT_NAME = re.compile(r"^\[(BK|BU)\] (\S+)$")
_TAG = re.compile(r"^\[(BK|BU)\] ")
_NAME = r"(?:\[[\w+]+\]\s+)?(\w{1,16})"
_MEMBER = (
    (re.compile(_NAME + r" joined the guild!", re.I), "joined"),
    (re.compile(_NAME + r" left the guild!", re.I), "left"),
    (re.compile(_NAME + r" was kicked from the guild", re.I), "kicked"),
    (re.compile(_NAME + r" was promoted from ", re.I), "promoted"),
    (re.compile(_NAME + r" was demoted from ", re.I), "demoted"),
)
_BRIDGE = re.compile(r"^\*\*(BK|BU) Bridge (Connected|Disconnected|stopped)")
_NAMES_ONLY = re.compile(r"^\w{1,16}(?:, \w{1,16})*$")
_JOINED_COLOUR, _LEFT_COLOUR, _MIXED_COLOUR = 0x2ECC71, 0xE74C3C, 0x979C9F


def _entry(category, kind, message, guild=None, actor=None, target=None, source="game") -> dict:
    return {"category": category, "kind": kind, "message": message[:2000], "guild_key": guild,
            "actor": actor, "target": target, "source": source}


def _presence(text: str, colour) -> list:
    """"a, b" in green or red, or "🟢 a · 🔴 b" when both happened; older posts said "a joined."."""
    old = re.match(r"^(\w{1,16}) (joined|left)\.$", text)
    if old:
        return [_entry("online", old[2], f"{old[1]} {old[2]}", actor=old[1])]
    if colour not in (_JOINED_COLOUR, _LEFT_COLOUR, _MIXED_COLOUR):
        return []
    entries = []
    for part in text.split(" \N{MIDDLE DOT} "):
        kind = "joined" if colour == _JOINED_COLOUR else "left" if colour == _LEFT_COLOUR else None
        if part.startswith("\N{LARGE GREEN CIRCLE} "):
            kind, part = "joined", part[2:]
        elif part.startswith("\N{LARGE RED CIRCLE} "):
            kind, part = "left", part[2:]
        part = part.replace("\\", "")  # markdown escapes around underscores
        if kind is None or not _NAMES_ONLY.match(part):
            return []
        entries += [_entry("online", kind, f"{n} {kind}", actor=n) for n in part.split(", ")]
    return entries


def parse_message(webhook: bool, bot: bool, author: str, content: str, embeds: list) -> list:
    """`embeds` is [{"title", "description", "colour"}]. Anything unrecognised gives []."""
    if content:
        chat = _CHAT_NAME.match(author) if webhook else None
        if chat:
            return [_entry("chat", "guild", content, chat[1].lower(), actor=chat[2])]
        if webhook:  # a dot-command reply, posted under the player's name
            return [_entry("chat", "command reply", content, actor=author, source="bot")]
        if not bot:
            return [_entry("chat", "guild", content, actor=author, source="discord")]
        return []

    entries = []
    for embed in embeds:
        text, title = (embed.get("description") or "").strip(), embed.get("title")
        if not text:
            continue
        if title:
            if text.startswith("Unlocked **"):
                entries.append(_entry("dyes", "drop", f"{title} {text[0].lower()}{text[1:]}".replace("**", ""), target=title))
            continue
        bridge = _BRIDGE.match(text)
        if bridge:
            kind = bridge[2].lower()
            entries.append(_entry("system", kind, text.replace("**", "").replace("`", ""), bridge[1].lower(), source="bot"))
            continue
        tag = _TAG.match(text)
        guild = tag[1].lower() if tag else None
        line = text[tag.end():] if tag else text
        member = next(((m, kind) for pattern, kind in _MEMBER if (m := pattern.match(line))), None)
        if member:
            entries.append(_entry("members", member[1], line, guild, target=member[0][1]))
        elif re.search(r" has (un)?muted ", line) and ":" not in line:
            kind = "unmuted" if " has unmuted " in line else "muted"
            entries.append(_entry("moderation", kind, line, guild))
        else:
            entries += _presence(text, embed.get("colour"))
    return entries
