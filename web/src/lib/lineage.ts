// Data -> AI -> people lineage graph shared by the "How it works" page (/how) and the district
// "Where does each number come from?" switch. Source: design/prototypes/Story.dc.html and Trace.dc.html.
// Facts that quote numbers are functions of live data (kpis / district) — never hard-code figures here.
import type { District, Kpis } from '../types'

export type SourceId =
  | 'imd' | 'chirps' | 'modis' | 'era5' | 'enso'
  | 'crops' | 'icrisat' | 'cgwb' | 'pds' | 'fci'
  | 'nfhs' | 'poshan' | 'census' | 'dst'
export type ModelId = 'bq' | 'weathernext' | 'lgbm' | 'timesfm' | 'gemini' | 'tts'
export type OutputId = 'map' | 'brief' | 'farmer'

export interface SourceGroup { name: string; items: { id: SourceId; label: string }[] }

export const SOURCE_GROUPS: SourceGroup[] = [
  { name: 'Weather & climate', items: [
    { id: 'imd', label: 'IMD daily rainfall' }, { id: 'chirps', label: 'Satellite rain' },
    { id: 'modis', label: 'Crop greenness' }, { id: 'era5', label: 'Soil moisture' },
    { id: 'enso', label: 'El Niño outlook (NOAA)' }] },
  { name: 'Farms & food', items: [
    { id: 'crops', label: 'Crop yields, 1997–2025' }, { id: 'icrisat', label: 'Farm prices (ICRISAT)' },
    { id: 'cgwb', label: 'Groundwater' }, { id: 'pds', label: 'Ration offtake' },
    { id: 'fci', label: 'Grain stocks (FCI)' }] },
  { name: 'People', items: [
    { id: 'nfhs', label: 'Health survey (NFHS)' }, { id: 'poshan', label: 'Child growth, monthly' },
    { id: 'census', label: 'Population' }, { id: 'dst', label: 'Climate vulnerability' }] },
]
export const ALL_SOURCES: SourceId[] = SOURCE_GROUPS.flatMap((g) => g.items.map((i) => i.id))
export const SOURCE_LABEL: Record<SourceId, string> = Object.fromEntries(
  SOURCE_GROUPS.flatMap((g) => g.items.map((i) => [i.id, i.label]))) as Record<SourceId, string>

/** Context the facts are computed from. `d` is the showcase district (default: national rank #1). */
export interface FactCtx { kpis: Kpis | null; d: District | null; scenarioKey: string; seasonLabel: string }

export interface ModelNode {
  id: ModelId
  name: string
  maker: string
  what: string
  ins: SourceId[]
  outs: OutputId[]
  /** Honesty note shown with the model (e.g. TimesFM is not in the risk score). */
  note?: string
  /** Plain one-line fact; every number must come from ctx. Return null to hide when data is missing. */
  fact: (c: FactCtx) => string | null
}

const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
const riskAt = (d: District | null, key: string): any => (d as any)?.risk?.[key] ?? null
const fmtPct = (v: number) => `${Math.abs(Math.round(v))}%`

