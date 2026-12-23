import re
from functools import lru_cache

# The chat filter: words masked in chat shown on the web panel, and messages containing one are
# not relayed in game to the other guild or sent from Discord to Minecraft. Both kinds of word
# tolerate simple obfuscation: leetspeak (f@ck, sh1t) and stretched letters (fuuuck).
# - Built-in words (below) match whole words with common suffixes (fucking, bitches), so "class"
#   or "Scunthorpe" are untouched.
# - Words added on the panel (lib/shared_settings.py, "censor" and "automute") also match inside a
#   longer word (diddyw, xxdiddy). Those of 3 letters or fewer only match at the start of a word,
#   so "kys" does not catch "skys".
_BASE_WORDS = [
    "fuck", "shit", "bitch", "asshole", "bastard", "cunt", "dick", "cock", "piss",
    "slut", "whore", "wanker", "twat", "prick",
    "nigger", "nigga", "faggot", "fag", "retard", "tranny", "dyke", "chink", "spic", "kike", "coon",
]

_LEET = {"a": "a@4", "e": "e3", "i": "i1!", "o": "o0", "s": "s$5", "t": "t7", "l": "l1"}
_SUFFIX = r"(?:s|es|ed|ing|in|er|ers|y)?"


def _char_class(ch: str) -> str:
    return "[" + "".join(re.escape(c) for c in _LEET.get(ch, ch)) + "]+"


_ALNUM = "[A-Za-z0-9]"
_SHORT = 3  # added words up to this long only match at the start of a word


@lru_cache(maxsize=4)
def _build_pattern(added: frozenset, base: frozenset = frozenset()) -> re.Pattern:
    def alternatives(words):
        ordered = sorted(words, key=len, reverse=True)
        return "(?:" + "|".join("".join(_char_class(c) for c in w) for w in ordered) + ")"

    start = f"(?<!{_ALNUM})"
    parts = []
    short = {w for w in added if len(w) <= _SHORT}
    if added - short:
        parts.append(f"{_ALNUM}*{alternatives(added - short)}{_ALNUM}*")
    if short:
        parts.append(f"{start}{alternatives(short)}{_ALNUM}*")
    if base:
        parts.append(f"{start}{alternatives(base)}{_SUFFIX}(?!{_ALNUM})")
    return re.compile("|".join(parts), re.IGNORECASE)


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
    added = frozenset(get_censor_words()).union(get_automute_words())
    return _build_pattern(added, frozenset(_BASE_WORDS)).sub(lambda m: "*" * len(m.group(0)), text)
