// Native voice-to-voice client for WS /api/live/{lgd} (docs/SCHEMA.md Addendum K).
// Mic: AudioWorklet -> 16 kHz PCM16 binary frames. Speech: 24 kHz PCM16 binary frames, scheduled gapless.

export type LiveEvent =
  | { type: 'ready'; session: string; language: string; district: string; max_seconds: number; auto?: boolean }
  /** auto mode: the farmer's spoken language was detected and the agent now answers in it */
  | { type: 'language'; language: string }
  /** tappable next questions the agent can answer from data */
  | { type: 'suggestions'; items: string[] }
  | { type: 'heard'; text: string; final: boolean }
  | { type: 'said'; text: string; final: boolean }
  | { type: 'step'; tool: string; label: string }
  | { type: 'interrupted' }
  | { type: 'videos'; topic: string; crop?: string; items: { url: string; title: string; channel?: string | null }[]; search_url?: string | null; search_html?: string | null }
  | { type: 'turn_done'; grounded: boolean; unverified_numbers: string[] }
  | { type: 'handoff'; label: string; phone: string }
  /** the farmer sounded in distress: free helplines to show as call buttons */
  | { type: 'support'; items: { id: string; label: string; phone: string }[] }
  /** what the agent has learned about the farm so far (any field may be missing; may repeat) */
  | { type: 'profile'; crops?: string[]; stage?: string; water?: string; holding?: string; worry?: string }
  | { type: 'error'; error: string; fallback?: string }
  | { type: 'ended'; reason: 'user' | 'timeout' | 'limit' | string }

export interface LiveHandlers {
  onEvent: (e: LiveEvent) => void
  onSpeaking: (speaking: boolean) => void
  /** socket closed (after the ended/error event, or unexpectedly) */
  onClose: (clean: boolean) => void
  /** mic could not start */
  onMicError: (kind: 'denied' | 'unsupported') => void
}

export function liveSupported(): boolean {
  try {
    return typeof WebSocket !== 'undefined' && typeof AudioWorkletNode !== 'undefined' &&
      !!navigator.mediaDevices?.getUserMedia && typeof AudioContext !== 'undefined'
  } catch { return false }
}

export class LiveCall {
  private ws: WebSocket | null = null
  private ctx: AudioContext | null = null
  private stream: MediaStream | null = null
  private node: AudioWorkletNode | null = null
  private src: MediaStreamAudioSourceNode | null = null
  private sources = new Set<AudioBufferSourceNode>()
  private next = 0
  private carry: Uint8Array | null = null
  private muted = false
  private ready = false
  private finished = false
  private speaking = false

  /** language 'auto' lets the server follow the farmer's spoken language, starting from `hint`. */
  constructor(private lgd: number, private language: string, private scenario: string | undefined, private h: LiveHandlers, private hint?: string) {}

