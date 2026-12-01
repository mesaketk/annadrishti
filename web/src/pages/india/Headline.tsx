import { useMemo } from 'react'
import { useStore } from '../../lib/store'
import { useScenario } from '../../lib/useScenario'
import { kpiBlock } from '../../lib/scenario'
import { seasonLabel } from '../../lib/plain'
import { fmtNum } from '../../lib/format'
import type { IndiaRow } from './useIndiaActions'
import { crore, joinList, leadDate, leadPassed } from './units'

/** Top states by Act-now (high band) district count, from the national action rows. */
export function topStates(rows: IndiaRow[], n = 4): { state: string; n: number }[] {
  const m = new Map<string, number>()
  for (const r of rows) if (r.band === 'high') m.set(r.state, (m.get(r.state) ?? 0) + 1)
  return [...m].map(([state, c]) => ({ state, n: c })).sort((a, b) => b.n - a.n || a.state.localeCompare(b.state)).slice(0, n)
}

export default function Headline({ rows }: { rows: IndiaRow[] | null }) {
  const kpis = useStore((s) => s.kpis)
  const { season, phase } = useScenario()
  const k = kpiBlock(kpis, season, phase)
  const high = (k as { counts?: { high?: number } } | null)?.counts?.high ?? (rows ? rows.filter((r) => r.band === 'high').length : null)
  const leadRaw = rows?.find((r) => r.lead)?.lead
  const passed = leadPassed(leadRaw)
  const lead = useMemo(() => leadDate(leadRaw), [leadRaw])
  const states = useMemo(() => (rows ? topStates(rows) : []), [rows])

  const h1 = high == null ? 'Loading the national picture…'
    : high === 0 ? 'No district needs to act this season.'
    : `${fmtNum(high)} ${high === 1 ? 'district needs' : 'districts need'} to act${passed ? ` now — the ${lead} target has passed` : lead ? ` before ${lead}` : ' this season'}.`
  return (
    <div className="shrink-0">
      <p className="mb-1.5 text-[13px] font-semibold uppercase tracking-[0.08em] text-ad-act">{seasonLabel(kpis, season)} · all India</p>
      <h1 className="max-w-[30ch] font-display text-[clamp(28px,3vw,42px)] font-medium leading-[1.08] tracking-[-0.02em] [text-wrap:balance] lg:max-w-none">{h1}</h1>
      {high != null && high > 0 && k?.people_in_high_risk != null && (
        <p className="mt-2 max-w-[900px] text-[17px] leading-normal text-ad-ink-2 [text-wrap:pretty]">
          {crore(k.people_in_high_risk)} people live in them
          {k.children_u5_in_high_risk != null && <>, {crore(k.children_u5_in_high_risk)} of them children under five</>}.
          {states.length > 0 && <> The largest numbers are in {joinList(states.map((s) => s.state))}.</>}
        </p>
      )}
    </div>
  )
}
