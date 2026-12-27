import { useCallback, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../App'
import { OnlineAtCard } from '../components/OnlineAtCard'
import { canViewLogs } from '../lib/perms'
import type { LogEntry } from '../types'

const TABS = [
  { id: '', label: 'All' },
  { id: 'chat', label: 'Chat' },
  { id: 'online', label: 'Online' },
  { id: 'members', label: 'Members' },
  { id: 'moderation', label: 'Moderation' },
  { id: 'actions', label: 'Staff actions' },
  { id: 'filter', label: 'Filter' },
  { id: 'dyes', label: 'Dyes' },
  { id: 'system', label: 'System' },
]

const BADGE: Record<string, string> = { moderation: 'badge-danger', filter: 'badge-warn', system: 'badge-off', online: 'badge-off', chat: 'badge-off' }

const NO_FILTERS = { q: '', guild: '', source: '', kind: '', from: '', to: '' }
type Filters = typeof NO_FILTERS

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
const stamp = (iso: string) => new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
/** Local midnight of a date input, `plusDays` later, as the server expects it. */
const midnight = (day: string, plusDays = 0) => {
  if (!day) return ''
  const [y, m, d] = day.split('-').map(Number)
  return new Date(y, m - 1, d + plusDays).toISOString()
}

function downloadCsv(entries: LogEntry[]) {
  // Chat is user-written: a leading = + - @ would run as a formula in a spreadsheet.
  const cell = (v: string | null) => `"${(v ?? '').replace(/^([=+\-@])/, "'$1").replace(/"/g, '""')}"`
  const rows = entries.map(e => [e.created_at, e.category, e.kind, e.guild_key, e.source, e.actor, e.target, e.message].map(cell).join(','))
  const blob = new Blob([['time,log,type,guild,source,by,about,details', ...rows].join('\r\n')], { type: 'text/csv' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = 'bumble-logs.csv'
  a.click()
  URL.revokeObjectURL(a.href)
}

/** Everything the bot and panel have done, one tab per kind, searchable. */
export default function Logs() {
  const { me } = useAuth()
  const [params, setParams] = useSearchParams()
  const canFilter = me?.can_manage_filter || me?.is_admin || me?.is_owner
  const tabs = TABS.filter(t => t.id !== 'filter' || canFilter)
  const tab = tabs.find(t => t.id === params.get('tab'))?.id ?? ''

  const [filters, setFilters] = useState<Filters>(NO_FILTERS)
  const [entries, setEntries] = useState<LogEntry[] | null>(null)
  const [kinds, setKinds] = useState<string[]>([])
  const [more, setMore] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const latest = useRef(0) // drops the answer to a search the user has already changed

  const allowed = canViewLogs(me)
  const load = useCallback((before?: number) => {
    const request = ++latest.current
    setLoading(true)
    api.logs({
      category: tab, q: filters.q, guild: filters.guild, source: filters.source, kind: filters.kind,
      since: midnight(filters.from), until: midnight(filters.to, 1), before: before ? String(before) : '',
    })
      .then(d => {
        if (request !== latest.current) return
        setEntries(old => (before ? [...(old ?? []), ...d.entries] : d.entries))
        setMore(d.more)
        setKinds(d.kinds)
        setError(null)
      })
      .catch(e => { if (request === latest.current) setError(e instanceof Error ? e.message : 'Failed to load the logs') })
      .finally(() => { if (request === latest.current) setLoading(false) })
  }, [tab, filters])

  useEffect(() => {
    if (!allowed) return
    const timer = setTimeout(() => load(), 250) // wait for typing to pause
    return () => clearTimeout(timer)
  }, [load, allowed])

  const set = (patch: Partial<Filters>) => { setEntries(null); setFilters(f => ({ ...f, ...patch })) }
  const openTab = (id: string) => { setEntries(null); setFilters(f => ({ ...f, kind: '' })); setParams(id ? { tab: id } : {}) }
  const filtered = Object.values(filters).some(Boolean)

  const name = (value: string | null) => value && (
    <button className="log-name" onClick={() => set({ q: value })} title={`Search for ${value}`}>{value}</button>
  )

  return (
    <div>
      <div className="crumb reveal">Tools / Logs</div>
      <div className="page-head reveal" style={{ '--i': 1 } as React.CSSProperties}>
        <h1 className="page-title">Logs</h1>
        {allowed && (
          <div className="head-actions">
            <button className="btn" onClick={() => load()} disabled={loading}>{loading ? 'Loading...' : 'Refresh'}</button>
            <button className="btn" onClick={() => entries && downloadCsv(entries)} disabled={!entries?.length}>Export CSV</button>
          </div>
        )}
      </div>

      {!allowed ? <div className="card card-pad">Logs are only visible to staff. Ask an admin for a panel permission.</div> : (
        <>
          <div className="tabs reveal" style={{ marginBottom: 12, flexWrap: 'wrap' }}>
            {tabs.map(t => <button key={t.id} className={`tab${t.id === tab ? ' active' : ''}`} onClick={() => openTab(t.id)}>{t.label}</button>)}
          </div>

          {tab === 'online' && <OnlineAtCard />}

          <div className="log-filters reveal" style={{ '--i': 2 } as React.CSSProperties}>
            <input className="form-input log-search" placeholder="Search names and messages" aria-label="Search" value={filters.q} onChange={e => set({ q: e.target.value })} />
            <select className="form-input" aria-label="Guild" value={filters.guild} onChange={e => set({ guild: e.target.value })}>
              <option value="">Both guilds</option><option value="bk">BK</option><option value="bu">BU</option>
            </select>
            <select className="form-input" aria-label="Source" value={filters.source} onChange={e => set({ source: e.target.value })}>
              <option value="">Any source</option><option value="game">In game</option><option value="discord">Discord</option>
              <option value="panel">Panel</option><option value="bot">Bot</option>
            </select>
            <select className="form-input" aria-label="Type" value={filters.kind} onChange={e => set({ kind: e.target.value })}>
              <option value="">Any type</option>
              {kinds.map(k => <option key={k} value={k}>{cap(k.replace(/_/g, ' '))}</option>)}
            </select>
            <label className="log-date">From <input type="date" className="form-input" value={filters.from} max={filters.to || undefined} onChange={e => set({ from: e.target.value })} /></label>
            <label className="log-date">To <input type="date" className="form-input" value={filters.to} min={filters.from || undefined} onChange={e => set({ to: e.target.value })} /></label>
            {filtered && <button className="btn btn-ghost" onClick={() => set(NO_FILTERS)}>Clear</button>}
          </div>

          <div className="card reveal" style={{ '--i': 3 } as React.CSSProperties}>
            {error && <p className="error-text" style={{ padding: '14px 20px 0' }}>{error}</p>}
            {!entries ? (
              !error && <div className="empty">Loading...</div>
            ) : entries.length === 0 ? (
              <div className="empty">{filtered ? 'Nothing matches those filters.' : 'Nothing logged here yet.'}</div>
            ) : (
              <div className="table-wrap">
                <table className="compact">
                  <thead><tr><th>When</th><th>Type</th><th>Where</th><th>Who</th><th>Details</th></tr></thead>
                  <tbody>
                    {entries.map(e => (
                      <tr key={e.id}>
                        <td className="text-muted" style={{ whiteSpace: 'nowrap' }}>{stamp(e.created_at)}</td>
                        <td><span className={`badge ${BADGE[e.category] ?? ''}`}>{cap(e.kind.replace(/_/g, ' '))}</span></td>
                        <td className="text-muted" style={{ whiteSpace: 'nowrap' }}>{[e.guild_key?.toUpperCase(), e.source === 'game' ? 'In game' : cap(e.source)].filter(Boolean).join(', ')}</td>
                        <td>{name(e.actor) ?? name(e.target) ?? <span className="text-muted">-</span>}</td>
                        <td style={{ width: '100%', overflowWrap: 'anywhere' }}><div style={{ minWidth: 180, whiteSpace: 'pre-line' }}>{e.message}</div></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
          {more && entries && entries.length > 0 && (
            <div style={{ textAlign: 'center', marginTop: 14 }}>
              <button className="btn" disabled={loading} onClick={() => load(entries[entries.length - 1].id)}>Load older</button>
            </div>
          )}
        </>
      )}
    </div>
  )
}
