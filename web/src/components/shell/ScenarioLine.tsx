import { useMemo, type KeyboardEvent } from 'react'
import { useStore } from '../../lib/store'
import { availablePhases, dominantPhase, seasonsOf } from '../../lib/scenario'
import type { PhaseId } from '../../types'

type Enso = 'elnino' | 'neutral' | 'lanina'
const ENSO_NAME: Record<Enso, string> = { elnino: 'El Niño holds', neutral: 'normal conditions hold', lanina: 'La Niña holds' }
const ENSO_OUTLOOK: Record<Enso, string> = { elnino: 'El Niño', neutral: 'normal-year', lanina: 'La Niña' }
const WHAT_IF: Record<string, string> = {
  neutral: 'a normal year', elnino: 'an El Niño year', elnino_strong: 'a strong El Niño like 2015', lanina: 'a La Niña year',
}
const STATUS: Record<string, string> = { sowing_now: 'sowing now', upcoming: 'coming up' }
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const fmtDate = (iso?: string) => { const m = iso?.match(/^(\d{4})-(\d{2})-(\d{2})/); return m ? `${+m[3]} ${MONTHS[+m[2] - 1]} ${m[1]}` : null }

/** Season tabs + "Assuming X holds. What if instead: …" + the persistent blue what-if bar. Drives the store (and so the URL). */
export default function ScenarioLine() {
  const kpis = useStore((s) => s.kpis)
  const districts = useStore((s) => s.districts)
  const season = useStore((s) => s.season)
  const phase = useStore((s) => s.phase)
  const setSeason = useStore((s) => s.setSeason)
  const setPhase = useStore((s) => s.setPhase)
  const seasons = seasonsOf(kpis)

  const { base, dominant, links } = useMemo(() => {
    const probs = season ? kpis?.outlook?.enso?.p_by_season?.[season] : undefined
    const top = probs ? (Object.entries(probs) as [Enso, number][]).sort((a, b) => b[1] - a[1])[0]?.[0] : undefined
    const stateName = kpis?.enso?.state?.toLowerCase() ?? ''
    const dom: Enso = top ?? (stateName.includes('niña') || stateName.includes('nina') ? 'lanina' : stateName.includes('neutral') ? 'neutral' : 'elnino')
    const avail = availablePhases(districts, season)
    const base = dominantPhase(kpis, season, districts)
    const cand: PhaseId[] = ['neutral', 'elnino', 'elnino_strong', 'lanina']
    const links = cand.filter((p) => p !== dom && avail.includes(p) && (p !== 'lanina' || (probs?.lanina ?? 0) > 0))
    return { base, dominant: dom, links }
  }, [kpis, districts, season])

  if (!seasons.length || !season) return null
  const whatIf = phase !== base
  const asOf = fmtDate(kpis?.outlook?.as_of ?? kpis?.as_of)

  const onTabKey = (e: KeyboardEvent<HTMLDivElement>) => {
    const i = seasons.findIndex((s) => s.id === season)
    const n = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? i + 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? i - 1 : null
    if (n == null) return
    e.preventDefault()
    const t = seasons[(n + seasons.length) % seasons.length]
    setSeason(t.id)
    requestAnimationFrame(() => document.getElementById(`season-tab-${t.id}`)?.focus())
  }

  return (
    <section aria-label="Scenario" className="shrink-0 border-b border-ad-rule bg-ad-band">
      <div className="mx-auto flex max-w-[1360px] flex-wrap items-center gap-x-8 gap-y-2 px-4 py-3 text-[15px] sm:px-10">
        <div role="tablist" aria-label="Season" onKeyDown={onTabKey} className="flex gap-1 rounded-lg border border-ad-rule bg-ad-paper p-[3px]">
          {seasons.map((s) => {
            const on = s.id === season
            return (
              <button
                key={s.id} id={`season-tab-${s.id}`} type="button" role="tab" aria-selected={on} tabIndex={on ? 0 : -1}
                onClick={() => setSeason(s.id)}
                className={`min-h-[44px] cursor-pointer rounded-md px-3.5 py-2 transition-colors duration-100 active:opacity-80 ${on ? 'bg-ad-ink font-semibold text-ad-card' : 'bg-transparent text-ad-ink hover:bg-ad-band'}`}
              >
                {s.label.replace('-', '–')}{s.status && STATUS[s.status] && on ? ` · ${STATUS[s.status]}` : ''}
              </button>
            )
          })}
        </div>
        <p className="m-0 min-w-0 flex-1 basis-[360px]">
          Assuming <b className="font-semibold">{ENSO_NAME[dominant]}</b>. <span className="text-ad-muted">What if instead:</span>{' '}
          {links.map((p, i) => (
            <span key={p}>
              {i > 0 && ' · '}
              <a
                href={`?phase=${p}`}
                aria-current={phase === p ? 'true' : undefined}
                onClick={(e) => { e.preventDefault(); setPhase(p) }}
                className={`inline-block py-3 underline underline-offset-2 hover:text-ad-act active:opacity-70 ${phase === p ? 'font-semibold' : ''}`}
              >{WHAT_IF[p]}</a>
            </span>
          ))}
        </p>
        {asOf && <span className="text-sm text-ad-muted">Data as of {asOf}</span>}
      </div>
      {whatIf && (
        <div role="status" className="bg-ad-model text-white">
          <div className="mx-auto flex max-w-[1360px] flex-wrap items-center gap-x-5 gap-y-1 px-4 py-2.5 sm:px-10">
            <span className="min-w-0 flex-1 basis-[320px]"><b className="font-semibold">Showing {WHAT_IF[phase] ?? 'a what-if year'}.</b> This is a what-if, not the forecast.</span>
            <button type="button" onClick={() => setPhase(base)} className="min-h-[44px] font-semibold text-white underline focus-visible:outline-white underline-offset-2 active:opacity-70">
              Back to the {ENSO_OUTLOOK[dominant]} outlook
            </button>
          </div>
        </div>
      )}
    </section>
  )
}
