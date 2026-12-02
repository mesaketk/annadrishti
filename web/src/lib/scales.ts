import type { Band, District, Kpis, PhaseId, ScenarioKey } from '../types'
import { gwStress, marketSpike } from './extra'
import { outlookOf, phaseLabel } from './scenario'
import type { IconName } from './icons'
import { M3 } from './m3'

export type LayerId =
  | 'risk' | 'yield_shock' | 'self_suff' | 'stunting' | 'anaemia'
  | 'rain_anom' | 'season_rain' | 'rain_shift' | 'elnino_sens' | 'ndvi' | 'rain10d' | 'price_spike' | 'gw_stress'

export type NfhsRound = 'nfhs5' | 'nfhs6'

export interface Scale {
  kind: 'sequential' | 'diverging'
  stops: [number, string][]      // ascending by value
  unit: string
  label: string
  format: (v: number) => string
  lowLabel: string
  highLabel: string
}

export const NULL_COLOR: string = M3.nodata // no-data sand-grey (hatched on top)
// Colour-blind-safe (Okabe-Ito style): orange = worse / drier, blue = better / wetter. Never red-green.
// Sequential ramps are single-hue (orange for "more is worse", blue for "more rain").
const ORANGE_SEQ = ['#FDF1E3', '#F9D2A6', '#F0A04B', '#D55E00', '#8A3B00']
// Diverging: orange (worse / drier) - near-white - blue (better / wetter)
const DIV = ['#A84A00', '#EE9B4F', '#F6F3EE', '#8DB6E2', '#1F5CA8']
const RISK_STOPS = ['#2F6DB5', '#E8A317', '#D55E00', '#8A3B00']
// Field-report map ramps (no risk colours): rain dry = plum, wet = teal; child nutrition = warm ink ramp.
const RAIN_DIV = ['#6E4F7A', '#B7A0BF', '#F3EEE4', '#8FC1C0', '#2E7C80']
const INK_SEQ = ['#E7ECE2', '#B9C4B2', '#7D8A76', '#4A5A4F', '#13241A'] // Khet skin (was warm greys ending #1D1A16)
// Rain-shift map: orange = drier, blue = wetter (not risk colours; non-significant districts sit at the pale centre).
const SHIFT_DIV = ['#B4560E', '#EDB07A', '#F4F1EA', '#9EBBDD', '#234A7A']
const BLUE_SEQ = ['#EAF2FB', '#B3D0EE', '#6FA3D8', '#2F6DB5', '#163F7A']

const ramp = (cols: string[], lo: number, hi: number): [number, string][] =>
  cols.map((c, i) => [lo + ((hi - lo) * i) / (cols.length - 1), c])

// Three semantic colours only, colour-blind-safe: low = blue, watch = amber, act = vermilion. Fill tones come from src/m3.css (via lib/m3.ts).
export const BAND_COLOR: Record<Band, string> = { low: M3.lowFill, medium: M3.watchFill, high: M3.actFill, no_data: NULL_COLOR }
// History "hit / miss" layer: hit = low-risk blue, miss = act vermilion, no loss = quiet neutral
export const HIT_COLOR = { hit: BAND_COLOR.low, miss: BAND_COLOR.high, noloss: M3.surfaceContainerHighest } as const
export const BAND_LABEL: Record<Band, string> = { low: 'Low risk', medium: 'Watch', high: 'Act now', no_data: 'No estimate' }

export interface BandThresholds { low_below: number; high_from: number }
/** Real thresholds come from kpis.band_thresholds (terciles of the El Nino scenario). */
export const DEFAULT_THRESHOLDS: BandThresholds = { low_below: 44.7, high_from: 55.7 }
export const thresholdsOf = (k: Kpis | null | undefined): BandThresholds => k?.band_thresholds ?? DEFAULT_THRESHOLDS
export const bandOf = (s: number | null | undefined, t: BandThresholds = DEFAULT_THRESHOLDS): Band | null =>
  s == null ? null : s >= t.high_from ? 'high' : s >= t.low_below ? 'medium' : 'low'

