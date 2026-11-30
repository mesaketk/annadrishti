// Client for POST /api/chat/stream (SSE, docs/SCHEMA.md Addendum J) with a plain /api/chat fallback.
// Kept out of lib/api.ts on purpose (owned by another agent). No numbers are generated here: the memo
// table comes from the server's tool results, never from model text.

export interface ChatTurn { role: 'user' | 'assistant'; content: string }
export interface StreamStep {
  n: number
  kind: 'tool_call' | 'tool_result' | 'model'
  tool?: string
  label?: string
  summary?: string
  lgds?: number[]
}
export interface MemoTable { columns: string[]; rows: (string | number | null)[][]; lgds?: number[] }
export interface Memo { sentence: string; table: MemoTable | null; source: string }
export interface StreamAnswer { reply: string; citations: number[]; model?: string; memo: Memo | null; viaFallback?: boolean }

export class ChatError extends Error {
  status: number
  constructor(message: string, status = 0) { super(message); this.status = status }
}

export interface StreamOpts {
  messages: ChatTurn[]
  scenario: string
  role?: string
  lgd?: number | null
  language?: string
  signal?: AbortSignal
  onStep?: (s: StreamStep) => void
}

const body = (o: StreamOpts) => JSON.stringify({
  messages: o.messages.slice(-12).map((m) => ({ role: m.role, content: m.content.slice(0, 2000) })),
  scenario: o.scenario,
  ...(o.lgd != null ? { lgd: o.lgd } : {}),
  ...(o.role ? { role: o.role } : {}),
  ...(o.language ? { language: o.language } : {}),
})

async function httpError(r: Response): Promise<ChatError> {
  let msg = `${r.status} ${r.statusText}`
  try {
    const j = await r.json()
    const d = (j as { detail?: unknown; error?: unknown }).detail ?? (j as { error?: unknown }).error
    if (typeof d === 'string') msg = d
  } catch { /* keep status text */ }
  if (r.status === 429) msg = 'Too many questions just now. Wait a moment and try again.'
  return new ChatError(msg, r.status)
}

/** Plain /api/chat, used when /api/chat/stream is not deployed (404/405). */
export async function askOnce(o: StreamOpts): Promise<StreamAnswer> {
  const r = await fetch('/api/chat', { method: 'POST', headers: { 'content-type': 'application/json' }, body: body(o), signal: o.signal })
  if (!r.ok) throw await httpError(r)
  const j = (await r.json()) as { reply?: string; citations?: number[]; model?: string }
  const reply = j.reply ?? ''
  return {
    reply, citations: Array.isArray(j.citations) ? j.citations : [], model: j.model, viaFallback: true,
    memo: null, // no server memo on the plain endpoint: the page shows the reply as written
  }
}

/** Streams steps via `onStep`, resolves with the final answer. Aborting rejects with an AbortError. */
export async function streamChat(o: StreamOpts): Promise<StreamAnswer> {
  const r = await fetch('/api/chat/stream', {
    method: 'POST', headers: { 'content-type': 'application/json', accept: 'text/event-stream' }, body: body(o), signal: o.signal,
  })
  if (r.status === 404 || r.status === 405) { o.onStep?.({ n: 1, kind: 'model', label: 'Looking it up' }); return askOnce(o) }
  if (!r.ok) throw await httpError(r)
  if (!r.body) throw new ChatError('The answer stream is not available.')
  const reader = r.body.getReader()
  const dec = new TextDecoder()
  let buf = ''
  const out: { a: StreamAnswer | null } = { a: null }
  const handle = (ev: string, data: string) => {
    let j: unknown
    try { j = JSON.parse(data) } catch { return }
    if (ev === 'step') o.onStep?.(j as StreamStep)
    else if (ev === 'answer') {
      const a = j as { reply?: string; citations?: number[]; model?: string; memo?: Memo | null }
      out.a = { reply: a.reply ?? '', citations: Array.isArray(a.citations) ? a.citations : [], model: a.model, memo: a.memo ?? null }
    } else if (ev === 'error') throw new ChatError(String((j as { error?: string }).error ?? 'The assistant could not answer.'))
  }
  for (;;) {
    const { value, done } = await reader.read()
    if (value) buf += dec.decode(value, { stream: !done })
    let i: number
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const block = buf.slice(0, i); buf = buf.slice(i + 2)
      let ev = 'message'; const data: string[] = []
      for (const line of block.split('\n')) {
        if (line.startsWith('event:')) ev = line.slice(6).trim()
        else if (line.startsWith('data:')) data.push(line.slice(5).replace(/^ /, ''))
      }
      if (data.length) handle(ev, data.join('\n'))
    }
    if (done) break
  }
  if (!out.a) throw new ChatError('The answer stream ended without an answer.')
  return out.a
}
