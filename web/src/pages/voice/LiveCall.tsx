import { useCallback, useEffect, useRef, useState } from 'react'
import DistrictCombobox from '../../components/DistrictCombobox'
import { LiveCall as Call, type LiveEvent } from '../../lib/live'
import { useStore } from '../../lib/store'
import { useScenario } from '../../lib/useScenario'
import { isVoiceLang, type PictureId, type VoiceLang } from '../../lib/voice'
import Pictogram from './Pictogram'
import { AUTO, FARM, LANGS, LIVE, PICTURE_WORDS, STR, SUPPORT } from './strings'

const ACCENT = '#234A7A'
const FOCUS = 'focus-visible:outline focus-visible:outline-[3px] focus-visible:outline-offset-2 focus-visible:outline-ad-model'
const KCC_TEL = 'tel:18001801551'
const CSS = `
@keyframes lv-ring{0%{transform:scale(1);opacity:.55}100%{transform:scale(1.7);opacity:0}}
@keyframes lv-breath{0%,100%{transform:scale(1)}50%{transform:scale(1.06)}}
@media (prefers-reduced-motion: reduce){.lv-anim{animation:none!important}}
`

type Phase = 'idle' | 'connecting' | 'incall' | 'ended'
interface Msg { id: number; who: 'you' | 'agent'; text: string; done: boolean; unverified?: string[]; grounded?: boolean; first?: boolean }
interface Farm { crops: string[]; stage?: string; water?: string; holding?: string }
interface Handoff { label: string; phone: string }

/** Transcription may arrive as deltas or as the running text: replace if it extends, otherwise append. */
function merge(prev: string, next: string): string {
  if (!prev) return next
  if (next.startsWith(prev)) return next
  if (prev.startsWith(next)) return prev
  return /^[\s.,?!।]/.test(next) ? prev + next : prev + ' ' + next
}

// Suggested videos (agent `videos` frames). English and Hindi; other languages use English labels. Hindi needs native-speaker review.
const VIDEOS = {
  en: { title: 'Suggested videos', more: 'More videos on YouTube', note: 'Found with Google Search. Only channels of public institutions (ICAR, Krishi Vigyan Kendras, agricultural universities, Doordarshan) are suggested.' },
  hi: { title: 'सुझाए गए वीडियो', more: 'YouTube पर और वीडियो', note: 'Google Search से मिले। केवल सरकारी संस्थाओं के चैनल (ICAR, कृषि विज्ञान केंद्र, कृषि विश्वविद्यालय, दूरदर्शन) सुझाए जाते हैं।' },
}

/** "What I know about your farm": fills in as the agent's `profile` frames arrive. */
function FarmStrip({ farm, lang }: { farm: Farm; lang: VoiceLang }) {
  const f = FARM[lang]
  const rows: [string, string[]][] = []
  if (farm.crops.length) rows.push([f.crops, farm.crops])
  if (farm.water) rows.push([f.water, [f.waterV[farm.water] ?? farm.water]])
  if (farm.holding) rows.push([f.land, [f.landV[farm.holding] ?? farm.holding]])
  if (farm.stage) rows.push([f.stage, [f.stageV[farm.stage] ?? farm.stage]])
  return (
    <section aria-label={f.title} data-testid="farm-strip" className="rounded-xl border border-ad-rule bg-ad-card px-3 py-2">
      <div className="text-xs font-semibold text-ad-muted">{f.title}</div>
      {rows.length === 0 ? <p className="m-0 mt-1 text-sm text-ad-muted">{f.empty}</p> : (
        <dl className="m-0 mt-1 flex flex-col gap-1" aria-live="polite">
          {rows.map(([k, vals]) => (
            <div key={k} className="flex flex-wrap items-center gap-x-2 gap-y-1">
              <dt className="text-xs text-ad-muted min-w-[52px]">{k}</dt>
              {vals.map((v) => <dd key={v} className="m-0 rounded-full border border-ad-edge bg-ad-paper px-2.5 py-0.5 text-[15px]" style={{ overflowWrap: 'anywhere' }}>{v}</dd>)}
            </div>
          ))}
        </dl>
      )}
    </section>
  )
}

const fmt = (s: number) => `${Math.floor(Math.max(0, s) / 60)}:${String(Math.floor(Math.max(0, s) % 60)).padStart(2, '0')}`

