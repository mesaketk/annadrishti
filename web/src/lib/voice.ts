// Client for POST /api/voice/{lgd} (docs/SCHEMA.md Addendum J) plus recording and playback helpers.

export type VoiceLang = 'hi' | 'mr' | 'te' | 'en'
export type VoiceStage = 'ask' | 'confirm_yes' | 'confirm_no'
export type VoiceReplyStage = 'confirm' | 'answer' | 'missed' | 'handoff'
export type PictureId = 'sow_on_time' | 'save_water' | 'insurance' | 'dry_spell' | 'heat'

export interface VoiceResponse {
  session: string
  stage: VoiceReplyStage
  /** language the reply is in (with `auto`, the language the farmer spoke) */
  language?: string
  heard: string
  intent?: { crop?: string; district_lgd?: number; question_type?: string } | null
  confirm_prompt?: string | null
  answer_lines?: string[]
  picture?: PictureId | null
  followups?: string[]
  audio_b64?: string | null
  handoff?: { label: string; phone: string } | null
  misses: number
}

export interface VoiceRequest {
  audio?: Blob
  text?: string
  language: VoiceLang
  /** let the server detect the spoken language (`language` is then the hint) */
  auto?: boolean
  scenario?: string
  stage: VoiceStage
  session?: string
  misses?: number
  signal?: AbortSignal
}

export class VoiceError extends Error {
  status: number
  constructor(message: string, status = 0) { super(message); this.status = status }
}

let mockActive = false
/** True once the endpoint answered 405 (route absent; the SPA catch-all answers POST with 405). A real 404 is an unknown district and surfaces as an error and canned MOCK responses are being used (dev only). */
export const isVoiceMock = () => mockActive

export async function askVoice(lgd: number, req: VoiceRequest): Promise<VoiceResponse> {
  const fd = new FormData()
  if (req.audio) fd.append('audio', req.audio, req.audio.type.includes('mp4') ? 'q.m4a' : 'q.webm')
  if (req.text != null) fd.append('text', req.text)
  fd.append('language', req.auto ? 'auto' : req.language)
  if (req.auto) fd.append('hint', req.language)
  if (req.scenario) fd.append('scenario', req.scenario)
  fd.append('stage', req.stage)
  if (req.session) fd.append('session', req.session)
  if (req.misses != null) fd.append('misses', String(req.misses))
  if (mockActive) return mockReply(req)
  let r: Response
  try {
    r = await fetch(`/api/voice/${lgd}`, { method: 'POST', body: fd, signal: req.signal })
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw e
    throw new VoiceError('network')
  }
  if (r.status === 405) { mockActive = true; return mockReply(req) } // endpoint not deployed yet
  if (!r.ok) throw new VoiceError(`http ${r.status}`, r.status)
  return (await r.json()) as VoiceResponse
}

// ---------------------------------------------------------------- recording
export function pickMime(): string {
  if (typeof MediaRecorder === 'undefined') return ''
  for (const m of ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4']) if (MediaRecorder.isTypeSupported(m)) return m
  return ''
}

export interface Recorder { stop: () => Promise<Blob>; cancel: () => void }

/** Throws a DOMException (NotAllowedError etc.) when the microphone is unavailable. */
export async function startRecording(): Promise<Recorder> {
  if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') throw new DOMException('unsupported', 'NotSupportedError')
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
  const mime = pickMime()
  const rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined)
  const chunks: Blob[] = []
  rec.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data) }
  const release = () => stream.getTracks().forEach((t) => t.stop())
  rec.start()
  return {
    stop: () => new Promise<Blob>((res) => {
      rec.onstop = () => { release(); res(new Blob(chunks, { type: rec.mimeType || mime || 'audio/webm' })) }
      if (rec.state !== 'inactive') rec.stop(); else { release(); res(new Blob(chunks, { type: mime })) }
    }),
    cancel: () => { rec.onstop = null; try { if (rec.state !== 'inactive') rec.stop() } catch { /* already stopped */ } release() },
  }
}

// ---------------------------------------------------------------- playback
export interface Player {
  el: HTMLAudioElement
  stop: () => void
}

