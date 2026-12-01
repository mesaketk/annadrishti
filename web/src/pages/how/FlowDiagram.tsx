// Interactive data -> AI -> people diagram for /how. Graph facts come from lib/lineage (numbers via FactCtx only).
// Tap/click or Enter on any node: its path lights up and dots flow along it. An auto-tour runs until the first touch.
import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from 'react'
import Link from '../../components/shell/Link'
import { MODEL_BY_ID, OUTPUTS, SOURCE_GROUPS, type FactCtx, type ModelId, type OutputId, type SourceId } from '../../lib/lineage'
import { AD } from '../../lib/theme'
import { GlyphAt, Glyph, type GlyphId } from './glyphs'

// ------------------------------------------------------------------ graph
type NodeId = SourceId | 'ee' | 'hub' | Exclude<ModelId, 'bq'> | OutputId
type Kind = 'src' | 'ee' | 'hub' | 'model' | 'out'
interface GNode { id: NodeId; kind: Kind; label: string; short: string; glyph: GlyphId; x: number; y: number; rx: number; ry: number }
interface GEdge { id: string; a: NodeId; b: NodeId }

const MODELS: Exclude<ModelId, 'bq'>[] = ['weathernext', 'lgbm', 'timesfm', 'gemini', 'tts']
const EE_SRC: SourceId[] = ['chirps', 'modis', 'era5']
const SRC_GLYPH: Record<SourceId, GlyphId> = {
  imd: 'rain', chirps: 'satellite', modis: 'leaf', era5: 'drop', enso: 'wave', crops: 'wheat', icrisat: 'rupee', cgwb: 'well',
  pds: 'bag', fci: 'store', nfhs: 'heart', poshan: 'child', census: 'people', dst: 'thermo',
}
const MODEL_GLYPH: Record<Exclude<ModelId, 'bq'>, GlyphId> = { weathernext: 'sunCloud', lgbm: 'tree', timesfm: 'trend', gemini: 'spark', tts: 'speaker' }
const MODEL_SHORT: Record<Exclude<ModelId, 'bq'>, string> = { weathernext: 'Weather', lgbm: 'Harvest', timesfm: 'TimesFM', gemini: 'Gemini', tts: 'Voice' }
const OUT_GLYPH: Record<OutputId, GlyphId> = { map: 'map', brief: 'brief', farmer: 'farmer' }
const OUT_SHORT: Record<OutputId, string> = { map: 'Planners', brief: 'Officers', farmer: 'Farmers' }

const EDGES: GEdge[] = (() => {
  const e: GEdge[] = []
  const add = (a: NodeId, b: NodeId) => e.push({ id: `${a}>${b}`, a, b })
  for (const g of SOURCE_GROUPS) for (const s of g.items) add(s.id, EE_SRC.includes(s.id) ? 'ee' : 'hub')
  add('ee', 'hub'); add('ee', 'weathernext')
  for (const m of ['lgbm', 'timesfm', 'gemini'] as const) add('hub', m)
  add('gemini', 'tts')
  for (const m of MODELS) for (const o of MODEL_BY_ID[m].outs) add(m, o)
  return e
})()

function activeEdges(f: NodeId | null): Set<string> {
  const E = new Set<string>()
  if (f == null) return E
  const srcUp = (s: SourceId) => { if (EE_SRC.includes(s)) { E.add(`${s}>ee`); E.add('ee>hub') } else E.add(`${s}>hub`) }
  const down = (m: Exclude<ModelId, 'bq'>) => {
    for (const o of MODEL_BY_ID[m].outs) E.add(`${m}>${o}`)
    if (m === 'gemini') { E.add('gemini>tts'); down('tts') }
  }
  const up = (m: Exclude<ModelId, 'bq'>) => {
    if (m === 'tts') { E.add('gemini>tts'); up('gemini'); return }
    if (m === 'weathernext') { E.add('ee>weathernext'); return }
    E.add(`hub>${m}`); MODEL_BY_ID[m].ins.forEach(srcUp)
  }
  if (f === 'hub') { EDGES.forEach((x) => E.add(x.id)); return E }
  if (f === 'ee') { EE_SRC.forEach(srcUp); E.add('ee>weathernext'); down('weathernext'); return E }
  if ((MODELS as string[]).includes(f)) { const m = f as Exclude<ModelId, 'bq'>; up(m); down(m); return E }
  if (f === 'map' || f === 'brief' || f === 'farmer') {
    for (const m of MODELS) if (MODEL_BY_ID[m].outs.includes(f)) { E.add(`${m}>${f}`); up(m) }
    return E
  }
  const s = f as SourceId
  srcUp(s)
  for (const m of MODELS) if (MODEL_BY_ID[m].ins.includes(s)) { E.add(`hub>${m}`); down(m) }
  return E
}

