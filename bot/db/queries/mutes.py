from db.base import BaseQueries


class MutesQueries(BaseQueries):
    """Guild mutes and the Discord role handed out for them (`guild_mutes`)."""

    def record_mute(self, guild_key: str, ign: str, uuid, expires_at) -> None:
        with self._cursor() as cur:
            cur.execute(
                "INSERT INTO guild_mutes (guild_key, ign, uuid, expires_at) VALUES (%s, %s, %s, %s) "
                "ON CONFLICT (guild_key, ign) DO UPDATE SET uuid = COALESCE(EXCLUDED.uuid, guild_mutes.uuid), "
                "expires_at = EXCLUDED.expires_at, updated_at = NOW()",
                (guild_key, ign, uuid or None, expires_at),
            )

    def end_mute(self, guild_key: str, ign: str, uuid=None) -> None:
        """Expires the mute now; the row stays until the role has actually been removed."""
        with self._cursor() as cur:
            cur.execute(
                "UPDATE guild_mutes SET expires_at = NOW(), updated_at = NOW() "
                "WHERE guild_key = %s AND (ign = %s OR uuid = %s) AND expires_at > NOW()",
                (guild_key, ign, uuid or None),
            )

    def get_mutes(self) -> list:
        """[(guild_key, ign, uuid, expires_at, discord_id, role_id, updated_at)]"""
        with self._cursor() as cur:
            cur.execute("SELECT guild_key, ign::TEXT, uuid, expires_at, discord_id, role_id, updated_at FROM guild_mutes")
            return cur.fetchall()

    def set_mute_applied(self, guild_key: str, ign: str, discord_id, role_id) -> None:
        with self._cursor() as cur:
            cur.execute(
                "UPDATE guild_mutes SET discord_id = %s, role_id = %s WHERE guild_key = %s AND ign = %s",
                (discord_id, role_id, guild_key, ign),
            )

    def delete_ended_mute(self, guild_key: str, ign: str) -> None:
        # The expiry check keeps a re-mute that arrived during the role removal.
        with self._cursor() as cur:
            cur.execute("DELETE FROM guild_mutes WHERE guild_key = %s AND ign = %s AND expires_at <= NOW()", (guild_key, ign))
