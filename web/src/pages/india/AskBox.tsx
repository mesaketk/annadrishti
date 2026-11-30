import { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import Link from '../../components/shell/Link'
import { useStore } from '../../lib/store'
import { useScenario } from '../../lib/useScenario'
import { streamChat, type StreamAnswer, type StreamStep } from '../../lib/chatStream'
import { districtHref } from './ActFirst'

interface Step { id: string; label: string; done: boolean; summary?: string }
type Phase = 'idle' | 'working' | 'answered' | 'error'

const FEEDBACK_KEY = 'annadrishti.feedback'
const save = (item: unknown) => {
  try {
    const all = JSON.parse(window.localStorage.getItem(FEEDBACK_KEY) ?? '[]') as unknown[]
    all.push(item); window.localStorage.setItem(FEEDBACK_KEY, JSON.stringify(all.slice(-50)))
    return true
  } catch { return false }
}
const reduced = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

const BTN = 'inline-flex min-h-[44px] items-center justify-center rounded-lg px-[18px] font-semibold transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ad-model disabled:opacity-60'
const BTN2 = 'inline-flex min-h-[44px] items-center rounded-lg border border-ad-model/40 px-4 text-[15px] font-medium text-ad-model transition-colors hover:bg-ad-model/10 active:bg-ad-model/20 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ad-model'

export default function AskBox({ suggestions, onShowOnMap, shownCount }: { suggestions: string[]; onShowOnMap: (lgds: number[] | null) => void; shownCount: number }) {
  const { gkey, season, phase } = useScenario()
  const byLgd = useStore((s) => s.byLgd)
  const districts = useStore((s) => s.districts)
  const id = useId()
  const [q, setQ] = useState('')
  const [phaseSt, setPhaseSt] = useState<Phase>('idle')
  const [steps, setSteps] = useState<Step[]>([])
  const [ans, setAns] = useState<StreamAnswer | null>(null)
  const [asked, setAsked] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const [elapsed, setElapsed] = useState(0)
  const [copied, setCopied] = useState(false)
  const [wrong, setWrong] = useState<{ open: boolean; note: string; saved: boolean }>({ open: false, note: '', saved: false })
  const ctl = useRef<AbortController | null>(null)
  const result = useRef<HTMLDivElement>(null)

  useEffect(() => () => ctl.current?.abort(), [])
  useEffect(() => {
    if (phaseSt !== 'working') return
    const t0 = Date.now()
    setElapsed(0)
    const t = window.setInterval(() => setElapsed(Date.now() - t0), 500)
    return () => window.clearInterval(t)
  }, [phaseSt])

  const nameToLgd = useMemo(() => new Map(districts.map((d) => [d.district.toLowerCase(), d.lgd])), [districts])

  const onStep = useCallback((s: StreamStep) => {
    setSteps((prev) => {
      const sid = s.kind === 'model' ? `m${s.n}` : `${s.n}:${s.tool ?? ''}`
      const i = prev.findIndex((x) => x.id === sid)
      if (s.kind === 'tool_result') {
        if (i >= 0) return prev.map((x, j) => (j === i ? { ...x, done: true, summary: s.summary } : x))
        return [...prev, { id: sid, label: s.summary ?? 'Checked the data', done: true }]
      }
      const label = (s.label ?? (s.kind === 'model' ? 'Writing the answer' : 'Checking the data')).replace(/…$/, '')
      // a new step means the previous one finished
      const closed = prev.map((x) => ({ ...x, done: true }))
      if (i >= 0) return prev
      return [...closed, { id: sid, label, done: false }]
    })
  }, [])

  const ask = useCallback(async (text: string) => {
    const question = text.trim()
    if (!question || phaseSt === 'working') return
    ctl.current?.abort()
    const c = new AbortController(); ctl.current = c
    setPhaseSt('working'); setSteps([]); setAns(null); setErr(null); setAsked(question); setCopied(false); setWrong({ open: false, note: '', saved: false })
    try {
      const a = await streamChat({ messages: [{ role: 'user', content: question }], scenario: gkey, role: 'planner', signal: c.signal, onStep })
      if (c.signal.aborted) return
      setAns(a); setPhaseSt('answered')
      requestAnimationFrame(() => result.current?.scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' }))
    } catch (e) {
      if (c.signal.aborted || (e instanceof DOMException && e.name === 'AbortError')) { setPhaseSt('idle'); return }
      setErr(e instanceof Error ? e.message : 'Something went wrong.'); setPhaseSt('error')
    }
  }, [gkey, onStep, phaseSt])

  const stop = () => { ctl.current?.abort(); setPhaseSt('idle'); setErr(null) }
  const working = phaseSt === 'working'
  const memo = ans?.memo
  const copy = async () => {
    const t = memo
      ? [memo.sentence, ...(memo.table ? [memo.table.columns.join('\t'), ...memo.table.rows.map((r) => r.join('\t'))] : []), memo.source].join('\n')
      : ans?.reply ?? ''
    try { await navigator.clipboard.writeText(t) } catch { /* clipboard blocked: still show state */ }
    setCopied(true); window.setTimeout(() => setCopied(false), 2000)
  }
  const cites = ans?.citations ?? []
  const mapped = cites.length > 0 && shownCount === cites.length

  return (
    <div className="mt-8">
      <form onSubmit={(e) => { e.preventDefault(); void ask(q) }} aria-busy={working}>
        <label htmlFor={`${id}-q`} className="mb-2 block font-semibold">Ask about this data</label>
        <div className="flex gap-2">
          <input
            id={`${id}-q`} type="text" value={q} onChange={(e) => setQ(e.target.value)} maxLength={500} autoComplete="off"
            placeholder={suggestions[0] ?? 'Which districts need pulses first?'}
            className="min-h-[48px] min-w-0 flex-1 rounded-lg border border-[#A89F90] bg-ad-card px-3.5 text-ad-ink placeholder:text-ad-muted/80 focus:border-ad-model focus:outline focus:outline-2 focus:outline-ad-model"
          />
          <button type="submit" disabled={working || !q.trim()} className={`${BTN} min-h-[48px] border border-ad-model bg-ad-card text-ad-model hover:bg-ad-model/10 active:bg-ad-model active:text-white`}>
            {working ? 'Asking…' : 'Ask'}
          </button>
        </div>
        <p className="mt-2 text-[13px] text-ad-muted">Answers come from Gemini, using only this data.</p>
        {!working && (
          <div className="mt-3">
            <p className="text-[13px] text-ad-muted">Or try one of these</p>
            <ul className="mt-1.5 flex flex-wrap gap-2">
              {suggestions.slice(0, 3).map((s) => (
                <li key={s}><button type="button" onClick={() => { setQ(s); void ask(s) }} className={BTN2}>{s}</button></li>
              ))}
            </ul>
          </div>
        )}
      </form>

      <div ref={result} aria-live="polite" className="mt-5">
        {working && (
          <div className="rounded-xl border border-ad-model/30 bg-ad-card p-4">
            <p className="text-[15px] text-ad-ink-2">“{asked}”</p>
            <ul className="mt-3 space-y-2">
              {steps.map((s) => (
                <li key={s.id} className="flex items-center gap-2 text-[15px]">
                  {s.done
                    ? <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#2F5D3A" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M5 12.5l4.5 4.5L19 7" /></svg>
                    : <span aria-hidden className="ml-1 mr-1 inline-block h-2.5 w-2.5 animate-pulse rounded-full bg-ad-model motion-reduce:animate-none" />}
                  <span>{s.done && s.summary ? `${s.label}: ${s.summary}` : `${s.label}${s.done ? '' : '…'}`}</span>
                </li>
              ))}
              {steps.length === 0 && elapsed >= 1000 && <li className="flex items-center gap-2 text-[15px]"><span aria-hidden className="ml-1 mr-1 inline-block h-2.5 w-2.5 animate-pulse rounded-full bg-ad-model motion-reduce:animate-none" />Reading the district data…</li>}
            </ul>
            {elapsed >= 10000 && <p className="mt-3 text-[14px] text-ad-muted">Still working, the data is large. You can stop and try a narrower question.</p>}
            <button type="button" onClick={stop} className={`${BTN2} mt-3`}>Stop</button>
          </div>
        )}

        {phaseSt === 'error' && (
          <div role="alert" className="rounded-xl border border-ad-act/40 bg-[#F2D9CF]/40 p-4">
            <p className="font-semibold">Couldn’t get an answer</p>
            <p className="mt-1 text-[15px]">{err} Your question is still in the box. The table above has the same numbers.</p>
            <button type="button" onClick={() => void ask(q || asked)} className={`${BTN2} mt-3`}>Try again</button>
          </div>
        )}

        {phaseSt === 'idle' && asked && !ans && <p className="text-[14px] text-ad-muted">Stopped. Your question is still in the box.</p>}

        {phaseSt === 'answered' && ans && (
          <article className="rounded-xl border border-ad-rule bg-ad-card p-4 sm:p-5" aria-label="Answer">
            <p className="text-[14px] text-ad-muted">{asked}</p>
            {memo ? (
              <>
                <p className="mt-2 font-display text-[22px] leading-snug [text-wrap:pretty]">{memo.sentence}</p>
                {memo.table && memo.table.rows.length > 0 && (
                  <div className="mt-4 overflow-x-auto">
                    <table className="w-full min-w-[320px] border-t-2 border-ad-ink text-left text-[15px]">
                      <thead><tr className="border-b border-ad-rule text-[13px] text-ad-muted">
                        {memo.table.columns.map((c, i) => <th key={i} scope="col" className={`py-2 pr-3 font-normal ${i > 0 ? 'text-right' : ''}`}>{c}</th>)}
                      </tr></thead>
                      <tbody>
                        {memo.table.rows.map((r, ri) => (
                          <tr key={ri} className="border-b border-ad-rule">
                            {r.map((cell, ci) => {
                              const lgd = ci === 0 ? (memo.table?.lgds?.[ri] ?? (typeof cell === 'string' ? nameToLgd.get(cell.toLowerCase()) : undefined)) : undefined
                              return (
                                <td key={ci} className={`py-2.5 pr-3 tabular-nums ${ci > 0 ? 'text-right' : 'font-medium'}`}>
                                  {lgd != null ? <Link href={districtHref(lgd, season, phase)} className="underline underline-offset-2 hover:text-ad-act focus-visible:outline focus-visible:outline-2 focus-visible:outline-ad-model">{cell}</Link> : (cell ?? '')}
                                </td>
                              )
                            })}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                <p className="mt-3 text-[13px] text-ad-muted">{memo.source} Gemini wrote the sentence; the numbers are copied from the data, not generated.</p>
              </>
            ) : (
              <>
                <div className="mt-2 text-[15px] [&_li]:ml-5 [&_li]:list-decimal [&_p]:mt-2"><ReactMarkdown>{ans.reply || 'No answer came back.'}</ReactMarkdown></div>
                <p className="mt-3 text-[13px] text-ad-muted">Answers use only this data.</p>
              </>
            )}
            <div className="mt-4 flex flex-wrap gap-2">
              {cites.length > 0 && <button type="button" onClick={() => onShowOnMap(mapped ? null : cites.filter((l) => byLgd.has(l)))} aria-pressed={mapped} className={BTN2}>{mapped ? 'Clear from map' : 'Show on map'}</button>}
              <button type="button" onClick={() => void copy()} className={BTN2}>{copied ? 'Copied' : 'Copy'}</button>
              <button type="button" onClick={() => setWrong((w) => ({ ...w, open: !w.open }))} aria-expanded={wrong.open} className={BTN2}>Not right?</button>
            </div>
            {wrong.open && (
              <form className="mt-3" onSubmit={(e) => { e.preventDefault(); const ok = save({ question: asked, sentence: memo?.sentence ?? ans.reply.slice(0, 300), note: wrong.note, scenario: gkey, at: new Date().toISOString() }); setWrong((w) => ({ ...w, saved: ok, open: !ok })) }}>
                <label htmlFor={`${id}-w`} className="block text-[14px] font-semibold">What looks wrong?</label>
                <textarea id={`${id}-w`} rows={3} value={wrong.note} onChange={(e) => setWrong((w) => ({ ...w, note: e.target.value }))} className="mt-1 w-full rounded-lg border border-[#A89F90] bg-ad-card p-3 focus:border-ad-model focus:outline focus:outline-2 focus:outline-ad-model" />
                <button type="submit" className={`${BTN2} mt-2`}>Save note</button>
              </form>
            )}
            {wrong.saved && <p className="mt-2 text-[14px] text-ad-muted" role="status">Saved on this device. Thank you.</p>}
          </article>
        )}
      </div>
    </div>
  )
}
