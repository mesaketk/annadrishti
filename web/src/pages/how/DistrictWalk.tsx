// "Follow one district": four tappable steps from rain to action, each a small picture and one big number.
// Every number is read from the district file for the selected season/scenario (never hard-coded).
import { useEffect, useState, type KeyboardEvent, type ReactNode } from 'react'
import DistrictCombobox from '../../components/DistrictCombobox'
import Link from '../../components/shell/Link'
import { outlookOf, riskAt } from '../../lib/scenario'
import { AD } from '../../lib/theme'
import type { District, PhaseId } from '../../types'
import { Glyph, type GlyphId } from './glyphs'

const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
const nf = (v: number) => Math.round(v).toLocaleString('en-IN')
/** 28185424 -> "2.8 crore" / 95489 -> "95,489" */
const big = (v: number) => (v >= 1e7 ? `${(v / 1e7).toFixed(1)} crore` : v >= 1e5 ? `${(v / 1e5).toFixed(1)} lakh` : nf(v))

type StepId = 'rain' | 'harvest' | 'risk' | 'act'
const STEPS: { id: StepId; label: string; glyph: GlyphId; tag: string; ai: boolean }[] = [
  { id: 'rain', label: 'Rain', glyph: 'rain', tag: 'IMD rainfall + El Niño outlook', ai: false },
  { id: 'harvest', label: 'Harvest', glyph: 'wheat', tag: 'AI harvest model', ai: true },
  { id: 'risk', label: 'Risk', glyph: 'thermo', tag: 'Risk score', ai: false },
  { id: 'act', label: 'Action', glyph: 'bag', tag: 'Gemini writes it for each department', ai: true },
]

/** Animate from 0 after mount / when `k` changes (CSS transitions do the motion). */
function useGrow(k: string): boolean {
  const [on, setOn] = useState(false)
  // a timer, not requestAnimationFrame: rAF is paused in background tabs and the visual would stay empty
  useEffect(() => { setOn(false); const id = setTimeout(() => setOn(true), 40); return () => clearTimeout(id) }, [k])
  return on
}

function Empty() { return <p className="m-0 text-[18px] text-ad-muted">Not available for this district.</p> }

function Rain({ d, season, phase, k }: { d: District; season: string | null; phase: PhaseId; k: string }) {
  const o = outlookOf(d, season, phase)
  const a = num(o?.rain_anom_pct)
  const grow = useGrow(k)
  if (a == null) return <Empty />
  const H = 170, now = Math.max(8, Math.min(1.5, 1 + a / 100) * H), top = Math.max(H, now)
  const bar = (h: number, color: string, label: string, sub: string) => (
    <div className="flex flex-col items-center gap-2">
      <div className="flex w-[96px] items-end" style={{ height: top }}>
        <div className="w-full rounded-t-lg transition-[height] duration-700 ease-out motion-reduce:transition-none" style={{ height: grow ? h : 0, background: color }} />
      </div>
      <div className="text-center text-sm font-semibold leading-tight">{label}<span className="block font-normal text-ad-muted">{sub}</span></div>
    </div>
  )
  return (
    <Visual
      big={Math.abs(a) < 3 ? 'About normal rain' : `${Math.round(Math.abs(a))}% ${a < 0 ? 'less' : 'more'} rain`}
      sub={o?.rain_window ? `expected ${o.rain_window}` : 'expected this season'}
      color={a < -10 ? AD.act : AD.ink}>
      <div className="flex items-end justify-center gap-8">{bar(H, AD.band, 'Normal', 'past years')}{bar(now, a < 0 ? AD.watch : AD.model, 'This season', 'outlook')}</div>
    </Visual>
  )
}

