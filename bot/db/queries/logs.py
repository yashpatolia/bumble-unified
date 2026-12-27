import datetime as _dt
from typing import Optional

from db.base import BaseQueries

_COLUMNS = ("id", "created_at", "category", "kind", "guild_key", "source", "actor", "target", "message")


class LogQueries(BaseQueries):
    """The panel's Logs page (`bot_logs`)."""

    def add_log(self, category: str, kind: str, message: str, guild_key: Optional[str],
                source: str, actor: Optional[str], target: Optional[str]) -> None:
        with self._cursor() as cur:
            cur.execute(
                "INSERT INTO bot_logs (category, kind, guild_key, source, actor, target, message) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (category, kind, guild_key, source, actor, target, message),
            )

    def get_logs(self, categories: list, guild_key: str = "", source: str = "", kind: str = "", search: str = "",
                 since: Optional[_dt.datetime] = None, until: Optional[_dt.datetime] = None,
                 before_id: int = 0, limit: int = 50) -> list[dict]:
        """Newest first. Empty filters are ignored; `search` matches the message or either name."""
        where, params = ["category IN %s"], [tuple(categories)]
        for clause, value in (("guild_key = %s", guild_key), ("source = %s", source), ("kind = %s", kind),
                              ("created_at >= %s", since), ("created_at < %s", until),
                              ("(created_at, id) < (SELECT created_at, id FROM bot_logs WHERE id = %s)", before_id)):
            if value:
                where.append(clause)
                params.append(value)
        if search:
            # Player names have underscores, so LIKE's wildcards are taken literally.
            like = "%" + search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            where.append("(message ILIKE %s OR actor ILIKE %s OR target ILIKE %s)")
            params += [like, like, like]
        with self._cursor() as cur:
            cur.execute(
                f"SELECT {', '.join(_COLUMNS)} FROM bot_logs WHERE {' AND '.join(where)} "
                "ORDER BY created_at DESC, id DESC LIMIT %s",
                (*params, limit),
            )
            return [dict(zip(_COLUMNS, row)) for row in cur.fetchall()]

    def get_log_starts(self, include_imported: bool = False) -> dict:
        """{category: time of its first entry}; by default only those recorded live or backfilled."""
        with self._cursor() as cur:
            where = "" if include_imported else "WHERE import_id IS NULL "
            cur.execute(f"SELECT category, MIN(created_at) FROM bot_logs {where}GROUP BY category")
            return dict(cur.fetchall())

    def add_imported_logs(self, rows: list) -> None:
        with self._cursor() as cur:
            for row in rows:
                cur.execute(
                    "INSERT INTO bot_logs (created_at, category, kind, guild_key, source, actor, target, message, import_id) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT (import_id) DO NOTHING",
                    tuple(row[c] for c in (*_COLUMNS[1:], "import_id")),
                )

    def get_presence_window(self, since: _dt.datetime, until: _dt.datetime) -> tuple[list, list]:
        """(join/leave notices, bot disconnects) between the two times, oldest first, for lib/online_at.py."""
        with self._cursor() as cur:
            cur.execute(
                "SELECT actor, kind, guild_key, created_at FROM bot_logs "
                "WHERE category = 'online' AND actor IS NOT NULL AND created_at > %s AND created_at <= %s "
                "ORDER BY created_at, id",
                (since, until),
            )
            events = cur.fetchall()
            cur.execute(
                "SELECT guild_key, created_at FROM bot_logs WHERE category = 'system' "
                "AND kind IN ('disconnected', 'stopped') AND created_at > %s AND created_at <= %s",
                (since, until),
            )
            return events, cur.fetchall()

    def get_log_kinds(self, categories: list) -> list:
        """[(category, kind), ...] that have entries, for the type filter."""
        with self._cursor() as cur:
            cur.execute("SELECT DISTINCT category, kind FROM bot_logs WHERE category IN %s ORDER BY 1, 2",
                        (tuple(categories),))
            return cur.fetchall()
