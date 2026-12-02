import { useEffect, useRef, useState } from 'react'
import { Spinner } from './components/ui'
import { bootstrap } from './lib/api'
import { useStore } from './lib/store'
import { navigate, uiVersion, useRoute, usePage, lastPath, rememberLast } from './lib/route'
import Header from './components/Header'
import RolePicker from './components/RolePicker'
import ChatPanel from './components/ChatPanel'
import Footer from './components/Footer'
import MethodsModal from './components/MethodsModal'
import TrackerSheet from './components/TrackerSheet'
import FarmerRoute from './routes/FarmerRoute'
import OfficerRoute from './routes/OfficerRoute'
import PlannerRoute from './routes/PlannerRoute'
import HeaderV2 from './components/shell/HeaderV2'
import ScenarioLine from './components/shell/ScenarioLine'
import { isScenarioPage, useScenarioUrl } from './components/shell/useScenarioUrl'
import { FooterV2 } from './components/Footer'
import HowPage from './pages/how/HowPage'
import IndiaPage from './pages/india/IndiaPage'
import DistrictPage from './pages/district/DistrictPage'
import VoicePage from './pages/voice/VoicePage'
import { dominantPhase, scenarioKey } from './lib/scenario'

function AppV1() {
  const { loading, error, setData, setError, role, setRole, mode, setMode } = useStore()
  const route = useRoute()
  const [methods, setMethods] = useState(false)
  const [picker, setPicker] = useState(false)
  useEffect(() => {
    bootstrap().then((b) => setData(b.districts, b.kpis, b.mock)).catch((e: Error) => setError(e.message))
  }, [setData, setError])

  // the URL is the source of truth for the role; "/" redirects to the remembered role (or asks)
  useEffect(() => {
    if (route === 'root') { if (role) navigate(role, true) } else if (route !== role) setRole(route)
  }, [route, role, setRole])
  useEffect(() => {
    document.documentElement.classList.toggle('farmer', route === 'farmer')
    if (route === 'farmer' && mode === 'history') setMode('now')
  }, [route, mode, setMode])

  const first = route === 'root' && !role
  return (
    <div className="flex h-[100dvh] flex-col bg-surface">
      <Header onMethods={() => setMethods(true)} />
      {loading ? (
        <div className="grid flex-1 place-items-center"><Spinner label="Loading district data…" /></div>
      ) : error ? (
        <div className="grid flex-1 place-items-center p-8 text-center md-body-large text-act-ink">Could not load data: {error}</div>
      ) : (
        <>
          {route === 'farmer' && <FarmerRoute />}
          {route === 'officer' && <OfficerRoute />}
          {route === 'planner' && <PlannerRoute />}
          {route !== 'root' && <ChatPanel />}
        </>
      )}
      {route !== 'farmer' && <Footer onMethods={() => setMethods(true)} />}
      <RolePicker open={first || picker} onClose={() => setPicker(false)} dismissible={!first} />
      {methods && <MethodsModal onClose={() => setMethods(false)} />}
      {(route === 'officer' || route === 'planner') && !loading && <TrackerSheet />}
    </div>
  )
}

/** Lowest national priority rank under the outlook scenario (the #1 district). */
function topRanked(): number | null {
  const { districts, kpis, season } = useStore.getState()
  const phase = dominantPhase(kpis, season, districts)
  let best: [number, number] | null = null
  for (const d of districts) {
    const r = d.risk?.[scenarioKey(d, season, phase)]?.actions?.priority_rank_national
    if (typeof r === 'number' && (!best || r < best[0])) best = [r, d.lgd]
  }
  return best ? best[1] : null
}

/** New "Field report" shell: header with nav, scenario line on India/District, routed pages, footer. */
function AppV2() {
  const { loading, error, setData, setError, setRole, historyMode, setHistoryMode, setMyLgd, mode, setMode } = useStore()
  const { page, lgd } = usePage()
  const [methods, setMethods] = useState(false)
  const mainRef = useRef<HTMLElement>(null)
  useEffect(() => {
    bootstrap().then((b) => setData(b.districts, b.kpis, b.mock)).catch((e: Error) => setError(e.message))
  }, [setData, setError])
  useScenarioUrl(page, true)

  // "/" -> the last page (first visit: /how; no role modal)
  useEffect(() => {
    if (page !== 'root') return
    const role = useStore.getState().role
    navigate(lastPath() ?? (role ? `/${role}` : '/how'), true)
  }, [page])
  // keep the old role API in step with the URL
  useEffect(() => { if (page === 'planner' || page === 'officer' || page === 'farmer') setRole(page) }, [page, setRole])
  useEffect(() => {
    document.documentElement.classList.toggle('farmer', page === 'farmer')
    if (page !== 'planner' && historyMode) setHistoryMode(false)
    if (page === 'farmer' && mode === 'history') setMode('now')
  }, [page, historyMode, setHistoryMode, mode, setMode])
  // /officer and /district/:lgd: remember the district; /officer alone resolves to the remembered or #1-ranked one
  useEffect(() => {
    if (loading || page !== 'officer') return
    const st = useStore.getState()
    if (lgd != null) { if (st.myLgd !== lgd && st.byLgd.has(lgd)) setMyLgd(lgd); return }
    const target = st.myLgd != null && st.byLgd.has(st.myLgd) ? st.myLgd : topRanked()
    if (target != null) navigate(`/district/${target}${window.location.search}`, true)
  }, [loading, page, lgd, setMyLgd])
  // remember the last page (after the scenario query has been written)
  const season = useStore((s) => s.season)
  const phase = useStore((s) => s.phase)
  useEffect(() => { if (!loading) rememberLast() }, [loading, page, lgd, season, phase])
  useEffect(() => { mainRef.current?.scrollTo?.(0, 0) }, [page, lgd])

  const body = (() => {
    if (loading) return <div className="grid min-h-[40vh] place-items-center"><Spinner label="Loading district data…" /></div>
    if (error) return <div className="grid min-h-[40vh] place-items-center p-8 text-center text-lg text-ad-act">Could not load data: {error}</div>
    if (page === 'how') return <HowPage onMethods={() => setMethods(true)} />
    if (page === 'planner') return <IndiaPage />
    if (page === 'officer') return lgd != null ? <DistrictPage lgd={lgd} /> : <div className="grid min-h-[40vh] place-items-center"><Spinner label="Finding your district…" /></div>
    if (page === 'ask') return <VoicePage lgd={lgd ?? useStore.getState().myLgd ?? undefined} />
    return null
  })()
  const showTracker = (page === 'planner' || page === 'officer') && !loading

  return (
    <div className="flex h-[100dvh] flex-col bg-ad-paper font-sans text-[16px] leading-normal text-ad-ink">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded-md focus:bg-ad-card focus:px-3 focus:py-2">Skip to content</a>
      <HeaderV2 onMethods={() => setMethods(true)} />
      {!loading && !error && isScenarioPage(page) && <ScenarioLine />}
      {page === 'farmer' && !loading && !error ? (
        <><FarmerRoute /><ChatPanel /></>
      ) : (
        <main id="main" ref={mainRef} data-scroll-root className="min-h-0 flex-1 overflow-y-auto">
          {body}
          {page !== 'root' && <FooterV2 onMethods={() => setMethods(true)} />}
        </main>
      )}
      {methods && <MethodsModal onClose={() => setMethods(false)} />}
      {showTracker && <TrackerSheet />}
    </div>
  )
}

export default function App() {
  const [ui] = useState(uiVersion)
  return ui === 'v1' ? <AppV1 /> : <AppV2 />
}