function Harvest({ d, k, keyId }: { d: District; k: string; keyId: string }) {
  const s = num(riskAt(d, keyId)?.expected_yield_shock_pct)
  const grow = useGrow(k)
  if (s == null) return <Empty />
  const lost = s < 0 ? Math.min(10, Math.max(Math.abs(s) >= 3 ? 1 : 0, Math.round(Math.abs(s) / 10))) : 0
  return (
    <Visual big={Math.abs(s) < 1 ? 'About the same harvest' : `${Math.round(Math.abs(s))}% ${s < 0 ? 'smaller' : 'bigger'} harvest`}
      sub="than a normal year" color={s < -5 ? AD.act : AD.ink}>
      <div className="grid grid-cols-5 gap-x-1 gap-y-3 sm:grid-cols-10" aria-hidden>
        {Array.from({ length: 10 }, (_, i) => {
          const gone = i >= 10 - lost
          return (
            <span key={i} className="grid h-16 w-11 place-items-center transition-[opacity,transform] duration-500 motion-reduce:transition-none"
              style={{ color: gone ? AD.act : AD.watchInk, opacity: grow ? (gone ? 0.28 : 1) : 0, transform: grow ? 'none' : 'translateY(10px)', transitionDelay: `${i * 50}ms` }}>
              <Glyph id="wheat" size={44} />
            </span>
          )
        })}
      </div>
      <p className="m-0 mt-3 text-sm text-ad-muted">Each stalk is a tenth of a normal harvest.</p>
    </Visual>
  )
}

function Gauge({ score, color, grow }: { score: number; color: string; grow: boolean }) {
  const r = 80, cx = 100, cy = 96, len = Math.PI * r
  const t = Math.max(0, Math.min(1, score / 100))
  const ang = Math.PI * (1 - (grow ? t : 0))
  return (
    <svg viewBox="0 0 200 112" className="h-auto w-[220px]" aria-hidden>
      <path d={`M${cx - r},${cy} A${r},${r} 0 0 1 ${cx + r},${cy}`} fill="none" stroke={AD.band} strokeWidth={16} strokeLinecap="round" />
      <path d={`M${cx - r},${cy} A${r},${r} 0 0 1 ${cx + r},${cy}`} fill="none" stroke={color} strokeWidth={16} strokeLinecap="round"
        strokeDasharray={len} strokeDashoffset={len * (1 - (grow ? t : 0))} style={{ transition: 'stroke-dashoffset 900ms ease-out' }} />
      <line x1={cx} y1={cy} x2={cx + (r - 26) * Math.cos(ang)} y2={cy - (r - 26) * Math.sin(ang)} stroke={AD.ink} strokeWidth={3} strokeLinecap="round" style={{ transition: 'all 900ms ease-out' }} />
      <circle cx={cx} cy={cy} r={6} fill={AD.ink} />
      <text x={cx - r} y={cy + 15} textAnchor="middle" className="fill-ad-muted text-[10px]">0</text>
      <text x={cx + r} y={cy + 15} textAnchor="middle" className="fill-ad-muted text-[10px]">100</text>
    </svg>
  )
}

function Risk({ d, k, keyId, nDistricts }: { d: District; k: string; keyId: string; nDistricts: number }) {
  const r: any = riskAt(d, keyId) // eslint-disable-line @typescript-eslint/no-explicit-any
  const grow = useGrow(k)
  const score = num(r?.score)
  if (score == null) return <Empty />
  const band = r?.band as string | undefined
  const color = band === 'high' ? AD.act : band === 'medium' ? AD.watch : AD.edge
  const rank = num(r?.actions?.priority_rank_national)
  const parts: { label: string; glyph: GlyphId; v: number | null }[] = [
    { label: 'Hit by weather', glyph: 'rain', v: num(r?.exposure) },
    { label: 'Depends on farms', glyph: 'wheat', v: num(r?.sensitivity) },
    { label: 'Hard to cope', glyph: 'heart', v: num(r?.capacity) },
  ]
  return (
    <Visual big={band === 'high' ? 'Act now' : band === 'medium' ? 'Watch' : 'Low risk'}
      sub={rank != null ? `number ${rank} of ${nDistricts} districts to help first` : 'risk this season'} color={band === 'high' ? AD.act : band === 'medium' ? AD.watchInk : AD.ink}>
      <div className="flex flex-wrap items-center gap-x-8 gap-y-4">
        <div className="flex flex-col items-center"><Gauge score={score} color={color} grow={grow} />
          <div className="-mt-1 font-display text-[30px] font-medium leading-none">{Math.round(score)}<span className="font-sans text-sm text-ad-muted"> / 100</span></div></div>
        <div className="flex min-w-[220px] flex-1 flex-col gap-3">
          {parts.map((p, i) => (
            <div key={p.label} className="grid grid-cols-[28px_minmax(0,1fr)] items-center gap-x-2.5 gap-y-1">
              <span className="row-span-2 text-ad-ink-2"><Glyph id={p.glyph} size={24} /></span>
              <span className="text-sm font-semibold">{p.label}</span>
              <span className="h-2.5 overflow-hidden rounded-full bg-ad-band">
                <span className="block h-full rounded-full bg-ad-ink transition-[width] duration-700 ease-out motion-reduce:transition-none"
                  style={{ width: grow && p.v != null ? `${Math.round(p.v * 100)}%` : 0, transitionDelay: `${150 + i * 120}ms` }} />
              </span>
            </div>
          ))}
        </div>
      </div>
    </Visual>
  )
}

