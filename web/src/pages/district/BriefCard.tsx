// Department brief (existing /api/advisory, audience official) + Gemini voice (/api/advisory/{lgd}/audio).
// Feedback rules (States.dc.html): press changes something at once; >1 s says what it is doing; >10 s offers Stop.
import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, getAdvisory, getAdvisoryAudio } from '../../lib/api'
import { useStore } from '../../lib/store'
import { Markdown } from '../../components/advisory'
import { Icon } from '../../components/ui'
import type { Department, District } from '../../types'
import { Chip } from './Tiles'

const briefCache = new Map<string, string>()
const audioCache = new Map<string, string>() // key -> object URL

/** True once `busy` has lasted `ms` (used for the 1 s "say what you are doing" and 10 s "offer Stop" thresholds). */
function useAfter(busy: boolean, ms: number): boolean {
  const [late, setLate] = useState(false)
  useEffect(() => {
    if (!busy) { setLate(false); return }
    const t = setTimeout(() => setLate(true), ms)
    return () => clearTimeout(t)
  }, [busy, ms])
  return late
}

const btn = 'inline-flex min-h-[48px] items-center justify-center gap-2 rounded-[10px] px-5 font-semibold transition-colors motion-reduce:transition-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ad-model disabled:cursor-not-allowed disabled:opacity-60'
const StopIcon = () => <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="6" y="6" width="12" height="12" rx="1.5" /></svg>

