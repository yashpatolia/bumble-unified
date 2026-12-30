import re
from functools import lru_cache

# The chat filter: words masked in chat shown on the web panel, and messages containing one are
# not relayed in game to the other guild or sent from Discord to Minecraft. Both kinds of word
# tolerate simple obfuscation: leetspeak (f@ck, sh1t) and stretched letters (fuuuck).
# Every filtered word comes from the panel's lists (lib/shared_settings.py, "censor" and
# "automute"); removing one there stops it being filtered.
# - The words the list started with (DEFAULT_WORDS, seeded by migration 038) match whole words
#   with common suffixes (fucking, bitches), so "class" or "Scunthorpe" are untouched.
# - Other words of 5 letters or more also match inside a longer word (diddyw, xxdiddy). Shorter
#   ones match like the default words, so a 3 letter word does not catch every word that starts
#   with it. An entry may be a phrase with spaces; phrases also match as whole words.
# The green light list ("greenlight") overrides both: a match that lies inside a green lit word or
# phrase is ignored. Those match exactly as written (any case), as whole words, with no leetspeak,
# stretching or suffixes, so a green lit "niger" can never let a slur with a doubled letter through.
# Only decides how these match while they are on the censor list, not whether they are filtered.
DEFAULT_WORDS = frozenset([
    "fuck", "shit", "bitch", "asshole", "bastard", "cunt", "dick", "cock", "piss",
    "slut", "whore", "wanker", "twat", "prick",
    "nigger", "nigga", "faggot", "fag", "retard", "tranny", "dyke", "chink", "spic", "kike", "coon",
])

_LEET = {"a": "a@4", "e": "e3", "i": "i1!", "o": "o0", "s": "s$5", "t": "t7", "l": "l1"}
_SUFFIX = r"(?:s|es|ed|ing|in|er|ers|y)?"


def _char_class(ch: str) -> str:
    return "[" + "".join(re.escape(c) for c in _LEET.get(ch, ch)) + "]+"


_ALNUM = "[A-Za-z0-9]"
_SHORT = 4  # words up to this long match whole words only, like the default ones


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


@lru_cache(maxsize=4)
def _greenlight_pattern(words: frozenset) -> re.Pattern:
    ordered = sorted(words, key=len, reverse=True)
    return re.compile(f"(?<!{_ALNUM})(?:{'|'.join(map(re.escape, ordered))})(?!{_ALNUM})", re.IGNORECASE)


def _blocked_matches(pattern: re.Pattern, text: str) -> list[re.Match]:
    """The pattern's matches in the text, minus those covered by a green lit word."""
    from lib.shared_settings import get_greenlight_words  # lazy, as in _word_sets()
    matches = list(pattern.finditer(text))
    words = frozenset(get_greenlight_words()) if matches else frozenset()
    if not words:
        return matches
    allowed = [m.span() for m in _greenlight_pattern(words).finditer(text)]
    return [m for m in matches if not any(a <= m.start() and m.end() <= b for a, b in allowed)]


def is_automute(text: str) -> bool:
    """True if the text contains a word from the auto mute list (lib/automute.py)."""
    from lib.shared_settings import get_automute_words  # lazy, as in censor()
    words = frozenset(get_automute_words())
    return bool(words) and bool(_blocked_matches(_build_pattern(words), text))


def is_filtered(text: str) -> bool:
    """True if the text contains a blocked word."""
    return censor(text) != text


def _word_sets() -> tuple[frozenset, frozenset]:
    """(added, base) for _build_pattern. A default word on the censor list matches as `base`; the
    same word on the auto mute list counts as added there too."""
    from lib.shared_settings import get_automute_words, get_censor_words  # lazy: lib is imported before the DB is needed
    censored = frozenset(get_censor_words())
    return (censored - DEFAULT_WORDS) | frozenset(get_automute_words()), censored & DEFAULT_WORDS


def find_matches(text: str) -> list[dict]:
    """[{"typed", "word"}] for each filter word the text trips: what the player wrote and the
    entry it matched, for the filter log. Every matching word is listed, not only the first."""
    added, base = _word_sets()
    # One word at a time, under the same rules as the combined pattern censor() uses.
    patterns = [(w, _build_pattern.__wrapped__(frozenset({w}))) for w in sorted(added)]
    patterns += [(w, _build_pattern.__wrapped__(frozenset(), frozenset({w}))) for w in sorted(base)]
    found = {}
    for word, pattern in patterns:
        for m in _blocked_matches(pattern, text):
            found.setdefault((m.group(0).lower(), word), {"typed": m.group(0), "word": word})
    return list(found.values())


def censor(text: str) -> str:
    """Replace each blocked word (auto mute words included) with asterisks of the same length.
    Green lit words are left as they are."""
    added, base = _word_sets()
    if not added and not base:
        return text  # an empty pattern would match everywhere
    chars = list(text)
    for m in _blocked_matches(_build_pattern(added, base), text):
        chars[m.start():m.end()] = "*" * len(m.group(0))
    return "".join(chars)
