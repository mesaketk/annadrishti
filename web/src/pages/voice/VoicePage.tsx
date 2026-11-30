import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent } from 'react'
import DistrictCombobox from '../../components/DistrictCombobox'
import { useStore } from '../../lib/store'
import { useScenario } from '../../lib/useScenario'
import { askVoice, isVoiceLang, isVoiceMock, playB64, setVoiceAuto, startRecording, voiceAuto, VoiceError, type Player, type Recorder, type VoiceLang, type VoiceResponse } from '../../lib/voice'
import { liveSupported } from '../../lib/live'
import LiveCallScreen from './LiveCall'
import Pictogram from './Pictogram'
import { AUTO, LANGS, LIVE, STR } from './strings'

type Phase = 'idle' | 'listening' | 'confirm' | 'thinking' | 'speaking' | 'followup' | 'missed'

const KCC = { label: 'Kisan Call Centre', phone: '1800-180-1551', tel: 'tel:18001801551' }
const FOCUS = 'focus-visible:outline focus-visible:outline-[3px] focus-visible:outline-offset-2 focus-visible:outline-ad-model'
const CHIP = `flex items-center gap-3.5 min-h-[64px] px-4 py-2.5 rounded-xl border border-ad-rule bg-ad-card text-ad-ink text-left text-[19px] ${FOCUS}`
const MAX_REC_S = 55
const HOLD_MS = 450

const CSS = `
@keyframes av-wave{0%,100%{transform:scaleY(.3)}50%{transform:scaleY(1)}}
@keyframes av-ring{0%{transform:scale(1);opacity:.5}100%{transform:scale(1.6);opacity:0}}
@keyframes av-dot{0%,80%,100%{opacity:.25}40%{opacity:1}}
@media (prefers-reduced-motion: reduce){.av-anim{animation:none!important}}
`

function readLang(v: string): VoiceLang { return (['hi', 'mr', 'te', 'en'] as const).find((l) => l === v) ?? 'hi' }
/** First visit (no saved language): the phone's own language if we speak it, else Hindi. */
function deviceLang(): VoiceLang {
  try { for (const l of navigator.languages ?? [navigator.language]) { const c = l.slice(0, 2).toLowerCase(); if (isVoiceLang(c) && (c !== 'en' || /-IN$/i.test(l))) return c } } catch { /* no navigator */ }
  return 'hi'
}

const Speaker = () => (
  <span aria-hidden className="w-10 h-10 shrink-0 rounded-full bg-ad-low grid place-items-center">
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M11 5L6 9H3v6h3l5 4V5z" /><path d="M15.5 8.5a5 5 0 0 1 0 7" /></svg>
  </span>
)

