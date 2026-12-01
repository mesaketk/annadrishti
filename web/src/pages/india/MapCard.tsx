import { useMemo, useState, type KeyboardEvent } from 'react'
import MapView from '../../components/MapView'
import HistoryBar from '../../components/HistoryBar'
import { useStore } from '../../lib/store'
import { useScenario } from '../../lib/useScenario'
import { navigate } from '../../lib/route'
import { HISTORY_LAYERS } from '../../lib/history'
import { rainShiftOf, type LayerId, type NfhsRound } from '../../lib/scales'
import type { Band } from '../../types'
import { districtHref } from './ActFirst'

export type MapTab = 'risk' | 'rain' | 'child'
// Three default tabs. All other layers stay in lib/scales.ts and the old LeftPanel, but are not offered here.
const TABS: { id: MapTab; label: string; layer: LayerId; nfhs?: NfhsRound }[] = [
  { id: 'risk', label: 'Risk this season', layer: 'risk' },
  { id: 'rain', label: 'Rain outlook', layer: 'season_rain' },
  { id: 'child', label: 'Child nutrition', layer: 'stunting', nfhs: 'nfhs6' }, // NFHS-6, falling back to NFHS-5 per district
]

function Tabs<T extends string>({ label, items, value, onChange }: { label: string; items: { id: T; label: string }[]; value: T; onChange: (v: T) => void }) {
  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    const i = items.findIndex((x) => x.id === value)
    const j = e.key === 'ArrowRight' ? (i + 1) % items.length : e.key === 'ArrowLeft' ? (i + items.length - 1) % items.length : -1
    if (j < 0) return
    e.preventDefault(); onChange(items[j].id)
    requestAnimationFrame(() => (e.currentTarget.querySelectorAll<HTMLElement>('[role=tab]')[j])?.focus())
  }
  return (
    <div role="tablist" aria-label={label} onKeyDown={onKey} className="flex flex-wrap gap-x-5 text-[15px]">
      {items.map((t) => (
        <button
          key={t.id} role="tab" type="button" aria-selected={t.id === value} tabIndex={t.id === value ? 0 : -1} onClick={() => onChange(t.id)}
          className={`min-h-[44px] border-b-2 bg-transparent py-2.5 transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ad-model ${t.id === value ? 'border-ad-ink font-semibold text-ad-ink' : 'border-transparent text-ad-muted hover:text-ad-ink active:text-ad-ink'}`}
        >{t.label}</button>
      ))}
    </div>
  )
}

export default function MapCard({ tab, setTab, highlight, clearHighlight }: { tab: MapTab; setTab: (t: MapTab) => void; highlight: number[] | null; clearHighlight: () => void }) {
  const { historyMode, setHistoryMode, historyLayer, setHistoryLayer, districts } = useStore()
  const { season, phase, key } = useScenario()
  const [shift, setShift] = useState(false)
  const hasShift = useMemo(() => districts.some((d) => rainShiftOf(d)?.trend != null), [districts])
  const base = TABS.find((t) => t.id === tab) ?? TABS[0]
  const showShift = tab === 'rain' && !historyMode && hasShift
  const cur = showShift && shift ? { ...base, layer: 'rain_shift' as LayerId, label: 'Change in rainfall since 2000' } : base
  const counts = useMemo(() => {
    const c: Partial<Record<Band, number>> = {}
    for (const d of districts) { const b = d.risk[key(d)]?.band; if (b) c[b] = (c[b] ?? 0) + 1 }
    return c
  }, [districts, key])

  return (
    <section aria-labelledby="where" className="flex min-h-0 flex-col rounded-xl border border-ad-rule bg-ad-card p-4 sm:p-5">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-1">
        <h2 id="where" className="font-display text-[24px] font-medium">Where</h2>
        {historyMode
          ? <Tabs label="Past years show" items={HISTORY_LAYERS.map((l) => ({ id: l.id, label: l.name }))} value={historyLayer} onChange={setHistoryLayer} />
          : <Tabs label="Map shows" items={TABS} value={tab} onChange={setTab} />}
        <button
          type="button" aria-pressed={historyMode} onClick={() => setHistoryMode(!historyMode)}
          className={`ml-auto inline-flex min-h-[40px] items-center rounded-lg border px-3.5 text-[14px] font-medium transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ad-model ${historyMode ? 'border-ad-ink bg-ad-ink text-ad-card' : 'border-ad-ink bg-transparent text-ad-ink hover:bg-ad-band active:bg-ad-rule'}`}
        >{historyMode ? 'Back to this season' : 'Past years'}</button>
      </div>
      {(showShift || (highlight && highlight.length > 0 && !historyMode)) && <div className="mt-1 flex flex-wrap items-center gap-3">
        {showShift && (
          <label className="inline-flex min-h-[44px] cursor-pointer items-center gap-2.5 text-[15px] text-ad-ink">
            <input type="checkbox" checked={shift} onChange={(e) => setShift(e.target.checked)} className="h-5 w-5 accent-ad-model focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ad-model" />
            Show how rainfall has changed since 2000
          </label>
        )}
        {highlight && highlight.length > 0 && !historyMode && (
          <span className="inline-flex min-h-[44px] items-center gap-3 rounded-lg bg-ad-model/10 px-3 text-[14px] text-ad-model" role="status">
            Showing {highlight.length} {highlight.length === 1 ? 'district' : 'districts'} from your question
            <button type="button" onClick={clearHighlight} className="min-h-[44px] font-semibold underline underline-offset-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-ad-model">Clear</button>
          </span>
        )}
      </div>}
      <div className="mt-3 h-[min(64vh,560px)] min-h-[360px] overflow-hidden rounded-lg border border-ad-rule lg:h-auto lg:min-h-[220px] lg:flex-1" role="group" aria-label={historyMode ? 'Map of past years' : `Map of districts: ${cur.label}`}>
        <MapView
          legendInline counts={counts} layer={cur.layer} nfhs={cur.nfhs} highlight={historyMode ? null : highlight}
          onSelect={(lgd) => navigate(districtHref(lgd, season, phase))}
        />
      </div>
      {showShift && shift && <p className="mt-2 text-[14px] text-ad-muted">Orange is drier, blue is wetter, per decade since 2000. Pale districts show no clear change.</p>}
      {historyMode && <div className="mt-3 overflow-hidden rounded-lg border border-ad-rule"><HistoryBar /></div>}
      <p className="sr-only">The Act first list next to the map is the keyboard route to every highest-risk district.</p>
    </section>
  )
}
