import json
from typing import Optional

from db.base import BaseQueries

_KEEP = 500


class FilterLogQueries(BaseQueries):
    """Messages the chat filter stopped (`filter_log`), shown on the Global settings page."""

    def add_filter_log(self, guild_key: Optional[str], player: str, source: str, chat: str,
                       message: str, action: str, matches: list) -> None:
        with self._cursor() as cur:
            cur.execute(
                "INSERT INTO filter_log (guild_key, player, source, chat, message, action, matches) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (guild_key, player, source, chat, message, action, json.dumps(matches)),
            )
            cur.execute(
                "DELETE FROM filter_log WHERE id <= (SELECT id FROM filter_log ORDER BY id DESC OFFSET %s LIMIT 1)",
                (_KEEP,),
            )

    def get_filter_log(self, limit: int = 50) -> list[dict]:
        """Newest first."""
        with self._cursor() as cur:
            cur.execute(
                "SELECT id, created_at, guild_key, player, source, chat, message, action, matches "
                "FROM filter_log ORDER BY id DESC LIMIT %s",
                (limit,),
            )
            rows = cur.fetchall()
        keys = ("id", "created_at", "guild_key", "player", "source", "chat", "message", "action", "matches")
        return [dict(zip(keys, row)) for row in rows]
