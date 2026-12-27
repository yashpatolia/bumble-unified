import type { Me } from '../types'

/** The logs hold officer chat, so only people with a staff permission see them (server checks too). */
export function canViewLogs(me: Me | null | undefined): boolean {
  return !!me && !me.is_guest && !!(me.is_admin || me.is_owner || me.can_control_bots || me.can_fetch_api
    || me.can_manage_links || me.can_manage_members || me.can_manage_config || me.can_manage_filter)
}
