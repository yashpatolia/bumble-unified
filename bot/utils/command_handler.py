import logging
from lib.botlog import log
from lib.avatar import mc_avatar_url
from lib.chat_text import fit_chat
from lib.dupe_notice import note_command
from constants import DUNGEON_CLASS_DISPLAY, DUNGEON_CLASS_LETTERS, DUNGEON_CLASSES, DUNGEON_FLOOR_XP
from lib import condense
from lib.hypixel import fetch_mayor_multiplier
from player import skyblock
from player import PlayerNotFoundError, HypixelAPIError
from player.chimera import chim_drop_rate, MAGIC_FIND_CAP
from config import GUILD_CONFIGS, GuildConfig
from db import manager
from lib.guild_settings import get_rank_requirements


async def bridge_commands(client, message: str, username: str, guild_rank: str,
                           chat_state: str, config: GuildConfig = None):
    """Route a dot-command from Minecraft or Discord to the appropriate handler.
    `?` is accepted as an alternative prefix (`?lvl` runs `.lvl`)."""
    try:
        note_command()
        if message.startswith("?"):
            message = "." + message[1:]
        parts = message.lower().split(" ")
        state = "/oc" if chat_state in ("Officer", "oc") else "/gc"
        webhook = client.officer if chat_state in ("Officer", "oc") else client.bridge

        handler = COMMANDS.get(parts[0])
        if handler is None:
            return

        try:
            if handler is _warpout:  # posts progress (queue place, invite) while it runs
                def notify(text):
                    _send_reply(client, state, webhook, username, text, text, username)
                result = await _warpout(username, parts, client, notify)
            else:
                result = await handler(username, parts, client)
        except PlayerNotFoundError as e:
            target = str(e) or username
            result = (username, f"Couldn't find a Minecraft account named '{target}'", username)
        except HypixelAPIError as e:
            logging.exception(e)
            result = (username, "Hypixel API error, try that again in a moment", username)
        except Exception as e:
            logging.exception(e)
            result = (username, "Something went wrong running that command", username)

        if result is None:
            return
        if len(result) == 4:
            name, mc_response, discord_response, raw_username = result
        else:
            name, mc_response, raw_username = result
            discord_response = mc_response

        _send_reply(client, state, webhook, name, mc_response, discord_response, raw_username)
    except Exception as e:
        logging.exception(e)


def _send_reply(client, chat_prefix: str, webhook, name: str, mc_response: str,
                discord_response: str, raw_username: str) -> None:
    """Posts a command's reply to every guild's in-game chat and the Discord webhook."""
    try:
        for state_obj in client.guilds_state.values():
            if state_obj.bot:
                state_obj.bot.chat(fit_chat(f"{chat_prefix} {name}: {mc_response}"))
        webhook.send(discord_response, username=name, avatar_url=mc_avatar_url(raw_username))
        log("chat", "command reply", mc_response, actor=name, target=raw_username)
    except Exception as e:
        logging.exception(e)


async def _help(username: str, parts: list, client):
    # In game, names go without their dots and separators: a long dotted list doesn't show up.
    if len(parts) > 1 and parts[1]:
        handler = COMMANDS.get("." + parts[1].lstrip(".?"))
        usage = _USAGE.get(handler, "No such command, try .help")
        return username, usage, username
    names = " ".join(name for name in _LISTED)
    return username, f"{names} (help <name> for usage)", username


async def _rank(username: str, parts: list, client):
    username = parts[1] if len(parts) > 1 else username
    key = manager.get_guild_key_for_ign(username)
    if key is None:
        return username, "Not in BK or BU", username
    config = GUILD_CONFIGS[key]
    player = skyblock.Player(username=username)
    level, _ = player.level.highest
    ranks = get_rank_requirements(config)
    labels = {bot_rank: hypixel_rank for hypixel_rank, bot_rank in config.discord_rank_map.items()}
    row = manager.get_member_row(key, username)
    current = (row[1] if row else None) or "Unknown"
    upcoming = next(((r, req) for r, req in ranks.items() if req >= level), None)
    if upcoming is None:
        progress = "Top rank reached"
    else:
        r, req = upcoming
        progress = f"Next: {labels.get(r, r)} above {req} ({max(req - level, 0):.2f} to go)"
    return f"{player.username}{player.gamemode}", f"{config.short_name} {current}, level {level:.2f} - {progress}", username