/** `needs`: layer is shown only when some district carries the field ('live' = disabled instead of hidden). */
export type LayerGroup = 'Risk' | 'Rain and crops' | 'People and food' | 'Prices and water'
export const LAYERS: { id: LayerId; name: string; icon: IconName; group: LayerGroup; hint: string; needsLive?: boolean; needs?: 'markets' | 'groundwater' | 'season_outlook' }[] = [
  { id: 'risk', name: 'Food-security risk', icon: 'traffic', group: 'Risk', hint: 'Act now, watch or low risk for the selected season and outlook' },
  { id: 'yield_shock', name: 'Expected harvest change', icon: 'trending_down', group: 'Risk', hint: 'How much the foodgrain harvest may fall below the usual trend' },
  { id: 'rain_anom', name: 'Rain this season vs normal', icon: 'rainy', group: 'Rain and crops', hint: 'Latest monsoon rain compared with the normal for the district' },
  { id: 'season_rain', name: 'Upcoming season rain vs normal', icon: 'cloud', group: 'Rain and crops', hint: 'Expected rain for the coming season compared with normal, beyond the 7-day outlook', needs: 'season_outlook' },
  { id: 'elnino_sens', name: 'How much El Niño cuts rain', icon: 'thermostat', group: 'Rain and crops', hint: 'Average monsoon rain change in past El Niño years' },
  { id: 'ndvi', name: 'Crop greenness now (satellite)', icon: 'satellite_alt', group: 'Rain and crops', hint: 'Satellite greenness compared with a normal year', needsLive: true },
  { id: 'rain10d', name: 'Rain expected in 7 days', icon: 'umbrella', group: 'Rain and crops', hint: 'ECMWF outlook for the next 7 days (Open-Meteo)', needsLive: true },
  { id: 'self_suff', name: 'Food grown vs food needed', icon: 'grass', group: 'People and food', hint: 'Grain a district grows compared with what its people need' },
  { id: 'stunting', name: "Children's nutrition (survey)", icon: 'child_care', group: 'People and food', hint: 'Children under 5 who are too short for their age, national health survey (NFHS)' },
  { id: 'anaemia', name: 'Children with anaemia (survey)', icon: 'bloodtype', group: 'People and food', hint: 'Children aged 6-59 months with low blood iron, national health survey (NFHS)' },
  { id: 'price_spike', name: 'Price swing risk', icon: 'payments', group: 'Prices and water', hint: 'How much foodgrain prices usually rise in El Niño years', needs: 'markets' },
  { id: 'gw_stress', name: 'Groundwater stress', icon: 'water_drop', group: 'Prices and water', hint: 'Wells and borewells running deeper or drying faster', needs: 'groundwater' },
]
export const LAYER_GROUPS: LayerGroup[] = ['Risk', 'Rain and crops', 'People and food', 'Prices and water']

/** Addendum L: `climate.rain_shift`, read defensively. Null when the block is absent. */
export interface RainShift {
  trend: number | null; significant: boolean; direction: string | null
  normalFixed: number | null; normalNow: number | null
  early: number | null; late: number | null; consistency: 'consistent' | 'mixed' | 'inconsistent' | null
  plain: string | null
}
const fin = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
export function rainShiftOf(d: District | null | undefined): RainShift | null {
  const rs = (d as any)?.climate?.rain_shift // eslint-disable-line @typescript-eslint/no-explicit-any
  if (!rs || typeof rs !== 'object') return null
  const el = rs.elnino_response ?? {}
  const c = (d as any)?.data_quality?.elnino_response_consistency ?? el.consistency // eslint-disable-line @typescript-eslint/no-explicit-any
  return {
    trend: fin(rs.jjas_trend_pct_decade), significant: rs.significant === true, direction: typeof rs.direction === 'string' ? rs.direction : null,
    normalFixed: fin(rs.normal_fixed_mm), normalNow: fin(rs.normal_now_mm), early: fin(el.early_pct), late: fin(el.late_pct),
    consistency: c === 'consistent' || c === 'mixed' || c === 'inconsistent' ? c : null,
    plain: typeof rs.plain === 'string' && rs.plain ? rs.plain : null,
  }
}
/** True when past El Niño years disagreed here, so the harvest estimate leans on the regional pattern. */
export const elninoUncertain = (d: District | null | undefined) => { const c = rainShiftOf(d)?.consistency; return c === 'mixed' || c === 'inconsistent' }

export function latestYear(d: District): string | null {
  const ks = Object.keys(d.climate?.jjas_anomaly_pct ?? {}).filter((k) => d.climate!.jjas_anomaly_pct[k] != null)
  return ks.length ? ks.sort()[ks.length - 1] : null
}

