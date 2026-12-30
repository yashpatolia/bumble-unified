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
export function FilterLogCard({ greenlight, onGreenlight }: { greenlight: string[]; onGreenlight: (word: string) => Promise<void> }) {
  const [adding, setAdding] = useState<string | null>(null)
  const [addError, setAddError] = useState<string | null>(null)

  const [entries, setEntries] = useState<FilterLogEntry[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  usePolling(() => {
    api.filterLog()
      .then(d => { setEntries(d.entries); setError(null) })
      .catch(e => setError(e instanceof Error ? e.message : 'Failed to load the log'))
  }, 30000, [])

  const add = async (word: string) => {
    setAdding(word)
    setAddError(null)
    try {
      await onGreenlight(word)
    } catch (e: unknown) {
      setAddError(e instanceof Error ? e.message : 'Could not add the word')
    } finally {
      setAdding(null)
    }
  }

  return (
    <div className="card reveal" style={{ '--i': 5, marginTop: 18 } as React.CSSProperties}>
      <div className="card-head">
        <span className="card-title">Filter log</span>
        <span className="card-sub">Last 50, <Link to="/logs?tab=filter" className="p-link" style={{ textDecoration: 'underline' }}>see all in Logs</Link></span>
      </div>
      {addError && <p className="error-text" style={{ padding: '0 20px 14px' }}>{addError}</p>}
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
                  <td style={{ width: '100%', overflowWrap: 'anywhere' }}><div style={{ minWidth: 160 }}>{e.message}</div></td>
                  <td>
                    {!e.matches?.length
                      ? <span className="card-sub">Not recorded</span>
                      : e.matches.map((m, i) => (
                        <div key={i} style={{ whiteSpace: 'nowrap', display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: 4, marginBottom: 6 }}>
                          <span>
                            <span className="mono">{m.typed}</span>
                            <span className="card-sub"> matched </span>
                            <b>{m.word}</b>
                          </span>
                          <GreenlightButton typed={m.typed} greenlight={greenlight} adding={adding} onAdd={add} />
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

/** Puts what the player typed (not the filter word) on the green light list. Green light
 * entries are letters, digits and spaces only, so look-alikes such as f@ck get no button. */
function GreenlightButton({ typed, greenlight, adding, onAdd }: { typed: string; greenlight: string[]; adding: string | null; onAdd: (word: string) => void }) {
  const word = typed.trim().replace(/\s+/g, ' ').toLowerCase()
  if (!/^(?=.{2,50}$)[a-z0-9]+( [a-z0-9]+)*$/.test(word)) return null
  if (greenlight.includes(word)) return <span className="badge badge-on">Green lit</span>
  return (
    <button className="btn btn-sm" title={`Never block "${word}" again`} disabled={adding !== null} onClick={() => onAdd(word)}>
      {adding === word ? 'Adding...' : 'Green light'}
    </button>
  )
}
