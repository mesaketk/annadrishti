// Department filter chips + up to 7 actions for that department, each with a Track button (lib/tracker.ts).
import { useEffect, useMemo, useRef, useState } from 'react'
import { actionItems } from '../../components/drawer/Actions'
import { leadDate } from '../../components/drawer/copy'
import { ActionWhyLine, whyFor } from '../../components/drawer/Confidence'
import { STATUS_LABEL, tracker, useTracker } from '../../lib/tracker'
import type { Department, District } from '../../types'
import { DEPT_CHIPS } from './depts'

const MAX = 7
const norm = (s: string) => s.trim().replace(/\s+/g, ' ').toLowerCase()
const btnLine = 'inline-flex min-h-[44px] items-center justify-center rounded-lg px-4 font-semibold transition-colors motion-reduce:transition-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ad-model'

export function DeptChips({ value, onChange }: { value: Department; onChange: (d: Department) => void }) {
  return (
    <div role="radiogroup" aria-label="Department" className="flex flex-wrap gap-2">
      {DEPT_CHIPS.map((x) => {
        const on = x.id === value
        return (
          <button key={x.id} type="button" role="radio" aria-checked={on} onClick={() => onChange(x.id)}
            className={`min-h-[44px] rounded-full border px-4 text-[15px] font-medium transition-colors motion-reduce:transition-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ad-model ${on ? 'border-ad-ink bg-ad-ink text-ad-card' : 'border-ad-edge bg-transparent text-ad-ink hover:bg-ad-band'}`}>
            {x.label}
          </button>
        )
      })}
    </div>
  )
}

export default function ActionList({ d, risk, seasonId, seasonName, dept }: { d: District; risk: any; seasonId: string | null; seasonName: string; dept: Department }) { // eslint-disable-line @typescript-eslint/no-explicit-any
  const data = useTracker()
  const mine = data[String(d.lgd)] ?? []
  const [toast, setToast] = useState<{ id: string; text: string; undo: (() => void) | null } | null>(null)
  const [open, setOpen] = useState(false)
  const timer = useRef<ReturnType<typeof setTimeout>>()
  useEffect(() => () => clearTimeout(timer.current), [])
  useEffect(() => { setToast(null) }, [d.lgd])

  const a = risk?.actions
  const leadRaw: string | undefined = (seasonId && a?.lead?.[seasonId]) || Object.values<string>(a?.lead ?? {})[0]
  const lead = leadDate(leadRaw)
  const due = /(\d{4}-\d{2}-\d{2})/.exec(leadRaw ?? '')?.[1] ?? ''
  const all = useMemo(() => (a ? actionItems(a) : []), [a])
  const items = useMemo(() => (dept === 'collector' ? all : all.filter((x) => x.dept === dept)).slice(0, MAX), [all, dept])
  const label = DEPT_CHIPS.find((x) => x.id === dept)?.label ?? dept

  const show = (text: string, undo: (() => void) | null, id: string) => {
    clearTimeout(timer.current)
    setToast({ id, text, undo })
    timer.current = setTimeout(() => setToast(null), 5000)
  }
  const find = (text: string) => mine.find((x) => norm(x.action) === norm(text))
  const toggle = (text: string, itemDept: Department) => {
    const cur = find(text)
    if (cur) { tracker.remove(d.lgd, cur.id); show('Removed from your tracker.', null, cur.id); return }
    const row = tracker.add(d.lgd, { action: text, dept: itemDept, due })
    if (row) show(`Tracked${due ? ` · due ${leadDate(due)}` : ''}`, () => { tracker.remove(d.lgd, row.id); setToast(null) }, row.id)
  }

  return (
    <section aria-labelledby="todo-h">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 id="todo-h" className="font-display text-[32px] font-medium leading-tight">What to do{lead ? ` ${lead}` : ` this ${seasonName}`}</h2>
        <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-controls="tracked-list" className="min-h-[44px] text-[15px] font-medium text-ad-ink underline underline-offset-2 hover:text-ad-act">
          {mine.length ? `Tracked ${mine.length} · ${open ? 'hide' : 'view'}` : 'Nothing tracked yet'}
        </button>
      </div>

      {open && (
        <ul id="tracked-list" className="mt-3 divide-y divide-ad-rule rounded-xl border border-ad-rule bg-ad-card">
          {mine.length === 0 && <li className="p-4 text-ad-muted">Tracked actions for {d.district} appear here.</li>}
          {mine.map((x) => (
            <li key={x.id} className="flex items-center gap-3 p-3">
              <div className="min-w-0 flex-1"><div className="text-[16px]">{x.action}</div>
                <div className="text-[13px] text-ad-muted">{STATUS_LABEL[x.status]}{x.due ? ` · due ${leadDate(x.due)}` : ''}</div></div>
              <button type="button" onClick={() => { tracker.remove(d.lgd, x.id); show('Removed from your tracker.', null, x.id) }} className={`${btnLine} border border-ad-edge text-ad-ink hover:bg-ad-band`}>Remove</button>
            </li>
          ))}
        </ul>
      )}

      <ul className="mt-4 border-t border-ad-rule" aria-label={`Actions for ${label}`}>
        {!a && <li className="border-b border-ad-rule py-5 text-ad-muted">No action plan is available for this district yet.</li>}
        {a && items.length === 0 && <li className="border-b border-ad-rule py-5 text-ad-muted">Nothing extra for {label} at this risk level.</li>}
        {items.map((it) => {
          const text = `${it.what} (${it.qty})`
          const on = !!find(text)
          return (
            <li key={it.what} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-4 border-b border-ad-rule py-[18px]">
              <div className="min-w-0">
                <div className="text-[13px] font-semibold uppercase tracking-[0.06em] text-ad-muted">{DEPT_CHIPS.find((x) => x.id === it.dept)?.label ?? it.dept}{lead ? ` · ${lead}` : ''}</div>
                <div className="mt-1 text-[18px] leading-snug"><b className="font-semibold">{it.qty}</b> · {it.what}</div>
                <ActionWhyLine w={whyFor(risk, it.field)} className="mt-2" />
              </div>
              <button type="button" aria-pressed={on} onClick={() => toggle(text, it.dept)}
                className={`${btnLine} min-w-[112px] border border-ad-ink ${on ? 'bg-ad-ink text-ad-card' : 'bg-transparent text-ad-ink hover:bg-ad-band'}`}>
                {on ? '✓ Tracking' : 'Track'}
              </button>
            </li>
          )
        })}
      </ul>

      {toast && (
        <div role="status" aria-live="polite" className="fixed bottom-6 left-1/2 z-50 flex -translate-x-1/2 items-center gap-4 rounded-xl bg-ad-ink py-2 pl-5 pr-2 text-ad-card shadow-elev-3">
          <span className="text-[15px]">{toast.text}</span>
          {toast.undo && <button type="button" onClick={toast.undo} className="inline-flex min-h-[44px] items-center rounded-lg px-4 font-semibold text-ad-highlight underline underline-offset-2 hover:bg-white/10 focus-visible:outline focus-visible:outline-2 focus-visible:outline-white">Undo</button>}
        </div>
      )}
    </section>
  )
}