interface Props {
  lgd: number | null
  lang: VoiceLang
  onLang: (l: VoiceLang) => void
  /** follow the language the farmer speaks (server-detected) */
  auto: boolean
  onAuto: (on: boolean) => void
  onLgd: (l: number) => void
  onFallback: (notice: string) => void
}

export default function LiveCallScreen({ lgd, lang, onLang, auto, onAuto, onLgd, onFallback }: Props) {
  const t = LIVE[lang]
  const storeLang = useStore((s) => s.language)
  const setLanguage = useStore((s) => s.setLanguage)
  const byLgd = useStore((s) => s.byLgd)
  const { gkey, label: scenarioLabel } = useScenario()
  const district = lgd != null ? byLgd.get(lgd) : undefined

  const [phase, setPhase] = useState<Phase>('idle')
  const [words, setWords] = useState(false) // "Connecting…" after 1 s
  const [msgs, setMsgs] = useState<Msg[]>([])
  const [step, setStep] = useState('')
  const [muted, setMuted] = useState(false)
  const [speaking, setSpeaking] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const [maxS, setMaxS] = useState(300)
  const [handoff, setHandoff] = useState<Handoff | null>(null)
  const [support, setSupport] = useState<{ id: string; label: string; phone: string }[]>([])
  const [issue, setIssue] = useState('')
  const [reason, setReason] = useState('')
  const [typing, setTyping] = useState(false)
  const [typed, setTyped] = useState('')
  const [pickOpen, setPickOpen] = useState(false)
  const [note, setNote] = useState('')
  const [sugs, setSugs] = useState<string[]>([])
  const [farm, setFarm] = useState<Farm>({ crops: [] })
  const [videos, setVideos] = useState<Extract<LiveEvent, { type: 'videos' }> | null>(null)

  const call = useRef<Call | null>(null)
  const idc = useRef(0)
  const phaseRef = useRef<Phase>('idle')
  phaseRef.current = phase
  const endRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => () => { call.current?.destroy(); call.current = null }, [])
  useEffect(() => { endRef.current?.scrollIntoView?.({ block: 'end', behavior: 'smooth' }) }, [msgs, step, handoff, support, videos])

  useEffect(() => {
    if (phase !== 'connecting') { setWords(false); return }
    const id = setTimeout(() => setWords(true), 1000)
    return () => clearTimeout(id)
  }, [phase])

  useEffect(() => {
    if (phase !== 'incall') return
    const t0 = Date.now(); setElapsed(0)
    const id = setInterval(() => setElapsed((Date.now() - t0) / 1000), 500)
    return () => clearInterval(id)
  }, [phase])

  const upsert = useCallback((who: 'you' | 'agent', text: string, final: boolean) => {
    setMsgs((cur) => {
      const last = cur[cur.length - 1]
      if (last && last.who === who && !last.done) {
        const copy = cur.slice(); copy[copy.length - 1] = { ...last, text: merge(last.text, text), done: who === 'you' ? final : false }
        return copy
      }
      return [...cur, { id: ++idc.current, who, text, done: who === 'you' ? final : false, first: who === 'agent' && !cur.some((m) => m.who === 'agent') }]
    })
  }, [])

  const onEvent = useCallback((e: LiveEvent) => {
    switch (e.type) {
      case 'ready': setMaxS(e.max_seconds || 300); setPhase('incall'); setSugs(STR[lang].examples.slice(0, 3)); break // starter questions until the agent offers its own
      case 'heard': setStep(''); setSugs([]); upsert('you', e.text, e.final); break
      case 'language':
        // auto mode: the agent switched to the farmer's language; switch the screen and the app with it
        if (isVoiceLang(e.language)) onLang(e.language)
        setLanguage(e.language as never)
        break
      case 'suggestions': setSugs((e.items ?? []).filter((x) => typeof x === 'string' && x.trim()).slice(0, 3)); break
      case 'said': setStep(''); upsert('agent', e.text, e.final); break
      case 'step': setStep(typeof e.label === 'string' && e.label.trim() ? e.label.trim().replace(/[.…]+$/, '') : FARM[lang].looking); break
      case 'profile': {
        const str = (v: unknown) => (typeof v === 'string' && v.trim() ? v.trim() : undefined)
        const crops = Array.isArray(e.crops) ? e.crops.filter((c): c is string => typeof c === 'string' && !!c.trim()).map((c) => c.trim()).slice(0, 5) : undefined
        setFarm((f) => ({ crops: crops && crops.length ? crops : f.crops, stage: str(e.stage) ?? f.stage, water: str(e.water) ?? f.water, holding: str(e.holding) ?? f.holding }))
        break
      }
      case 'turn_done':
        setStep('')
        setMsgs((cur) => {
          const i = cur.map((m) => m.who).lastIndexOf('agent')
          if (i < 0) return cur
          const copy = cur.slice(); copy[i] = { ...copy[i], done: true, grounded: e.grounded, unverified: e.unverified_numbers ?? [] }
          return copy
        })
        break
      case 'videos': setStep(''); setVideos(e); break
      case 'handoff': setHandoff({ label: e.label, phone: e.phone }); break
      case 'support': setSupport((e.items ?? []).filter((x) => x && typeof x.phone === 'string')); break
      case 'error':
        if (e.fallback === 'push_to_talk' || phaseRef.current !== 'incall') onFallback(t.busy)
        else { setIssue(t.lost); setPhase('ended'); setReason('error') }
        break
      case 'ended': setReason(e.reason); setPhase('ended'); break
      default: break
    }
  }, [upsert, onFallback, onLang, setLanguage, lang, t.busy, t.lost])

  const start = () => {
    if (lgd == null || call.current) return
    setMsgs([]); setSugs([]); setStep(''); setFarm({ crops: [] }); setHandoff(null); setSupport([]); setIssue(''); setReason(''); setMuted(false); setSpeaking(false); setNote('')
    setPhase('connecting')
    const c = new Call(lgd, auto ? 'auto' : lang, gkey || undefined, {
      onEvent,
      onSpeaking: setSpeaking,
      onMicError: (kind) => { call.current = null; setPhase('idle'); setIssue(kind === 'denied' ? t.micDenied : t.micUnsupported) },
      onClose: (clean) => {
        call.current = null
        if (phaseRef.current === 'connecting') onFallback(t.busy)
        else if (phaseRef.current === 'incall') { if (!clean) setIssue(t.lost); setPhase('ended') }
      },
    }, lang)
    call.current = c
    void c.start()
  }

  const end = () => { call.current?.end(); setReason('user'); setPhase('ended') }
  const toggleMute = () => { const m = !muted; call.current?.setMuted(m); setMuted(m) }
  const sendTyped = () => {
    const v = typed.trim(); if (!v) return
    call.current?.sendText(v); setTyped('')
    upsert('you', v, true)
  }
  const askSuggestion = (q: string) => { if (!call.current) return; setSugs([]); call.current.sendText(q); upsert('you', q, true) }

  const advice = msgs.filter((m) => m.who === 'agent' && m.text).slice(-3).map((m) => m.text)
  const share = async () => {
    const text = `${advice.join('\n')}\n— ${t.shareHead}`
    try { if (navigator.share) { await navigator.share({ text }); return } } catch (e) { if ((e as Error).name === 'AbortError') return }
    try { await navigator.clipboard.writeText(text); setNote(t.copied) } catch { /* clipboard blocked */ }
    window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, '_blank', 'noopener')
  }

  const lastAgent = [...msgs].reverse().find((m) => m.who === 'agent')
  const picId = lastAgent ? (PICTURE_WORDS.find(([, re]) => re.test(lastAgent.text))?.[0] as PictureId | undefined) : undefined
  const noLgd = lgd == null
  const wrap = { overflowWrap: 'anywhere' as const }

  const statusText = muted ? t.muted : speaking ? t.speaking : t.listening

  return (
    <div className="min-h-[calc(100dvh-150px)] bg-ad-paper text-ad-ink font-sans">
      <style>{CSS}</style>
      <div className="mx-auto w-full max-w-[430px] min-h-[calc(100dvh-150px)] flex flex-col text-[18px] leading-normal">
        <header className="flex items-center gap-3 px-5 py-4 border-b border-ad-rule">
          <button type="button" disabled={phase === 'connecting' || phase === 'incall'} onClick={() => setPickOpen((o) => !o)} aria-expanded={pickOpen} className={`flex-1 min-w-0 min-h-[56px] text-left rounded-lg ${FOCUS}`}>
            <span className="block text-2xl font-semibold leading-tight truncate">{district?.district ?? t.pickDistrict}</span>
            <span className="block text-sm text-ad-muted truncate">{scenarioLabel}</span>
          </button>
          <label className="sr-only" htmlFor="live-lang">{t.language}</label>
          <select id="live-lang" value={auto ? 'auto' : lang} disabled={phase === 'connecting' || phase === 'incall'}
            onChange={(e) => { const v = e.target.value; if (v === 'auto') { onAuto(true); return } onAuto(false); onLang(v as VoiceLang); setLanguage(v as never) }}
            className={`min-h-[56px] px-3 rounded-full border border-ad-edge bg-ad-card text-base disabled:opacity-50 ${FOCUS}`}>
            <option value="auto">{AUTO[lang].label} · {LANGS.find((l) => l.id === lang)?.label}</option>
            {LANGS.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
          </select>
        </header>

        <main className="flex-1 min-h-0 px-5 pt-5 pb-3 flex flex-col gap-4">
          {(noLgd || pickOpen) && phase === 'idle' && (
            <div className="flex flex-col gap-2">
              <div className="text-base font-semibold">{t.pickDistrict}</div>
              <DistrictCombobox value={lgd} lang={storeLang} big onPick={(l) => { onLgd(l); setPickOpen(false) }} />
            </div>
          )}

          {issue && <div role="alert" className="rounded-xl border border-ad-ink bg-ad-card p-4 text-base">{issue}</div>}

          {phase === 'idle' && (
            <div className="flex flex-col gap-5 flex-1">
              <h1 className="m-0 font-display text-[34px] font-semibold leading-tight">{t.title}</h1>
              <p className="m-0 text-ad-ink-2">{t.intro}</p>
              {auto && <p className="m-0 text-base text-ad-muted" data-testid="auto-note">{AUTO[lang].note}</p>}
              <div className="mt-auto flex flex-col items-center gap-3 pb-4">
                <button type="button" onClick={start} disabled={noLgd} aria-label={t.start}
                  className={`w-[104px] h-[104px] rounded-full border-0 grid place-items-center text-white disabled:opacity-40 ${FOCUS}`} style={{ background: ACCENT }}>
                  <svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></svg>
                </button>
                <div className="text-xl font-semibold">{t.start}</div>
              </div>
            </div>
          )}

          {phase === 'connecting' && (
            <div className="flex-1 flex flex-col items-center justify-center gap-4" role="status">
              <span aria-hidden className="lv-anim w-[104px] h-[104px] rounded-full" style={{ background: ACCENT, animation: 'lv-breath 1.6s ease-in-out infinite', opacity: 0.85 }} />
              <p className="m-0 text-xl font-medium min-h-[32px]">{words ? t.connectingWords : ''}</p>
              <span className="sr-only">{t.connecting}</span>
            </div>
          )}

          {phase === 'incall' && (
            <>
              <div className="flex items-center gap-4">
                <span className="relative w-[64px] h-[64px] shrink-0 grid place-items-center" aria-hidden>
                  {!muted && <span className="lv-anim absolute inset-0 rounded-full border-[3px]" style={{ borderColor: ACCENT, animation: `lv-ring ${speaking ? 1.1 : 2.2}s ease-out infinite` }} />}
                  <span className="lv-anim w-[44px] h-[44px] rounded-full" style={{ background: muted ? '#6b7280' : ACCENT, animation: muted ? 'none' : `lv-breath ${speaking ? 0.9 : 2.2}s ease-in-out infinite` }} />
                </span>
                <div className="min-w-0 flex-1">
                  <div className="text-lg font-semibold" role="status">{statusText}</div>
                  <div className="text-sm text-ad-muted tabular-nums">{fmt(elapsed)} · {fmt(maxS - elapsed)} {t.left}</div>
                </div>
              </div>
              <FarmStrip farm={farm} lang={lang} />
            </>
          )}

          {(phase === 'incall' || phase === 'ended') && (
            <div className="flex-1 min-h-0 flex flex-col gap-3 overflow-y-auto" aria-live="polite" aria-label={t.advisor}>
              {msgs.map((m) => (
                <div key={m.id} className={`flex flex-col gap-1.5 ${m.who === 'you' ? 'items-end' : 'items-start'}`}>
                  <div className="text-xs text-ad-muted">{m.who === 'you' ? t.you : t.advisor}</div>
                  <p className={`m-0 max-w-[88%] rounded-2xl px-4 py-2.5 text-[19px] leading-snug ${m.who === 'you' ? 'text-white' : 'bg-ad-card border border-ad-rule text-ad-ink'}`}
                    style={{ ...wrap, ...(m.who === 'you' ? { background: ACCENT } : {}), opacity: m.done ? 1 : 0.85 }}>{m.text}</p>
                  {m.first && m.grounded && <div className="text-xs text-ad-muted">{t.fromData}</div>}
                  {m.unverified && m.unverified.length > 0 && (
                    <div className="rounded-full border border-ad-ink px-3 py-1.5 text-sm" style={wrap}>{t.checkNumber(m.unverified.join(', '))}</div>
                  )}
                </div>
              ))}
              {picId && phase === 'incall' && (
                <div className="bg-ad-card border border-ad-rule rounded-[14px] p-3 flex items-center gap-4">
                  <span aria-hidden className="w-[64px] h-[64px] shrink-0 rounded-[12px] bg-ad-low grid place-items-center text-ad-ink"><Pictogram id={picId} /></span>
                  <div className="text-xl font-bold leading-tight">{t.pictures[picId]}</div>
                </div>
              )}
              {step && <div className="text-base text-ad-ink-2 italic" role="status">{step}…</div>}
              {phase === 'incall' && !step && sugs.length > 0 && (
                <div className="flex flex-col gap-2" data-testid="live-suggestions">
                  <div className="text-xs text-ad-muted">{t.next}</div>
                  {sugs.map((q) => (
                    <button key={q} type="button" onClick={() => askSuggestion(q)}
                      className={`min-h-[52px] px-4 py-2 rounded-xl border border-ad-edge bg-ad-card text-left text-[17px] leading-snug ${FOCUS}`} style={wrap}>{q}</button>
                  ))}
                </div>
              )}
              {videos && (
                <section className="flex flex-col gap-2 rounded-xl border border-ad-rule bg-ad-card p-3" data-testid="live-videos" aria-label={VIDEOS[lang === 'hi' ? 'hi' : 'en'].title}>
                  <div className="text-[15px] font-semibold text-ad-model">{VIDEOS[lang === 'hi' ? 'hi' : 'en'].title}</div>
                  {(videos.items ?? []).filter((v) => v && typeof v.url === 'string' && v.url.startsWith('https://')).slice(0, 3).map((v) => (
                    <a key={v.url} href={v.url} target="_blank" rel="noopener noreferrer" className={`flex min-h-[56px] items-center gap-3 rounded-lg border border-ad-edge px-3 py-2 text-ad-ink no-underline ${FOCUS}`}>
                      <span aria-hidden className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-ad-model text-white">▶</span>
                      <span className="min-w-0"><span className="block text-[16px] font-medium leading-snug" style={wrap}>{v.title}</span>
                        {v.channel && <span className="block text-[13px] text-ad-muted">{v.channel} · YouTube</span>}</span>
                    </a>
                  ))}
                  {videos.search_url?.startsWith('https://www.youtube.com/') && <a href={videos.search_url} target="_blank" rel="noopener noreferrer" className={`inline-flex min-h-[44px] items-center text-[16px] font-medium text-ad-model underline ${FOCUS}`}>{VIDEOS[lang === 'hi' ? 'hi' : 'en'].more}</a>}
                  {(videos.items ?? []).length > 0 && <div className="text-[13px] text-ad-muted">{VIDEOS[lang === 'hi' ? 'hi' : 'en'].note}</div>}
                  {(videos.items ?? []).length > 0 && videos.search_html && <iframe title="Google Search suggestions" sandbox="allow-popups allow-popups-to-escape-sandbox" srcDoc={videos.search_html} className="h-[52px] w-full border-0" />}
                </section>
              )}
              {support.length > 0 && (
                <section className="flex flex-col gap-2 rounded-xl border-2 border-ad-model bg-ad-card p-3" data-testid="live-support" aria-label={SUPPORT[lang].title}>
                  <div className="text-[15px] font-semibold text-ad-model">{SUPPORT[lang].title}</div>
                  {support.map((x) => (
                    <a key={x.id} href={`tel:${x.phone.replace(/[^\d+]/g, '')}`} className={`flex min-h-[60px] items-center justify-between gap-3 rounded-lg bg-ad-model px-4 text-white no-underline ${FOCUS}`}>
                      <span className="text-[15px] leading-snug">{(SUPPORT[lang] as Record<string, string>)[x.id] ?? x.label}</span>
                      <span className="shrink-0 text-[20px] font-semibold tabular-nums">{x.phone}</span>
                    </a>
                  ))}
                </section>
              )}
              {handoff && (
                <a href={`tel:${handoff.phone.replace(/[^\d+]/g, '')}` || KCC_TEL} className={`flex items-center justify-center text-center gap-3 min-h-[64px] px-4 rounded-xl bg-ad-ink text-ad-card no-underline text-lg font-semibold ${FOCUS}`}>
                  {handoff.phone === '1800-180-1551' ? t.handoff : `${handoff.label} ${handoff.phone}`}
                </a>
              )}
              <div ref={endRef} />
            </div>
          )}

          {phase === 'ended' && (
            <div className="rounded-[14px] border border-ad-rule bg-ad-card p-4 flex flex-col gap-3">
              <div className="text-xl font-semibold">{t.endedTitle}{reason === 'limit' || reason === 'timeout' ? ` · ${t.endedLimit}` : ''}</div>
              <div>
                <div className="text-sm text-ad-muted">{t.adviceHead}</div>
                {advice.length ? advice.map((a, i) => <p key={i} className="m-0 mt-1 text-[17px]" style={wrap}>{a}</p>) : <p className="m-0 mt-1 text-ad-ink-2">{t.noAdvice}</p>}
              </div>
              <div className="grid grid-cols-2 gap-2">
                <button type="button" disabled={!advice.length} onClick={() => void share()} className={`min-h-[56px] rounded-xl border-2 border-ad-ink font-semibold disabled:opacity-40 ${FOCUS}`}>{note || t.share}</button>
                <button type="button" onClick={() => { setPhase('idle'); setMsgs([]); setIssue('') }} className={`min-h-[56px] rounded-xl text-white font-semibold ${FOCUS}`} style={{ background: ACCENT }}>{t.again}</button>
              </div>
            </div>
          )}
        </main>

        {phase === 'incall' && (
          <footer className="sticky bottom-0 bg-ad-paper px-5 pt-3 pb-5 flex flex-col gap-3 border-t border-ad-rule">
            {typing ? (
              <form className="flex flex-col gap-2" onSubmit={(e) => { e.preventDefault(); sendTyped() }}>
                <label htmlFor="live-typed" className="text-base font-medium">{t.typeLabel}</label>
                <div className="flex gap-2">
                  <input id="live-typed" value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={t.typePlaceholder} className={`flex-1 min-w-0 min-h-[56px] px-4 rounded-xl border border-ad-edge bg-ad-card text-lg ${FOCUS}`} />
                  <button type="submit" disabled={!typed.trim()} className={`min-h-[56px] px-5 rounded-xl text-white font-semibold disabled:opacity-50 ${FOCUS}`} style={{ background: ACCENT }}>{t.send}</button>
                </div>
              </form>
            ) : (
              <button type="button" onClick={() => setTyping(true)} className={`self-center min-h-[56px] px-4 text-base underline text-ad-ink-2 ${FOCUS}`}>{t.typeInstead}</button>
            )}
            <div className="grid grid-cols-2 gap-3">
              <button type="button" aria-pressed={muted} onClick={toggleMute} className={`min-h-[64px] rounded-xl border-2 text-lg font-semibold ${muted ? 'border-ad-ink bg-ad-ink text-ad-card' : 'border-ad-edge bg-ad-card'} ${FOCUS}`}>{muted ? t.unmute : t.mute}</button>
              <button type="button" onClick={end} className={`min-h-[64px] rounded-xl border-2 border-ad-ink bg-ad-card text-lg font-semibold ${FOCUS}`}>{t.end}</button>
            </div>
          </footer>
        )}
      </div>
    </div>
  )
}
