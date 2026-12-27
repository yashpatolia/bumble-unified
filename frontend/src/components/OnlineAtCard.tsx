import { useState } from 'react'
import { api } from '../api'
import type { OnlinePlayer } from '../types'

const GUILDS: { key: string | null; name: string }[] = [
  { key: 'bk', name: 'Kindergarten' }, { key: 'bu', name: 'University' }, { key: null, name: 'Guild unknown' },
]
const clock = (iso: string) => new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
/** Now, in the local form a datetime-local input takes. */
const localNow = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60_000).toISOString().slice(0, 16)

function describe(p: OnlinePlayer, ranged: boolean) {
  const parts = [p.since ? `Joined ${clock(p.since)}` : 'Join not recorded']
  if (p.left) parts.push(`left ${clock(p.left)}`)
  if (ranged && p.whole) parts.push('on the whole time')
  if (p.uncertain) parts.push('the bot disconnected after they joined, so they may have left unseen')
  return parts.join(', ')
}

const time = (iso: string) => new Date(iso).toLocaleTimeString(undefined, { timeStyle: 'short' })

function Name({ p, ranged, note }: { p: OnlinePlayer; ranged: boolean; note?: string }) {
  return (
    <span className="badge" title={describe(p, ranged)} style={p.uncertain ? { opacity: 0.55 } : undefined}>
      {p.name}{p.uncertain ? ' ?' : ''}
      {note && <span style={{ fontWeight: 400, marginLeft: 6, color: 'var(--text-2)' }}>{note}</span>}
    </span>
  )
}

/** When a part-time player was on, for a result that covers from `start`. */
function partNote(p: OnlinePlayer, start: string) {
  const joined = p.since && new Date(p.since) > new Date(start) ? `joined ${time(p.since)}` : ''
  return [joined, p.left ? `left ${time(p.left)}` : ''].filter(Boolean).join(', ')
}

/** Pick a time, or two, and see who was online then, from the join and leave records. */
export function OnlineAtCard() {
  const [when, setWhen] = useState(localNow)
  const [end, setEnd] = useState('')
  const [result, setResult] = useState<{ players: OnlinePlayer[]; records_start: string | null; at: string; until: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const check = async () => {
    if (!when) return
    setBusy(true)
    setError(null)
    try {
      const at = new Date(when).toISOString()
      // The inputs are to the minute, so the second time includes the whole of its minute.
      const until = end ? new Date(new Date(end).getTime() + 59_999).toISOString() : ''
      setResult({ ...await api.onlineAt(at, until), at, until })
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Could not check that time')
    } finally {
      setBusy(false)
    }
  }

  const tooEarly = result && (!result.records_start || result.at < new Date(result.records_start).toISOString())
  const period = result && (result.until ? `between ${clock(result.at)} and ${clock(result.until)}` : `at ${clock(result.at)}`)

  return (
    <div className="card card-pad reveal" style={{ marginBottom: 12 }}>
      <div className="card-title">Who was online</div>
      <p className="card-sub" style={{ margin: '4px 0 12px' }}>Worked out from join and leave notices, in your local time. Add a second time, such as when someone was muted, to see everyone on in between.</p>
      <form className="log-filters" style={{ marginBottom: 0 }} onSubmit={e => { e.preventDefault(); check() }}>
        <span className="card-sub">From</span>
        <input type="datetime-local" className="form-input" aria-label="From" value={when} max={localNow()} onChange={e => { setWhen(e.target.value); setResult(null) }} />
        <span className="card-sub">To</span>
        <input type="datetime-local" className="form-input" aria-label="To (optional)" value={end} min={when} max={localNow()} onChange={e => { setEnd(e.target.value); setResult(null) }} />
        <button className="btn btn-primary" disabled={busy || !when}>{busy ? 'Checking...' : 'Check'}</button>
      </form>
      {error && <p className="error-text" style={{ marginTop: 10 }}>{error}</p>}
      {result && (tooEarly ? (
        <p className="card-sub" style={{ marginTop: 12 }}>
          {result.records_start ? `Join and leave records start ${clock(result.records_start)}.` : 'No join or leave records yet.'}
        </p>
      ) : result.players.length === 0 ? (
        <p className="card-sub" style={{ marginTop: 12 }}>Nobody was recorded online {period}.</p>
      ) : (
        <div style={{ marginTop: 12, display: 'grid', gap: 10 }}>
          <div><b>{result.players.length}</b> online {period}</div>
          {(result.until
            ? [
              { title: 'On the whole time', players: result.players.filter(p => p.whole) },
              { title: 'Only part of the time', players: result.players.filter(p => !p.whole) },
            ]
            : [{ title: '', players: result.players }]
          ).map(section => section.players.length > 0 && (
            <div key={section.title} style={{ display: 'grid', gap: 8 }}>
              {section.title && (
                <div style={{ fontWeight: 600, borderTop: '1px solid var(--border)', paddingTop: 10 }}>{section.title} ({section.players.length})</div>
              )}
              {GUILDS.map(g => {
                const players = section.players.filter(p => p.guild === g.key)
                return players.length > 0 && (
                  <div key={g.name}>
                    <div className="card-sub" style={{ marginBottom: 6 }}>{g.name} ({players.length})</div>
                    <div className="chips">
                      {players.map(p => (
                        <Name key={p.name} p={p} ranged={!!result.until}
                          note={result.until && !p.whole ? partNote(p, result.at) : undefined} />
                      ))}
                    </div>
                  </div>
                )
              })}
            </div>
          ))}
        </div>
      ))}
    </div>
  )
}