export function PushToTalk({ lgd: lgdProp, langInit, auto = false, onAuto }: { lgd?: number; langInit?: VoiceLang; auto?: boolean; onAuto?: (on: boolean) => void }) {
  const storeLang = useStore((s) => s.language)
  const setLanguage = useStore((s) => s.setLanguage)
  const myLgd = useStore((s) => s.myLgd)
  const setMyLgd = useStore((s) => s.setMyLgd)
  const byLgd = useStore((s) => s.byLgd)
  const { gkey, label: scenarioLabel } = useScenario()

  const urlLgd = useMemo(() => { const v = Number(new URLSearchParams(window.location.search).get('lgd')); return Number.isFinite(v) && v > 0 ? v : undefined }, [])
  const [picked, setPicked] = useState<number | null>(null)
  const [pickOpen, setPickOpen] = useState(false)
  const lgd = picked ?? lgdProp ?? urlLgd ?? myLgd ?? null
  const district = lgd != null ? byLgd.get(lgd) : undefined

  const [hasSaved] = useState(() => { try { return localStorage.getItem('annadrishti.language') != null } catch { return false } })
  const [chosen, setChosen] = useState<VoiceLang | null>(langInit ?? null)
  const lang: VoiceLang = chosen ?? (hasSaved ? readLang(storeLang) : deviceLang())
  const t = STR[lang]

  const [phase, setPhase] = useState<Phase>('idle')
  const [resp, setResp] = useState<VoiceResponse | null>(null)
  const [elapsed, setElapsed] = useState(0)
  const [slow, setSlow] = useState(false) // thinking > 10 s
  const [typing, setTyping] = useState(false)
  const [typed, setTyped] = useState('')
  const [issue, setIssue] = useState<null | 'denied' | 'unsupported' | 'net'>(null)
  const [prog, setProg] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [rate, setRate] = useState(1)
  const [hasMic, setHasMic] = useState(true)
  const [note, setNote] = useState('')

  const rec = useRef<Promise<Recorder> | null>(null)
  const player = useRef<Player | null>(null)
  const abort = useRef<AbortController | null>(null)
  const session = useRef<string | undefined>(undefined)
  const misses = useRef(0)
  const holding = useRef(false)
  const holdAt = useRef(0)
  const startXY = useRef<[number, number]>([0, 0])
  const keyUsed = useRef(false)
  const lastReq = useRef<{ text?: string; audio?: Blob; stage: 'ask' | 'confirm_yes' | 'confirm_no' } | null>(null)
  const phaseRef = useRef<Phase>('idle')
  phaseRef.current = phase

  const stopAudio = useCallback(() => {
    player.current?.stop(); player.current = null
    try { window.speechSynthesis?.cancel() } catch { /* not available */ }
    setPlaying(false)
  }, [])

  const speakLocal = useCallback((text: string) => { // last resort when the server sent no audio
    try {
      const u = new SpeechSynthesisUtterance(text)
      u.lang = LANGS.find((l) => l.id === lang)!.bcp
      window.speechSynthesis.cancel(); window.speechSynthesis.speak(u)
    } catch { /* not available */ }
  }, [lang])

  const play = useCallback((b64: string | null | undefined, r: number, fallbackText?: string, onEnd?: () => void) => {
    stopAudio()
    if (!b64) { if (fallbackText) speakLocal(fallbackText); return }
    setProg(0); setPlaying(true)
    player.current = playB64(b64, { rate: r, onProgress: setProg, onEnd: () => { setPlaying(false); onEnd?.() }, onError: () => setPlaying(false) })
  }, [stopAudio, speakLocal])

  // greeting: best effort (browsers may block autoplay before a touch; the speaker button is the reliable path)
  useEffect(() => { if (phase === 'idle' && !resp) speakLocal(t.greeting); return stopAudio }, []) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => { abort.current?.abort(); stopAudio(); void rec.current?.then((r) => r.cancel()).catch(() => undefined) }, [stopAudio])

  // elapsed clock while listening
  useEffect(() => {
    if (phase !== 'listening') return
    const t0 = Date.now(); setElapsed(0)
    const id = setInterval(() => { const s = (Date.now() - t0) / 1000; setElapsed(s); if (s >= MAX_REC_S) void finish() }, 250)
    return () => clearInterval(id)
  }, [phase]) // eslint-disable-line react-hooks/exhaustive-deps

  // "Stop" after 10 s of thinking
  useEffect(() => {
    setSlow(false)
    if (phase !== 'thinking') return
    const id = setTimeout(() => setSlow(true), 10000)
    return () => clearTimeout(id)
  }, [phase])

  const handle = useCallback((r: VoiceResponse) => {
    session.current = r.session; misses.current = r.misses ?? 0
    setResp(r); setIssue(null); setNote('')
    // auto mode: the server answered in the language the farmer spoke; follow it on screen and across the app
    if (auto && isVoiceLang(r.language) && r.language !== lang) { setChosen(r.language); setLanguage(r.language as never) }
    if (r.stage === 'confirm') { setPhase('confirm'); play(r.audio_b64, 1, r.confirm_prompt ?? undefined) }
    else if (r.stage === 'answer') { setPhase('speaking'); setRate(1); play(r.audio_b64, 1, (r.answer_lines ?? []).join(' ')) }
    else { setPhase('missed'); play(r.audio_b64, 1, undefined) }
  }, [play, stopAudio, auto, lang, setLanguage])

  const send = useCallback(async (req: { text?: string; audio?: Blob; stage: 'ask' | 'confirm_yes' | 'confirm_no' }, fromTyped = false) => {
    if (lgd == null) return
    lastReq.current = req
    stopAudio(); setPhase('thinking'); setIssue(null)
    const ctl = new AbortController(); abort.current = ctl
    try {
      const r = await askVoice(lgd, { ...req, language: lang, auto, scenario: gkey || undefined, session: session.current, misses: misses.current, signal: ctl.signal })
      if (fromTyped) setTyped('')
      handle(r)
    } catch (e) {
      if ((e as Error).name === 'AbortError') return
      setIssue('net'); setPhase(resp?.stage === 'confirm' && req.stage !== 'ask' ? 'confirm' : 'idle') // typed text is kept
      if (e instanceof VoiceError && fromTyped) setTyping(true)
    }
  }, [lgd, lang, auto, gkey, handle, stopAudio, resp])

  // ---- recording
  const begin = useCallback(async () => {
    if (lgd == null || phaseRef.current === 'thinking') return
    stopAudio(); setIssue(null); setPhase('listening')
    const p = startRecording(); rec.current = p
    try { await p } catch (e) {
      rec.current = null
      const name = (e as DOMException).name
      setHasMic(false); setIssue(name === 'NotAllowedError' || name === 'SecurityError' ? 'denied' : 'unsupported')
      setPhase('idle'); setTyping(true); holding.current = false
    }
  }, [lgd, stopAudio])

  const finish = useCallback(async () => {
    const p = rec.current; rec.current = null; holding.current = false
    if (!p) return
    try { const blob = await (await p).stop(); void send({ audio: blob, stage: 'ask' }) } catch { setPhase('idle') }
  }, [send])

  const cancelRec = useCallback(() => {
    const p = rec.current; rec.current = null; holding.current = false
    void p?.then((r) => r.cancel()).catch(() => undefined)
    setPhase('idle')
  }, [])

  const onPointerDown = (e: PointerEvent<HTMLButtonElement>) => {
    if (e.button !== 0 && e.pointerType === 'mouse') return
    if (phase === 'thinking') return
    if (phase === 'speaking') { stopAudio(); setPhase('followup'); return }
    if (phase === 'listening') { void finish(); return } // toggle mode: second tap sends
    try { e.currentTarget.setPointerCapture(e.pointerId) } catch { /* ignore */ }
    holding.current = true; holdAt.current = Date.now(); startXY.current = [e.clientX, e.clientY]
    void begin()
  }
  const onPointerUp = (e: PointerEvent<HTMLButtonElement>) => {
    if (!holding.current) return
    const [x, y] = startXY.current
    if (Math.hypot(e.clientX - x, e.clientY - y) > 90) { cancelRec(); return } // slid away = cancel
    if (Date.now() - holdAt.current < HOLD_MS) { holding.current = false; return } // quick tap: stay in toggle mode
    void finish()
  }
  const onKeyDown = (e: KeyboardEvent<HTMLButtonElement>) => {
    if (e.key !== ' ' && e.key !== 'Enter') return
    e.preventDefault(); if (e.repeat) return
    keyUsed.current = true
    if (phase === 'listening') void finish()
    else if (phase === 'speaking') { stopAudio(); setPhase('followup') }
    else void begin()
  }
  const onKeyUp = (e: KeyboardEvent<HTMLButtonElement>) => { if (e.key === ' ') e.preventDefault(); keyUsed.current = false }
  const onClick = (e: React.MouseEvent) => { // screen readers dispatch a bare click
    if (e.detail !== 0 || keyUsed.current) return
    if (phase === 'listening') void finish(); else if (phase === 'speaking') { stopAudio(); setPhase('followup') } else void begin()
  }

  const ask = (q: string) => { setTyping(false); void send({ text: q, stage: 'ask' }) }
  const goIdle = () => { stopAudio(); setPhase('idle') }

  // ---- speaking: caption highlight in step with audio
  const lines = resp?.answer_lines ?? []
  const active = useMemo(() => {
    if (!playing || !lines.length) return -1
    const w = lines.map((l) => Math.max(1, l.length)); const total = w.reduce((a, b) => a + b, 0)
    let acc = 0
    for (let i = 0; i < w.length; i++) { acc += w[i] / total; if (prog <= acc + 1e-6) return i }
    return lines.length - 1
  }, [playing, prog, lines])

  const share = async () => {
    const text = `${lines.join('\n')}\n— ${t.shareHead}`
    try { if (navigator.share) { await navigator.share({ text }); return } } catch (e) { if ((e as Error).name === 'AbortError') return }
    try { await navigator.clipboard.writeText(text); setNote(t.copied) } catch { /* clipboard blocked */ }
    window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, '_blank', 'noopener')
  }

  const mic = (() => {
    switch (phase) {
      case 'listening': return { bg: 'bg-ad-model', text: t.stopListening }
      case 'speaking': return { bg: 'bg-ad-ink-2', text: t.speakingStop }
      case 'thinking': return { bg: 'bg-ad-edge', text: t.wait }
      case 'confirm': return { bg: 'bg-ad-ink', text: t.orSayYes }
      case 'missed': return { bg: 'bg-ad-ink', text: t.sayAgain }
      default: return { bg: 'bg-ad-ink', text: t.tapToTalk }
    }
  })()
  const mm = Math.floor(elapsed / 60), ss = Math.floor(elapsed % 60)
  const wave = useMemo(() => Array.from({ length: 14 }, (_, i) => ((i * 37) % 9) / 10), [])
  const noLgd = lgd == null
  const caption: CSSProperties = { overflowWrap: 'anywhere' }

  return (
    <div className="min-h-[100dvh] bg-ad-paper text-ad-ink font-sans">
      <style>{CSS}</style>
      <div className="mx-auto w-full max-w-[430px] min-h-[100dvh] flex flex-col text-[18px] leading-normal">
        <header className="flex items-center gap-3 px-5 py-4 border-b border-ad-rule">
          <button type="button" onClick={() => setPickOpen((o) => !o)} aria-expanded={pickOpen} className={`flex-1 min-w-0 min-h-[56px] text-left rounded-lg ${FOCUS}`}>
            <span className="block text-2xl font-semibold leading-tight truncate">{district?.district ?? t.pickDistrict}</span>
            <span className="block text-sm text-ad-muted truncate">{scenarioLabel}</span>
          </button>
          <label className="sr-only" htmlFor="voice-lang">{t.language}</label>
          <select id="voice-lang" value={auto ? 'auto' : lang} onChange={(e) => { stopAudio(); const v = e.target.value; if (v === 'auto') { onAuto?.(true); return } onAuto?.(false); setChosen(v as VoiceLang); setLanguage(v as never) }}
            className={`min-h-[56px] px-3 rounded-full border border-ad-edge bg-ad-card text-base ${FOCUS}`}>
            {onAuto && <option value="auto">{AUTO[lang].label} · {LANGS.find((l) => l.id === lang)?.label}</option>}
            {LANGS.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
          </select>
        </header>

        <main className="flex-1 min-h-0 px-5 pt-6 pb-3 flex flex-col gap-4" aria-live="polite">
          {(noLgd || pickOpen) && (
            <div className="flex flex-col gap-2">
              <div className="text-base font-semibold">{t.pickDistrict}</div>
              <DistrictCombobox value={lgd} lang={storeLang} big onPick={(l) => { setPicked(l); setMyLgd(l); setPickOpen(false) }} />
            </div>
          )}

          {issue && (
            <div role="alert" className="rounded-xl border border-ad-act bg-ad-card p-4 text-base text-ad-ink">
              <p className="m-0">{issue === 'denied' ? t.micDenied : issue === 'unsupported' ? t.micUnsupported : t.netError}</p>
              {issue === 'net' && lastReq.current && (
                <button type="button" onClick={() => void send(lastReq.current!, !!typed)} className={`mt-3 min-h-[56px] px-5 rounded-xl border-2 border-ad-ink font-semibold ${FOCUS}`}>{t.retry}</button>
              )}
            </div>
          )}

          {phase === 'idle' && (
            <div className="flex flex-col gap-4">
              <div>
                <h1 className="m-0 font-display text-[34px] font-semibold leading-tight">{t.title}</h1>
              </div>
              <div className="flex items-start gap-3">
                <p className="m-0 text-ad-ink-2 flex-1">{t.intro}</p>
                <button type="button" aria-label={t.greeting} onClick={() => speakLocal(t.greeting)} className={`min-w-[56px] min-h-[56px] rounded-full border border-ad-edge bg-ad-card grid place-items-center ${FOCUS}`}><Speaker /></button>
              </div>
              {t.examples.map((q) => (
                <button key={q} type="button" disabled={noLgd} onClick={() => ask(q)} className={`${CHIP} disabled:opacity-50`}><Speaker /><span className="font-medium">{q}</span></button>
              ))}
            </div>
          )}

          {phase === 'listening' && (
            <div className="flex flex-col gap-5 flex-1">
              <div className="flex items-baseline gap-3 text-base font-semibold text-ad-model">
                <span>{t.listening}</span><span className="tabular-nums text-ad-muted font-normal">{mm}:{String(ss).padStart(2, '0')}</span>
              </div>
              <div aria-hidden className="mt-auto h-[72px] flex items-center justify-center gap-1.5">
                {wave.map((d, i) => <span key={i} className="av-anim w-1.5 h-16 rounded-[3px] bg-ad-model" style={{ transformOrigin: 'center', animation: `av-wave .9s ease-in-out ${d}s infinite` }} />)}
              </div>
              <p className="m-0 text-center text-[15px] text-ad-muted">{t.releaseToSend}</p>
              <button type="button" onClick={cancelRec} className={`self-center min-h-[56px] px-6 rounded-xl border border-ad-edge text-base ${FOCUS}`}>{t.cancel}</button>
            </div>
          )}

          {phase === 'confirm' && resp && (
            <div className="flex flex-col gap-[18px] flex-1">
              <div className="text-[15px] text-ad-muted">{t.youAsked}</div>
              <p className="m-0 text-[30px] font-medium leading-[1.3]" style={caption}>{resp.confirm_prompt}</p>
              <div className="mt-auto grid grid-cols-2 gap-2.5">
                <button type="button" onClick={() => void send({ stage: 'confirm_yes' })} className={`min-h-[72px] rounded-[14px] bg-ad-done text-white text-2xl font-semibold flex items-center justify-center gap-2 ${FOCUS}`}>
                  <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M5 12.5l4.5 4.5L19 7" /></svg>{t.yes}
                </button>
                <button type="button" onClick={() => { stopAudio(); void askVoice(lgd!, { stage: 'confirm_no', language: lang, session: session.current }).catch(() => undefined); void begin() }}
                  className={`min-h-[72px] rounded-[14px] border-2 border-ad-ink text-xl font-semibold ${FOCUS}`}>{t.noAgain}</button>
              </div>
            </div>
          )}

          {phase === 'thinking' && (
            <div className="flex flex-col gap-4 flex-1 justify-center items-center text-center">
              <div aria-hidden className="flex gap-2.5">
                {[0, 0.2, 0.4].map((d) => <span key={d} className="av-anim w-3.5 h-3.5 rounded-full bg-ad-ink" style={{ animation: `av-dot 1.2s ${d}s infinite` }} />)}
              </div>
              <p className="m-0 text-[26px] font-medium">{t.thinking}</p>
              {slow && (
                <>
                  <p className="m-0 text-base text-ad-muted">{t.stillThinking}</p>
                  <button type="button" onClick={() => { abort.current?.abort(); goIdle() }} className={`min-h-[56px] px-6 rounded-xl border-2 border-ad-ink font-semibold ${FOCUS}`}>{t.stop}</button>
                </>
              )}
            </div>
          )}

          {phase === 'speaking' && resp && (
            <div className="flex flex-col gap-4 flex-1">
              {resp.picture && (
                <div className="bg-ad-card border border-ad-rule rounded-[14px] p-4 flex items-center gap-4">
                  <span aria-hidden className="w-[72px] h-[72px] shrink-0 rounded-[14px] bg-ad-low grid place-items-center text-ad-ink"><Pictogram id={resp.picture} /></span>
                  <div className="text-2xl font-bold leading-tight">{t.pictures[resp.picture]}</div>
                </div>
              )}
              <div className="flex flex-col gap-2 text-xl leading-[1.45]">
                {lines.map((l, i) => (
                  <p key={i} className={`m-0 rounded-md px-1.5 py-0.5 ${i === active ? 'bg-ad-highlight text-ad-ink' : active >= 0 && i > active ? 'text-ad-muted' : 'text-ad-ink'}`} style={caption}>{l}</p>
                ))}
              </div>
              <div className="mt-auto grid grid-cols-3 gap-2">
                <button type="button" onClick={() => { setRate(1); play(resp.audio_b64, 1, lines.join(' ')) }} className={`min-h-[56px] rounded-xl border border-ad-edge bg-ad-card text-base ${FOCUS}`}>{t.replay}</button>
                <button type="button" aria-pressed={rate < 1} onClick={() => { const r = rate < 1 ? 1 : 0.8; setRate(r); play(resp.audio_b64, r, lines.join(' ')) }} className={`min-h-[56px] rounded-xl border text-base ${rate < 1 ? 'border-ad-model border-2 bg-ad-card' : 'border-ad-edge bg-ad-card'} ${FOCUS}`}>{t.slower}</button>
                <button type="button" onClick={() => void share()} className={`min-h-[56px] rounded-xl border border-ad-edge bg-ad-card text-base ${FOCUS}`}>{note || t.share}</button>
              </div>
              <button type="button" onClick={() => { stopAudio(); setPhase('followup') }} className={`min-h-[56px] rounded-xl bg-ad-ink text-ad-card text-lg font-semibold ${FOCUS}`}>{t.next}</button>
            </div>
          )}

          {phase === 'followup' && (
            <div className="flex flex-col gap-3.5 flex-1">
              <p className="m-0 text-[28px] font-medium leading-[1.3]">{t.more}</p>
              {(resp?.followups ?? []).slice(0, 2).map((f) => (
                <button key={f} type="button" onClick={() => ask(f)} className={`${CHIP} text-xl`}><Speaker />{f}</button>
              ))}
              <a href={KCC.tel} className={`flex items-center gap-3.5 min-h-[64px] px-4 py-2.5 rounded-xl bg-ad-ink text-ad-card no-underline text-xl ${FOCUS}`}>
                <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2" /></svg>
                {t.person}
              </a>
            </div>
          )}

          {phase === 'missed' && (
            <div className="flex flex-col gap-4 flex-1">
              <p className="m-0 text-[28px] font-medium leading-[1.3]" style={caption}>{resp?.answer_lines?.[0] || t.missed}</p>
              <p className="m-0 text-ad-ink-2">{t.missedHelp}</p>
              {resp?.stage === 'handoff' && (
                <a href={`tel:${(resp.handoff?.phone ?? KCC.phone).replace(/[^\d+]/g, '')}`} className={`mt-auto flex items-center justify-center gap-3 min-h-[64px] rounded-xl bg-ad-ink text-ad-card no-underline text-xl font-semibold ${FOCUS}`}>
                  {t.callCentre} · {resp.handoff?.phone ?? KCC.phone}
                </a>
              )}
            </div>
          )}
        </main>

        <footer className="px-5 pt-3 pb-7 flex flex-col items-center gap-2.5">
          {typing || !hasMic ? (
            <form className="w-full flex flex-col gap-2" onSubmit={(e) => { e.preventDefault(); if (typed.trim()) { void send({ text: typed.trim(), stage: 'ask' }, true) } }}>
              <label htmlFor="voice-typed" className="text-base font-medium">{t.typeLabel}</label>
              <div className="flex gap-2">
                <input id="voice-typed" value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={t.typePlaceholder} disabled={noLgd}
                  className={`flex-1 min-w-0 min-h-[56px] px-4 rounded-xl border border-ad-edge bg-ad-card text-lg ${FOCUS}`} />
                <button type="submit" disabled={noLgd || !typed.trim() || phase === 'thinking'} className={`min-h-[56px] px-5 rounded-xl bg-ad-model text-white font-semibold disabled:opacity-50 ${FOCUS}`}>{t.send}</button>
              </div>
            </form>
          ) : null}
          {hasMic && (
            <button type="button" aria-label={mic.text} disabled={noLgd}
              aria-pressed={phase === 'listening'}
              onPointerDown={onPointerDown} onPointerUp={onPointerUp} onPointerCancel={() => { if (holding.current) cancelRec() }}
              onKeyDown={onKeyDown} onKeyUp={onKeyUp} onClick={onClick} onContextMenu={(e) => e.preventDefault()}
              className={`relative w-[104px] h-[104px] rounded-full border-0 grid place-items-center text-white touch-none select-none disabled:opacity-40 ${mic.bg} ${FOCUS}`}>
              {phase === 'listening' && <span aria-hidden className="av-anim absolute inset-0 rounded-full border-[3px] border-ad-model" style={{ animation: 'av-ring 1.4s ease-out infinite' }} />}
              {phase === 'listening' || phase === 'speaking'
                ? <span aria-hidden className="w-[30px] h-[30px] rounded-md bg-white" />
                : <svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></svg>}
            </button>
          )}
          <div className="text-base font-medium text-ad-ink-2">{hasMic ? mic.text : ''}</div>
          {hasMic && !typing && (
            <button type="button" onClick={() => setTyping(true)} className={`min-h-[56px] px-4 text-base underline text-ad-ink-2 ${FOCUS}`}>{t.typeInstead}</button>
          )}
          <p className="m-0 text-xs text-ad-muted text-center">{STR.en.scenarios}{lang !== 'en' && <><br />{t.scenarios}</>}{isVoiceMock() && <><br />MOCK data (voice endpoint not deployed)</>}</p>
        </footer>
      </div>
    </div>
  )
}