function Act({ d, k, keyId }: { d: District; k: string; keyId: string }) {
  const a: any = riskAt(d, keyId)?.actions // eslint-disable-line @typescript-eslint/no-explicit-any
  const grow = useGrow(k)
  const all: { glyph: GlyphId; v: number | null; unit: string; what: string }[] = [
    { glyph: 'bag', v: num(a?.pulses_preposition_t), unit: 't', what: 'pulses to ration shops' },
    { glyph: 'store', v: num(a?.grain_preposition_t), unit: 't', what: 'grain to move in' },
    { glyph: 'child', v: num(a?.anganwadi_children), unit: '', what: 'children for extra anganwadi meals' },
    { glyph: 'people', v: num(a?.mgnrega_persondays), unit: '', what: 'NREGA work days this year' },
    { glyph: 'wheat', v: num(a?.seed_bank_ha), unit: 'ha', what: 'of short-duration seed' },
  ]
  const tiles = all.filter((t) => t.v != null && t.v > 0)
  if (!tiles.length) return <Empty />
  return (
    <Visual big="What to do" sub="each department gets its own list" color={AD.ink}>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {tiles.slice(0, 6).map((t, i) => (
          <div key={t.what} className="flex flex-col gap-1 rounded-xl border border-ad-rule bg-ad-paper p-3 transition-[opacity,transform] duration-500 motion-reduce:transition-none"
            style={{ opacity: grow ? 1 : 0, transform: grow ? 'none' : 'translateY(8px)', transitionDelay: `${i * 80}ms` }}>
            <span className="text-ad-ink-2"><Glyph id={t.glyph} size={26} /></span>
            <span className="font-display text-[24px] font-medium leading-none">{big(t.v!)}{t.unit && <span className="font-sans text-sm"> {t.unit}</span>}</span>
            <span className="text-[13px] leading-snug text-ad-muted">{t.what}</span>
          </div>
        ))}
      </div>
      <div className="mt-4 flex flex-wrap gap-2.5">
        <Link href={`/farmer/ask?lgd=${d.lgd}`} className="inline-flex min-h-[48px] items-center gap-2 rounded-full bg-ad-model px-5 font-semibold text-white no-underline"><Glyph id="speaker" size={20} />Hear what a farmer hears</Link>
        <Link href={`/district/${d.lgd}`} className="inline-flex min-h-[48px] items-center rounded-full border border-ad-ink px-5 font-semibold text-ad-ink no-underline">Open {d.district} →</Link>
      </div>
    </Visual>
  )
}

function Visual({ big: headline, sub, color, children }: { big: string; sub: string; color: string; children: ReactNode }) {
  return (
    <div className="grid gap-6 md:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] md:items-center md:gap-10">
      <div>
        <div className="font-display text-[clamp(34px,4.4vw,56px)] font-medium leading-[1.02]" style={{ color }}>{headline}</div>
        <div className="mt-2 text-[18px] text-ad-ink-2">{sub}</div>
      </div>
      <div className="min-w-0">{children}</div>
    </div>
  )
}

