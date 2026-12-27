import { useEffect, useState } from 'react'
import { api } from '../api'
import type { DiscordRole, SharedSettings } from '../types'

/** The Discord role given to guild-muted members (Global settings page). Saves on its own. */
export function MutedRoleCard({ canEdit }: { canEdit: boolean }) {
  const [data, setData] = useState<SharedSettings | null>(null)
  const [roles, setRoles] = useState<DiscordRole[] | null>(null)
  const [offline, setOffline] = useState(false)
  const [roleId, setRoleId] = useState('')
  const [loadError, setLoadError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)

  const apply = (d: SharedSettings) => {
    setData(d)
    setRoleId(d.muted_role_id)
  }

  useEffect(() => {
    api.sharedSettings().then(apply).catch(e => setLoadError(e instanceof Error ? e.message : 'Failed to load settings'))
    api.discordRoles().then(d => { setRoles(d.roles); setOffline(!!d.offline) }).catch(() => { setRoles([]); setOffline(true) })
  }, [])

  if (loadError) return <p className="error-text">{loadError}</p>
  if (!data || !roles) return <p className="text-muted">Loading...</p>

  const manual = offline && roles.length === 0
  const selected = roles.find(r => r.id === roleId)
  const invalid = roleId !== '' && !/^\d{17,20}$/.test(roleId)

  const save = async () => {
    setSaving(true)
    setSaveError(null)
    setSaved(false)
    try {
      apply(await api.saveSharedSettings({ muted_role_id: roleId }))
      setSaved(true)
      setTimeout(() => setSaved(false), 4000)
    } catch (e: unknown) {
      setSaveError(e instanceof Error ? e.message : 'Save failed')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="card reveal" style={{ '--i': 4 } as React.CSSProperties}>
      <div className="card-head">
        <span className="card-title">Muted role</span>
        {canEdit && (
          <span style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            {saved && <span className="badge badge-on">Saved</span>}
            <button className="btn btn-primary btn-sm" onClick={save} disabled={roleId === data.muted_role_id || invalid || saving}>{saving ? 'Saving...' : 'Save'}</button>
          </span>
        )}
      </div>
      <div className="attn-fields">
        <div className="attn-field" style={{ gridColumn: '1 / -1' }}>
          <label className="p-name" htmlFor="muted-role">Discord role for muted members</label>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginTop: 8, flexWrap: 'wrap' }}>
            {manual ? (
              <input id="muted-role" className="form-input mono" style={{ width: 240 }} inputMode="numeric" placeholder="Role ID (bot offline)"
                value={roleId} disabled={!canEdit} onChange={e => { setRoleId(e.target.value.trim()); setSaved(false) }} />
            ) : (
              <select id="muted-role" className="form-input" style={{ width: 240 }} value={roleId} disabled={!canEdit}
                onChange={e => { setRoleId(e.target.value); setSaved(false) }}>
                <option value="">Off (no role)</option>
                {roleId && !selected && <option value={roleId}>Unknown role ({roleId})</option>}
                {roles.filter(r => (r.assignable && r.selectable !== false) || r.id === roleId).map(r => <option key={r.id} value={r.id}>{r.name}{r.assignable ? '' : ' (bot cannot assign)'}</option>)}
              </select>
            )}
            {selected && !selected.assignable && <span className="badge badge-warn" title="Move the bot's role above this role in Discord's role list">Too high</span>}
          </div>
          <div className="card-sub">Given to a linked member while they are muted in either guild, and removed when the mute ends or they are unmuted.</div>
        </div>
      </div>
      {saveError && <p className="error-text" style={{ padding: '0 20px 14px' }}>{saveError}</p>}
      {data.muted_role_updated_by && data.muted_role_updated_at && (
        <p className="card-sub" style={{ padding: '0 20px 14px' }}>Last changed by {data.muted_role_updated_by} on {new Date(data.muted_role_updated_at).toLocaleString()}.</p>
      )}
    </div>
  )
}
