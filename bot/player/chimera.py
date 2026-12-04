"""Chimera I book drop-rate math. Pure formula, no Hypixel API call: takes the
magic find the player supplies via `.chim` directly.

After the Oct/Nov 2026 Magic Find rework (0.27.3): Looting is gone (it only
adds magic find now), the base chance is 2.5%, and Magic Find is capped at 500.
A chance under 100% is base * (1 + MF / 100)."""

MAGIC_FIND_CAP = 500
BASE_CHANCE = 2.5


def chim_drop_rate(magic_find: int) -> float:
    """Returns the Chimera I drop chance in percent for the given magic find
    (clamped to the cap)."""
    return BASE_CHANCE * (1 + min(magic_find, MAGIC_FIND_CAP) / 100)
