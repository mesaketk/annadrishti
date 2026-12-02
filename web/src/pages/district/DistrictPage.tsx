// District, "behind every number" (design/prototypes/Trace.dc.html + District.dc.html + BriefFlow.dc.html).
import { useEffect, useMemo, useState } from 'react'
import DistrictCombobox from '../../components/DistrictCombobox'
import { ConfidenceBadge } from '../../components/drawer/Confidence'
import { TopDrivers } from '../../components/drawer/Why'
import SeasonOutlookCard from '../../components/drawer/SeasonOutlook'
import { OfficerTrends } from '../../components/drawer/TrendsTab'
import { useTimeseries } from '../../components/drawer/useTimeseries'
import { riskAt } from '../../lib/scenario'
import { useStore } from '../../lib/store'
import { useScenario } from '../../lib/useScenario'
import { PHASE_PLAIN } from '../../lib/plain'
import type { Department } from '../../types'
import ActionList, { DeptChips } from './ActionList'
import BriefCard from './BriefCard'
import { DEPT_CHIPS } from './depts'
import { Tile, buildTiles } from './Tiles'
import RainShiftCard from './RainShift'

const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)

/** National #1 for the scenario (fallback when no district is chosen anywhere). */
function useTopDistrict(skip: boolean, gkey: string): number | null {
  const [lgd, setLgd] = useState<number | null>(null)
  useEffect(() => {
    if (skip) return
    let live = true
    fetch(`/api/actions?scenario=${encodeURIComponent(gkey)}`).then((r) => (r.ok ? r.json() : null)).then((j) => {
      const rows: any[] = Array.isArray(j?.rows) ? j.rows : [] // eslint-disable-line @typescript-eslint/no-explicit-any
      const best = rows.filter((x) => num(x.priority_rank_national) != null).sort((a, b) => a.priority_rank_national - b.priority_rank_national)[0]
      if (live && best) setLgd(best.lgd)
    }).catch(() => { /* leave the empty state */ })
    return () => { live = false }
  }, [skip, gkey])
  return lgd
}

