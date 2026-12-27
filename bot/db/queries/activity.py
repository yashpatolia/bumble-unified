import datetime as _dt

from db.base import BaseQueries


class ActivityQueries(BaseQueries):
    """Periodic online-member snapshots (`online_snapshots`), backing the panel's activity graph."""

    def record_online_snapshot(self, guild_key: str, online_count: int) -> None:
        now = _dt.datetime.now(_dt.timezone.utc)
        with self._cursor() as cur:
            cur.execute(
                "INSERT INTO online_snapshots (guild_key, taken_at, online_count) VALUES (%s, %s, %s) "
                "ON CONFLICT DO NOTHING",
                (guild_key, now, online_count),
            )

    def get_daily_online_activity(self, guild_key: str, days: int = 0) -> list:
        """[(utc_date, peak_online_that_day), ...] oldest first, for the last `days` days (0 = all recorded)."""
        now = _dt.datetime.now(_dt.timezone.utc)
        since = (now - _dt.timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0) if days \
            else _dt.datetime(1970, 1, 1, tzinfo=_dt.timezone.utc)
        with self._cursor() as cur:
            cur.execute(
                "SELECT (taken_at AT TIME ZONE 'UTC')::date AS d, MAX(online_count) "
                "FROM online_snapshots WHERE guild_key = %s AND taken_at >= %s "
                "GROUP BY d ORDER BY d",
                (guild_key, since),
            )
            return cur.fetchall()

    def get_online_activity(self, guild_key: str, hours: int = 24) -> list:
        """Returns [(hour_start, peak_online_in_that_hour), ...] oldest first, for the last `hours` hours."""
        since = _dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(hours=hours)
        with self._cursor() as cur:
            cur.execute(
                "SELECT date_trunc('hour', taken_at) AS h, MAX(online_count) "
                "FROM online_snapshots WHERE guild_key = %s AND taken_at >= %s "
                "GROUP BY h ORDER BY h",
                (guild_key, since),
            )
            return cur.fetchall()