export default function BriefCard({ d, scenarioKey, dept, deptLabel, showLineage }: { d: District; scenarioKey: string; dept: Department; deptLabel: string; showLineage: boolean }) {
  const mock = useStore((s) => s.mock)
  const key = `${d.lgd}|${scenarioKey}|${dept}`
  const [, bump] = useState(0)
  const [busyKey, setBusyKey] = useState<string | null>(null)
  const [err, setErr] = useState<{ key: string; msg: string } | null>(null)
  const req = useRef(0)
  const md = briefCache.get(key) ?? null
  const writing = busyKey === key
  const wLate = useAfter(writing, 1000), wStop = useAfter(writing, 10000)

  useEffect(() => { req.current++; setBusyKey(null) }, [key])

  const write = useCallback(async (force = false) => {
    if (force) briefCache.delete(key)
    if (briefCache.has(key)) { bump((n) => n + 1); return }
    const id = ++req.current
    setBusyKey(key); setErr(null)
    try {
      const text = await getAdvisory(d, 'official', 'en', scenarioKey, mock, { department: dept })
      if (id === req.current) briefCache.set(key, text)
    } catch (e) {
      if (id === req.current) setErr({ key, msg: e instanceof Error ? e.message : 'Request failed' })
    } finally { if (id === req.current) setBusyKey(null); bump((n) => n + 1) }
  }, [key, d, scenarioKey, mock, dept])
  const stopWrite = () => { req.current++; setBusyKey(null) }

  // ---- voice
  const aKey = `${d.lgd}|${scenarioKey}`
  const audio = useRef<HTMLAudioElement | null>(null)
  const [aState, setAState] = useState<'idle' | 'loading' | 'playing' | 'paused'>('idle')
  const [aErr, setAErr] = useState<string | null>(null)
  const areq = useRef(0)
  const aLate = useAfter(aState === 'loading', 1000), aStop = useAfter(aState === 'loading', 10000)
  useEffect(() => () => { audio.current?.pause(); areq.current++ }, [])
  useEffect(() => { audio.current?.pause(); audio.current = null; areq.current++; setAState('idle'); setAErr(null) }, [aKey])

  const attach = (url: string) => {
    const el = new Audio(url)
    el.onended = () => setAState('idle')
    el.onpause = () => { if (!el.ended) setAState((s) => (s === 'playing' ? 'paused' : s)) }
    el.onplay = () => setAState('playing')
    audio.current = el
    return el.play().catch(() => setAState('paused'))
  }
  const listen = async () => {
    if (aState === 'playing') { audio.current?.pause(); return }
    if (aState === 'paused' && audio.current) { void audio.current.play(); return }
    setAErr(null)
    const cached = audioCache.get(aKey)
    if (cached) { setAState('playing'); void attach(cached); return }
    const id = ++areq.current
    setAState('loading')
    try {
      const blob = await getAdvisoryAudio(d.lgd, 'en', scenarioKey)
      if (id !== areq.current) return
      const url = URL.createObjectURL(blob)
      audioCache.set(aKey, url)
      setAState('playing'); void attach(url)
    } catch (e) {
      if (id !== areq.current) return
      setAState('idle')
      setAErr(e instanceof ApiError && e.status === 503 ? 'Voice is not set up on this server.' : 'Could not load the voice. Try again.')
    }
  }
  const stopListen = () => { areq.current++; audio.current?.pause(); audio.current = null; setAState('idle') }

  return (
    <section aria-labelledby="brief-h" className={`rounded-xl border bg-ad-card px-7 py-6 transition-colors duration-200 motion-reduce:transition-none ${showLineage ? 'border-ad-model' : 'border-ad-rule'}`}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <h2 id="brief-h" className="text-[13px] font-semibold uppercase tracking-[0.08em] text-ad-muted">Brief for {deptLabel}</h2>
        <div className="flex flex-wrap items-center gap-2">
          {aState === 'loading' && aStop && <button type="button" onClick={stopListen} className={`${btn} border border-ad-ink text-ad-ink hover:bg-ad-band`}><StopIcon />Stop</button>}
          <button type="button" onClick={() => void listen()} disabled={aState === 'loading'} aria-busy={aState === 'loading'} className={`${btn} bg-ad-ink text-ad-card hover:bg-ad-ink-2`}>
            {aState === 'loading' ? <span className="h-[18px] w-[18px] animate-spin rounded-full border-2 border-current border-t-transparent motion-reduce:animate-none" aria-hidden />
              : <Icon name={aState === 'playing' ? 'pause' : 'play_arrow'} fill size={22} />}
            {aState === 'playing' ? 'Pause' : aState === 'paused' ? 'Resume' : aState === 'loading' ? 'Getting the voice' : 'Listen'}
          </button>
          {aState === 'playing' || aState === 'paused' ? <button type="button" onClick={stopListen} className={`${btn} border border-ad-ink text-ad-ink hover:bg-ad-band`}><StopIcon />Stop</button> : null}
        </div>
      </div>
      <div role="status" aria-live="polite" className="mt-1 min-h-[22px] text-[14px] text-ad-muted">
        {aState === 'loading' && aLate && 'Gemini is turning the brief into speech. This can take a few seconds.'}
        {aErr && <span className="text-ad-act">{aErr}</span>}
      </div>

      {!md && !writing && err?.key !== key && (
        <div className="mt-2">
          <p className="max-w-[60ch] font-display text-[22px] leading-snug text-ad-ink-2">A one-page plan for {d.district}, written for the {deptLabel} department: what is happening, what to do first and by when.</p>
          <button type="button" onClick={() => void write()} className={`${btn} mt-4 bg-ad-ink text-ad-card hover:bg-ad-ink-2`}>Write the {deptLabel} brief</button>
        </div>
      )}
      {writing && (
        <div className="mt-2" aria-busy="true">
          <div className="flex items-center gap-3">
            <span className="h-[18px] w-[18px] animate-spin rounded-full border-2 border-ad-ink border-t-transparent motion-reduce:animate-none" aria-hidden />
            <span className="text-[16px]" role="status">{wLate ? 'Reading the district numbers, then writing. About 10 seconds.' : 'Writing…'}</span>
            {wStop && <button type="button" onClick={stopWrite} className={`${btn} ml-auto border border-ad-ink text-ad-ink hover:bg-ad-band`}><StopIcon />Stop</button>}
          </div>
        </div>
      )}
      {err?.key === key && !writing && (
        <div className="mt-2 rounded-lg border border-ad-act bg-[#F2D9CF] p-4 text-[15px] text-[#6E2410]" role="alert">
          Could not write the brief: {err.msg}
          <button type="button" onClick={() => void write(true)} className={`${btn} ml-3 min-h-[44px] border border-ad-ink bg-ad-card text-ad-ink`}>Try again</button>
        </div>
      )}
      {md && !writing && (
        <div className="mt-2">
          <Markdown>{md}</Markdown>
          <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-ad-rule pt-3">
            <button type="button" onClick={() => void write(true)} className={`${btn} border border-ad-ink text-ad-ink hover:bg-ad-band`}>Write it again</button>
            <span className="text-[13px] text-ad-muted">Scenarios built from past years, not exact forecasts.</span>
          </div>
        </div>
      )}

      <div className={`grid transition-[grid-template-rows,opacity] duration-300 ease-out motion-reduce:transition-none ${showLineage ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0'}`} aria-hidden={!showLineage}>
        <div className="overflow-hidden">
          <div className="mt-4 flex flex-wrap gap-1.5 border-t border-dashed border-ad-edge pt-3">
            <Chip kind="ai">Gemini wrote it from these numbers</Chip>
            <Chip kind="ai">Gemini voice reads it</Chip>
          </div>
        </div>
      </div>
    </section>
  )
}
