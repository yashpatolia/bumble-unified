"""Makes text safe to send as one Minecraft chat line."""

CHAT_LIMIT = 256  # the whole line, including the /gc or /oc prefix


def one_line(text: str) -> str:
    """Collapses newlines and runs of whitespace into single spaces."""
    return " ".join(text.split())


def fit_chat(text: str, limit: int = CHAT_LIMIT) -> str:
    """One line, cut to `limit` characters with a trailing "..." if it was too long."""
    text = one_line(text)
    return text if len(text) <= limit else text[:limit - 3].rstrip() + "..."