// ------------------------------------------------------------------ layouts
interface Layout { w: number; h: number; nodes: Record<NodeId, GNode>; wide: boolean }

function layout(wide: boolean): Layout {
  const nodes = {} as Record<NodeId, GNode>
  const put = (n: Omit<GNode, 'rx' | 'ry'> & Partial<Pick<GNode, 'rx' | 'ry'>>) => { nodes[n.id] = { rx: 16, ry: 16, ...n } }
  if (wide) {
    let y = 34
    for (const g of SOURCE_GROUPS) {
      y += 22
      for (const s of g.items) { put({ id: s.id, kind: 'src', label: s.label, short: s.label, glyph: SRC_GLYPH[s.id], x: 262, y }); y += 36 }
      y += 14
    }
    const eeY = (nodes.chirps.y + nodes.era5.y) / 2
    put({ id: 'ee', kind: 'ee', label: 'Google Earth Engine', short: 'Earth Engine', glyph: 'globe', x: 386, y: eeY, rx: 22, ry: 22 })
    put({ id: 'hub', kind: 'hub', label: 'BigQuery', short: 'BigQuery', glyph: 'db', x: 500, y: 330, rx: 42, ry: 42 })
    const my = [96, 214, 330, 446, 556]
    MODELS.forEach((m, i) => put({ id: m, kind: 'model', label: MODEL_BY_ID[m].name, short: MODEL_SHORT[m], glyph: MODEL_GLYPH[m], x: 742, y: my[i], rx: 104, ry: 30 }))
    const oy = [170, 330, 490]
    OUTPUTS.forEach((o, i) => put({ id: o.id, kind: 'out', label: o.who, short: OUT_SHORT[o.id], glyph: OUT_GLYPH[o.id], x: 1050, y: oy[i], rx: 34, ry: 34 }))
    return { w: 1160, h: y + 4, nodes, wide }
  }
  // phone: top-to-bottom tree
  let y = 30
  for (const g of SOURCE_GROUPS) {
    y += 22
    g.items.forEach((s, i) => put({ id: s.id, kind: 'src', label: s.label, short: s.label, glyph: SRC_GLYPH[s.id], x: 39 + i * 78, y: y + 20, rx: 19, ry: 19 }))
    y += 66
  }
  put({ id: 'ee', kind: 'ee', label: 'Google Earth Engine', short: 'Earth Engine', glyph: 'globe', x: 60, y: y + 60, rx: 22, ry: 22 })
  put({ id: 'hub', kind: 'hub', label: 'BigQuery', short: 'BigQuery', glyph: 'db', x: 214, y: y + 60, rx: 36, ry: 36 })
  const my = y + 180
  MODELS.forEach((m, i) => put({ id: m, kind: 'model', label: MODEL_BY_ID[m].name, short: MODEL_SHORT[m], glyph: MODEL_GLYPH[m], x: 39 + i * 78, y: my, rx: 25, ry: 25 }))
  const oy = my + 150
  OUTPUTS.forEach((o, i) => put({ id: o.id, kind: 'out', label: o.who, short: OUT_SHORT[o.id], glyph: OUT_GLYPH[o.id], x: 70 + i * 125, y: oy, rx: 30, ry: 30 }))
  return { w: 390, h: oy + 62, nodes, wide }
}

function edgePath(a: GNode, b: GNode): string {
  const dx = b.x - a.x, dy = b.y - a.y
  if (Math.abs(dx) >= Math.abs(dy)) {
    const sx = a.x + Math.sign(dx) * a.rx, ex = b.x - Math.sign(dx) * b.rx, h = (ex - sx) / 2
    return `M${sx},${a.y} C${sx + h},${a.y} ${ex - h},${b.y} ${ex},${b.y}`
  }
  const sy = a.y + Math.sign(dy) * a.ry, ey = b.y - Math.sign(dy) * b.ry, v = (ey - sy) / 2
  return `M${a.x},${sy} C${a.x},${sy + v} ${b.x},${ey - v} ${b.x},${ey}`
}

