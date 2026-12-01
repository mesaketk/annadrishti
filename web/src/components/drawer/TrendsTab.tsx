import { useMemo } from 'react'
import { useScenario } from '../../lib/useScenario'
import type { District, Lang, Timeseries } from '../../types'
import { isRabiId } from './outlook'
import { Icon } from '../ui'
import { NutritionMultiples, PdsChart, PoshanChart, PriceChart, RainChart, YieldChart, useYearNote } from './charts'
import { t } from './i18n'
import { Card, ErrorNote, Skeleton } from './ui'
import type { TsState } from './useTimeseries'

function Loading() {
  return <div className="space-y-3" aria-busy="true"><Skeleton className="h-60 w-full" /><Skeleton className="h-52 w-full" /><Skeleton className="h-52 w-full" /></div>
}

export function OfficerTrends({ d, s, year }: { d: District; s: TsState; year?: number }) {
  const note = useYearNote(d, s.ts, year)
  if (s.loading && !s.ts) return <Loading />
  if (s.error && !s.noHistory) return <ErrorNote onRetry={s.retry}>Year-by-year history could not be loaded: {s.error}</ErrorNote>
  return (
    <div className="space-y-3">
      {note && <div className="rounded-m3-md bg-primary-container px-4 py-3 md-title-small text-on-primary-container" role="status">{note}</div>}
      {s.noHistory && <Card><p className="md-body text-muted">Year-by-year history for yield, ration-shop grain and the like is not available in demo mode. Charts that come from the district file are shown below.</p></Card>}
      {s.ts && <YieldChart d={d} ts={s.ts} year={year} />}
      <RainChart d={d} ts={s.ts} year={year} />
      <NutritionMultiples d={d} ts={s.ts} />
      <PoshanChart d={d} />
      <PdsChart ts={s.ts} />
      <PriceChart d={d} />
    </div>
  )
}

type Harvest = 'good' | 'normal' | 'bad'
type Rain = 'more' | 'normal' | 'less' | null
const isRec = (x: unknown): x is Record<string, unknown> => !!x && typeof x === 'object' && !Array.isArray(x)

/**
 * Last 10 years as pictures, for an 8th-grade reader: each year is a harvest mark (good / normal / bad) and a rain mark.
 * Harvest = this year's grain per hectare vs the average of the 5 years before it (so a slow rise over time is not
 * read as "good"); ±10 % bands. Rain = the season's rain anomaly from the district file (±10 %). All from artifacts.
 */
function usePastYears(d: District, ts: Timeseries | null, rabi: boolean) {
  return useMemo(() => {
    const ys = ts?.yield?.foodgrain_t_ha ?? {}
    const years = Object.keys(ys).filter((y) => ys[y] != null && +y >= 1995).sort()
    const climate = (d.climate ?? null) as unknown as Record<string, unknown> | null
    const pick = (k: string) => (isRec(climate?.[k]) ? climate![k] : isRec((ts as unknown as Record<string, unknown> | null)?.[k]) ? (ts as unknown as Record<string, unknown>)[k] : null) as Record<string, number | null> | null
    const rain = (rabi ? pick('ond_anomaly_pct') : null) ?? pick('jjas_anomaly_pct') ?? {}
    const rows: { year: string; h: Harvest; r: Rain }[] = []
    years.forEach((y, i) => {
      const prev = years.slice(Math.max(0, i - 5), i).map((x) => ys[x] as number)
      if (prev.length < 3) return
      const base = prev.reduce((a, b) => a + b, 0) / prev.length
      const ratio = (ys[y] as number) / base
      const a = rain[y]
      rows.push({ year: y, h: ratio < 0.9 ? 'bad' : ratio > 1.1 ? 'good' : 'normal', r: typeof a === 'number' ? (a < -10 ? 'less' : a > 10 ? 'more' : 'normal') : null })
    })
    return rows.slice(-10)
  }, [d, ts, rabi])
}

const H_STYLE: Record<Harvest, string> = { good: 'bg-ad-done text-white', normal: 'bg-surface-container-high text-on-surface', bad: 'bg-ad-act text-white' }
const H_KEY: Record<Harvest, string> = { good: 'past.good', normal: 'past.normal', bad: 'past.badh' }
const R_KEY: Record<string, string> = { more: 'past.rmore', normal: 'past.rnorm', less: 'past.rless' }
function Drops({ r }: { r: string }) {
  const n = r === 'more' ? 2 : 1
  return (
    <span className={`inline-flex ${r === 'less' ? 'opacity-40' : ''}`}>
      {Array.from({ length: n }).map((_, i) => <Icon key={i} name="water_drop" fill={r !== 'less'} size={16} />)}
    </span>
  )
}

