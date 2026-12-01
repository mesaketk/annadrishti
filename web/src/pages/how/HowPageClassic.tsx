// Previous "How it works" page (three text columns), kept for reference; not routed. Replaced by HowPage.tsx (interactive).
import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from 'react'
import Link from '../../components/shell/Link'
import { getActions } from '../../lib/api'
import {
  AI_MODEL_COUNT, DATASET_COUNT, MODEL_BY_ID, OUTPUTS, SOURCE_GROUPS, type ModelId,
} from '../../lib/lineage'
import { dominantPhase, globalKey } from '../../lib/scenario'
import { useStore } from '../../lib/store'
import type { District } from '../../types'

const T = 'transition-[background-color,color,border-color,opacity] duration-200 motion-reduce:transition-none'
const H2 = 'm-0 text-[13px] font-semibold uppercase tracking-[0.08em] text-ad-muted'

// the model buttons in the AI column; BigQuery is the first radio, then the five AI models
const ORDER: ModelId[] = ['bq', 'weathernext', 'lgbm', 'timesfm', 'gemini', 'tts']

/** National #1 district for the outlook scenario: first row of /api/actions, else the best rank found in the loaded data. */
function useTopDistrict(): District | null {
  const { districts, byLgd, kpis, season, mock } = useStore()
  const [lgd, setLgd] = useState<number | null>(null)
  const phase = useMemo(() => dominantPhase(kpis, season, districts), [kpis, season, districts])
  useEffect(() => {
    let live = true
    if (!kpis || !districts.length) return
    getActions(season, phase, districts, kpis, mock)
      .then((r) => { if (live) setLgd(r.rows[0]?.lgd ?? null) })
      .catch(() => { if (live) setLgd(null) })
    return () => { live = false }
  }, [districts, kpis, season, phase, mock])
  return lgd != null ? byLgd.get(lgd) ?? null : null
}

