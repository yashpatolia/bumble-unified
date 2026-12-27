import { useState } from 'react'
import { api } from '../api'
import type { OnlinePlayer } from '../types'

const GUILDS: { key: string | null; name: string }[] = [
  { key: 'bk', name: 'Kindergarten' }, { key: 'bu', name: 'University' }, { key: null, name: 'Guild unknown' },
]
const clock = (iso: string) => new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
/** Now, in the local form a datetime-local input takes. */
const localNow = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60_000).toISOString().slice(0, 16)

/** Pick a date and time, see who was online then, from the join and leave records. */
export function OnlineAtCard() {
  const [when, setWhen] = useState(localNow)
  const [result, setResult] = useState<{ players: OnlinePlayer[]; records_start: string | null; at: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const check = async () => {
    if (!when) return
    setBusy(true)
    setError(null)
    try {
      const at = new Date(when).toISOString()
      setResult({ ...await api.onlineAt(at), at })
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Could not check that time')
    } finally {
      setBusy(false)
    }
  }

  const tooEarly = result && (!result.records_start || result.at < new Date(result.records_start).toISOString())

  return (
    <div className="card card-pad reveal" style={{ marginBottom: 12 }}>
      <div className="card-title">Who was online</div>
      <p className="card-sub" style={{ margin: '4px 0 12px' }}>Worked out from join and leave notices, in your local time.</p>
      <form className="log-filters" style={{ marginBottom: 0 }} onSubmit={e => { e.preventDefault(); check() }}>
        <input type="datetime-local" className="form-input" aria-label="Date and time" value={when} max={localNow()} onChange={e => { setWhen(e.target.value); setResult(null) }} />
        <button className="btn btn-primary" disabled={busy || !when}>{busy ? 'Checking...' : 'Check'}</button>
      </form>
      {error && <p className="error-text" style={{ marginTop: 10 }}>{error}</p>}
      {result && (tooEarly ? (
        <p className="card-sub" style={{ marginTop: 12 }}>
          {result.records_start ? `Join and leave records start ${clock(result.records_start)}.` : 'No join or leave records yet.'}
        </p>
      ) : result.players.length === 0 ? (
        <p className="card-sub" style={{ marginTop: 12 }}>Nobody was recorded online at {clock(result.at)}.</p>
      ) : (
        <div style={{ marginTop: 12, display: 'grid', gap: 10 }}>
          <div><b>{result.players.length}</b> online at {clock(result.at)}</div>
          {GUILDS.map(g => {
            const players = result.players.filter(p => p.guild === g.key)
            return players.length > 0 && (
              <div key={g.name}>
                <div className="card-sub" style={{ marginBottom: 6 }}>{g.name} ({players.length})</div>
                <div className="chips">
                  {players.map(p => (
                    <span key={p.name} className="badge" style={p.uncertain ? { opacity: 0.55 } : undefined}
                      title={`Joined ${clock(p.since)}${p.uncertain ? '. The bot disconnected after that, so they may have left unseen.' : ''}`}>
                      {p.name}{p.uncertain ? ' ?' : ''}
                    </span>
                  ))}
                </div>
              </div>
            )
          })}
        </div>
      ))}
    </div>
  )
}