export function getScale(layer: LayerId, nfhs: NfhsRound = 'nfhs5', thr: BandThresholds = DEFAULT_THRESHOLDS): Scale {
  const r = nfhs === 'nfhs6' ? 'NFHS-6' : 'NFHS-5'
  switch (layer) {
    case 'risk':
      // anchored at the band thresholds so low / medium / high are visually distinct
      return {
        kind: 'sequential',
        stops: [[0, RISK_STOPS[0]], [thr.low_below, RISK_STOPS[1]], [thr.high_from, RISK_STOPS[2]], [100, RISK_STOPS[3]]],
        unit: '', label: 'Food-security risk', format: (v) => v.toFixed(0), lowLabel: 'Low risk', highLabel: 'Act now',
      }
    case 'yield_shock':
      // diverging around 0 = near-white; negative (loss) = orange
      return {
        kind: 'diverging',
        stops: [[-40, '#8A3B00'], [-20, '#D55E00'], [-8, '#F2B27A'], [0, '#F3F0EA'], [10, '#8DB6E2']],
        unit: '%', label: 'Expected harvest change vs usual', format: (v) => (v > 0 ? '+' : '') + v.toFixed(0) + '%', lowLabel: 'Harvest falls', highLabel: 'Harvest grows',
      }
    case 'self_suff':
      return { kind: 'diverging', stops: [[0.3, DIV[0]], [0.65, DIV[1]], [1, DIV[2]], [1.4, DIV[3]], [2, DIV[4]]], unit: 'x', label: 'Food grown vs food needed', format: (v) => v.toFixed(1) + 'x', lowLabel: 'Grows less than needed', highLabel: 'Grows more than needed' }
    case 'stunting':
      return { kind: 'sequential', stops: ramp(INK_SEQ, 10, 50), unit: '%', label: `Children too short for their age (${r}${nfhs === 'nfhs6' ? ', NFHS-5 where missing' : ''})`, format: (v) => v.toFixed(0) + '%', lowLabel: 'Fewer children', highLabel: 'More children' }
    case 'anaemia':
      return { kind: 'sequential', stops: ramp(ORANGE_SEQ, 40, 80), unit: '%', label: `Children with anaemia (${r})`, format: (v) => v.toFixed(0) + '%', lowLabel: 'Fewer children', highLabel: 'More children' }
    case 'rain_anom':
      return { kind: 'diverging', stops: ramp(RAIN_DIV, -40, 40), unit: '%', label: 'Rain this season vs normal', format: (v) => (v > 0 ? '+' : '') + v.toFixed(0) + '%', lowLabel: 'Drier than normal', highLabel: 'Wetter than normal' }
    case 'season_rain':
      return { kind: 'diverging', stops: ramp(RAIN_DIV, -30, 30), unit: '%', label: 'Upcoming season rain vs normal', format: (v) => (v > 0 ? '+' : '') + v.toFixed(0) + '%', lowLabel: 'Drier', highLabel: 'Wetter' }
    case 'rain_shift':
      return { kind: 'diverging', stops: ramp(SHIFT_DIV, -30, 30), unit: '%', label: 'Change in monsoon rain, % per decade since 2000', format: (v) => (v === 0 ? 'no clear change' : (v > 0 ? '+' : '') + v.toFixed(0) + '% per decade'), lowLabel: 'Drier', highLabel: 'Wetter' }
    case 'elnino_sens':
      return { kind: 'diverging', stops: ramp(DIV, -35, 35), unit: '%', label: 'Rain change in past El Niño years', format: (v) => (v > 0 ? '+' : '') + v.toFixed(0) + '%', lowLabel: 'Much drier', highLabel: 'Wetter' }
    case 'ndvi':
      return { kind: 'diverging', stops: ramp(DIV, -0.2, 0.2), unit: '', label: 'Crop greenness vs normal', format: (v) => (v > 0 ? '+' : '') + v.toFixed(2), lowLabel: 'Browner than normal', highLabel: 'Greener than normal' }
    case 'rain10d':
      return { kind: 'sequential', stops: ramp(BLUE_SEQ, 0, 80), unit: 'mm', label: 'Rain expected in next 7 days', format: (v) => v.toFixed(0) + ' mm', lowLabel: 'Little rain', highLabel: 'Heavy rain (80+ mm)' }
    case 'price_spike':
      return { kind: 'sequential', stops: ramp(ORANGE_SEQ, -5, 25), unit: '%', label: 'Price rise in El Niño years', format: (v) => (v > 0 ? '+' : '') + v.toFixed(0) + '%', lowLabel: 'Steady prices', highLabel: 'Big price rise' }
    case 'gw_stress':
      return { kind: 'sequential', stops: ramp(ORANGE_SEQ, 0, 1), unit: '', label: 'Groundwater stress', format: (v) => (v >= 0.67 ? 'High' : v >= 0.34 ? 'Medium' : 'Low'), lowLabel: 'Water secure', highLabel: 'Water stressed' }
  }
}