export default function HowPage(_props: Record<string, unknown>) {
  const { kpis, districts, season } = useStore()
  const [sel, setSel] = useState<ModelId>('lgbm')
  const refs = useRef<Partial<Record<ModelId, HTMLButtonElement | null>>>({})
  const top = useTopDistrict()
  const cur = MODEL_BY_ID[sel]
  const phase = useMemo(() => dominantPhase(kpis, season, districts), [kpis, season, districts])
  const seasonLabel = (kpis?.outlook?.seasons?.find((s) => s.id === season)?.label ?? '').split(/[  ]/)[0]
  const fact = useMemo(
    () => cur.fact({ kpis, d: top, scenarioKey: globalKey(districts, season, phase), seasonLabel: seasonLabel || 'season' }),
    [cur, kpis, top, districts, season, phase, seasonLabel],
  )

  const pick = (id: ModelId, focus = false) => { setSel(id); if (focus) refs.current[id]?.focus() }
  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    const i = ORDER.indexOf(sel)
    let n: number | null = null
    if (e.key === 'ArrowDown' || e.key === 'ArrowRight') n = (i + 1) % ORDER.length
    else if (e.key === 'ArrowUp' || e.key === 'ArrowLeft') n = (i - 1 + ORDER.length) % ORDER.length
    else if (e.key === 'Home') n = 0
    else if (e.key === 'End') n = ORDER.length - 1
    if (n == null) return
    e.preventDefault()
    pick(ORDER[n], true)
  }

  const Arrow = () => <div aria-hidden="true" className="hidden place-items-center text-[28px] text-[#A89F90] xl:grid">→</div>

  return (
    <div className="mx-auto flex max-w-[1360px] flex-col gap-9 px-4 py-10 sm:px-10 lg:py-14">
      <header className="flex flex-wrap items-end justify-between gap-x-12 gap-y-4">
        <div>
          <p className="m-0 text-[13px] font-semibold uppercase tracking-[0.08em] text-ad-act">How AnnaDrishti works</p>
          <h1 className="m-0 mt-2 font-display text-[clamp(34px,5vw,56px)] font-medium leading-[1.02] tracking-[-0.02em] text-ad-ink">
            {DATASET_COUNT} public datasets. {AI_MODEL_COUNT} AI models.<br className="hidden sm:inline" /> One clear answer for every district.
          </h1>
        </div>
        <p className="m-0 max-w-[360px] text-[17px] text-ad-ink-2">Tap a model to see what it reads and who it helps.</p>
      </header>

      <div className="grid gap-8 lg:grid-cols-2 xl:grid-cols-[minmax(0,420px)_64px_minmax(0,1fr)_64px_minmax(0,300px)] xl:items-stretch xl:gap-0">
        <section aria-labelledby="how-data" className="flex flex-col gap-3.5">
          <h2 id="how-data" className={H2}>Data in</h2>
          {SOURCE_GROUPS.map((g) => (
            <div key={g.name}>
              <div className="mb-1.5 font-semibold">{g.name}</div>
              <ul className="m-0 flex list-none flex-wrap gap-1.5 p-0">
                {g.items.map((s) => {
                  const on = cur.ins.includes(s.id)
                  return (
                    <li key={s.id} data-on={on}
                      className={`inline-flex min-h-8 items-center rounded-md border px-2.5 text-sm ${T} ${on ? 'border-ad-ink bg-ad-ink text-ad-card' : 'border-ad-rule bg-ad-card text-ad-ink opacity-45'}`}>
                      {s.label}
                    </li>
                  )
                })}
              </ul>
            </div>
          ))}
          <p className="m-0 mt-1 text-[13px] text-ad-muted">Satellite layers come through Google Earth Engine. Everything is public data.</p>
        </section>

        <Arrow />

        <section aria-labelledby="how-ai" className="flex flex-col gap-2.5">
          <h2 id="how-ai" className={H2}>Joined, then read by AI</h2>
          <div role="radiogroup" aria-label="AI step" onKeyDown={onKey} className="flex flex-col gap-2.5">
            {ORDER.map((id) => {
              const m = MODEL_BY_ID[id]
              const on = id === sel
              const base = `min-h-[44px] w-full cursor-pointer text-left active:opacity-80 ${T}`
              if (id === 'bq') {
                return (
                  <button key={id} ref={(el) => { refs.current[id] = el }} type="button" role="radio" aria-checked={on} tabIndex={on ? 0 : -1}
                    onClick={() => pick(id)}
                    className={`${base} rounded-[10px] border-2 border-dashed px-4 py-3 text-ad-ink ${on ? 'border-ad-ink bg-ad-band' : 'border-[#A89F90] bg-transparent hover:bg-ad-band/60'}`}>
                    <b className="font-semibold">BigQuery joins all {DATASET_COUNT}</b>{' '}
                    <span className="text-ad-ink-2">into one table: {districts.length || '…'} districts by year.</span>
                  </button>
                )
              }
              return (
                <button key={id} ref={(el) => { refs.current[id] = el }} type="button" role="radio" aria-checked={on} tabIndex={on ? 0 : -1}
                  onClick={() => pick(id)}
                  className={`${base} grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-4 gap-y-1 rounded-[10px] border px-4 py-3 ${on ? 'border-ad-model bg-ad-model text-white' : 'border-ad-rule bg-ad-card text-ad-ink hover:border-ad-edge'}`}>
                  <b className="text-[17px] font-semibold">{m.name}</b>
                  <span className="text-xs font-semibold uppercase tracking-[0.04em] opacity-75">{m.maker}</span>
                  <span className="col-span-2 text-sm opacity-90">{m.what}</span>
                  {m.note && <span className="col-span-2 text-sm font-semibold">{m.note}</span>}
                </button>
              )
            })}
          </div>
        </section>

        <Arrow />

        <section aria-labelledby="how-out" className="flex flex-col gap-3 lg:col-span-2 xl:col-span-1">
          <h2 id="how-out" className={H2}>People get</h2>
          {OUTPUTS.map((o) => {
            const on = cur.outs.includes(o.id)
            return (
              <Link key={o.id} href={o.href}
                className={`block min-h-[44px] rounded-xl border px-[18px] py-4 text-ad-ink no-underline hover:border-ad-ink active:opacity-80 ${T} ${on ? 'border-ad-ink bg-ad-card' : 'border-ad-rule bg-transparent opacity-45'}`}>
                <span className="block text-xs font-semibold uppercase tracking-[0.06em] opacity-75">{o.who}</span>
                <span className="mt-1 block font-display text-[22px] leading-[1.2]">{o.name}</span>
                <span className="mt-1.5 block text-sm font-semibold">Open →</span>
              </Link>
            )
          })}
        </section>
      </div>

      <div role="status" aria-live="polite" className={fact ? 'flex min-h-16 flex-wrap items-center gap-x-5 gap-y-1 rounded-xl bg-ad-ink px-6 py-4 text-ad-card' : ''}>
        {fact && (
          <>
            <span className="whitespace-nowrap text-xs font-semibold uppercase tracking-[0.08em] text-ad-highlight">{cur.name}</span>
            <span className="min-w-0 flex-1 basis-[320px] text-lg">{fact}</span>
          </>
        )}
      </div>
    </div>
  )
}