  /** Must be called from a user gesture (creates/resumes the AudioContext). */
  async start(): Promise<void> {
    try {
      this.ctx = new AudioContext()
      void this.ctx.resume()
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
      })
      await this.ctx.audioWorklet.addModule('/live-mic-worklet.js')
    } catch (e) {
      this.cleanup()
      const n = (e as DOMException).name
      this.h.onMicError(n === 'NotAllowedError' || n === 'SecurityError' ? 'denied' : 'unsupported')
      return
    }
    if (this.finished) { this.cleanup(); return }
    const ctx = this.ctx!
    this.src = ctx.createMediaStreamSource(this.stream!)
    this.node = new AudioWorkletNode(ctx, 'live-mic', { numberOfInputs: 1, numberOfOutputs: 0, channelCount: 1 })
    this.node.port.onmessage = (m) => {
      if (this.muted || !this.ready || this.ws?.readyState !== WebSocket.OPEN) return
      this.ws.send(m.data as ArrayBuffer)
    }
    this.src.connect(this.node)

    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    const q = new URLSearchParams({ language: this.language }); if (this.scenario) q.set('scenario', this.scenario)
    if (this.language === 'auto' && this.hint) q.set('hint', this.hint)
    const ws = new WebSocket(`${proto}://${location.host}/api/live/${this.lgd}?${q}`)
    ws.binaryType = 'arraybuffer'
    this.ws = ws
    let sawFinal = false
    ws.onmessage = (m) => {
      if (typeof m.data !== 'string') { this.play(m.data as ArrayBuffer); return }
      let e: LiveEvent
      try { e = JSON.parse(m.data) as LiveEvent } catch { return }
      if (!e || typeof e !== 'object' || typeof (e as { type?: unknown }).type !== 'string') return
      if (e.type === 'ready') this.ready = true
      if (e.type === 'interrupted') this.flush()
      if (e.type === 'ended' || e.type === 'error') sawFinal = true
      this.h.onEvent(e)
    }
    ws.onclose = () => { const clean = sawFinal || this.finished; this.finished = true; this.cleanup(); this.h.onClose(clean) }
    ws.onerror = () => { /* onclose follows */ }
  }

  setMuted(m: boolean) { this.muted = m; this.stream?.getAudioTracks().forEach((t) => { t.enabled = !m }) }
  get isMuted() { return this.muted }

  sendText(text: string) { if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify({ type: 'text', text })) }

  /** hang up: tell server, stop audio; socket closes from the server side (or here after a short grace). */
  end() {
    if (this.finished) return
    try { if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify({ type: 'end' })) } catch { /* closing */ }
    this.flush(); this.ready = false
    this.stream?.getTracks().forEach((t) => t.stop())
    const ws = this.ws
    setTimeout(() => { try { ws?.close() } catch { /* closed */ } }, 600)
  }

  destroy() {
    this.finished = true
    if (this.ws) { this.ws.onclose = null; this.ws.onmessage = null; try { if (this.ws.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify({ type: 'end' })); this.ws.close() } catch { /* closed */ } }
    this.cleanup()
  }

  private cleanup() {
    this.ready = false
    this.flush()
    try { this.node?.port.close(); this.node?.disconnect(); this.src?.disconnect() } catch { /* ignore */ }
    this.stream?.getTracks().forEach((t) => t.stop())
    const c = this.ctx
    this.node = null; this.src = null; this.stream = null; this.ctx = null
    if (c && c.state !== 'closed') void c.close().catch(() => undefined)
  }

  // ---- playback: 24 kHz PCM16 LE, buffers scheduled back to back
  private play(buf: ArrayBuffer) {
    const ctx = this.ctx
    if (!ctx || this.finished) return
    let bytes = new Uint8Array(buf)
    if (this.carry) { const m = new Uint8Array(this.carry.length + bytes.length); m.set(this.carry); m.set(bytes, this.carry.length); bytes = m; this.carry = null }
    if (bytes.length % 2) { this.carry = bytes.slice(bytes.length - 1); bytes = bytes.subarray(0, bytes.length - 1) }
    const n = bytes.length / 2
    if (!n) return
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.length)
    const ab = ctx.createBuffer(1, n, 24000)
    const d = ab.getChannelData(0)
    for (let i = 0; i < n; i++) d[i] = view.getInt16(i * 2, true) / 32768
    const s = ctx.createBufferSource()
    s.buffer = ab; s.connect(ctx.destination)
    const t = Math.max(ctx.currentTime + 0.03, this.next)
    s.start(t); this.next = t + ab.duration
    this.sources.add(s); this.setSpeaking(true)
    s.onended = () => { this.sources.delete(s); if (!this.sources.size) this.setSpeaking(false) }
  }

  /** barge-in: stop everything queued right now */
  private flush() {
    this.sources.forEach((s) => { s.onended = null; try { s.stop() } catch { /* not started */ } })
    this.sources.clear(); this.next = 0; this.carry = null
    this.setSpeaking(false)
  }

  private setSpeaking(v: boolean) { if (v !== this.speaking) { this.speaking = v; this.h.onSpeaking(v) } }
}