function useWidth<T extends HTMLElement>(): [React.RefObject<T>, number] {
  const ref = useRef<T>(null)
  const [w, setW] = useState(0)
  useEffect(() => {
    const el = ref.current; if (!el) return
    const ro = new ResizeObserver(([e]) => setW(e.contentRect.width))
    ro.observe(el); setW(el.getBoundingClientRect().width)
    return () => ro.disconnect()
  }, [])
  return [ref, w]
}

function useReducedMotion(): boolean {
  const [r, setR] = useState(() => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches)
  useEffect(() => {
    if (typeof matchMedia !== 'function') return
    const m = matchMedia('(prefers-reduced-motion: reduce)'); const f = () => setR(m.matches)
    m.addEventListener?.('change', f); return () => m.removeEventListener?.('change', f)
  }, [])
  return r
}

// ------------------------------------------------------------------ info for the selected node
export interface NodeInfo { title: string; tag: 'DATA' | 'GOOGLE CLOUD' | 'AI' | 'PEOPLE'; line: string | null; value?: string | null; href?: string }

const SRC_LINE: Record<SourceId, string> = {
  imd: 'Daily rainfall for every district, decades back. The base of every rain number.',
  chirps: 'Rain seen from space, so recent weeks are never a blank.',
  modis: 'How green the crops look from orbit: an early sign of stress.',
  era5: 'How wet the soil is right now.',
  enso: 'The odds of El Niño or La Niña this season.',
  crops: 'What each district harvested, year after year.',
  icrisat: 'Farm-gate prices, to spot price shocks.',
  cgwb: 'Groundwater levels: can farmers irrigate through a dry spell?',
  pds: 'How much ration grain people already draw.',
  fci: 'Grain in government stores, ready to move.',
  nfhs: 'Child and mother health: who is already vulnerable.',
  poshan: 'Child growth measured every month at anganwadis.',
  census: 'How many people live in each district.',
  dst: 'Which districts cope worst with climate shocks.',
}

export function nodeInfo(id: NodeId, ctx: FactCtx, srcValue: (s: SourceId) => string | null): NodeInfo {
  if (id === 'hub') return { title: 'BigQuery', tag: 'GOOGLE CLOUD', line: MODEL_BY_ID.bq.fact(ctx) }
  if (id === 'ee') return { title: 'Google Earth Engine', tag: 'GOOGLE CLOUD', line: 'Pulls satellite rain, crop greenness, soil moisture and the WeatherNext forecast for every district.' }
  if ((MODELS as string[]).includes(id)) {
    const m = MODEL_BY_ID[id as ModelId]
    return { title: m.name, tag: 'AI', line: m.fact(ctx) ?? m.what, value: m.note ?? null }
  }
  const o = OUTPUTS.find((x) => x.id === id)
  if (o) return { title: o.who, tag: 'PEOPLE', line: o.name, href: o.href }
  const s = id as SourceId
  const label = SOURCE_GROUPS.flatMap((g) => g.items).find((x) => x.id === s)?.label ?? s
  return { title: label, tag: 'DATA', line: SRC_LINE[s], value: srcValue(s) }
}

const TOUR: NodeId[] = ['imd', 'ee', 'hub', 'lgbm', 'gemini', 'tts', 'farmer', 'map']

