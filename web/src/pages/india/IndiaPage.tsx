import { useLayoutEffect, useMemo, useRef, useState, type CSSProperties } from 'react'
import { useStore } from '../../lib/store'
import { useScenario } from '../../lib/useScenario'
import ActFirst from './ActFirst'
import AskBox from './AskBox'
import Headline, { topStates } from './Headline'
import MapCard, { type MapTab } from './MapCard'
import Prepare, { type TotalsWhy } from './Prepare'
import { useIndiaActions } from './useIndiaActions'
import { signedPct } from './units'

/** Pixels above `el` (app header + scenario line + page padding), kept current on resize, so the first screen can fill the rest. */
function useTopOffset() {
  const ref = useRef<HTMLDivElement>(null)
  const [top, setTop] = useState<number | null>(null)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const measure = () => setTop(Math.round(el.getBoundingClientRect().top + window.scrollY))
    measure()
    const ro = typeof ResizeObserver === 'function' ? new ResizeObserver(measure) : null
    ro?.observe(document.body)
    window.addEventListener('resize', measure)
    return () => { ro?.disconnect(); window.removeEventListener('resize', measure) }
  }, [])
  return { ref, top }
}

export default function IndiaPage() {
  const fit = useTopOffset()
  const kpis = useStore((s) => s.kpis)
  const { season, phase, seasonObj } = useScenario()
  const { data, status, retry, sums, gkey } = useIndiaActions()
  const [tab, setTab] = useState<MapTab>('risk')
  const [highlight, setHighlight] = useState<number[] | null>(null)
  const rows = data?.rows ?? null

  const totals = useMemo(() => ({ ...sums, ...(data?.totals ?? {}), ...(kpis?.actions_total?.[gkey] ?? {}) }), [sums, data, kpis, gkey])
  const suggestions = useMemo(() => {
    const top = rows ? topStates(rows, 1)[0]?.state : null
    return [
      'Where are most children at risk?',
      top ? `Which ${top} districts need pulses first?` : 'Which districts need pulses first?',
      'What changes in a normal year?',
    ]
  }, [rows])

  const showOnMap = (l: number[] | null) => {
    setHighlight(l && l.length ? l : null)
    setTab('risk')
    if (l?.length) document.getElementById('where')?.scrollIntoView({ block: 'start', behavior: window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  }

  const national = kpis && season ? (kpis.by_season_scenario?.[season]?.[phase]?.national_expected_shock_pct ?? null) : null
  const pool = kpis?.central_pool
  const enso = kpis?.enso

  return (
    <div className="min-h-0 flex-1 overflow-y-auto bg-ad-paper text-ad-ink">
      <main className="mx-auto max-w-[1360px] px-5 pb-10 pt-6 sm:px-10">
        {/* First screen: headline + map + ranked list fit the viewport on laptops (lg+), so the whole map shows without scrolling. */}
        <div ref={fit.ref} className="flex flex-col lg:h-[calc(100dvh-var(--ad-chrome))] lg:min-h-[500px]" style={{ '--ad-chrome': `${(fit.top ?? 166) + 16}px` } as CSSProperties}>
        <Headline rows={rows} />

        <div className="mt-5 grid min-h-0 flex-1 items-stretch gap-6 lg:grid-cols-[minmax(0,1.75fr)_minmax(340px,1fr)] xl:gap-8">
          <MapCard tab={tab} setTab={setTab} highlight={highlight} clearHighlight={() => setHighlight(null)} />

          <section aria-labelledby="first" className="min-h-0 lg:overflow-y-auto lg:pr-1">
            <div className="flex flex-wrap items-baseline justify-between gap-3">
              <h2 id="first" className="font-display text-[24px] font-medium">Act first</h2>
              <span className="text-[14px] text-ad-muted">Ranked by risk{seasonObj ? `, ${seasonObj.label}` : ', this season'}</span>
            </div>
            {status === 'loading' && !rows && (
              <div className="mt-4 space-y-3" aria-busy="true" aria-label="Loading the ranked list">
                {Array.from({ length: 8 }).map((_, i) => <div key={i} className="h-11 animate-pulse rounded bg-ad-band motion-reduce:animate-none" />)}
              </div>
            )}
            {status === 'error' && (
              <div role="alert" className="mt-4 rounded-xl border border-ad-act/40 p-4">
                <p className="font-semibold">Couldn’t load the ranked list</p>
                <button type="button" onClick={retry} className="mt-2 inline-flex min-h-[44px] items-center rounded-lg border border-ad-ink px-4 font-medium">Try again</button>
              </div>
            )}
            {rows && <ActFirst rows={rows} />}
            <AskBox suggestions={suggestions} onShowOnMap={showOnMap} shownCount={highlight?.length ?? 0} />
          </section>
        </div>
        </div>

        {rows && <Prepare totals={totals} gkey={gkey} rows={rows} why={(kpis as { actions_total_why?: Record<string, TotalsWhy> } | null)?.actions_total_why?.[gkey] ?? null} />}

        <section aria-label="Context" className="mt-14 grid gap-6 text-[15px] [grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr))]">
          {national != null && <div className="border-t border-ad-rule pt-3.5"><b className="font-semibold">Harvest vs usual:</b> {signedPct(national, 1)} across India in this scenario. The loss is concentrated, not spread evenly.</div>}
          {pool && <div className="border-t border-ad-rule pt-3.5"><b className="font-semibold">Central grain stock:</b> {pool.total_lmt.toLocaleString('en-IN', { maximumFractionDigits: 1 })} lakh tonnes, about {Math.round(pool.months_of_offtake)} months of ration supply (FCI, {pool.date}).</div>}
          {enso && <div className="border-t border-ad-rule pt-3.5"><b className="font-semibold">{enso.state}:</b> Niño 3.4 at {enso.nino34 > 0 ? '+' : ''}{enso.nino34.toFixed(1)} °C ({enso.source}).</div>}
        </section>
        <p className="mt-8 text-[13px] text-ad-muted md:hidden">Scenarios built from past years, not exact forecasts.</p>
      </main>
    </div>
  )
}
