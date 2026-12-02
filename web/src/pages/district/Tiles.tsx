// Six number tiles (Trace.dc.html). Every figure comes from the district file; chips come from lib/lineage.
import type { ReactNode } from 'react'
import { MODEL_BY_ID, SOURCE_LABEL, TILE_LINEAGE, type LineageChip, type TileId } from '../../lib/lineage'
import { elninoUncertain } from '../../lib/scales'
import { AD } from '../../lib/theme'
import { NB, leadDate } from '../../components/drawer/copy'
import type { District } from '../../types'

const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
const nf = (v: number) => Math.round(v).toLocaleString('en-IN')

export interface TileData { id: TileId; big: ReactNode; caption: string; color: string; note?: string; empty: boolean; uncertain?: boolean }

interface TileInput { d: District; key: string; seasonName: string; seasonId: string | null; nDistricts: number }

export function buildTiles({ d, key, seasonName, seasonId, nDistricts }: TileInput): TileData[] {
  const any = d as any // eslint-disable-line @typescript-eslint/no-explicit-any
  const r = any.risk?.[key] ?? null
  const live = any.climate?.live ?? null
  const band = r?.band as string | null | undefined
  const riskInk = band === 'high' ? AD.act : band === 'medium' ? AD.watchInk : AD.ink
  const unit = (t: string) => <span className="font-sans text-[20px] font-medium">{t}</span>
  const na = { big: <span className="text-[28px] text-ad-muted">Not available</span>, empty: true } as const

  const rank = num(r?.actions?.priority_rank_national)
  const shock = num(r?.expected_yield_shock_pct)
  const src = any.models?.expected_shock_source as string | undefined
  const chirps = num(live?.chirps_30d_anom_pct)
  const fc7 = num(live?.fc_7d_rain_mm)
  const mm = fc7 ?? num(live?.wn_10d_rain_mm)
  const tmax = fc7 != null ? num(live?.fc_7d_tmax_c) : num(live?.wn_10d_tmax_c)
  const fcDays = fc7 != null ? 7 : 10
  const fcNote = fc7 != null ? `ECMWF ${live?.fc_model === 'aifs' ? 'AI ' : ''}model · Open-Meteo${live?.fc_label === 'forecast' ? '' : ' · indicative'}` : undefined
  const stunt = num(any.nutrition?.nfhs6?.stunting) ?? num(any.nutrition?.nfhs5?.stunting)
  const stuntYear = num(any.nutrition?.nfhs6?.stunting) != null ? any.nutrition?.nfhs6?.year : any.nutrition?.nfhs5?.year
  const pulses = num(r?.actions?.pulses_preposition_t)
  const leadRaw: string | undefined = (seasonId && r?.actions?.lead?.[seasonId]) || Object.values<string>(r?.actions?.lead ?? {})[0]
  const lead = leadDate(leadRaw)

  return [
    band
      ? { id: 'band', big: band === 'high' ? 'Act now' : band === 'medium' ? 'Watch' : band === 'low' ? 'Low risk' : 'No estimate', color: riskInk, empty: false,
          caption: rank != null ? `number ${rank} of ${nDistricts} districts to help first` : 'risk band for this season' }
      : { id: 'band', color: AD.ink, caption: 'risk band for this season', ...na },
    shock != null
      ? { id: 'harvest', empty: false, color: shock < 0 ? riskInk : AD.ink,
          big: Math.abs(shock) < 1 ? <>about the same</> : <>{Math.round(Math.abs(shock))}% {unit(shock < 0 ? 'lower' : 'higher')}</>,
          caption: `expected ${seasonName} harvest vs a normal year`, note: src ? `estimate: ${src}` : undefined, uncertain: elninoUncertain(d) }
      : { id: 'harvest', color: AD.ink, caption: `expected ${seasonName} harvest`, ...na },
    chirps != null
      ? { id: 'rain30', empty: false, color: AD.ink, big: Math.abs(chirps) < 3 ? <>near normal</> : <>{Math.round(Math.abs(chirps))}% {unit(chirps < 0 ? 'less' : 'more')}</>, caption: 'rain than normal in the last 30 days' }
      : { id: 'rain30', color: AD.ink, caption: 'rain, last 30 days', ...na },
    mm != null
      ? { id: 'next10', empty: false, color: AD.ink, big: <><span className="whitespace-nowrap">{mm < 10 ? mm.toFixed(0) : nf(mm)}{NB}mm{tmax != null ? <> · {Math.round(tmax)}{NB}°C</> : null}</span></>, caption: tmax != null ? `rain and heat, next ${fcDays} days` : `rain, next ${fcDays} days`, note: fcNote }
      : { id: 'next10', color: AD.ink, caption: 'rain, next 7 days', ...na },
    stunt != null
      ? { id: 'stunting', empty: false, color: AD.ink, big: <>{Math.round(stunt)}%</>, caption: 'of young children are stunted', note: stuntYear ? `NFHS ${stuntYear}` : undefined }
      : { id: 'stunting', color: AD.ink, caption: 'of young children are stunted', ...na },
    pulses != null
      ? { id: 'pulses', empty: false, color: AD.ink, big: <>{nf(pulses)}{NB}t</>, caption: lead ? `pulses to move ${lead.replace(/^by /, 'by ')}` : 'pulses to move to ration shops' }
      : { id: 'pulses', color: AD.ink, caption: 'pulses to move', ...na },
  ]
}

