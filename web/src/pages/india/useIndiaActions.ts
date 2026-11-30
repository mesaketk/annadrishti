import { useCallback, useEffect, useMemo, useState } from 'react'
import { useStore } from '../../lib/store'
import { useScenario } from '../../lib/useScenario'
import type { ActionsTotal, Band, District } from '../../types'

/** One national action row, as served by /api/actions (or derived from the loaded districts). */
export interface IndiaRow {
  lgd: number; district: string; state: string
  score: number | null; band: Band | null
  rank: number | null
  shock: number | null // expected_yield_shock_pct
  lead: string | null
  grain: number | null; pulses: number | null; seed: number | null; children: number | null; nrega: number | null
}
export interface IndiaActions { rows: IndiaRow[]; totals: ActionsTotal | null }

const num = (v: unknown): number | null => (v === '' || v == null || Number.isNaN(Number(v)) ? null : Number(v))

function fromApi(x: Record<string, unknown>, season: string | null): IndiaRow {
  const lead = (x.lead ?? {}) as Record<string, string>
  const sk = season ? season.replace(/-/g, '_') : ''
  const leadKey = Object.keys(x).find((k) => sk && k === `lead_${sk}`)
  return {
    lgd: Number(x.lgd), district: String(x.district ?? ''), state: String(x.state ?? ''),
    score: num(x.score), band: (x.band as Band) ?? null, rank: num(x.priority_rank_national),
    shock: num(x.expected_yield_shock_pct),
    lead: (leadKey ? (x[leadKey] as string) : null) ?? (season ? lead[season] : null) ?? (Object.values(lead)[0] ?? null),
    grain: num(x.grain_preposition_t), pulses: num(x.pulses_preposition_t), seed: num(x.seed_bank_ha), children: num(x.anganwadi_children), nrega: num(x.mgnrega_persondays),
  }
}

function derive(districts: District[], keyOf: (d: District) => string): IndiaRow[] {
  const rows: IndiaRow[] = []
  for (const d of districts) {
    const r = d.risk[keyOf(d)]
    const a = r?.actions as Record<string, unknown> | undefined
    if (!r || !a) continue
    rows.push({
      lgd: d.lgd, district: d.district, state: d.state, score: num(r.score), band: r.band, rank: num(a.priority_rank_national), shock: num(r.expected_yield_shock_pct),
      lead: null, grain: num(a.grain_preposition_t), pulses: num(a.pulses_preposition_t), seed: num(a.seed_bank_ha), children: num(a.anganwadi_children), nrega: num(a.mgnrega_persondays),
    })
  }
  return rows.sort((a, b) => (a.rank ?? 1e9) - (b.rank ?? 1e9))
}

/** National rows for the effective scenario key (`/api/actions?scenario=<key>`), falling back to rows derived from the districts. */
export function useIndiaActions() {
  const { gkey, season, key: keyOf } = useScenario()
  const districts = useStore((s) => s.districts)
  const [data, setData] = useState<IndiaActions | null>(null)
  const [status, setStatus] = useState<'loading' | 'ok' | 'error'>('loading')
  const [nonce, setNonce] = useState(0)

  useEffect(() => {
    const ctl = new AbortController()
    setStatus('loading')
    fetch(`/api/actions?scenario=${encodeURIComponent(gkey)}`, { signal: ctl.signal })
      .then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json() })
      .then((j: { rows?: Record<string, unknown>[]; actions_total?: ActionsTotal }) => {
        const rows = (j.rows ?? []).map((x) => fromApi(x, season))
        if (!rows.length) throw new Error('empty')
        setData({ rows: rows.sort((a, b) => (a.rank ?? 1e9) - (b.rank ?? 1e9)), totals: j.actions_total ?? null }); setStatus('ok')
      })
      .catch(() => {
        if (ctl.signal.aborted) return
        const rows = derive(districts, keyOf)
        if (rows.length) { setData({ rows, totals: null }); setStatus('ok') } else { setData(null); setStatus('error') }
      })
    return () => ctl.abort()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [gkey, season, nonce, districts])

  const retry = useCallback(() => setNonce((n) => n + 1), [])
  const sums = useMemo(() => {
    const r = data?.rows ?? []
    const s = (k: keyof IndiaRow) => r.reduce((a, x) => a + (Number(x[k]) || 0), 0)
    return { grain_preposition_t: s('grain'), pulses_preposition_t: s('pulses'), seed_bank_ha: s('seed'), anganwadi_children: s('children'), mgnrega_persondays: s('nrega') }
  }, [data])
  return { data, status, retry, sums, gkey }
}
