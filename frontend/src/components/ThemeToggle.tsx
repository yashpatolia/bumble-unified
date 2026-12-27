import { NEXT_THEME, useTheme } from '../theme'
import { ContrastIcon, MoonIcon, SunIcon } from './icons'

export function ThemeToggle() {
  const { theme, toggle } = useTheme()
  const next = NEXT_THEME[theme]
  const Icon = { light: SunIcon, gray: ContrastIcon, dark: MoonIcon }[next] // shows where a click goes
  return (
    <button className="icon-btn" onClick={toggle} title={`Switch to ${next} mode`} aria-label={`Switch to ${next} mode`}>
      <Icon />
    </button>
  )
}
