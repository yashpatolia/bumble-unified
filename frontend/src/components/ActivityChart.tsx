import { useMemo } from 'react'
import type { ActivityPoint } from '../types'
import { AreaChart, type Slot } from './AreaChart'
import { daySlots } from '../lib/days'

const HOURS = 24

/** Members online: by hour for the last 24h (range 1), else the peak of each day (range 30, 90,
 * or 0 for everything recorded). */
export function ActivityChart({ points, range }: { points: ActivityPoint[]; range: number }) {
  const slots: Slot[] = useMemo(() => {
    if (range !== 1) return daySlots(points.map(p => [p.t, p.online]), range)
    const end = new Date()
    end.setMinutes(0, 0, 0)
    const byHour = new Map(points.map(p => {
      const d = new Date(p.t)
      d.setMinutes(0, 0, 0)
      return [d.getTime(), p.online] as const
    }))
    return Array.from({ length: HOURS }, (_, i) => {
      const time = new Date(end.getTime() - (HOURS - 1 - i) * 3600000)
      return { label: `${String(time.getHours()).padStart(2, '0')}:00`, value: byHour.get(time.getTime()) ?? null }
    })
  }, [points, range])

  if (slots.every(s => s.value == null)) {
    return (
      <div className="chart-empty">
        No activity recorded yet. The bot samples who is online every 10 minutes, so the graph fills in shortly after it connects.
      </div>
    )
  }
  const last = slots.length - 1
  const ticks = range === 1 ? [0, 6, 12, 18, 23] : Array.from(new Set([0, 1, 2, 3, 4].map(k => Math.floor(last * k / 4))))
  return <AreaChart slots={slots} xTicks={ticks} yMode="zero" unit="online" ariaLabel={range === 1 ? 'Members online by hour' : 'Peak members online by day'} />
}