/** Plays base64 WAV through an <audio> element (object URL). Resolves control handle immediately. */
export function playB64(b64: string, o: { rate?: number; onProgress?: (frac: number) => void; onEnd?: () => void; onError?: () => void }): Player {
  const bin = atob(b64)
  const bytes = new Uint8Array(bin.length)
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i)
  const url = URL.createObjectURL(new Blob([bytes], { type: 'audio/wav' }))
  const el = new Audio(url)
  el.playbackRate = o.rate ?? 1
  const done = () => URL.revokeObjectURL(url)
  el.ontimeupdate = () => { if (el.duration > 0) o.onProgress?.(el.currentTime / el.duration) }
  el.onended = () => { o.onProgress?.(1); done(); o.onEnd?.() }
  el.onerror = () => { done(); o.onError?.() }
  el.play().catch(() => o.onError?.())
  return { el, stop: () => { el.onended = null; el.ontimeupdate = null; el.pause(); done() } }
}

// ---------------------------------------------------------------- MOCK (dev only: used solely when /api/voice 404s)
const MOCK_LINES: Record<VoiceLang, string[]> = {
  hi: ['MOCK: चना जल्दी बोइए।', 'MOCK: फूल आने पर एक सिंचाई बचाइए।', 'MOCK: बीमा की आख़िरी तारीख़ से पहले पंजीकरण कीजिए।'],
  mr: ['MOCK: हरभरा लवकर पेरा.', 'MOCK: फुलोऱ्यात एक पाणी वाचवा.'],
  te: ['MOCK: శనగ త్వరగా విత్తండి.', 'MOCK: పూత సమయంలో ఒక తడి ఆదా చేయండి.'],
  en: ['MOCK: Sow gram early.', 'MOCK: Save one irrigation at flowering.', 'MOCK: Register for insurance before the cut-off.'],
}
let mockMisses = 0
async function mockReply(r: VoiceRequest): Promise<VoiceResponse> {
  await new Promise((res) => setTimeout(res, 600))
  const session = r.session || 'mock-session'
  const lang = r.language
  if (r.stage === 'confirm_no') return { session, stage: 'missed', heard: '', misses: (mockMisses = 0) }
  if (r.stage === 'confirm_yes') {
    mockMisses = 0
    return { session, stage: 'answer', heard: '', picture: 'sow_on_time', answer_lines: MOCK_LINES[lang] ?? MOCK_LINES.en, followups: lang === 'en' ? ['Where do I get seed?', 'Crop insurance'] : ['बीज कहाँ मिलेगा?', 'फसल बीमा'], audio_b64: null, handoff: null, misses: 0 }
  }
  const t = (r.text ?? '').trim()
  if (r.audio || (t && t.toLowerCase() !== 'miss')) {
    mockMisses = 0
    return { session, stage: 'confirm', heard: t || 'MOCK heard', confirm_prompt: lang === 'en' ? 'MOCK: You are asking about gram in your district, right?' : 'MOCK: आप अपने ज़िले में चना के बारे में पूछ रहे हैं, सही?', intent: { crop: 'Gram', question_type: 'sowing' }, audio_b64: null, misses: 0 }
  }
  mockMisses += 1
  return { session, stage: mockMisses >= 2 ? 'handoff' : 'missed', heard: '', misses: mockMisses, handoff: mockMisses >= 2 ? { label: 'Kisan Call Centre', phone: '1800-180-1551' } : null }
}

// ---------------------------------------------------------------- automatic language (voice screens)
const AUTO_KEY = 'annadrishti.voiceAuto'
/** On by default: the voice screens follow the language the farmer speaks. Picking a language turns it off. */
export function voiceAuto(): boolean { try { return localStorage.getItem(AUTO_KEY) !== '0' } catch { return true } }
export function setVoiceAuto(on: boolean) { try { localStorage.setItem(AUTO_KEY, on ? '1' : '0') } catch { /* private mode */ } }
export const isVoiceLang = (x: unknown): x is VoiceLang => x === 'hi' || x === 'mr' || x === 'te' || x === 'en'