async def _skyblock_level(username: str, parts: list, client):
    username = parts[1] if len(parts) > 1 else username
    player = skyblock.Player(username=username)
    return f"{player.username}{player.gamemode}", f"Skyblock Level - {player.level.current:.2f}", username


async def _highest_level(username: str, parts: list, client):
    username = parts[1] if len(parts) > 1 else username
    player = skyblock.Player(username=username)
    level, gamemode = player.level.highest
    return f"{player.username}{gamemode}", f"Highest Skyblock Level - {level:.2f}", username


async def _networth(username: str, parts: list, client):
    username = parts[1] if len(parts) > 1 else username
    player = skyblock.Player(username=username)
    nw = player.networth(client.skyhelper)
    return (
        f"{player.username}{player.gamemode}",
        f"Networth - {condense(nw.cosmetic_networth)} | Non-Cosmetic - {condense(nw.non_cosmetic_networth)}",
        username,
    )


async def _sacks(username: str, parts: list, client):
    username = parts[1] if len(parts) > 1 else username
    player = skyblock.Player(username=username)
    return f"{player.username}{player.gamemode}", f"Sacks - {condense(player.sack_value(client.skyhelper))}", username


async def _slayers(username: str, parts: list, client):
    username = parts[1] if len(parts) > 1 else username
    player = skyblock.Player(username=username)
    return f"{player.username}{player.gamemode}", f"Slayer Levels - {player.slayers.levels}", username


async def _slayer_xp(username: str, parts: list, client):
    if len(parts) < 2:
        return username, "Usage: .slayerxp <type> [username]", username
    slayer_alias = parts[1]
    username = parts[2] if len(parts) > 2 else username
    player = skyblock.Player(username=username)
    result = player.slayers.xp_for(slayer_alias)
    if result is None:
        return f"{username}", f"Unknown slayer '{slayer_alias}'", username
    display_name, xp = result
    return f"{player.username}{player.gamemode}", f"{display_name} XP - {xp:,}", username


async def _catacombs(username: str, parts: list, client):
    username = parts[1] if len(parts) > 1 else username
    player = skyblock.Player(username=username)
    cata = player.catacombs
    return (
        f"{player.username}{player.gamemode}",
        f"Cata Level - {cata.level} | Secrets - {cata.secrets:,} | S/R - {cata.spr}",
        username,
    )


_RTC_USAGE = "Usage: .rtc [username] [level 1-50] [floor], e.g. .rtc steve 40 m6"


async def _runs_to_cata_level(username: str, parts: list, client):
    args = [a for a in parts[1:] if a]
    floor = "m7"
    level = 50
    for arg in args:
        if arg in DUNGEON_FLOOR_XP:
            floor = arg
        elif arg.isdigit() and 1 <= int(arg) <= 50:
            level = int(arg)
        elif arg.isdigit():
            return username, _RTC_USAGE, username
        else:
            username = arg

    player = skyblock.Player(username=username)
    mayor_multiplier = await fetch_mayor_multiplier()
    total = player.catacombs.runs_to_level(
        DUNGEON_FLOOR_XP[floor], target_level=level,
        mayor_multiplier=mayor_multiplier, boost=player.class_average.shared_boost,
    )

    name = f"{player.username}{player.gamemode}"
    if total == 0:
        return name, f"Already Cata {level}", username

    floor_name = floor.title() if floor == "entrance" else floor.upper()
    return name, f"{total:,} {floor_name} runs to Cata {level}", username


_RTCA_USAGE = "Usage: .rtca [username] [floor f1-f7/m1-m7], e.g. .rtca steve m6"


async def _runs_to_class_average(username: str, parts: list, client):
    args = [a for a in parts[1:] if a]
    # A leading argument that is a floor belongs to the sender, so .rtca m6 still means "me".
    if args and args[0] not in DUNGEON_FLOOR_XP:
        username = args.pop(0)

    floor = "m7"
    for arg in args:
        if arg not in DUNGEON_FLOOR_XP:
            return username, _RTCA_USAGE, username
        floor = arg

    player = skyblock.Player(username=username)
    mayor_multiplier = await fetch_mayor_multiplier()
    total, per_class = player.class_average.runs_to_target(
        DUNGEON_FLOOR_XP[floor], mayor_multiplier=mayor_multiplier
    )

    name = f"{player.username}{player.gamemode}"
    if total == 0:
        return name, "Already CA50", username

    floor_name = floor.title() if floor == "entrance" else floor.upper()
    # Classes needing no dedicated runs reach 50 on passive XP alone - listing them as 0 is noise.
    breakdown = " | ".join(
        f"{DUNGEON_CLASS_DISPLAY[c]} {per_class[c]:,}" for c in DUNGEON_CLASSES if per_class[c]
    )
    return name, f"{total:,} {floor_name} runs to CA50 | {breakdown}", username