const STYLE: Record<LineageChip['kind'], { tag: string; cls: string }> = {
  data: { tag: 'DATA', cls: 'border-ad-ink bg-ad-card text-ad-ink' },
  ai: { tag: 'AI', cls: 'border-ad-model bg-ad-model text-white' },
  formula: { tag: 'FORMULA', cls: 'border-ad-edge bg-ad-low text-ad-ink' },
}
export function lineageLabel(c: LineageChip): string {
  return c.label || (c.source ? SOURCE_LABEL[c.source] : c.model ? MODEL_BY_ID[c.model].name : '')
}
export function Chip({ kind, children }: { kind: LineageChip['kind']; children: ReactNode }) {
  const s = STYLE[kind]
  return (
    <span className={`inline-flex min-h-[30px] items-center gap-1.5 rounded-md border px-2.5 text-[13px] font-medium ${s.cls}`}>
      <span className="text-[10px] font-bold tracking-[0.08em] opacity-80">{s.tag}</span>{children}
    </span>
  )
}

const UNCERTAIN_TIP = 'Past El Niño years disagreed here; this estimate leans on the regional pattern.'

export function Tile({ t, showLineage }: { t: TileData; showLineage: boolean }) {
  const chips = TILE_LINEAGE[t.id]
  return (
    <article className={`flex flex-col gap-1.5 rounded-xl border bg-ad-card px-6 py-[22px] transition-colors duration-200 motion-reduce:transition-none ${showLineage ? 'border-ad-ink' : 'border-ad-rule'}`} data-tile={t.id}>
      <div className="font-display text-[clamp(34px,3.6vw,46px)] font-medium leading-none" style={{ color: t.color }}>{t.big}</div>
      <div className="text-[17px] leading-snug text-ad-ink-2">{t.caption}</div>
      {t.note && <div className="text-[13px] text-ad-muted">{t.note}</div>}
      {t.uncertain && (
        <span tabIndex={0} title={UNCERTAIN_TIP} aria-label={`Uncertain. ${UNCERTAIN_TIP}`} data-testid="uncertain-tag"
          className="mt-0.5 inline-flex min-h-[28px] w-fit items-center rounded-md border border-ad-ink px-2.5 text-[13px] font-medium text-ad-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ad-model">uncertain</span>
      )}
      {/* animated reveal: grid row 0fr -> 1fr; no motion when the user prefers reduced motion */}
      <div className={`grid transition-[grid-template-rows,opacity] duration-300 ease-out motion-reduce:transition-none ${showLineage ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0'}`} aria-hidden={!showLineage}>
        <div className="overflow-hidden">
          <div className="mt-3 flex flex-wrap gap-1.5 border-t border-dashed border-ad-edge pt-3">
            {chips.map((c, i) => <Chip key={i} kind={c.kind}>{lineageLabel(c)}</Chip>)}
          </div>
        </div>
      </div>
    </article>
  )
}
