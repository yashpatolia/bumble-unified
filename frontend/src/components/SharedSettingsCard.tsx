import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { SharedSettings } from '../types'
import { FilterLogCard } from './FilterLogCard'

const parseWords = (v: string) => Array.from(new Set(v.split(',').map(w => w.trim().replace(/\s+/g, ' ').toLowerCase()).filter(Boolean)))
// Plain character order, matching the server: a space sorts before letters.
const sortWords = (words: string[]) => [...words].sort()

/** Censored-word settings shared by both guilds (Global settings page). Each list saves on
 * its own, and saving puts it in alphabetical order. */
export function SharedSettingsCard({ canEdit }: { canEdit: boolean }) {
  const [data, setData] = useState<SharedSettings | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)

  useEffect(() => {
    api.sharedSettings().then(setData).catch(e => setLoadError(e instanceof Error ? e.message : 'Failed to load settings'))
  }, [])

  if (loadError) return <p className="error-text">{loadError}</p>
  if (!data) return <p className="text-muted">Loading...</p>

  return (
    <>
    <div className="card reveal" style={{ '--i': 4 } as React.CSSProperties}>
      <div className="card-head">
        <span className="card-title">Chat filter</span>
      </div>
      <div className="attn-fields">
        <WordList id="censor-words" label="Censored words" field="censor_words" words={data.censor_words}
          canEdit={canEdit} onSaved={setData}>
          Words of 5 letters or more also match inside longer words; shorter ones, and the common swear words the list started with, match whole words only. Matches are masked in the panel's guild chat, and messages containing one are not relayed to the other guild or sent from Discord into the game (they still show in Discord). Separate entries with commas; an entry can be a phrase with spaces, which matches as whole words.
        </WordList>
        <WordList id="automute-words" label="Auto mute list" field="automute_words" words={data.automute_words}
          canEdit={canEdit} onSaved={setData}>
          Saying one of these in guild chat, in game or from Discord, guild mutes the sender for 1 hour and logs it in the officer channel with an Unmute button. Officer chat is exempt. These words are also filtered like the list above.
        </WordList>
        <WordList id="greenlight-words" label="Green light words" field="greenlight_words" words={data.greenlight_words}
          canEdit={canEdit} onSaved={setData}>
          Words that are never blocked or auto muted, even when one of the lists above would catch them. Only the exact word counts (any capitals), so add plurals and other forms separately. A phrase allows its words only when typed together.
        </WordList>
      </div>
      {data.updated_by && data.updated_at && (
        <p className="card-sub" style={{ padding: '0 20px 14px' }}>Last changed by {data.updated_by} on {new Date(data.updated_at).toLocaleString()}.</p>
      )}
    </div>
    {canEdit && (
      <FilterLogCard greenlight={data.greenlight_words}
        onGreenlight={async word => setData(await api.addGreenlightWord(word))} />
    )}
    </>
  )
}

interface WordListProps {
  id: string
  label: string
  field: 'censor_words' | 'automute_words' | 'greenlight_words'
  words: string[]
  canEdit: boolean
  onSaved: (d: SharedSettings) => void
  children: React.ReactNode
}

function WordList({ id, label, field, words, canEdit, onSaved, children }: WordListProps) {
  const [text, setText] = useState(words.join(', '))
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)

  // A word added from the filter log joins the box, keeping any unsaved edits in it.
  const known = useRef(words)
  useEffect(() => {
    const added = words.filter(w => !known.current.includes(w))
    known.current = words
    if (added.length) setText(t => sortWords(Array.from(new Set([...parseWords(t), ...added]))).join(', '))
  }, [words])

  const parsed = parseWords(text)
  const error = parsed.some(w => !/^(?=.{2,50}$)[a-z0-9]+( [a-z0-9]+)*$/.test(w))
    ? 'Entries are 2-50 letters, digits and spaces each, separated by commas.'
    : null
  // Compared with the stored order, so a list saved before sorting existed can be saved to sort it.
  const dirty = sortWords(parsed).join(',') !== words.join(',')

  const save = async () => {
    setSaving(true)
    setSaveError(null)
    setSaved(false)
    try {
      const next = await api.saveSharedSettings({ [field]: parsed })
      onSaved(next)
      setText(next[field].join(', '))
      setSaved(true)
      setTimeout(() => setSaved(false), 4000)
    } catch (e: unknown) {
      setSaveError(e instanceof Error ? e.message : 'Save failed')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="attn-field" style={{ gridColumn: '1 / -1' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
        <label className="p-name" htmlFor={id}>{label}</label>
        {canEdit && (
          <span style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            {saved && <span className="badge badge-on">Saved</span>}
            <button className="btn btn-primary btn-sm" onClick={save} disabled={!dirty || !!error || saving}>{saving ? 'Saving...' : 'Save'}</button>
          </span>
        )}
      </div>
      <textarea id={id} className="form-input" rows={2} style={{ width: '100%', marginTop: 8, resize: 'vertical' }}
        value={text} disabled={!canEdit || saving} placeholder="word, a short phrase"
        onChange={e => { setText(e.target.value); setSaved(false) }} />
      <div className="card-sub">{children}</div>
      {(error || saveError) && <p className="error-text">{saveError ?? error}</p>}
    </div>
  )
}
