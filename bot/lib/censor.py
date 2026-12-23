import re
from functools import lru_cache

# The chat filter: words masked in chat shown on the web panel, and messages containing one are
# not relayed in game to the other guild or sent from Discord to Minecraft. Whole words only (so "class" or
# "Scunthorpe" are untouched), tolerant of simple obfuscation: leetspeak
# (f@ck, sh1t), stretched letters (fuuuck) and common suffixes (fucking, bitches).
# Add more from the panel's Config page (lib/shared_settings.py, "censor").
_BASE_WORDS = [
    "fuck", "shit", "bitch", "asshole", "bastard", "cunt", "dick", "cock", "piss",
    "slut", "whore", "wanker", "twat", "prick",
    "nigger", "nigga", "faggot", "fag", "retard", "tranny", "dyke", "chink", "spic", "kike", "coon",
]

_LEET = {"a": "a@4", "e": "e3", "i": "i1!", "o": "o0", "s": "s$5", "t": "t7", "l": "l1"}
_SUFFIX = r"(?:s|es|ed|ing|in|er|ers|y)?"


def _char_class(ch: str) -> str:
    return "[" + "".join(re.escape(c) for c in _LEET.get(ch, ch)) + "]+"


@lru_cache(maxsize=4)
def _build_pattern(words: frozenset) -> re.Pattern:
    ordered = sorted(words, key=len, reverse=True)
    alternatives = ["".join(_char_class(c) for c in w) for w in ordered]
    return re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(alternatives) + r")" + _SUFFIX + r"(?![A-Za-z0-9])", re.IGNORECASE)


def is_automute(text: str) -> bool:
    """True if the text contains a word from the auto mute list (lib/automute.py)."""
    from lib.shared_settings import get_automute_words  # lazy, as in censor()
    words = frozenset(get_automute_words())
    return bool(words) and _build_pattern(words).search(text) is not None


def is_filtered(text: str) -> bool:
    """True if the text contains a blocked word."""
    return censor(text) != text


def censor(text: str) -> str:
    """Replace each blocked word (auto mute words included) with asterisks of the same length."""
    from lib.shared_settings import get_automute_words, get_censor_words  # lazy: lib is imported before the DB is needed
    words = frozenset(_BASE_WORDS).union(get_censor_words(), get_automute_words())
    return _build_pattern(words).sub(lambda m: "*" * len(m.group(0)), text)
