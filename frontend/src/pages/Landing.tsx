import { GuestButton } from '../components/GuestButton'
import { ThemeToggle } from '../components/ThemeToggle'

// Sample chat only; nothing here is real guild data or a real message.
const SAMPLE_CHAT = [
  { from: 'BK', name: 'PixelFern', text: 'anyone up for m7?' },
  { from: 'BU', name: 'MossyKai', text: 'i can, need a tank' },
  { from: 'DC', name: 'nova', text: 'save me a spot' },
  { from: 'BK', name: 'PixelFern', text: '.cata MossyKai', kind: 'cmd' },
  { from: 'BK', name: 'Bumble', text: 'MossyKai: Catacombs 48.2', kind: 'reply' },
]

const ENDS = [
  { title: 'Kindergarten', note: 'In game' },
  { title: 'Discord', note: 'Bridge channel' },
  { title: 'University', note: 'In game' },
]

const FACTS = [
  { title: 'Stats from guild chat', desc: 'Level, net worth, dungeons and slayers with a dot command.' },
  { title: 'Ranks that keep up', desc: 'Promotions follow your Skyblock level without anyone asking.' },
  { title: 'Dye drops', desc: 'Chatting can unlock a dye, which you can wear as a Discord colour.' },
]

const step = (i: number) => ({ '--i': i }) as React.CSSProperties

export default function Landing() {
  return (
    <div className="landing">
      <header className="landing-bar">
        <span className="brand" style={{ padding: 0 }}>Bumble</span>
        <div className="head-actions">
          <ThemeToggle />
          <a href="/auth/discord" className="btn btn-primary">Sign in</a>
        </div>
      </header>

      <main className="landing-main">
        <h1 className="landing-title reveal">Two guilds.<br />One chat.</h1>
        <p className="landing-sub reveal" style={step(1)}>
          Bumble carries guild chat between Bumble Kindergarten, Bumble University and Discord, so nobody has to pick a side to join the conversation.
        </p>
        <div className="landing-cta reveal" style={step(2)}>
          <a href="/auth/discord" className="btn btn-discord">
              <svg width="20" height="20" viewBox="0 0 127.14 96.36" fill="currentColor" aria-hidden="true">
                <path d="M107.7,8.07A105.15,105.15,0,0,0,81.47,0a72.06,72.06,0,0,0-3.36,6.83A97.68,97.68,0,0,0,49,6.83,72.37,72.37,0,0,0,45.64,0,105.89,105.89,0,0,0,19.39,8.09C2.79,32.65-1.71,56.6.54,80.21h0A105.73,105.73,0,0,0,32.71,96.36,77.7,77.7,0,0,0,39.6,85.25a68.42,68.42,0,0,1-10.85-5.18c.91-.66,1.8-1.34,2.66-2a75.57,75.57,0,0,0,64.32,0c.87.71,1.76,1.39,2.66,2a68.68,68.68,0,0,1-10.87,5.19,77,77,0,0,0,6.89,11.1A105.25,105.25,0,0,0,126.6,80.22h0C129.24,52.84,122.09,29.11,107.7,8.07ZM42.45,65.69C36.18,65.69,31,60,31,53s5-12.74,11.43-12.74S54,46,53.89,53,48.84,65.69,42.45,65.69Zm42.24,0C78.41,65.69,73.25,60,73.25,53s5-12.74,11.44-12.74S96.23,46,96.12,53,91.08,65.69,84.69,65.69Z" />
              </svg>
            Continue with Discord
          </a>
          <GuestButton />
        </div>
        <p className="card-sub reveal" style={{ marginTop: 12, ...step(2) }}>Guests can look around but cannot change anything.</p>
        {import.meta.env.DEV && (
          <button className="btn btn-ghost btn-sm" style={{ marginTop: 10 }} onClick={() => { localStorage.setItem('dev_bypass', '1'); window.location.href = '/' }}>
            Skip login (dev only)
          </button>
        )}

        <div className="relay" role="img" aria-label="Example: the same messages appearing in Kindergarten, Discord and University">
          {ENDS.map((end, n) => (
            <div key={end.title} className="relay-part">
              {n > 0 && <div className="relay-wire"><i /><i /></div>}
              <div className="card">
                <div className="relay-head">
                  <span className="card-title">{end.title}</span>
                  <span className="card-sub">{end.note}</span>
                </div>
                <div className="relay-feed">
                  {SAMPLE_CHAT.map((m, i) => (
                    <div key={i} className="relay-line reveal" style={step(4 + i * 4)}>
                      <span className="relay-tag">{m.from}</span>
                      <b>{m.name}</b>
                      <span className={m.kind ? `relay-${m.kind}` : undefined}>{m.text}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ))}
        </div>
        <p className="card-sub" style={{ marginTop: 10 }}>Example conversation</p>

        <div className="landing-facts reveal" style={step(6)}>
          {FACTS.map(f => (
            <div key={f.title}>
              <h3>{f.title}</h3>
              <p>{f.desc}</p>
            </div>
          ))}
        </div>
      </main>

      <footer className="landing-foot">
        <span>Bumble Kindergarten and Bumble University, Hypixel Skyblock</span>
        <a href="/auth/discord" style={{ fontWeight: 700 }}>Sign in</a>
      </footer>
    </div>
  )
}
