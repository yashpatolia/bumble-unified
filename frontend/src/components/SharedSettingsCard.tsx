import { useEffect, useState } from 'react'
import { api } from '../api'
import type { SharedSettings } from '../types'

const parseWords = (v: string) => Array.from(new Set(v.split(',').map(w => w.trim().replace(/\s+/g, ' ').toLowerCase()).filter(Boolean)))

/** Censored-word settings shared by both guilds (Global settings page). Saves on its own,
 * separately from the guild's settings. */
export function SharedSettingsCard({ canEdit }: { canEdit: boolean }) {
  const [data, setData] = useState<SharedSettings | null>(null)
  const [words, setWords] = useState('')
  const [muteWords, setMuteWords] = useState('')
  const [loadError, setLoadError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)

  const apply = (d: SharedSettings) => {
    setData(d)
    setWords(d.censor_words.join(', '))
    setMuteWords(d.automute_words.join(', '))
  }

  useEffect(() => {
    api.sharedSettings().then(apply).catch(e => setLoadError(e instanceof Error ? e.message : 'Failed to load settings'))
  }, [])

  if (loadError) return <p className="error-text">{loadError}</p>
  if (!data) return <p className="text-muted">Loading...</p>

  const error = [...parseWords(words), ...parseWords(muteWords)].some(w => !/^(?=.{2,50}$)[a-z0-9]+( [a-z0-9]+)*$/.test(w))
    ? 'Entries are 2-50 letters, digits and spaces each, separated by commas.'
    : null
  const censorDirty = parseWords(words).join(',') !== data.censor_words.join(',')
  const muteDirty = parseWords(muteWords).join(',') !== data.automute_words.join(',')
  const dirty = censorDirty || muteDirty

  const save = async () => {
    if (error) return
    setSaving(true)
    setSaveError(null)
    setSaved(false)
    try {
      apply(await api.saveSharedSettings({
        censor_words: censorDirty ? parseWords(words) : undefined,
        automute_words: muteDirty ? parseWords(muteWords) : undefined,
      }))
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
        <span className="card-title">Chat filter</span>
        {canEdit && (
          <span style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            {saved && <span className="badge badge-on">Saved</span>}
            <button className="btn btn-primary btn-sm" onClick={save} disabled={!dirty || !!error || saving}>{saving ? 'Saving...' : 'Save'}</button>
          </span>
        )}
      </div>
      <div className="attn-fields">
        <div className="attn-field" style={{ gridColumn: '1 / -1' }}>
          <label className="p-name" htmlFor="censor-words">Extra censored words</label>
          <textarea id="censor-words" className="form-input" rows={2} style={{ width: '100%', marginTop: 8, resize: 'vertical' }}
            value={words} disabled={!canEdit} placeholder="word, a short phrase"
            onChange={e => { setWords(e.target.value); setSaved(false) }} />
          <div className="card-sub">Added to the built-in list. Words of 5 letters or more also match inside longer words; shorter ones match whole words only. Matches are masked in the panel's guild chat, and messages containing one are not relayed to the other guild or sent from Discord into the game (they still show in Discord). Separate entries with commas; an entry can be a phrase with spaces, which matches as whole words.</div>
        </div>
        <div className="attn-field" style={{ gridColumn: '1 / -1' }}>
          <label className="p-name" htmlFor="automute-words">Auto mute list</label>
          <textarea id="automute-words" className="form-input" rows={2} style={{ width: '100%', marginTop: 8, resize: 'vertical' }}
            value={muteWords} disabled={!canEdit} placeholder="word, a short phrase"
            onChange={e => { setMuteWords(e.target.value); setSaved(false) }} />
          <div className="card-sub">Saying one of these in guild chat, in game or from Discord, guild mutes the sender for 1 hour and logs it in the officer channel with an Unmute button. Officer chat is exempt. These words are also filtered like the list above.</div>
        </div>
      </div>
      {(error || saveError) && <p className="error-text" style={{ padding: '0 20px 14px' }}>{saveError ?? error}</p>}
      {data.updated_by && data.updated_at && (
        <p className="card-sub" style={{ padding: '0 20px 14px' }}>Last changed by {data.updated_by} on {new Date(data.updated_at).toLocaleString()}.</p>
      )}
    </div>
  )
}
