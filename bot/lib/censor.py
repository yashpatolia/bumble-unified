import re
from functools import lru_cache

# The chat filter: words masked in chat shown on the web panel, and messages containing one are
# not relayed in game to the other guild or sent from Discord to Minecraft. Both kinds of word
# tolerate simple obfuscation: leetspeak (f@ck, sh1t) and stretched letters (fuuuck).
# - Built-in words (below) match whole words with common suffixes (fucking, bitches), so "class"
#   or "Scunthorpe" are untouched.
# - Words added on the panel (lib/shared_settings.py, "censor" and "automute") of 5 letters or
#   more also match inside a longer word (diddyw, xxdiddy). Shorter ones match like built-in
#   words, so a 3 letter word does not catch every word that starts with it. An added entry may be
#   a phrase with spaces; phrases also match as whole words.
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
_SHORT = 4  # added words up to this long match whole words only, like the built-in ones


@lru_cache(maxsize=4)
def _build_pattern(added: frozenset, base: frozenset = frozenset()) -> re.Pattern:
    def alternatives(words):
        ordered = sorted(words, key=len, reverse=True)
        return "(?:" + "|".join("".join(_char_class(c) for c in w) for w in ordered) + ")"

    parts = []
    long = {w for w in added if len(w) > _SHORT and " " not in w}  # phrases match whole words
    whole = base | (added - long)
    if long:
        parts.append(f"{_ALNUM}*{alternatives(long)}{_ALNUM}*")
    if whole:
        parts.append(f"(?<!{_ALNUM}){alternatives(whole)}{_SUFFIX}(?!{_ALNUM})")
    return re.compile("|".join(parts), re.IGNORECASE)


def is_automute(text: str) -> bool:
    """True if the text contains a word from the auto mute list (lib/automute.py)."""
    from lib.shared_settings import get_automute_words  # lazy, as in censor()
    words = frozenset(get_automute_words())
    return bool(words) and _build_pattern(words).search(text) is not None


def is_filtered(text: str) -> bool:
    """True if the text contains a blocked word."""
    return censor(text) != text


def find_matches(text: str) -> list[dict]:
    """[{"typed", "word"}] for each filter word the text trips: what the player wrote and the
    entry it matched, for the filter log. Every matching word is listed, not only the first."""
    from lib.shared_settings import get_automute_words, get_censor_words  # lazy, as in censor()
    added = set(get_censor_words()).union(get_automute_words())
    # One word at a time, under the same rules as the combined pattern censor() uses.
    patterns = [(w, _build_pattern.__wrapped__(frozenset({w}))) for w in sorted(added)]
    patterns += [(w, _build_pattern.__wrapped__(frozenset(), frozenset({w}))) for w in _BASE_WORDS]
    found = {}
    for word, pattern in patterns:
        for m in pattern.finditer(text):
            found.setdefault((m.group(0).lower(), word), {"typed": m.group(0), "word": word})
    return list(found.values())


def censor(text: str) -> str:
    """Replace each blocked word (auto mute words included) with asterisks of the same length."""
    from lib.shared_settings import get_automute_words, get_censor_words  # lazy: lib is imported before the DB is needed
    added = frozenset(get_censor_words()).union(get_automute_words())
    return _build_pattern(added, frozenset(_BASE_WORDS)).sub(lambda m: "*" * len(m.group(0)), text)