const MODE_KEY = 'annadrishti.voiceMode'
type Mode = 'live' | 'hold'

/** /farmer/ask: native "Talk" call by default where supported; "Press and hold" is the fallback flow. */
export default function VoicePage({ lgd: lgdProp }: { lgd?: number }) {
  const supported = useMemo(() => liveSupported(), [])
  const storeLang = useStore((s) => s.language)
  const myLgd = useStore((s) => s.myLgd)
  const setMyLgd = useStore((s) => s.setMyLgd)
  const [hasSaved] = useState(() => { try { return localStorage.getItem('annadrishti.language') != null } catch { return false } })
  const [lang, setLang] = useState<VoiceLang>(hasSaved ? readLang(storeLang) : deviceLang())
  const [auto, setAuto] = useState(voiceAuto)
  const onAuto = (on: boolean) => { setVoiceAuto(on); setAuto(on) }
  const [mode, setMode] = useState<Mode>(() => {
    if (!supported) return 'hold'
    try { return localStorage.getItem(MODE_KEY) === 'hold' ? 'hold' : 'live' } catch { return 'live' }
  })
  const [notice, setNotice] = useState('')
  const [picked, setPicked] = useState<number | null>(null)
  const urlLgd = useMemo(() => { const v = Number(new URLSearchParams(window.location.search).get('lgd')); return Number.isFinite(v) && v > 0 ? v : undefined }, [])
  const lgd = picked ?? lgdProp ?? urlLgd ?? myLgd ?? null
  const t = LIVE[lang]

  const choose = (m: Mode) => {
    setNotice('')
    try { if (localStorage.getItem('annadrishti.language') != null) setLang(readLang(useStore.getState().language)) } catch { /* private mode */ } // the other mode may have changed it
    try { localStorage.setItem(MODE_KEY, m) } catch { /* private mode */ }
    setMode(m)
  }

  const seg = (m: Mode, label: string) => (
    <button key={m} type="button" role="radio" aria-checked={mode === m} onClick={() => choose(m)}
      className={`flex-1 min-h-[56px] rounded-full text-base font-semibold ${mode === m ? 'bg-ad-ink text-ad-card' : 'text-ad-ink-2'} ${FOCUS}`}>{label}</button>
  )

  return (
    <div className="bg-ad-paper">
      {supported && (
        <div className="mx-auto w-full max-w-[430px] px-5 pt-3">
          <div role="radiogroup" aria-label={t.modeLabel} className="flex gap-1 p-1 rounded-full border border-ad-edge bg-ad-card">
            {seg('live', t.modeTalk)}{seg('hold', t.modeHold)}
          </div>
          {notice && <div role="alert" className="mt-3 rounded-xl border border-ad-ink bg-ad-card p-3 text-base">{notice}</div>}
        </div>
      )}
      {mode === 'live' && supported
        ? <LiveCallScreen lgd={lgd} lang={lang} onLang={setLang} auto={auto} onAuto={onAuto} onLgd={(l) => { setPicked(l); setMyLgd(l) }}
            onFallback={(n) => { setNotice(n); setMode('hold') }} />
        : <PushToTalk key={lang} lgd={lgd ?? undefined} langInit={supported || hasSaved ? lang : undefined} auto={auto} onAuto={onAuto} />}
    </div>
  )
}