_RTCAF_USAGE = ("Usage: .rtcaf [username] <letters> [floor] - skip 1-4 classes, "
                "a=archer b=berserk h=healer m=mage t=tank, e.g. .rtcaf a h m6")


async def _runs_to_class_average_skip(username: str, parts: list, client):
    args = [a for a in parts[1:] if a]
    floor = "m7"
    skip_letters = []
    for arg in args:
        if arg in DUNGEON_FLOOR_XP:
            floor = arg
        elif arg in DUNGEON_CLASS_LETTERS:
            skip_letters.append(arg)
        else:
            username = arg

    skip_letters = set(skip_letters)
    if not 1 <= len(skip_letters) <= 4:
        return username, _RTCAF_USAGE, username

    skip_classes = {DUNGEON_CLASS_LETTERS[letter] for letter in skip_letters}
    active_classes = tuple(c for c in DUNGEON_CLASSES if c not in skip_classes)

    player = skyblock.Player(username=username)
    mayor_multiplier = await fetch_mayor_multiplier()
    class_average = player.class_average
    total, _ = class_average.runs_to_target(
        DUNGEON_FLOOR_XP[floor], mayor_multiplier=mayor_multiplier, playable=active_classes
    )

    name = f"{player.username}{player.gamemode}"
    if total == 0:
        return name, "Already CA50", username

    # The minimum dedicated plays each active class needs - once met, further runs can go to
    # any active class (passive share depends only on total runs, not who else was played).
    needed = class_average.minimum_runs_needed(
        DUNGEON_FLOOR_XP[floor], total, mayor_multiplier=mayor_multiplier, playable=active_classes
    )
    slack = total - sum(needed.values())

    floor_name = floor.title() if floor == "entrance" else floor.upper()
    skipped = "+".join(DUNGEON_CLASS_DISPLAY[c] for c in DUNGEON_CLASSES if c in skip_classes)
    dedicated = " | ".join(
        f"{DUNGEON_CLASS_DISPLAY[c]} {needed[c]:,}" for c in active_classes if needed[c]
    )
    any_active = "/".join(DUNGEON_CLASS_DISPLAY[c] for c in active_classes)
    any_phrase = f"play {any_active}" if len(active_classes) == 1 else f"any of {any_active}"
    if dedicated and slack > 0:
        breakdown = f"{dedicated} | then {slack:,} runs, any class"
    elif dedicated:
        breakdown = dedicated
    else:
        breakdown = f"{any_phrase} the whole way"

    return name, f"{total:,} {floor_name} runs to CA50 (skip {skipped}) | {breakdown}", username


async def _catacombs_pb(username: str, parts: list, client):
    if len(parts) < 2 or len(parts[1]) != 2 or parts[1][0] not in ("f", "m"):
        return username, "Usage: .pb (f/m)(1-7) [username], e.g. .pb f7", username
    username = parts[2] if len(parts) > 2 else username
    floor_type, floor = parts[1][0], parts[1][1]
    player = skyblock.Player(username=username)
    s_plus, s, comp, cata_type = player.catacombs.pb(floor_type, floor)
    return f"{player.username}", f"[{cata_type} {floor}] S+ {s_plus} | S {s} | Best {comp}", username


async def _kuudra(username: str, parts: list, client):
    username = parts[1] if len(parts) > 1 else username
    player = skyblock.Player(username=username)
    return f"{player.username}{player.gamemode}", f"Total Infernal Runs - {player.infernal_kuudra_runs:,}", username


async def _magical_power(username: str, parts: list, client):
    username = parts[1] if len(parts) > 1 else username
    player = skyblock.Player(username=username)
    mp = player.magical_power
    return f"{player.username}{player.gamemode}", f"Total MP - {mp.total} | Highest MP - {mp.highest}", username