export default function DistrictPage({ lgd }: { lgd?: number }) {
  const sc = useScenario()
  const districts = useStore((s) => s.districts)
  const byLgd = useStore((s) => s.byLgd)
  const kpis = useStore((s) => s.kpis)
  const selected = useStore((s) => s.selected)
  const myLgd = useStore((s) => s.myLgd)
  const select = useStore((s) => s.select)
  const department = useStore((s) => s.department)
  const setDepartment = useStore((s) => s.setDepartment)

  const [picked, setPicked] = useState<number | null>(null)
  useEffect(() => { setPicked(null) }, [lgd])
  const fromStore = lgd ?? picked ?? selected ?? myLgd
  const top = useTopDistrict(fromStore != null, sc.gkey)
  const cur = picked ?? fromStore ?? top
  const d = cur != null ? byLgd.get(cur) : undefined

  const [lineage, setLineage] = useState(false)
  const [dept, setDept] = useState<Department>(department)
  const [trendsOpen, setTrendsOpen] = useState(false)
  const ts = useTimeseries(d?.lgd ?? 0, !!d && trendsOpen)

  const key = d ? sc.key(d) : sc.gkey
  const r: any = d ? riskAt(d, key) : null // eslint-disable-line @typescript-eslint/no-explicit-any
  const seasonLabel = sc.seasonObj?.label ?? ''
  const seasonName = (seasonLabel.split(/\s/)[0] || 'season').replace(/^\w/, (c) => c.toUpperCase())
  const tiles = useMemo(() => (d ? buildTiles({ d, key, seasonName, seasonId: sc.season, nDistricts: districts.length }) : []), [d, key, seasonName, sc.season, districts.length])

  if (!d) return <div className="mx-auto max-w-[1360px] px-6 py-12 text-ad-muted" role="status">{districts.length ? 'Choosing a district…' : 'Loading districts…'}</div>

  const band: string | null | undefined = r?.band
  const rank = num(r?.actions?.priority_rank_national)
  const badge = band === 'high' ? { w: 'Act now', c: 'bg-ad-act text-white' } : band === 'medium' ? { w: 'Watch', c: 'bg-ad-watch text-ad-ink' } : band === 'low' ? { w: 'Low risk', c: 'bg-ad-low text-ad-ink' } : null
  const ens = kpis?.outlook?.enso?.state
  const outlook = sc.phase === 'current' ? (ens ? `${ens} outlook` : 'current outlook') : PHASE_PLAIN[sc.phase]
  const deptLabel = DEPT_CHIPS.find((x) => x.id === dept)?.label ?? dept
  const switchTo = (l: number) => { setPicked(l); select(l, false) }

  return (
    <div className="mx-auto w-full max-w-[1360px] px-6 pb-16 pt-10 text-ad-ink sm:px-10">
      <header className="flex flex-wrap items-end justify-between gap-x-10 gap-y-6">
        <div className="min-w-0">
          <nav aria-label="Breadcrumb" className="flex gap-2 text-[14px] text-ad-muted"><a href="/" className="text-ad-muted hover:text-ad-act">India</a><span aria-hidden>/</span><span>{d.state}</span></nav>
          <div className="mt-2.5 flex flex-wrap items-center gap-4">
            <h1 className="m-0 font-display text-[clamp(44px,5vw,68px)] font-medium leading-none tracking-[-0.02em]">{d.district}</h1>
            {badge && <span className={`rounded-full px-3.5 py-2 text-[15px] font-semibold ${badge.c}`} data-testid="badge">{badge.w}{rank != null ? ` · #${rank} in India` : ''}</span>}
          </div>
          <p className="mt-3 text-[18px] text-ad-ink-2">{seasonLabel || 'This season'} · {outlook}</p>
          <ConfidenceBadge r={r} className="mt-2" />
          <div className="mt-4 w-full max-w-[320px]">
            <DistrictCombobox value={d.lgd} onPick={switchTo} ariaLabel="Change district" label="District" fieldBg="paper" />
          </div>
        </div>
        <button type="button" role="switch" aria-checked={lineage} onClick={() => setLineage((v) => !v)}
          className={`flex min-h-[60px] items-center gap-3.5 rounded-xl border-2 border-ad-ink px-5 text-left transition-colors motion-reduce:transition-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ad-model ${lineage ? 'bg-ad-ink text-ad-card' : 'bg-ad-card text-ad-ink'}`}>
          <span className="text-[17px] font-semibold">Where does each number come from?</span>
          <span aria-hidden className={`flex h-7 w-12 shrink-0 rounded-[14px] p-[3px] transition-all duration-200 motion-reduce:transition-none ${lineage ? 'justify-end bg-ad-model' : 'justify-start bg-ad-rule'}`}><span className="h-[22px] w-[22px] rounded-full bg-white" /></span>
        </button>
      </header>

      <section aria-label="Key numbers" className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {tiles.map((t) => <Tile key={t.id} t={t} showLineage={lineage} />)}
      </section>

      {(r?.drivers?.length ?? 0) > 0 && band !== 'no_data' && (
        <section aria-labelledby="why-h" className="mt-10" data-testid="why-district">
          <h2 id="why-h" className="font-display text-[32px] font-medium leading-tight">Why this district</h2>
          <div className="mt-4 max-w-[760px] rounded-xl border border-ad-rule bg-ad-card p-5 text-ad-ink"><TopDrivers d={d} r={r} n={3} /></div>
        </section>
      )}

      <RainShiftCard d={d} showLineage={lineage} />

      <section aria-labelledby="dept-h" className="mt-10">
        <h2 id="dept-h" className="font-display text-[32px] font-medium leading-tight">For your department</h2>
        <div className="mt-4"><DeptChips value={dept} onChange={(x) => { setDept(x); setDepartment(x) }} /></div>
        <div className="mt-6 grid items-start gap-10 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
          <BriefCard d={d} scenarioKey={key} dept={dept} deptLabel={deptLabel} showLineage={lineage} />
          <ActionList d={d} risk={r} seasonId={sc.season} seasonName={seasonName} dept={dept} />
        </div>
      </section>

      {/* Trends are reference material: collapsed by default so the decision content stays short. Charts load on open. */}
      <details className="group mt-14 rounded-xl border border-ad-rule bg-ad-card" onToggle={(e) => setTrendsOpen((e.target as HTMLDetailsElement).open)}>
        <summary className="flex min-h-[64px] cursor-pointer list-none items-center justify-between gap-4 px-6 py-4 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ad-model [&::-webkit-details-marker]:hidden">
          <span>
            <span id="trends-h" className="block font-display text-[28px] font-medium leading-tight">District trends</span>
            <span className="block text-[15px] text-ad-muted">Season outlook, harvest, rain, nutrition and ration-shop history</span>
          </span>
          <span aria-hidden className="grid h-10 w-10 shrink-0 place-items-center rounded-full border border-ad-ink text-[20px] transition-transform group-open:rotate-180 motion-reduce:transition-none">⌄</span>
        </summary>
        {trendsOpen && (
          <div className="space-y-4 border-t border-ad-rule px-4 pb-6 pt-4 sm:px-6">
            <SeasonOutlookCard d={d} seasonId={sc.season} seasonLabel={seasonLabel || null} phase={sc.phase} />
            <OfficerTrends d={d} s={ts} />
          </div>
        )}
      </details>

      <p className="mt-10 text-[14px] text-ad-muted">Scenarios built from past years, not exact forecasts.{kpis?.outlook?.as_of ? ` Data as of ${kpis.outlook.as_of}.` : ''}</p>
    </div>
  )
}
