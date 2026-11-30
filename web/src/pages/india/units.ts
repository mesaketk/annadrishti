// Plain Indian units for headline numbers. Every figure passed in comes from the API.
const fix = (v: number, d = 1) => v.toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d })

/** 354_000_000 -> "35.4 crore"; 2_900_000 -> "29 lakh"; small values in full. */
export function crore(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return '–'
  if (n >= 1e7) return `${fix(n / 1e7)} crore`
  if (n >= 1e5) return `${fix(n / 1e5, n >= 1e6 ? 0 : 1)} lakh`
  return Math.round(n).toLocaleString('en-IN')
}
/** [value, unit] pair for big-number tiles, scaled from `base` units (e.g. tonnes -> lakh t). */
export function scaled(n: number | null | undefined, unitAfter: { lakh: string; crore: string; plain: string }): [string, string] {
  if (n == null || Number.isNaN(n)) return ['–', '']
  if (n >= 1e7) return [fix(n / 1e7), unitAfter.crore]
  if (n >= 1e5) return [fix(n / 1e5), unitAfter.lakh]
  return [Math.round(n).toLocaleString('en-IN'), unitAfter.plain]
}
/** True minus sign. */
export const signedPct = (v: number | null | undefined, d = 0) => (v == null ? '–' : `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(d)}%`)
/** "by 2026-11-15" -> "15 November" */
export function leadDate(s: string | null | undefined): string | null {
  const m = s?.match(/(\d{4})-(\d{2})-(\d{2})/)
  if (!m) return null
  const dt = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]))
  return Number.isNaN(dt.getTime()) ? null : dt.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', timeZone: 'UTC' })
}
/** True when the lead string's date is before today: the headline then says "act now". */
export function leadPassed(s: string | null | undefined, now: Date = new Date()): boolean {
  const m = s?.match(/(\d{4})-(\d{2})-(\d{2})/)
  if (!m) return false
  return new Date(+m[1], +m[2] - 1, +m[3]).getTime() < new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime()
}
/** "Odisha, Karnataka and Bihar" */
export const joinList = (xs: string[]) => (xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`)
