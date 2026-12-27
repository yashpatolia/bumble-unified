import re

_RANK_HEADER = re.compile(r"^-+\s+(.+?)\s+-+$")
# Every name in /guild list and /guild online is followed by a status dot. Anything else that
# lands in the buffer while we wait (lobby joins such as "X slid into the lobby!") has none.
_MEMBER = re.compile(r"(?<![A-Za-z0-9_])([A-Za-z0-9_]{3,16})(?:\s+\[[\w+]+\])?\s*[●•]")


def parse_guild_list(lines: list) -> list:
    """Parse /guild list output into [{"ign": str, "rank": str}, ...]."""
    members = []
    current_rank = ""
    for line in lines:
        line = line.strip()
        if not line or ":" in line:
            continue
        m = _RANK_HEADER.match(line)
        if m:
            current_rank = m.group(1).strip()
            continue
        members += [{"ign": ign, "rank": current_rank} for ign in _MEMBER.findall(line)]
    return members


def parse_online_igns(lines: list) -> set:
    """Parse /guild online output into a set of online IGNs."""
    return {ign for line in lines if ":" not in line for ign in _MEMBER.findall(line)}
