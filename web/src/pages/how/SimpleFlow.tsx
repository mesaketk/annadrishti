// Simple three-step flow for /how: Data -> Models -> People. Tap a step to see what is inside.
// Dots drift along the connectors (CSS only); animation is switched off under prefers-reduced-motion.
// No numbers are hard-coded: the counts come from lib/lineage constants that mirror the lists shown.
import { useState } from 'react'
import Link from '../../components/shell/Link'
import { AI_MODEL_COUNT, DATASET_COUNT, MODELS, OUTPUTS, SOURCE_GROUPS } from '../../lib/lineage'
import { Glyph, type GlyphId } from './glyphs'

const CSS = `
.sf-track{position:relative;overflow:hidden}
.sf-dot{position:absolute;width:10px;height:10px;border-radius:9999px;background:currentColor;opacity:0}
.sf-h .sf-dot{top:50%;left:0;margin-top:-5px;animation:sf-x 3.2s linear infinite}
.sf-v .sf-dot{left:50%;top:0;margin-left:-5px;animation:sf-y 3.2s linear infinite}
.sf-dot:nth-child(2){animation-delay:1.05s!important}
.sf-dot:nth-child(3){animation-delay:2.1s!important}
@keyframes sf-x{0%{left:0;opacity:0}12%{opacity:.9}88%{opacity:.9}100%{left:calc(100% - 10px);opacity:0}}
@keyframes sf-y{0%{top:0;opacity:0}12%{opacity:.9}88%{opacity:.9}100%{top:calc(100% - 10px);opacity:0}}
@media (prefers-reduced-motion: reduce){.sf-dot{animation:none!important;opacity:.9}.sf-h .sf-dot:nth-child(1){left:20%}.sf-h .sf-dot:nth-child(2){left:50%}.sf-h .sf-dot:nth-child(3){left:80%}.sf-v .sf-dot:nth-child(1){top:20%}.sf-v .sf-dot:nth-child(2){top:50%}.sf-v .sf-dot:nth-child(3){top:80%}}
`
type StepId = 'data' | 'models' | 'people'
const FOCUS = 'focus-visible:outline focus-visible:outline-[3px] focus-visible:outline-offset-2 focus-visible:outline-ad-model'

const STEPS: { id: StepId; n: string; title: string; line: string; glyph: GlyphId }[] = [
  { id: 'data', n: '1', title: 'Data', line: 'Public rain, harvest, food and health records', glyph: 'rain' },
  { id: 'models', n: '2', title: 'Models', line: 'AI that turns the records into a risk and a plan', glyph: 'spark' },
  { id: 'people', n: '3', title: 'People', line: 'Planners, officers and farmers act on it', glyph: 'people' },
]

function Connector() {
  return (
    <div aria-hidden className="flex items-center justify-center text-ad-model">
      <div className="sf-track sf-h hidden h-6 w-full min-w-[56px] md:block">
        <span className="absolute left-0 right-0 top-1/2 h-[2px] -translate-y-1/2 bg-ad-rule" /><span className="sf-dot" /><span className="sf-dot" /><span className="sf-dot" />
      </div>
      <div className="sf-track sf-v relative h-12 w-6 md:hidden">
        <span className="absolute bottom-0 left-1/2 top-0 w-[2px] -translate-x-1/2 bg-ad-rule" /><span className="sf-dot" /><span className="sf-dot" /><span className="sf-dot" />
      </div>
    </div>
  )
}

