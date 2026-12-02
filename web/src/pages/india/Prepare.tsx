import { useEffect, useRef, useState } from 'react'
import { useStore } from '../../lib/store'
import { fmtNum } from '../../lib/format'
import type { ActionsTotal } from '../../types'
import type { IndiaRow } from './useIndiaActions'
import { scaled } from './units'

const esc = (v: unknown) => (v == null ? '' : /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v))
/** Client-side CSV, used only when there is no API (demo data). */
function indiaCsv(rows: IndiaRow[]): string {
  const head = ['priority_rank_national', 'state', 'district', 'lgd', 'score', 'band', 'harvest_change_pct', 'grain_t', 'pulses_t', 'seed_bank_ha', 'anganwadi_children', 'nrega_persondays']
  return [head.join(','), ...rows.map((r) => [r.rank, r.state, r.district, r.lgd, r.score, r.band, r.shock, r.grain, r.pulses, r.seed, r.children, r.nrega].map(esc).join(','))].join('\n')
}

/** Addendum S: kpis.actions_total_why[scenario][action].why, a sentence built by the export from the district data. */
export type TotalsWhy = Partial<Record<keyof ActionsTotal, { why?: string; n_districts?: number }>>

export default function Prepare({ totals, gkey, rows, why }: { totals: Partial<ActionsTotal>; gkey: string; rows: IndiaRow[]; why?: TotalsWhy | null }) {
  const mock = useStore((s) => s.mock)
  const [csv, setCsv] = useState<'idle' | 'working' | 'done'>('idle')
  const t = useRef<number | undefined>(undefined)
  useEffect(() => () => window.clearTimeout(t.current), [])

  const items: { k: keyof ActionsTotal; v: [string, string]; label: string }[] = [
    { k: 'grain_preposition_t', v: scaled(totals.grain_preposition_t, { lakh: 'lakh t', crore: 'crore t', plain: 't' }), label: 'grain to pre-position at ration shops' },
    { k: 'pulses_preposition_t', v: scaled(totals.pulses_preposition_t, { lakh: 'lakh t', crore: 'crore t', plain: 't' }), label: 'pulses to pre-position' },
    { k: 'seed_bank_ha', v: scaled(totals.seed_bank_ha, { lakh: 'lakh ha', crore: 'crore ha', plain: 'ha' }), label: 'of seed to hold in reserve for resowing' },
    { k: 'anganwadi_children', v: scaled(totals.anganwadi_children, { lakh: 'lakh', crore: 'crore', plain: '' }), label: 'children to cover at anganwadis' },
    { k: 'mgnrega_persondays', v: scaled(totals.mgnrega_persondays, { lakh: 'lakh', crore: 'crore', plain: '' }), label: 'NREGA work-days to keep ready this year (a normal year in these districts, from NREGA records)' },
  ]
  const href = `/api/actions?scenario=${encodeURIComponent(gkey)}&format=csv`
  const onDownload = (e: React.MouseEvent) => {
    setCsv('working')
    window.clearTimeout(t.current)
    t.current = window.setTimeout(() => { setCsv('done'); t.current = window.setTimeout(() => setCsv('idle'), 3000) }, 900)
    if (mock) { // no API: build the file here
      e.preventDefault()
      const a = document.createElement('a')
      a.href = URL.createObjectURL(new Blob([indiaCsv(rows)], { type: 'text/csv' })); a.download = `annadrishti_actions_${gkey.replace(':', '_')}.csv`; a.click()
      setTimeout(() => URL.revokeObjectURL(a.href), 2000)
    }
  }
  const anyWhy = items.some((it) => why?.[it.k]?.why)
  return (
    <section aria-labelledby="prep" className="mt-16 border-t-2 border-ad-ink pt-6">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 id="prep" className="font-display text-[28px] font-medium">What to prepare</h2>
        <span className="text-[14px] text-ad-muted">National totals for this scenario</span>
      </div>
      <div className="mt-6 grid grid-cols-[repeat(auto-fit,minmax(min(240px,100%),1fr))] gap-8">
        {items.map((it) => {
          const w = why?.[it.k]?.why
          return (
            <div key={it.label}>
              <div className="font-display text-[44px] font-medium leading-none">{it.v[0]}{it.v[1] && <span className="ml-1.5 text-[20px]">{it.v[1]}</span>}</div>
              <div className="mt-2 text-ad-ink-2">{it.label}</div>
              {w && (
                <p className="mt-2 text-[14px] leading-snug text-ad-muted">
                  <span className="font-medium text-ad-ink-2">How this is worked out: </span>{w}
                </p>
              )}
            </div>
          )
        })}
      </div>
      {anyWhy && (
        <p className="mt-6 max-w-[70ch] text-[14px] text-ad-muted">
          These are planning quantities worked out from each district&rsquo;s own data, not orders. Open a district to see the reason and the numbers behind its share.
        </p>
      )}
      <div className="mt-8 flex flex-wrap items-center gap-3">
        <a
          href={href} download onClick={onDownload} aria-busy={csv === 'working'}
          className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-ad-ink px-[18px] font-medium text-ad-ink no-underline transition-colors hover:bg-ad-band active:bg-ad-rule focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ad-model"
        >
          {csv === 'working' ? 'Preparing…' : csv === 'done' ? `${fmtNum(rows.length)} rows saved` : 'Download CSV'}
        </a>
        <span className="text-[14px] text-ad-muted">One row per district, with quantities for every department.</span>
      </div>
    </section>
  )
}
