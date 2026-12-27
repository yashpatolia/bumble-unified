import { useMemo } from 'react'
import type { LevelTrendPoint } from '../types'
import { AreaChart, type Slot } from './AreaChart'
import { daySlots } from '../lib/days'

/** Guild average Skyblock level per day (`days` 0 = all time). */
export function LevelTrendChart({ points, days }: { points: LevelTrendPoint[]; days: number }) {
  const slots: Slot[] = useMemo(() => daySlots(points.map(p => [p.t, p.avg]), days), [points, days])

  if (slots.filter(s => s.value != null).length < 2) {
    return <div className="chart-empty">Level history builds up one snapshot per member per day, so this graph needs a couple of days of data.</div>
  }
  const last = slots.length - 1
  const ticks = Array.from(new Set([0, 1, 2, 3, 4].map(k => Math.floor(last * k / 4))))
  return <AreaChart slots={slots} xTicks={ticks} yMode="fit" unit="avg level" decimals={2} ariaLabel="Average Skyblock level over time" />
}