async def _bank(username: str, parts: list, client):
    username = parts[1] if len(parts) > 1 else username
    player = skyblock.Player(username=username)
    return (
        f"{player.username}{player.gamemode}",
        f"Bank - {condense(player.bank)} | Personal - {condense(player.personal_bank)} | Purse - {condense(player.purse)}",
        username,
    )


async def _chim(username: str, parts: list, client):
    if len(parts) != 2 or not parts[1].isdigit():
        return username, "Usage: .chim <magic find>", username
    magic_find = min(int(parts[1]), MAGIC_FIND_CAP)
    return username, f"Chim Drop Rate: {magic_find}✯ [{chim_drop_rate(magic_find):.2f}%]", username


async def _petscore(username: str, parts: list, client):
    username = parts[1] if len(parts) > 1 else username
    player = skyblock.Player(username=username)
    return f"{player.username}{player.gamemode}", f"Pet Score - {player.pet_score}", username


async def _garden(username: str, parts: list, client):
    username = parts[1] if len(parts) > 1 else username
    player = skyblock.Player(username=username)
    return (
        f"{player.username}{player.gamemode}",
        f"Pests Killed - {player.pests_killed:,} | Unique Visitors Served - {player.unique_visitors_served():,}",
        username,
    )


async def _warpout(username: str, parts: list, client, notify):
    from utils.warpout import warpout
    ign = parts[1] if len(parts) > 1 else username
    return username, await warpout(client, ign, notify), username


COMMANDS = {
    ".help": _help, ".commands": _help,
    ".rank": _rank,
    ".lvl": _skyblock_level, ".level": _skyblock_level, ".sblvl": _skyblock_level,
    ".hlvl": _highest_level, ".hlevel": _highest_level,
    ".nw": _networth, ".networth": _networth,
    ".sacks": _sacks, ".sax": _sacks,
    ".slayer": _slayers, ".slayers": _slayers,
    ".slayerxp": _slayer_xp, ".sxp": _slayer_xp,
    ".cata": _catacombs, ".catacombs": _catacombs,
    ".rtc": _runs_to_cata_level,
    ".rtca": _runs_to_class_average,
    ".rtcaf": _runs_to_class_average_skip,
    ".pb": _catacombs_pb, ".pbs": _catacombs_pb,
    ".kuudra": _kuudra,
    ".mp": _magical_power, ".magicalpower": _magical_power,
    ".bank": _bank,
    ".chim": _chim,
    ".petscore": _petscore, ".pets": _petscore, ".ps": _petscore,
    ".ga": _garden,
    ".warpout": _warpout,
}

_LISTED = ("rank", "lvl", "hlvl", "nw", "sacks", "cata", "rtc", "rtca", "rtcaf", "slayer",
           "sxp", "pb", "kuudra", "mp", "bank", "chim", "ps", "ga", "warpout")

# One line each, shown by ".help <name>". <> is required, [] is optional.
_USAGE = {
    _help: "help [name] - list commands, or show one's usage",
    _rank: "rank [ign] - guild rank and levels to the next one",
    _skyblock_level: "lvl [ign] - Skyblock level",
    _highest_level: "hlvl [ign] - highest level on any profile",
    _networth: "nw [ign] - networth",
    _sacks: "sacks [ign] - value of sacks",
    _slayers: "slayer [ign] - slayer levels",
    _slayer_xp: "sxp <type> [ign] - XP for one slayer",
    _catacombs: "cata [ign] - Catacombs level, secrets, S/R",
    _runs_to_cata_level: "rtc [ign] [level] [floor] - runs to a Cata level (default 50, m7)",
    _runs_to_class_average: "rtca [ign] [floor] - runs to class average 50 (default m7)",
    _runs_to_class_average_skip: "rtcaf [ign] <a b h m t> [floor] - rtca, skipping those classes",
    _catacombs_pb: "pb <f1-f7/m1-m7> [ign] - best run times",
    _kuudra: "kuudra [ign] - Infernal Kuudra runs",
    _magical_power: "mp [ign] - magical power",
    _bank: "bank [ign] - bank and purse",
    _chim: "chim <magic find> - Chimera drop chance",
    _petscore: "ps [ign] - pet score",
    _garden: "ga [ign] - garden pests and visitors",
    _warpout: "warpout [ign] - party warp a player out to the bot",
}
