import datetime as _dt

from db.base import BaseQueries


class ProfileLevelQueries(BaseQueries):
    """Daily Skyblock level of each of a player's profiles (`profile_level_history`)."""

    def record_profile_levels(self, uuid: str, profiles: list) -> None:
        """`profiles` is [{"id", "name", "level"}, ...]; today's row keeps the latest level."""
        day = _dt.datetime.now(_dt.timezone.utc).date()
        with self._cursor() as cur:
            for p in profiles:
                cur.execute(
                    "INSERT INTO profile_level_history (uuid, profile_id, day, profile_name, level) "
                    "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (uuid, profile_id, day) "
                    "DO UPDATE SET profile_name = EXCLUDED.profile_name, level = EXCLUDED.level",
                    (uuid, p["id"], day, p["name"], p["level"]),
                )

    def get_profile_levels(self, uuid: str, days: int = 90) -> list:
        """[(profile_id, profile_name, day, level), ...] oldest first."""
        since = _dt.datetime.now(_dt.timezone.utc).date() - _dt.timedelta(days=days - 1)
        with self._cursor() as cur:
            cur.execute(
                "SELECT profile_id, profile_name, day, level FROM profile_level_history "
                "WHERE uuid = %s AND day >= %s ORDER BY day",
                (uuid, since),
            )
            return cur.fetchall()
