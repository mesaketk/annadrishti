import { useEffect, useState } from 'react'
import { replaceQuery, type Page } from '../../lib/route'
import { availablePhases, dominantPhase, isPhase, seasonsOf } from '../../lib/scenario'
import { useStore } from '../../lib/store'

/** Pages whose URL carries the scenario (?season=rabi_2026_27&phase=neutral). */
export const isScenarioPage = (p: Page) => p === 'planner' || p === 'officer'

/** Apply ?season / ?phase from the current URL to the store. Params that are absent or invalid leave the state alone. */
function applyUrl(resetMissing: boolean) {
  const st = useStore.getState()
  const q = new URLSearchParams(window.location.search)
  const qs = q.get('season'); const qp = q.get('phase')
  const seasons = seasonsOf(st.kpis)
  const defSeason = seasons.length ? (dominantSeason(st)) : null
  const season = qs && seasons.some((s) => s.id === qs) ? qs : resetMissing ? defSeason : st.season
  if (season && season !== st.season) st.setSeason(season)
  const cur = useStore.getState()
  const phase = qp && isPhase(qp) && availablePhases(cur.districts, cur.season).includes(qp) ? qp
    : resetMissing ? dominantPhase(cur.kpis, cur.season, cur.districts) : cur.phase
  if (phase !== cur.phase) cur.setPhase(phase)
}
const dominantSeason = (st: ReturnType<typeof useStore.getState>) => {
  const s = seasonsOf(st.kpis)
  return (s.find((x) => x.status === 'sowing_now') ?? s[0])?.id ?? null
}

/**
 * Season and phase live in the URL: read once data has loaded (and on back/forward), written with replaceState on change.
 * Only active on scenario pages; elsewhere the query is left alone.
 */
export function useScenarioUrl(page: Page, active: boolean) {
  const loading = useStore((s) => s.loading)
  const season = useStore((s) => s.season)
  const phase = useStore((s) => s.phase)
  const [ready, setReady] = useState(false)
  const on = active && isScenarioPage(page)

  useEffect(() => {
    if (!active || loading) return
    applyUrl(false)
    setReady(true)
    const h = () => { if (isScenarioPage(parse())) applyUrl(true) }
    window.addEventListener('popstate', h)
    return () => window.removeEventListener('popstate', h)
  }, [active, loading])

  // arriving on a scenario page through a link that carries ?season/&phase (history entry or router push)
  useEffect(() => { if (on && ready) applyUrl(false) }, [on, ready, page])

  useEffect(() => {
    if (!on || !ready || !season) return
    replaceQuery((q) => { q.set('season', season); q.set('phase', phase) })
  }, [on, ready, season, phase])
}
const parse = () => {
  const a = window.location.pathname.split('/')[1]
  return a === 'planner' ? 'planner' : a === 'officer' || a === 'district' ? 'officer' : 'root'
}

/** `?season=…&phase=…` for links between scenario pages ('' until data has loaded). */
export function useScenarioQuery(): string {
  const season = useStore((s) => s.season)
  const phase = useStore((s) => s.phase)
  return season ? `?season=${encodeURIComponent(season)}&phase=${encodeURIComponent(phase)}` : ''
}
