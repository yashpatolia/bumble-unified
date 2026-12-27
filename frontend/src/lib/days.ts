const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

/** One chart slot per day up to today, from [YYYY-MM-DD, value] points. `days` 0 starts at the
 * first point (all time). Days without a point are gaps. */
export function daySlots(points: (readonly [string, number])[], days: number): { label: string; value: number | null }[] {
  const byDay = new Map(points)
  const today = new Date()
  let count = days
  if (!count) {
    if (points.length === 0) return []
    const [y, m, d] = points[0][0].split('-').map(Number)
    count = Math.max(1, Math.round((Date.UTC(today.getFullYear(), today.getMonth(), today.getDate()) - Date.UTC(y, m - 1, d)) / 86400000) + 1)
  }
  return Array.from({ length: count }, (_, i) => {
    const d = new Date(today.getFullYear(), today.getMonth(), today.getDate() - (count - 1 - i))
    const iso = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
    const year = count > 365 ? ` ${d.getFullYear()}` : ''
    return { label: `${MONTHS[d.getMonth()]} ${d.getDate()}${year}`, value: byDay.get(iso) ?? null }
  })
}