export default function DistrictWalk({ d, quick, onPick, season, phase, keyId, nDistricts }: {
  d: District | null; quick: District[]; onPick: (lgd: number) => void
  season: string | null; phase: PhaseId; keyId: string; nDistricts: number
}) {
  const [step, setStep] = useState(0)
  const k = `${d?.lgd}-${step}-${keyId}`
  const cur = STEPS[step]
  const go = (i: number) => setStep(Math.max(0, Math.min(STEPS.length - 1, i)))
  const onKey = (e: KeyboardEvent) => {
    if (e.key === 'ArrowRight') { e.preventDefault(); go(step + 1) }
    if (e.key === 'ArrowLeft') { e.preventDefault(); go(step - 1) }
  }

  return (
    <div className="rounded-2xl border border-ad-rule bg-ad-card p-4 sm:p-7">
      <div className="flex flex-wrap items-center gap-2.5">
        {quick.map((q) => (
          <button key={q.lgd} type="button" onClick={() => onPick(q.lgd)} aria-pressed={q.lgd === d?.lgd}
            className={`min-h-[44px] rounded-full border px-4 text-[15px] font-semibold ${q.lgd === d?.lgd ? 'border-ad-ink bg-ad-ink text-ad-card' : 'border-ad-edge bg-ad-paper text-ad-ink hover:border-ad-ink'}`}>
            {q.district}
          </button>
        ))}
        <div className="min-w-[220px] flex-1 sm:max-w-[320px]">
          <DistrictCombobox value={null} onPick={onPick} clearOnPick label="Any district" placeholder="Type a name…" ariaLabel="Pick any district" fieldBg={AD.card} />
        </div>
      </div>

      {/* step rail */}
      <div role="tablist" aria-label="Steps" onKeyDown={onKey} className="relative mt-6 grid grid-cols-4">
        <span aria-hidden className="absolute left-[12.5%] right-[12.5%] top-[27px] h-[3px] rounded bg-ad-band" />
        <span aria-hidden className="absolute left-[12.5%] top-[27px] h-[3px] rounded bg-ad-ink transition-[width] duration-500 motion-reduce:transition-none" style={{ width: `${(step / (STEPS.length - 1)) * 75}%` }} />
        {STEPS.map((s, i) => {
          const on = i === step, done = i < step
          return (
            <button key={s.id} type="button" role="tab" aria-selected={on} tabIndex={on ? 0 : -1} onClick={() => go(i)}
              className="relative flex flex-col items-center gap-1.5 rounded-xl py-1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-ad-model">
              <span className={`grid h-14 w-14 place-items-center rounded-full border-2 transition-colors duration-300 ${on ? (s.ai ? 'border-ad-model bg-ad-model text-white' : 'border-ad-ink bg-ad-ink text-ad-card') : done ? 'border-ad-ink bg-ad-card text-ad-ink' : 'border-ad-rule bg-ad-card text-ad-muted'}`}>
                <Glyph id={s.glyph} size={26} />
              </span>
              <span className={`text-[14px] font-semibold ${on ? 'text-ad-ink' : 'text-ad-muted'}`}>{s.label}</span>
            </button>
          )
        })}
      </div>

      <div role="tabpanel" aria-label={cur.label} className="mt-6 min-h-[300px]">
        {!d ? <p className="m-0 text-ad-muted">Loading…</p> : (
          <>
            {cur.id === 'rain' && <Rain d={d} season={season} phase={phase} k={k} />}
            {cur.id === 'harvest' && <Harvest d={d} k={k} keyId={keyId} />}
            {cur.id === 'risk' && <Risk d={d} k={k} keyId={keyId} nDistricts={nDistricts} />}
            {cur.id === 'act' && <Act d={d} k={k} keyId={keyId} />}
          </>
        )}
      </div>

      <div className="mt-5 flex items-center justify-between gap-3 border-t border-ad-rule pt-4">
        <span className={`inline-flex items-center gap-2 rounded-md px-2 py-1 text-[12px] font-bold tracking-[0.06em] ${cur.ai ? 'bg-ad-model text-white' : 'border border-ad-ink text-ad-ink'}`}>
          {cur.ai ? 'AI' : 'DATA'}<span className="font-medium normal-case tracking-normal">{cur.tag}</span>
        </span>
        <div className="flex gap-2">
          <button type="button" onClick={() => go(step - 1)} disabled={step === 0} aria-label="Previous step"
            className="grid h-12 w-12 place-items-center rounded-full border border-ad-edge text-xl disabled:opacity-30">←</button>
          <button type="button" onClick={() => go(step + 1)} disabled={step === STEPS.length - 1} aria-label="Next step"
            className="grid h-12 w-12 place-items-center rounded-full bg-ad-ink text-xl text-ad-card disabled:opacity-30">→</button>
        </div>
      </div>
    </div>
  )
}

