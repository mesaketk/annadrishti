// "How it works" (/how): explore by tapping, not reading. Graph + model facts: lib/lineage.ts; diagram: FlowDiagram;
// one-district walk-through: DistrictWalk. Every number shown comes from the loaded artifacts (kpis / districts).
// The previous three-column version is kept in HowPageClassic.tsx (not routed).
import { useEffect, useMemo, useRef, useState } from 'react'
import Link from '../../components/shell/Link'
import { getActions } from '../../lib/api'
import { AI_MODEL_COUNT, DATASET_COUNT, OUTPUTS, type FactCtx, type SourceId } from '../../lib/lineage'
import { dominantPhase, globalKey, outlookOf, riskAt } from '../../lib/scenario'
import { useStore } from '../../lib/store'
import type { District } from '../../types'
import DistrictWalk from './DistrictWalk'
import FlowDiagram from './FlowDiagram'
import { Glyph, type GlyphId } from './glyphs'

const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
const KICK = 'm-0 text-[13px] font-semibold uppercase tracking-[0.08em]'

/** Top national districts for the outlook scenario (first rows of /api/actions). */
function useTopDistricts(n = 3): number[] {
  const { districts, kpis, season, mock } = useStore()
  const [lgds, setLgds] = useState<number[]>([])
  const phase = useMemo(() => dominantPhase(kpis, season, districts), [kpis, season, districts])
  useEffect(() => {
    let live = true
    if (!kpis || !districts.length) return
    getActions(season, phase, districts, kpis, mock)
      .then((r) => { if (live) setLgds(r.rows.slice(0, n).map((x) => x.lgd)) })
      .catch(() => { if (live) setLgds([]) })
    return () => { live = false }
  }, [districts, kpis, season, phase, mock, n])
  return lgds
}

/** Counts up to `to` once visible (respects reduced motion). */
function CountUp({ to }: { to: number }) {
  const [v, setV] = useState(0)
  const ref = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    const reduced = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches
    if (reduced || !to) { setV(to); return }
    let raf = 0
    const run = () => {
      const t0 = performance.now()
      const tick = (t: number) => { const p = Math.min(1, (t - t0) / 900); setV(Math.round(to * (1 - Math.pow(1 - p, 3)))); if (p < 1) raf = requestAnimationFrame(tick) }
      raf = requestAnimationFrame(tick)
    }
    const el = ref.current
    if (!el || typeof IntersectionObserver !== 'function') { run(); return () => cancelAnimationFrame(raf) }
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { io.disconnect(); run() } })
    io.observe(el)
    return () => { io.disconnect(); cancelAnimationFrame(raf) }
  }, [to])
  return <span ref={ref} className="tabular-nums">{v.toLocaleString('en-IN')}</span>
}

const OUT_GLYPH: Record<string, GlyphId> = { map: 'map', brief: 'brief', farmer: 'farmer' }
const OUT_HINT: Record<string, string> = { map: 'Which districts need help first', brief: 'What each department should do', farmer: 'Ask by voice, in your language' }

