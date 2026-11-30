import { useState } from 'react'
import type { LayerId, Scale } from '../lib/scales'
import { BAND_COLOR, HIT_COLOR } from '../lib/scales'
import { Icon } from './ui'
import type { HistoryLayerId } from '../lib/history'
import type { Band } from '../types'
import { fmtNum } from '../lib/format'
import { useStore } from '../lib/store'

const Swatch = ({ color, hatch, dotted }: { color?: string; hatch?: boolean; dotted?: boolean }) => (
  <i
    className={`inline-block h-4 w-4 shrink-0 rounded-m3-xs ${hatch ? 'hatch border border-outline-variant' : ''} ${dotted ? 'border-2 border-dotted border-on-surface bg-surface' : ''} ${color ? 'shadow-[inset_0_0_0_1px_rgb(0_0_0/0.18)]' : ''}`}
    style={color ? { background: color } : undefined}
  />
)
const Item = ({ children, ...p }: { children: string; color?: string; hatch?: boolean; dotted?: boolean }) => (
  <li className="flex items-center gap-2"><Swatch {...p} />{children}</li>
)

/** Plain-word legend for the active map layer (now or history). */
export default function Legend({ scale, layer, compact, window: win, inline, counts }: { scale: Scale; layer: LayerId | HistoryLayerId; compact?: boolean; window?: string; inline?: boolean; counts?: Partial<Record<Band, number>> }) {
  const mode = useStore((s) => s.mode)
  if (inline) return <InlineLegend scale={scale} layer={layer} win={win} counts={counts} />
  const [open, setOpen] = useState(!compact)
  const bands = layer === 'risk' || layer === 'h_tool'
  const hit = layer === 'h_hit'
  const lo = scale.stops[0][0], hi = scale.stops[scale.stops.length - 1][0]
  const grad = scale.stops.map(([v, c]) => `${c} ${(((v - lo) / (hi - lo)) * 100).toFixed(1)}%`).join(', ')
  const title = layer === 'h_rain' ? 'What happened: monsoon rain' : layer === 'h_yield' ? 'What happened: harvest' : layer === 'h_tool' ? 'What the tool would have said' : hit ? 'Did the warning match what happened?' : layer === 'risk' ? 'Risk this season' : scale.label
  return (
    <div className="absolute bottom-6 left-3 z-10 max-w-[calc(100%-1.5rem)] rounded-m3-md bg-surface-container-low p-3 shadow-elev-1 md-body-medium text-on-surface" style={{ width: bands || hit ? 'auto' : 280 }}>
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open} className="md-state md-focus-inset -m-1 flex w-[calc(100%+0.5rem)] items-center justify-between gap-3 rounded-m3-sm p-1 text-left md-title-small">
        {title}<Icon name="expand_more" size={20} className={`text-on-surface-variant transition-transform ${open ? '' : '-rotate-90'}`} />
      </button>
      {open && (
        <div className="mt-2">
          {bands && (
            <ul className="space-y-1.5">
              <Item color={BAND_COLOR.high}>Act now</Item>
              <Item color={BAND_COLOR.medium}>Watch</Item>
              <Item color={BAND_COLOR.low}>Low risk</Item>
              {layer === 'risk' && mode === 'now' && <Item dotted>Estimated from nearby data (dotted)</Item>}
              <Item hatch>No estimate</Item>
            </ul>
          )}
          {hit && (
            <ul className="space-y-1.5">
              <Item color={HIT_COLOR.hit}>Warned and harvest fell</Item>
              <Item color={HIT_COLOR.miss}>Harvest fell, not warned</Item>
              <Item color={HIT_COLOR.noloss}>No harvest loss</Item>
              <Item hatch>No estimate</Item>
            </ul>
          )}
          {!bands && !hit && (
            <>
              <div className="h-3 rounded-m3-xs" style={{ background: `linear-gradient(90deg, ${grad})` }} />
              <div className="mt-1.5 flex justify-between gap-2 md-body-small text-muted"><span>← {scale.lowLabel}</span><span>{scale.highLabel} →</span></div>
              {layer === 'season_rain' && <div className="mt-1 md-body-small text-muted">Expected vs normal{win ? ` for ${win}` : ' for the coming season'}</div>}
              <div className="mt-2 flex items-center gap-2 md-body-small text-muted"><Swatch hatch />No estimate</div>
            </>
          )}
        </div>
      )}
    </div>
  )
}

const N = ({ n }: { n?: number }) => (n == null ? null : <span className="tabular-nums text-ad-muted">{fmtNum(n)}</span>)

/** Legend strip under the map (India page): swatches carry a 1 px outline; counts come from the data. */
function InlineLegend({ scale, layer, win, counts }: { scale: Scale; layer: LayerId | HistoryLayerId; win?: string; counts?: Partial<Record<Band, number>> }) {
  const bands = layer === 'risk' || layer === 'h_tool'
  const hit = layer === 'h_hit'
  const lo = scale.stops[0][0], hi = scale.stops[scale.stops.length - 1][0]
  const grad = scale.stops.map(([v, c]) => `${c} ${(((v - lo) / (hi - lo)) * 100).toFixed(1)}%`).join(', ')
  return (
    <div className="flex flex-wrap items-center gap-x-6 gap-y-2 border-t border-ad-rule bg-ad-card px-4 py-3 text-[14px] text-ad-ink">
      {bands && (
        <>
          <span className="flex items-center gap-2"><Swatch color={BAND_COLOR.high} /><b className="font-semibold">Act now</b><N n={layer === 'risk' ? counts?.high : undefined} /></span>
          <span className="flex items-center gap-2"><Swatch color={BAND_COLOR.medium} /><b className="font-semibold">Watch</b><N n={layer === 'risk' ? counts?.medium : undefined} /></span>
          <span className="flex items-center gap-2"><Swatch color={BAND_COLOR.low} /><b className="font-semibold">Low</b><N n={layer === 'risk' ? counts?.low : undefined} /></span>
        </>
      )}
      {hit && (
        <>
          <span className="flex items-center gap-2"><Swatch color={HIT_COLOR.hit} />Warned and harvest fell</span>
          <span className="flex items-center gap-2"><Swatch color={HIT_COLOR.miss} />Harvest fell, not warned</span>
          <span className="flex items-center gap-2"><Swatch color={HIT_COLOR.noloss} />No harvest loss</span>
        </>
      )}
      {!bands && !hit && (
        <span className="flex min-w-[260px] flex-1 flex-col gap-1">
          <span className="font-semibold">{scale.label}{layer === 'season_rain' ? ` · expected vs normal${win ? ` for ${win}` : ''}` : ''}</span>
          <span className="h-3 rounded-m3-xs border border-ad-edge/40" style={{ background: `linear-gradient(90deg, ${grad})` }} aria-hidden />
          <span className="flex justify-between gap-2 text-[13px] text-ad-muted"><span>{scale.lowLabel}</span><span>{scale.highLabel}</span></span>
        </span>
      )}
      {layer === 'risk' && <span className="flex items-center gap-2 text-ad-muted"><Swatch dotted />Estimated from nearby data</span>}
      <span className="flex items-center gap-2 text-ad-muted"><Swatch hatch />No estimate{bands && layer === 'risk' ? <N n={counts?.no_data} /> : null}</span>
      <span className="ml-auto text-ad-muted">Click a district to open its brief</span>
    </div>
  )
}