// ------------------------------------------------------------------ component
export default function FlowDiagram({ ctx, srcValue }: { ctx: FactCtx; srcValue: (s: SourceId) => string | null }) {
  const [boxRef, width] = useWidth<HTMLDivElement>()
  const wide = width >= 820
  const L = useMemo(() => layout(wide), [wide])
  const reduced = useReducedMotion()
  const [focus, setFocus] = useState<NodeId>('lgbm')
  const [touring, setTouring] = useState(!reduced)
  const tourIdx = useRef(0)

  useEffect(() => { if (reduced) setTouring(false) }, [reduced])
  useEffect(() => {
    if (!touring) return
    const id = setInterval(() => { tourIdx.current = (tourIdx.current + 1) % TOUR.length; setFocus(TOUR[tourIdx.current]) }, 3200)
    return () => clearInterval(id)
  }, [touring])

  const act = useMemo(() => activeEdges(focus), [focus])
  const activeNodes = useMemo(() => {
    const s = new Set<NodeId>([focus])
    for (const e of EDGES) if (act.has(e.id)) { s.add(e.a); s.add(e.b) }
    return s
  }, [act, focus])
  const info = nodeInfo(focus, ctx, srcValue)

  const choose = (id: NodeId) => { setTouring(false); setFocus(id) }
  const onKey = (e: KeyboardEvent, id: NodeId) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(id) } }

  const order: NodeId[] = useMemo(() => Object.keys(L.nodes) as NodeId[], [L])
  const nodes = order.map((id) => L.nodes[id])

  return (
    <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_320px] xl:items-start">
      <div ref={boxRef} className="relative min-w-0 rounded-2xl border border-ad-rule bg-ad-card p-3 sm:p-5">
        <div className="mb-2 flex items-center justify-between gap-3">
          <span className="text-[13px] font-semibold uppercase tracking-[0.08em] text-ad-muted">Tap anything</span>
          {!reduced && (
            <button type="button" onClick={() => setTouring((t) => !t)} aria-pressed={touring}
              className="inline-flex min-h-[40px] items-center gap-2 rounded-full border border-ad-edge bg-ad-paper px-3.5 text-sm font-semibold text-ad-ink hover:border-ad-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-ad-model">
              <Glyph id={touring ? 'pause' : 'play'} size={16} />{touring ? 'Pause tour' : 'Play tour'}
            </button>
          )}
        </div>
        {width > 0 && (
          <svg viewBox={`0 0 ${L.w} ${L.h}`} className="block h-auto w-full" role="group" aria-label="How data flows from public sources through Google AI to people">
            {/* group headers */}
            {(() => {
              const heads: JSX.Element[] = []
              for (const g of SOURCE_GROUPS) {
                const first = L.nodes[g.items[0].id]
                heads.push(<text key={g.name} x={L.wide ? first.x - 26 : 8} y={first.y - (L.wide ? 26 : 30)} textAnchor={L.wide ? 'end' : 'start'}
                  className="fill-ad-muted text-[11px] font-semibold uppercase tracking-[0.08em]">{g.name}</text>)
              }
              return heads
            })()}
            {L.wide && (
              <>
                <text x={L.nodes.hub.x} y={22} textAnchor="middle" className="fill-ad-muted text-[11px] font-semibold uppercase tracking-[0.08em]">Joined</text>
                <text x={L.nodes.weathernext.x} y={22} textAnchor="middle" className="fill-ad-muted text-[11px] font-semibold uppercase tracking-[0.08em]">Read by AI</text>
                <text x={L.nodes.map.x} y={22} textAnchor="middle" className="fill-ad-muted text-[11px] font-semibold uppercase tracking-[0.08em]">People</text>
              </>
            )}

            {/* edges: faint base, then active on top with flowing dots */}
            {EDGES.map((e) => {
              const on = act.has(e.id)
              return <path key={e.id} d={edgePath(L.nodes[e.a], L.nodes[e.b])} fill="none" stroke={on ? AD.model : AD.rule}
                strokeWidth={on ? 2.2 : 1.2} opacity={on ? 0.9 : 0.55} style={{ transition: 'stroke 250ms, opacity 250ms' }} />
            })}
            {!reduced && EDGES.filter((e) => act.has(e.id)).map((e, i) => {
              const d = edgePath(L.nodes[e.a], L.nodes[e.b])
              return [0, 1].map((k) => (
                // hidden until its motion starts, or it would sit at the SVG origin during the start delay
                <circle key={`${focus}-${e.id}-${k}`} r={L.wide ? 3.6 : 3} fill={AD.model} opacity={0}>
                  <set attributeName="opacity" to="1" begin={`${(k * 1.1 + (i % 5) * 0.13).toFixed(2)}s`} />
                  <animateMotion dur="2.2s" repeatCount="indefinite" begin={`${(k * 1.1 + (i % 5) * 0.13).toFixed(2)}s`} path={d} />
                </circle>
              ))
            })}

            {/* nodes */}
            {nodes.map((n) => {
              const on = activeNodes.has(n.id)
              const sel = n.id === focus
              const ai = n.kind === 'model'
              const google = n.kind === 'hub' || n.kind === 'ee'
              const fill = sel ? (ai || google ? AD.model : AD.ink) : AD.card
              const stroke = sel ? fill : on ? (ai ? AD.model : AD.ink) : AD.rule
              const ink = sel ? '#fff' : on ? (ai ? AD.model : AD.ink) : AD.edge
              const label = n.kind === 'src' ? n.label : n.short
              return (
                <g key={n.id} role="button" tabIndex={0} aria-pressed={sel} aria-label={`${n.kind === 'model' ? n.label : label}`}
                  onClick={() => choose(n.id)} onKeyDown={(e) => onKey(e, n.id)}
                  className="cursor-pointer outline-none [&:focus-visible>.ring]:opacity-100"
                  style={{ opacity: on ? 1 : 0.42, transition: 'opacity 250ms' }}>
                  {n.kind === 'model' && L.wide ? (
                    <>
                      <rect className="ring opacity-0" x={n.x - n.rx - 4} y={n.y - n.ry - 4} width={n.rx * 2 + 8} height={n.ry * 2 + 8} rx={14} fill="none" stroke={AD.model} strokeWidth={2} />
                      <rect x={n.x - n.rx} y={n.y - n.ry} width={n.rx * 2} height={n.ry * 2} rx={11} fill={fill} stroke={stroke} strokeWidth={1.5} style={{ transition: 'fill 250ms' }} />
                      <g style={{ color: ink }}><GlyphAt id={n.glyph} x={n.x - n.rx + 26} y={n.y} size={24} /></g>
                      <text x={n.x - n.rx + 50} y={n.y - 3} className="text-[15px] font-semibold" fill={sel ? '#fff' : AD.ink}>{n.label}</text>
                      <text x={n.x - n.rx + 50} y={n.y + 14} className="text-[11px]" fill={sel ? '#fff' : AD.muted}>{MODEL_BY_ID[n.id as ModelId].maker}</text>
                    </>
                  ) : (
                    <>
                      <circle className="ring opacity-0" cx={n.x} cy={n.y} r={n.rx + 5} fill="none" stroke={AD.model} strokeWidth={2} />
                      {/* bigger invisible hit target for small icons */}
                      <circle cx={n.x} cy={n.y} r={Math.max(n.rx, 22)} fill="transparent" />
                      <circle cx={n.x} cy={n.y} r={n.rx} fill={fill} stroke={stroke} strokeWidth={n.kind === 'hub' ? 2 : 1.5} strokeDasharray={n.kind === 'hub' && !sel ? '5 4' : undefined} style={{ transition: 'fill 250ms' }} />
                      <g style={{ color: ink }}><GlyphAt id={n.glyph} x={n.x} y={n.y} size={n.kind === 'hub' ? 34 : n.kind === 'out' ? 30 : n.rx * 1.15} /></g>
                      {n.kind === 'src' && L.wide && (
                        <text x={n.x - n.rx - 10} y={n.y + 4.5} textAnchor="end" className="text-[13px]" fill={sel ? AD.ink : AD.ink2} fontWeight={sel ? 700 : 400}>{label}</text>
                      )}
                      {n.kind !== 'src' && (
                        <text x={n.x} y={n.y + n.ry + 17} textAnchor="middle" className={L.wide ? 'text-[13px] font-semibold' : 'text-[11px] font-semibold'} fill={AD.ink}>{label}</text>
                      )}
                    </>
                  )}
                </g>
              )
            })}
          </svg>
        )}
      </div>

      {/* what the selected node is, in one line */}
      <aside aria-live="polite" className="flex min-h-[180px] flex-col gap-3 rounded-2xl bg-ad-ink p-5 text-ad-card xl:sticky xl:top-4">
        <span className={`self-start rounded-md px-2 py-0.5 text-[11px] font-bold tracking-[0.08em] ${info.tag === 'AI' || info.tag === 'GOOGLE CLOUD' ? 'bg-ad-model text-white' : 'bg-ad-card text-ad-ink'}`}>{info.tag}</span>
        <div className="font-display text-[26px] font-medium leading-tight">{info.title}</div>
        {info.value && <div className="text-[19px] font-semibold text-ad-highlight">{info.value}</div>}
        {info.line && <p className="m-0 text-[16px] leading-snug text-ad-card/85">{info.line}</p>}
        {info.href && (
          <Link href={info.href} className="mt-auto inline-flex min-h-[44px] items-center self-start rounded-full bg-ad-card px-4 font-semibold text-ad-ink no-underline">Open →</Link>
        )}
      </aside>
    </div>
  )
}
