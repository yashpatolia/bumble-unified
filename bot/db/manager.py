from db.queries.activity import ActivityQueries
from db.queries.api_usage import ApiUsageQueries
from db.queries.dyes import DyesQueries
from db.queries.filter_log import FilterLogQueries
from db.queries.guild_config import GuildConfigQueries
from db.queries.logs import LogQueries
from db.queries.guild_members import GuildMembersQueries
from db.queries.member_events import MemberEventsQueries
from db.queries.message_counts import MessageCountsQueries
from db.queries.mutes import MutesQueries
from db.queries.panel_users import PanelUsersQueries
from db.queries.profile_levels import ProfileLevelQueries
from db.queries.settings import SettingsQueries
from db.queries.users import UsersQueries


class DatabaseManager(
    UsersQueries,
    DyesQueries,
    GuildMembersQueries,
    PanelUsersQueries,
    ApiUsageQueries,
    MessageCountsQueries,
    ActivityQueries,
    GuildConfigQueries,
    SettingsQueries,
    MemberEventsQueries,
    MutesQueries,
    LogQueries,
    ProfileLevelQueries,
    FilterLogQueries,
):
    """Centralized PostgreSQL access via a threaded connection pool.

    Behavior lives in the per-domain mixins under db/queries/; this class just
    composes them. __init__ (which builds the pool) and the shared _cursor()
    contextmanager both come from BaseQueries via the mixin chain.
    """