export default function HowPage(_props: Record<string, unknown>) {
  const { kpis, districts, byLgd, season } = useStore()
  const top = useTopDistricts(3)
  const [picked, setPicked] = useState<number | null>(null)
  const phase = useMemo(() => dominantPhase(kpis, season, districts), [kpis, season, districts])
  const keyId = useMemo(() => globalKey(districts, season, phase), [districts, season, phase])
  const seasonLabel = (kpis?.outlook?.seasons?.find((s) => s.id === season)?.label ?? '').split(/[  ]/)[0] || 'season'
  const lead: District | null = top[0] != null ? byLgd.get(top[0]) ?? null : null
  const d: District | null = (picked != null ? byLgd.get(picked) : undefined) ?? lead
  const quick = top.map((l) => byLgd.get(l)).filter((x): x is District => !!x)
  if (d && !quick.some((q) => q.lgd === d.lgd)) quick.push(d)

  const ctx: FactCtx = { kpis, d, scenarioKey: keyId, seasonLabel }

  // a live value for the selected data source, about the district being followed
  const srcValue = (s: SourceId): string | null => {
    if (!d) return null
    const any = d as any // eslint-disable-line @typescript-eslint/no-explicit-any
    if (s === 'imd') { const a = num(outlookOf(d, season, phase)?.rain_anom_pct); return a == null ? null : `${d.district}: ${Math.round(Math.abs(a))}% ${a < 0 ? 'less' : 'more'} rain expected` }
    if (s === 'chirps') { const a = num(any.climate?.live?.chirps_30d_anom_pct); return a == null ? null : `${d.district}, last 30 days: ${Math.round(Math.abs(a))}% ${a < 0 ? 'less' : 'more'} rain` }
    if (s === 'enso') { const p = num((kpis as any)?.enso?.p_by_season?.[season ?? '']?.elnino); return p == null ? null : `${Math.round(p * 100)}% chance of El Niño this ${seasonLabel}` } // eslint-disable-line @typescript-eslint/no-explicit-any
    if (s === 'crops') { const v = num(riskAt(d, keyId)?.expected_yield_shock_pct); return v == null ? null : `${d.district}: harvest ${Math.round(Math.abs(v))}% ${v < 0 ? 'lower' : 'higher'} this ${seasonLabel}` }
    if (s === 'nfhs') { const v = num(any.nutrition?.nfhs6?.stunting) ?? num(any.nutrition?.nfhs5?.stunting); return v == null ? null : `${d.district}: ${Math.round(v)}% of young children stunted` }
    if (s === 'census') { const v = num(any.population_2026); return v == null ? null : `${d.district}: ${(v / 1e5).toFixed(1)} lakh people` }
    return null
  }

  return (
    <div className="mx-auto flex max-w-[1360px] flex-col gap-14 px-4 py-10 sm:px-10 lg:py-14">
      <header className="flex flex-col gap-7">
        <div>
          <p className={`${KICK} text-ad-act`}>How AnnaDrishti works</p>
          <h1 className="m-0 mt-2 max-w-[18ch] font-display text-[clamp(36px,5.4vw,64px)] font-medium leading-[1.02] tracking-[-0.02em] text-ad-ink">
            From public data to a voice in the field.
          </h1>
        </div>
        <div className="grid max-w-[760px] grid-cols-3 gap-3">
          {([[DATASET_COUNT, 'public datasets', 'rain'], [AI_MODEL_COUNT, 'AI models', 'spark'], [districts.length, 'districts', 'map']] as [number, string, GlyphId][]).map(([v, l, g]) => (
            <div key={l} className="flex flex-col gap-1 rounded-2xl border border-ad-rule bg-ad-card p-4">
              <span className={l === 'AI models' ? 'text-ad-model' : 'text-ad-ink-2'}><Glyph id={g} size={26} /></span>
              <span className="font-display text-[clamp(30px,4vw,44px)] font-medium leading-none"><CountUp to={v} /></span>
              <span className="text-[14px] text-ad-muted">{l}</span>
            </div>
          ))}
        </div>
      </header>

      <section aria-labelledby="how-flow" className="flex flex-col gap-4">
        <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
          <h2 id="how-flow" className="m-0 font-display text-[clamp(26px,3vw,36px)] font-medium">Follow the data</h2>
          <p className="m-0 text-[16px] text-ad-muted">Tap a source, a model or a person.</p>
        </div>
        <FlowDiagram ctx={ctx} srcValue={srcValue} />
      </section>

      <section aria-labelledby="how-walk" className="flex flex-col gap-4">
        <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
          <h2 id="how-walk" className="m-0 font-display text-[clamp(26px,3vw,36px)] font-medium">Follow one district</h2>
          <p className="m-0 text-[16px] text-ad-muted">Rain → harvest → risk → action. Tap the steps.</p>
        </div>
        <DistrictWalk d={d} quick={quick} onPick={setPicked} season={season} phase={phase} keyId={keyId} nDistricts={districts.length} />
      </section>

      <section aria-labelledby="how-people" className="flex flex-col gap-4">
        <h2 id="how-people" className="m-0 font-display text-[clamp(26px,3vw,36px)] font-medium">Who it is for</h2>
        <div className="grid gap-3 sm:grid-cols-3">
          {OUTPUTS.map((o) => (
            <Link key={o.id} href={o.href}
              className="group flex min-h-[150px] flex-col gap-3 rounded-2xl border border-ad-rule bg-ad-card p-5 text-ad-ink no-underline transition-colors hover:border-ad-ink">
              <span className={`grid h-14 w-14 place-items-center rounded-full ${o.id === 'farmer' ? 'bg-ad-model text-white' : 'bg-ad-ink text-ad-card'}`}><Glyph id={OUT_GLYPH[o.id]} size={28} /></span>
              <span className="font-display text-[24px] leading-tight">{o.who}</span>
              <span className="text-[15px] text-ad-muted">{OUT_HINT[o.id]}</span>
              <span className="mt-auto text-[15px] font-semibold group-hover:underline">Open →</span>
            </Link>
          ))}
        </div>
        <p className="m-0 text-[14px] text-ad-muted">All data is public. Numbers are scenarios built from past years, not exact forecasts.</p>
      </section>
    </div>
  )
}
