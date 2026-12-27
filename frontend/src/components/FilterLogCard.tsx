import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { usePolling } from '../hooks/usePolling'
import type { FilterLogEntry } from '../types'

const ACTIONS: Record<FilterLogEntry['action'], { label: string; badge: string }> = {
  blocked: { label: 'Filtered', badge: 'badge-off' },
  muted: { label: 'Auto muted', badge: 'badge-danger' },
  mute_failed: { label: 'Mute failed', badge: 'badge-warn' },
  mute_skipped: { label: 'Not muted (unlinked)', badge: 'badge-warn' },
}

/** The last 50 messages the chat filter or auto mute list stopped. Only rendered for people
 * with Manage Filter, and the server checks the same. */
export function FilterLogCard() {
  const [entries, setEntries] = useState<FilterLogEntry[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  usePolling(() => {
    api.filterLog()
      .then(d => { setEntries(d.entries); setError(null) })
      .catch(e => setError(e instanceof Error ? e.message : 'Failed to load the log'))
  }, 30000, [])

  return (
    <div className="card reveal" style={{ '--i': 5, marginTop: 18 } as React.CSSProperties}>
      <div className="card-head">
        <span className="card-title">Filter log</span>
        <span className="card-sub">Last 50, <Link to="/logs?tab=filter" className="p-link" style={{ textDecoration: 'underline' }}>see all in Logs</Link></span>
      </div>
      {error && <p className="error-text" style={{ padding: '0 20px 14px' }}>{error}</p>}
      {!entries ? (
        !error && <p className="text-muted" style={{ padding: '0 20px 14px' }}>Loading...</p>
      ) : entries.length === 0 ? (
        <p className="card-sub" style={{ padding: '0 20px 16px' }}>Nothing has been filtered yet.</p>
      ) : (
        <div className="table-wrap">
          <table className="compact">
            <thead>
              <tr>
                <th>When</th>
                <th>Player</th>
                <th>Message</th>
                <th>Typed, then filter word</th>
                <th>Result</th>
              </tr>
            </thead>
            <tbody>
              {entries.map(e => (
                <tr key={e.id}>
                  <td className="text-muted" style={{ whiteSpace: 'nowrap' }}>{new Date(e.created_at).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })}</td>
                  <td>
                    <div className="p-name">{e.player}</div>
                    <div className="card-sub" style={{ whiteSpace: 'nowrap' }}>
                      {e.source === 'discord' ? 'Discord' : e.guild_key?.toUpperCase()}{e.chat === 'officer' ? ', officer chat' : ''}
                    </div>
                  </td>
                  <td style={{ width: '100%', overflowWrap: 'anywhere' }}><div style={{ minWidth: 240 }}>{e.message}</div></td>
                  <td>
                    {!e.matches?.length
                      ? <span className="card-sub">Not recorded</span>
                      : e.matches.map((m, i) => (
                        <div key={i} style={{ whiteSpace: 'nowrap' }}>
                          <span className="mono">{m.typed}</span>
                          <span className="card-sub"> matched </span>
                          <b>{m.word}</b>
                        </div>
                      ))}
                  </td>
                  <td><span className={`badge ${ACTIONS[e.action].badge}`}>{ACTIONS[e.action].label}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