export function layerValue(d: District, layer: LayerId, scenario: ScenarioKey, nfhs: NfhsRound, ctx?: { season: string | null; phase: PhaseId }): number | null {
  switch (layer) {
    case 'risk': return d.risk[scenario]?.score ?? null
    case 'yield_shock': return d.risk[scenario]?.expected_yield_shock_pct ?? null
    case 'self_suff': return d.food_balance?.self_sufficiency ?? null
    case 'stunting': return d.nutrition?.[nfhs]?.stunting ?? (nfhs === 'nfhs6' ? d.nutrition?.nfhs5?.stunting ?? null : null)
    case 'anaemia': return d.nutrition?.[nfhs]?.child_anaemia ?? null
    case 'rain_anom': { const y = latestYear(d); return y ? d.climate!.jjas_anomaly_pct[y] : null }
    case 'season_rain': return ctx ? outlookOf(d, ctx.season, ctx.phase)?.rain_anom_pct ?? null : null
    case 'rain_shift': { const r = rainShiftOf(d); return r?.trend == null ? null : r.significant ? r.trend : 0 }
    case 'elnino_sens': return d.climate?.elnino_mean_anomaly_pct ?? null
    case 'ndvi': return d.climate?.live?.ndvi_anom ?? null
    case 'rain10d': return d.climate?.live?.fc_7d_rain_mm ?? d.climate?.live?.wn_10d_rain_mm ?? null
    case 'price_spike': return marketSpike(d) ?? null
    case 'gw_stress': return gwStress(d) ?? null
  }
}

function hex(c: string): [number, number, number] {
  return [parseInt(c.slice(1, 3), 16), parseInt(c.slice(3, 5), 16), parseInt(c.slice(5, 7), 16)]
}

export function colorFor(scale: Scale, v: number | null): string {
  if (v == null || Number.isNaN(v)) return NULL_COLOR
  const s = scale.stops
  if (v <= s[0][0]) return s[0][1]
  if (v >= s[s.length - 1][0]) return s[s.length - 1][1]
  for (let i = 1; i < s.length; i++) {
    if (v <= s[i][0]) {
      const [v0, c0] = s[i - 1], [v1, c1] = s[i]
      const t = (v - v0) / (v1 - v0)
      const a = hex(c0), b = hex(c1)
      const m = a.map((x, k) => Math.round(x + (b[k] - x) * t))
      return `rgb(${m[0]},${m[1]},${m[2]})`
    }
  }
  return NULL_COLOR
}

const LEGACY_LABEL: Record<string, string> = { neutral: 'Neutral year', elnino: 'El Niño', elnino_strong: 'Strong El Niño (2015-like)' }
/** Works for legacy keys and `<season>:<phase>` keys (see lib/scenario.ts for season labels). */
export const scenarioLabel = (s: ScenarioKey) => {
  if (LEGACY_LABEL[s]) return LEGACY_LABEL[s]
  const [a, b] = s.includes(':') ? s.split(':') : ['', s]
  return `${a ? a.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase()) + ' · ' : ''}${phaseLabel(b)}`
}

export const DRIVER_LABELS: Record<string, string> = {
  rainfed_share: 'Rainfed cropland share',
  elnino_rain_deficit: 'El Niño rain deficit',
  yield_cv: 'Yield variability',
  child_stunting: 'Child stunting',
  small_marginal_share: 'Small & marginal holdings',
  low_irrigation: 'Low irrigation cover',
  pds_dependency: 'PDS dependency',
  food_deficit: 'Local food deficit',
  crop_concentration: 'Crop concentration',
  clim_vuln_index: 'Climate vulnerability index',
}
export const driverLabel = (n: string) =>
  DRIVER_LABELS[n] ?? n.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase())
