export interface Me {
  discord_id: string
  discord_name: string
  is_admin: boolean
  can_control_bots: boolean
  can_fetch_api: boolean
  can_manage_links: boolean
  can_manage_members?: boolean
  can_manage_config?: boolean
  can_manage_filter?: boolean
  avatar_url: string
  is_owner: boolean
  is_guest?: boolean
}

export interface GuildStatus {
  key: string
  name: string
  short_name: string
  username: string
  connected: boolean
}

export interface ChatMessage {
  time: string
  player: string
  message: string
}

export interface GuildOverview {
  key: string
  name: string
  short_name: string
  username: string
  connected: boolean
  member_count: number
  recent_chat: ChatMessage[]
  chat_disabled?: boolean
}

export interface GuildMember {
  rank: string
  ign: string
  uuid: string | null
  discord_name: string | null
  discord_id: string | null
  discord_avatar: string | null
  online: boolean
  skyblock_level: number | null
  last_login: number | null
  stats_fetched_at: number | null
  messages_90d: number
  messages_total: number
  is_bot?: boolean
  level_gain_90d: number | null
  level_gain_days: number | null
}

export interface ApiUsageStats {
  local: {
    last_minute: number
    last_5min: number
    last_hour: number
    today: number
  }
  hypixel: {
    queries_in_past_minute?: number
    total_queries?: number
    limit?: number
  }
  rate_limit: {
    requests: number
    window_minutes: number
  }
}

export interface PanelUser {
  discord_id: string
  discord_name: string
  is_admin: boolean
  can_control_bots: boolean
  can_fetch_api: boolean
  can_manage_links: boolean
  can_manage_members?: boolean
  can_manage_config?: boolean
  can_manage_filter?: boolean
  is_owner: boolean
}

export interface Dye {
  dye_id: string
  dye_name: string
  hex: string
  weight: number
  odds: string
  unlocked: boolean
  emoji_id?: string | null
  has_role?: boolean
}

export interface DyeProfile {
  linked: boolean
  uuid?: string
  ign?: string
  discord_name?: string | null
  discord_avatar?: string | null
  dyes?: Dye[]
  selected_dye_id?: string | null
}

export interface DyeSearchResult {
  uuid: string
  ign: string
  discord_id: string | null
  discord_name: string | null
  discord_avatar: string | null
  unlocked_count: number
}

export interface DyeDrop {
  dye_id: string
  dye_name: string
  hex: string
  unlocked_at: string
  uuid: string
  ign: string
  discord_name: string | null
  discord_avatar: string | null
  emoji_id?: string | null
}

export interface LevelTrendPoint {
  t: string
  avg: number
  members: number
}

export interface ActivityPoint {
  t: string
  online: number
}

export interface AttentionSettings {
  kick_risk_days: number
  inactive_days: number
  low_activity_days: number
  bottom_n: number
  stale_hours: number
  level_drop: number
}

export interface RankRequirement {
  key: string
  label: string
  level: number
  default_level: number
  editable: boolean
  role_id: string | null
}

export interface DiscordRole {
  id: string
  name: string
  server: string
  color: string | null
  assignable: boolean
  selectable?: boolean // false for the "!" divider role and everything above it
}

export type ActivityTiers = Record<'red' | 'yellow' | 'green' | 'blue' | 'white', number>

export interface ActivityConfig {
  d90: ActivityTiers
  total: ActivityTiers
}

export interface GuildConfigData {
  ranks: RankRequirement[]
  attention: AttentionSettings
  attention_defaults: AttentionSettings
  activity: ActivityConfig
  activity_defaults: ActivityConfig
  member_role_id: string | null
  guild_role_name: string
  minecraft_version: string
  minecraft_version_default: string
  minecraft_versions: string[]
  tab_updates: Partial<Record<'ranks' | 'activity' | 'bot', { by: string; at: string }>>
}

export interface LogEntry {
  id: number
  created_at: string
  category: string
  kind: string
  guild_key: string | null
  source: 'game' | 'discord' | 'panel' | 'bot'
  actor: string | null
  target: string | null
  message: string
}

export interface OnlinePlayer {
  name: string
  guild: string | null
  since: string | null
  left: string | null
  whole: boolean
  uncertain: boolean
}

export interface FilterLogEntry {
  id: number
  created_at: string
  guild_key: string | null
  player: string
  source: 'game' | 'discord'
  chat: 'guild' | 'officer'
  message: string
  action: 'blocked' | 'muted' | 'mute_failed' | 'mute_skipped'
  matches: { typed: string; word: string }[] | null
}

export interface SharedSettings {
  muted_role_id: string
  muted_role_updated_by: string | null
  muted_role_updated_at: string | null
  censor_words: string[]
  automute_words: string[]
  greenlight_words: string[]
  guilds: { key: string; name: string }[]
  updated_by: string | null
  updated_at: string | null
}

export interface CatalogDye {
  dye_id: string
  dye_name: string
  weight: number
  hex: string
  role_id: string | null
  emoji_id: string | null
  unlocked_by: number
  odds: string
}

export interface DyeCatalog {
  dyes: CatalogDye[]
  total_weight: number
  unlocks_removed?: number
}

export interface LevelPerson {
  ign: string
  rank: string
  level: number
  uuid: string | null
  discord_name: string | null
  discord_avatar: string | null
  gain: number | null
  days_covered: number | null
}

export interface LevelLeaderboardData {
  days: number
  top: LevelPerson[]
  climbers: LevelPerson[]
}

export interface BotEmoji {
  id: string
  name: string
  animated: boolean
}

export interface MemberHistoryPoint {
  t: string
  level: number | null
  catacombs_xp: number | null
  catacombs_level: number | null
  slayer: Record<string, number> | null
  slayer_total: number | null
}

export interface MemberProfile {
  id: string
  name: string
  history: { t: string; level: number }[]
}

export interface MemberDetail {
  ign: string
  rank: string
  uuid: string | null
  level: number | null
  last_login: number | null
  stats_fetched_at: number | null
  discord: { name: string; avatar: string | null; id: string | null } | null
  next_rank: { label: string; level: number } | null
  messages_90d: number | null
  messages_total: number | null
  dyes_owned: number | null
  dyes_total: number
  history: MemberHistoryPoint[]
  profiles: MemberProfile[]
  events: MemberEvent[]
  joined_at: string | null
  tracked_since: string | null
}

export interface MemberEvent {
  t: string
  guild: string
  kind: 'joined' | 'left' | 'kicked' | 'promoted' | 'demoted' | 'renamed'
  ign: string
  detail: { from?: string; to?: string; seen?: string }
}