export const MODELS: ModelNode[] = [
  { id: 'bq', name: 'BigQuery', maker: 'Google Cloud', what: 'Joins every source by district and year',
    ins: ALL_SOURCES, outs: ['map', 'brief', 'farmer'],
    fact: () => 'Every source lines up by district and year, so one question can use rain, harvests, health and stocks together.' },
  { id: 'weathernext', name: 'ECMWF AIFS + IFS', maker: 'ECMWF · via Open-Meteo',
    what: 'Rain for the next 7 days from ECMWF’s AI weather model, checked against its physics model', ins: [], outs: ['brief', 'farmer'],
    note: 'Open data (CC BY 4.0). Weather data by Open-Meteo.com.',
    fact: ({ d }) => {
      const live: any = (d as any)?.climate?.live
      const mm = num(live?.fc_7d_rain_mm); const a = num(live?.fc_7d_rain_mm_aifs); const i = num(live?.fc_7d_rain_mm_ifs)
      if (!d || mm == null) return null
      const both = a != null && i != null ? ` (AI model ${Math.round(a)} mm, physics model ${Math.round(i)} mm)` : ''
      return `${d.district}, next 7 days: about ${Math.round(mm)} mm of rain${both}.`
    } },
  { id: 'lgbm', name: 'Harvest model', maker: 'LightGBM',
    what: 'LightGBM gives the harvest number. The past El Niño years explain it. For rabi it also uses crop-specific water and heat', ins: ['imd', 'enso', 'crops', 'cgwb'],
    outs: ['map', 'brief', 'farmer'],
    note: 'The number comes from LightGBM; the past El Niño years are the explanation, not the number.',
    fact: ({ kpis, d, scenarioKey, seasonLabel }) => {
      const st: any = (kpis as any)?.models?.skill_table
      const lg = Array.isArray(st) ? st.find((r: any) => r.model === 'lgbm') : null
      const n = num(lg?.n)
      const shock = num(riskAt(d, scenarioKey)?.expected_yield_shock_pct)
      const parts: string[] = []
      const v7 = (kpis as any)?.models?.version === 'v7'
      if (n != null) parts.push(`Trained on about ${Math.round(n / 1000).toLocaleString('en-IN')},000 district-years and tested on years it never saw.${v7 ? ' It accounts for rainfall that has shifted since 2000.' : ''}`)
      if (d && shock != null) parts.push(`${d.district} this ${seasonLabel}: harvest likely ${fmtPct(shock)} ${shock < 0 ? 'lower' : 'higher'}.`)
      return parts.length ? parts.join(' ') : null
    } },
  { id: 'timesfm', name: 'TimesFM', maker: 'Google · in BigQuery',
    what: 'A second opinion on the 2027 monsoon from 25 years of rainfall', ins: ['imd', 'enso'], outs: ['map'],
    note: 'Display only. In our tests it did worse than the long-run average, so it is not in the risk score.',
    fact: () => 'Shown next to the main forecast as a second opinion, for display only. In our tests it did worse than simply using the long-run average, so it never changes a risk score.' },
  { id: 'gemini', name: 'Gemini', maker: 'Google',
    what: 'Writes a brief for each department; the voice agent asks the farmer about their crops and looks up district data and a knowledge base', ins: ALL_SOURCES,
    outs: ['brief', 'farmer'],
    fact: () => 'Gemini looks every number up in the data instead of guessing. On a call it asks the farmer which crops they grow and how they water them, then answers from district data and a knowledge base.' },
  { id: 'tts', name: 'Gemini voice', maker: 'Google', what: 'Speaks the advice in 9 Indian languages', ins: [],
    outs: ['farmer'],
    fact: () => 'A farmer who cannot read hears the same advice an officer reads, in Hindi, Kannada, Tamil and 6 more languages.' },
]
export const MODEL_BY_ID: Record<ModelId, ModelNode> = Object.fromEntries(MODELS.map((m) => [m.id, m])) as any

export const OUTPUTS: { id: OutputId; who: string; name: string; href: '/planner' | '/officer' | '/farmer' }[] = [
  { id: 'map', who: 'State planners', name: 'India risk map, 753 districts', href: '/planner' },
  { id: 'brief', who: 'District officers', name: 'A brief and actions for 7 departments, each with a confidence level and a reason', href: '/officer' },
  { id: 'farmer', who: 'Farmers', name: 'Advice they can hear and ask about', href: '/farmer' },
]

// ---- District "behind every number" tiles (Trace.dc.html). Chip kinds: DATA (outlined ink), AI (filled blue), FORMULA (sand).
export type ChipKind = 'data' | 'ai' | 'formula'
export interface LineageChip { kind: ChipKind; label: string; source?: SourceId; model?: ModelId }
export type TileId = 'band' | 'harvest' | 'rain30' | 'next10' | 'stunting' | 'pulses' | 'rainshift'

export const TILE_LINEAGE: Record<TileId, LineageChip[]> = {
  band: [
    { kind: 'data', label: 'All 14 sources via BigQuery', model: 'bq' },
    { kind: 'formula', label: 'Exposure × sensitivity × ability to cope' }],
  harvest: [
    { kind: 'ai', label: 'Harvest model: LightGBM + past El Niño years', model: 'lgbm' },
    { kind: 'data', label: 'IMD rain', source: 'imd' }, { kind: 'data', label: 'Crop yields', source: 'crops' },
    { kind: 'data', label: 'El Niño outlook', source: 'enso' }],
  rain30: [{ kind: 'data', label: 'CHIRPS satellite rain via Earth Engine', source: 'chirps' }],
  next10: [{ kind: 'ai', label: 'ECMWF AI weather model (AIFS) and IFS, via Open-Meteo', model: 'weathernext' }],
  stunting: [
    { kind: 'data', label: 'Health survey (NFHS)', source: 'nfhs' },
    { kind: 'data', label: 'Poshan Tracker, monthly', source: 'poshan' }],
  pulses: [
    { kind: 'ai', label: 'Harvest model', model: 'lgbm' },
    { kind: 'data', label: 'Population (Census)', source: 'census' }, { kind: 'data', label: 'Crop yields', source: 'crops' },
    { kind: 'formula', label: 'Shortfall × pulses share' }],
  rainshift: [
    { kind: 'data', label: 'IMD rainfall 1990–2026', source: 'imd' },
    { kind: 'formula', label: 'Trend (Theil–Sen) + regional pooling' }],
}

/** Count of public datasets shown in the app and deck (keep in sync with SOURCE_GROUPS). */
export const DATASET_COUNT = ALL_SOURCES.length
export const AI_MODEL_COUNT = MODELS.filter((m) => m.id !== 'bq').length
