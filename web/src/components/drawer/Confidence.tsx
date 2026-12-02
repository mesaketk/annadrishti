// Confidence in the band and the reason behind each action. Both come from the data (risk[key].confidence and
// risk[key].actions_why); nothing is computed here, and nothing renders when the data is absent.
import { useId, useState } from 'react'
import { useStore } from '../../lib/store'
import { useScenario } from '../../lib/useScenario'
import type { ActionWhy, Confidence, Risk } from '../../types'

const LEVELS: Record<string, { word: string; dot: string }> = {
  high: { word: 'high', dot: 'bg-ad-low' },
  medium: { word: 'medium', dot: 'bg-ad-watch' },
  low: { word: 'low', dot: 'bg-ad-act' },
}
const FOCUS = 'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ad-model'
const strs = (v: unknown): string[] => (Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string' && !!x.trim()) : [])

/** "Confidence: high" with the reasons on tap. Renders nothing without a recognised level. */
export function ConfidenceBadge({ r, className = '' }: { r: Risk | null | undefined; className?: string }) {
  const c: Confidence | null | undefined = r?.confidence
  const id = useId()
  const kpis = useStore((s) => s.kpis)
  const { season } = useScenario()
  const [open, setOpen] = useState(false)
  const lv = typeof c?.level === 'string' ? LEVELS[c.level] : undefined
  if (!c || !lv) return null
  const reasons = strs(c.reasons)
  const rawFlags = c.data_flags
  const flags = Array.isArray(rawFlags) ? strs(rawFlags) : rawFlags && typeof rawFlags === 'object' ? Object.keys(rawFlags) : []
  const meta = (kpis as unknown as { confidence_meta?: { season_note?: Record<string, { text?: unknown }> } } | null)?.confidence_meta?.season_note
  const sk = /rabi/i.test(season ?? '') ? 'rabi' : 'kharif'
  const note = typeof meta?.[sk]?.text === 'string' ? (meta[sk].text as string) : null
  const body = reasons.length > 0 || flags.length > 0 || !!note
  return (
    <div className={className} data-testid="confidence">
      <button type="button" aria-expanded={body ? open : undefined} aria-controls={body ? id : undefined} disabled={!body} onClick={() => setOpen((o) => !o)}
        className={`inline-flex min-h-[44px] items-center gap-2 rounded-full border border-ad-edge bg-ad-card px-3.5 text-[15px] font-medium text-ad-ink ${FOCUS} ${body ? 'hover:bg-ad-band' : ''}`}>
        <span aria-hidden className={`h-2.5 w-2.5 rounded-full ${lv.dot}`} />
        Confidence: {lv.word}
        {body && <span aria-hidden className={`text-[13px] transition-transform motion-reduce:transition-none ${open ? 'rotate-180' : ''}`}>⌄</span>}
      </button>
      {body && open && (
        <div id={id} className="mt-2 max-w-[520px] rounded-xl border border-ad-rule bg-ad-card p-3 text-[15px] leading-snug text-ad-ink-2">
          {reasons.length > 0 && <ul className="m-0 list-disc space-y-1 pl-5">{reasons.map((x) => <li key={x}>{x}</li>)}</ul>}
          {note && <p className="m-0 mt-2 text-[13px] text-ad-muted">{note}</p>}
          {flags.length > 0 && <p className="m-0 mt-2 text-[13px] text-ad-muted">Data notes: {flags.join(', ').replace(/_/g, ' ')}</p>}
        </div>
      )}
    </div>
  )
}

const SUFFIX = /_(t|ha|persondays|pd|children|farmers|flag)$/
/** Find the `actions_why` entry for an action field name (exact, then without a unit suffix). */
export function whyFor(r: Risk | null | undefined, key: string | undefined): ActionWhy | null {
  const m = r?.actions_why
  if (!m || !key) return null
  const e = m[key] ?? m[key.replace(SUFFIX, '')] ?? Object.entries(m).find(([k]) => k.replace(SUFFIX, '') === key.replace(SUFFIX, ''))?.[1]
  return e && typeof e.why === 'string' && e.why.trim() ? e : null
}

const label = (k: string) => k.replace(/_/g, ' ').replace(/\s+/g, ' ').trim()
const show = (v: unknown): string | null => {
  if (typeof v === 'number' && Number.isFinite(v)) return Math.abs(v) >= 1000 ? Math.round(v).toLocaleString('en-IN') : String(Math.round(v * 100) / 100)
  if (typeof v === 'string' && v.trim()) return v
  if (typeof v === 'boolean') return v ? 'yes' : 'no'
  return null
}

/** "Why: ..." with the driving numbers underneath. */
export function ActionWhyLine({ w, className = '' }: { w: ActionWhy | null; className?: string }) {
  if (!w) return null
  const inputs = Object.entries(w.inputs ?? {}).map(([k, v]) => [k, show(v)] as const).filter((x): x is readonly [string, string] => x[1] != null)
  return (
    <div className={`text-[15px] leading-snug text-ad-ink-2 ${className}`} data-testid="action-why">
      <span className="font-semibold text-ad-ink">Why: </span>{w.why}
      {inputs.length > 0 && (
        <ul className="m-0 mt-1 flex list-none flex-wrap gap-x-4 gap-y-0.5 p-0 text-[13px] text-ad-muted">
          {inputs.map(([k, v]) => <li key={k}>{label(k)}: <b className="font-semibold text-ad-ink-2">{v}</b></li>)}
        </ul>
      )}
      {w.formula && <div className="mt-1 text-[13px] text-ad-muted">How: {w.formula}</div>}
    </div>
  )
}
