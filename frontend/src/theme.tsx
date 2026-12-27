import { createContext, useContext, useEffect, useState } from 'react'

export type Theme = 'light' | 'gray' | 'dark'

/** The order the toggle steps through. */
export const NEXT_THEME: Record<Theme, Theme> = { light: 'gray', gray: 'dark', dark: 'light' }

interface ThemeCtx {
  theme: Theme
  toggle: () => void
}

const ThemeContext = createContext<ThemeCtx>({ theme: 'dark', toggle: () => {} })
export const useTheme = () => useContext(ThemeContext)

function initialTheme(): Theme {
  const attr = document.documentElement.getAttribute('data-theme')
  return attr === 'light' || attr === 'gray' ? attr : 'dark'
}

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setTheme] = useState<Theme>(initialTheme)

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    try { localStorage.setItem('theme', theme) } catch { /* private mode */ }
  }, [theme])

  const toggle = () => setTheme(t => NEXT_THEME[t])
  return <ThemeContext.Provider value={{ theme, toggle }}>{children}</ThemeContext.Provider>
}