function Wheat({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M12 21V9 M12 9C10 8 9 6 9 3.5c2 1 3 3 3 5.5zm0 0c2-1 3-3 3-5.5-2 1-3 3-3 5.5z M12 15c-2.2-.8-4-2.5-4-5 2.2.8 4 2.5 4 5zm0 0c2.2-.8 4-2.5 4-5-2.2.8-4 2.5-4 5z" />
    </svg>
  )
}

function PastYears({ d, ts, lang }: { d: District; ts: Timeseries | null; lang: Lang }) {
  const { season } = useScenario()
  const rows = usePastYears(d, ts, isRabiId(season))
  if (!rows.length) return <Card><p className="md-body text-muted">{t(lang, 'trends.none')}</p></Card>
  const bad = rows.filter((r) => r.h === 'bad')
  const badDry = bad.filter((r) => r.r === 'less').length
  return (
    <Card>
      <h3 className="md-title-large text-on-surface">{t(lang, 'past.title', { n: rows.length, district: d.district })}</h3>
      <p className="mt-2 md-body-large text-on-surface">
        {bad.length ? t(lang, 'past.bad', { b: bad.length, n: rows.length }) : t(lang, 'past.none', { n: rows.length })}
        {bad.length > 0 && badDry > 0 && <> {t(lang, 'past.badrain', { k: badDry })}</>}
      </p>
      <ol className="mt-4 grid grid-cols-5 gap-2" aria-label={t(lang, 'past.title', { n: rows.length, district: d.district })}>
        {rows.map((r) => (
          <li key={r.year} className="flex flex-col items-center gap-1" title={`${r.year}: ${t(lang, H_KEY[r.h])}${r.r ? `, ${t(lang, R_KEY[r.r])}` : ''}`}>
            <span className={`grid h-14 w-full place-items-center rounded-m3-md ${H_STYLE[r.h]}`}><Wheat size={r.h === 'bad' ? 22 : r.h === 'good' ? 32 : 27} /></span>
            <span aria-hidden className="h-5 text-[13px] leading-5 text-[#2F6FA8]">{r.r ? <Drops r={r.r} /> : null}</span>
            <span className="md-label-medium tabular-nums text-muted">{r.year}</span>
            <span className="sr-only">{t(lang, H_KEY[r.h])}{r.r ? `, ${t(lang, R_KEY[r.r])}` : ''}</span>
          </li>
        ))}
      </ol>
      <div className="mt-4 flex flex-wrap gap-x-4 gap-y-2 md-body-small text-on-surface" aria-hidden>
        {(['good', 'normal', 'bad'] as Harvest[]).map((h) => <span key={h} className="inline-flex items-center gap-1.5"><span className={`inline-grid h-5 w-5 place-items-center rounded ${H_STYLE[h]}`}><Wheat size={14} /></span>{t(lang, H_KEY[h])}</span>)}
        {(['more', 'normal', 'less'] as const).map((k) => <span key={k} className="inline-flex items-center gap-1.5"><span className="text-[#2F6FA8]"><Drops r={k} /></span>{t(lang, R_KEY[k])}</span>)}
      </div>
    </Card>
  )
}

export function FarmerTrends({ d, s, lang, year }: { d: District; s: TsState; lang: Lang; year?: number }) {
  const note = useYearNote(d, s.ts, year)
  if (s.loading && !s.ts) return <Loading />
  if (s.error && !s.noHistory) return <ErrorNote onRetry={s.retry}>{t(lang, 'trends.none')}</ErrorNote>
  return (
    <div className="space-y-4">
      {note && <div className="rounded-m3-lg bg-primary-container px-4 py-3 md-title-medium text-on-primary-container" role="status">{note}</div>}
      <PastYears d={d} ts={s.ts} lang={lang} />
      {/* the detailed charts stay one tap away for those who want them */}
      <details className="rounded-m3-lg border border-outline-variant" open={year != null}>
        <summary className="md-focus flex min-h-[52px] cursor-pointer items-center px-4 md-title-medium">{t(lang, 'past.charts')}</summary>
        <div className="space-y-4 p-2">
          {s.ts ? <YieldChart d={d} ts={s.ts} year={year} lang={lang} /> : <Card><p className="md-body text-muted">{t(lang, 'trends.none')}</p></Card>}
          <RainChart d={d} ts={s.ts} year={year} lang={lang} />
        </div>
      </details>
    </div>
  )
}