function Panel({ id }: { id: StepId }) {
  if (id === 'data') {
    return (
      <div className="flex flex-col gap-4">
        <p className="m-0 text-[17px] text-ad-ink-2">{DATASET_COUNT} public datasets, all joined by district and year.</p>
        <div className="grid gap-4 sm:grid-cols-3">
          {SOURCE_GROUPS.map((g) => (
            <div key={g.name}>
              <h4 className="m-0 text-[13px] font-semibold uppercase tracking-[0.08em] text-ad-muted">{g.name}</h4>
              <ul className="m-0 mt-2 list-none space-y-1 p-0 text-[16px]">{g.items.map((s) => <li key={s.id}>{s.label}</li>)}</ul>
            </div>
          ))}
        </div>
        <p className="m-0 text-[15px] text-ad-muted">The 7-day rain outlook comes from ECMWF open data, via <a className="underline" href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo.com</a>.</p>
      </div>
    )
  }
  if (id === 'models') {
    const ms = MODELS.filter((m) => m.id !== 'bq')
    return (
      <div className="flex flex-col gap-4">
        <p className="m-0 text-[17px] text-ad-ink-2">{AI_MODEL_COUNT} AI models, each with one job.</p>
        <ul className="m-0 grid list-none gap-3 p-0 sm:grid-cols-2">
          {ms.map((m) => (
            <li key={m.id} className="rounded-xl border border-ad-rule bg-ad-paper p-4">
              <div className="text-[18px] font-semibold">{m.name} <span className="text-[14px] font-normal text-ad-muted">· {m.maker}</span></div>
              <p className="m-0 mt-1 text-[16px] leading-snug text-ad-ink-2">{m.what}.</p>
              {m.note && <p className="m-0 mt-1 text-[14px] leading-snug text-ad-muted">{m.note}</p>}
            </li>
          ))}
        </ul>
        <p className="m-0 rounded-xl bg-ad-band p-4 text-[16px] leading-snug">Every risk band comes with a <b>confidence level</b>, and every action comes with the <b>reason</b> for it, so officers can see how far to trust it.</p>
      </div>
    )
  }
  return (
    <ul className="m-0 grid list-none gap-3 p-0 sm:grid-cols-3">
      {OUTPUTS.map((o) => (
        <li key={o.id}>
          <Link href={o.href} className={`flex h-full min-h-[88px] flex-col gap-1 rounded-xl border border-ad-rule bg-ad-paper p-4 text-ad-ink no-underline hover:border-ad-ink ${FOCUS}`}>
            <span className="text-[19px] font-semibold">{o.who}</span>
            <span className="text-[15px] text-ad-muted">{o.name}</span>
            <span className="mt-auto pt-1 text-[15px] font-semibold">Open →</span>
          </Link>
        </li>
      ))}
    </ul>
  )
}

export default function SimpleFlow() {
  const [open, setOpen] = useState<StepId | null>(null)
  return (
    <div className="flex flex-col gap-4 rounded-2xl border border-ad-rule bg-ad-card p-4 sm:p-6">
      <style>{CSS}</style>
      <div className="grid items-stretch gap-0 md:grid-cols-[minmax(0,1fr)_minmax(56px,120px)_minmax(0,1fr)_minmax(56px,120px)_minmax(0,1fr)]" role="group" aria-label="Three steps: data, models, people">
        {STEPS.flatMap((s, i) => {
          const on = open === s.id
          const card = (
            <button key={s.id} type="button" aria-expanded={on} aria-controls={`sf-${s.id}`} onClick={() => setOpen(on ? null : s.id)}
              className={`flex min-h-[132px] flex-col items-start gap-2 rounded-2xl border-2 p-5 text-left transition-colors motion-reduce:transition-none ${on ? 'border-ad-ink bg-ad-ink text-ad-card' : 'border-ad-edge bg-ad-paper text-ad-ink hover:border-ad-ink'} ${FOCUS}`}>
              <span className="flex w-full items-center gap-3">
                <span className={`grid h-12 w-12 shrink-0 place-items-center rounded-full ${on ? 'bg-ad-card text-ad-ink' : s.id === 'models' ? 'bg-ad-model text-white' : 'bg-ad-ink text-ad-card'}`}><Glyph id={s.glyph} size={26} /></span>
                <span className="font-display text-[clamp(28px,3vw,36px)] font-medium leading-none">{s.n}. {s.title}</span>
                <span aria-hidden className={`ml-auto text-[20px] transition-transform motion-reduce:transition-none ${on ? 'rotate-180' : ''}`}>⌄</span>
              </span>
              <span className={`text-[17px] leading-snug ${on ? 'text-ad-card/85' : 'text-ad-ink-2'}`}>{s.line}</span>
            </button>
          )
          return i < STEPS.length - 1 ? [card, <Connector key={`c${i}`} />] : [card]
        })}
      </div>
      {STEPS.map((s) => (
        <section key={s.id} id={`sf-${s.id}`} aria-label={s.title} hidden={open !== s.id} className="rounded-xl border border-ad-rule bg-ad-card p-4 sm:p-5">
          {open === s.id && <Panel id={s.id} />}
        </section>
      ))}
      {open == null && <p className="m-0 text-center text-[15px] text-ad-muted">Tap a step to see what is inside.</p>}
    </div>
  )
}
