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

export default function Prepare({ totals, gkey, rows }: { totals: Partial<ActionsTotal>; gkey: string; rows: IndiaRow[] }) {
  const mock = useStore((s) => s.mock)
  const [csv, setCsv] = useState<'idle' | 'working' | 'done'>('idle')
  const t = useRef<number | undefined>(undefined)
  useEffect(() => () => window.clearTimeout(t.current), [])

  const items: { v: [string, string]; label: string }[] = [
    { v: scaled(totals.grain_preposition_t, { lakh: 'lakh t', crore: 'crore t', plain: 't' }), label: 'grain to pre-position at ration shops' },
    { v: scaled(totals.pulses_preposition_t, { lakh: 'lakh t', crore: 'crore t', plain: 't' }), label: 'pulses to pre-position' },
    { v: scaled(totals.seed_bank_ha, { lakh: 'lakh ha', crore: 'crore ha', plain: 'ha' }), label: 'of seed to hold in reserve for resowing' },
    { v: scaled(totals.anganwadi_children, { lakh: 'lakh', crore: 'crore', plain: '' }), label: 'children to cover at anganwadis' },
    { v: scaled(totals.mgnrega_persondays, { lakh: 'lakh', crore: 'crore', plain: '' }), label: 'NREGA work-days to keep ready this year (a normal year in these districts, from NREGA records)' },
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
  return (
    <section aria-labelledby="prep" className="mt-16 border-t-2 border-ad-ink pt-6">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 id="prep" className="font-display text-[28px] font-medium">What to prepare</h2>
        <span className="text-[14px] text-ad-muted">National totals for this scenario</span>
      </div>
      <div className="mt-6 grid grid-cols-[repeat(auto-fit,minmax(min(200px,100%),1fr))] gap-8">
        {items.map((it) => (
          <div key={it.label}>
            <div className="font-display text-[44px] font-medium leading-none">{it.v[0]}{it.v[1] && <span className="ml-1.5 text-[20px]">{it.v[1]}</span>}</div>
            <div className="mt-2 text-ad-ink-2">{it.label}</div>
          </div>
        ))}
      </div>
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
