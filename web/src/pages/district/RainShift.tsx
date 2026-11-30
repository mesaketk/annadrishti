// "Rainfall has shifted here" (Addendum L). Renders nothing when the district has no climate.rain_shift block.
import { TILE_LINEAGE } from '../../lib/lineage'
import { rainShiftOf } from '../../lib/scales'
import { AD } from '../../lib/theme'
import { NB } from '../../components/drawer/copy'
import type { District } from '../../types'
import { Chip, lineageLabel } from './Tiles'

const nf = (v: number) => Math.round(v).toLocaleString('en-IN')
const sgn = (v: number) => `${v < 0 ? '−' : v > 0 ? '+' : ''}${Math.abs(Math.round(v))}${NB}%`
const CONS: Record<string, string> = { consistent: 'consistent', mixed: 'mixed', inconsistent: 'inconsistent' }

export default function RainShiftCard({ d, showLineage }: { d: District; showLineage: boolean }) {
  const r = rainShiftOf(d)
  if (!r || (r.trend == null && !r.plain)) return null
  const clear = r.significant && r.trend != null
  const color = !clear ? AD.ink : r.trend! < 0 ? '#B4560E' : AD.model // drier = orange, wetter = blue (not risk colours)
  const hasNormals = r.normalFixed != null && r.normalNow != null
  const hasEarlyLate = r.early != null && r.late != null
  return (
    <section aria-labelledby="shift-h" data-testid="rain-shift"
      className={`mt-5 rounded-xl border bg-ad-card px-6 py-[22px] transition-colors duration-200 motion-reduce:transition-none ${showLineage ? 'border-ad-ink' : 'border-ad-rule'}`}>
      <h2 id="shift-h" className="text-[15px] font-semibold uppercase tracking-[0.06em] text-ad-muted">Rainfall has shifted here</h2>
      <div className="mt-3 grid items-start gap-x-10 gap-y-5 lg:grid-cols-2">
        <div>
          <div className="font-display text-[clamp(34px,3.6vw,46px)] font-medium leading-none" style={{ color }}>
            {clear ? <>{sgn(r.trend!)} <span className="font-sans text-[20px] font-medium">per decade</span></> : 'No clear change'}
          </div>
          {r.plain && <p className="mt-3 max-w-[56ch] text-[17px] leading-snug text-ad-ink-2">{r.plain}</p>}
        </div>
        <div className="space-y-3 text-[17px] leading-snug text-ad-ink-2">
          {hasNormals && (Math.abs(r.normalNow! - r.normalFixed!) / Math.max(1, r.normalFixed!) >= 0.02 ? (
            <p data-testid="rain-normals">
              <span className="text-ad-muted">Normal then (2000–24 avg): </span><b className="font-semibold text-ad-ink">{nf(r.normalFixed!)}{NB}mm</b>
              <span aria-hidden className="mx-2">→</span><span className="sr-only"> to </span>
              <span className="text-ad-muted">Normal now: </span><b className="font-semibold text-ad-ink">{nf(r.normalNow!)}{NB}mm</b>
            </p>
          ) : (
            // The long-run trend (2000–2026) can be clear while the last 15 years alone are too noisy to move the
            // baseline; say so instead of showing "then → now" with the same number.
            <p data-testid="rain-normals">
              <span className="text-ad-muted">Normal used: </span><b className="font-semibold text-ad-ink">{nf(r.normalFixed!)}{NB}mm</b>
              {clear && <span className="block text-[15px] text-ad-muted">Recent years alone are too uneven to move it yet.</span>}
            </p>
          ))}
          {r.consistency && (
            <p data-testid="elnino-line">
              <span className="text-ad-muted">Past El Niño years here: </span><b className="font-semibold text-ad-ink">{CONS[r.consistency]}</b>
              {hasEarlyLate && <span className="block text-[15px] text-ad-muted">1991–2009: {sgn(r.early!)}, 2014–2023: {sgn(r.late!)}</span>}
            </p>
          )}
        </div>
      </div>
      <div className={`grid transition-[grid-template-rows,opacity] duration-300 ease-out motion-reduce:transition-none ${showLineage ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0'}`} aria-hidden={!showLineage}>
        <div className="overflow-hidden">
          <div className="mt-4 flex flex-wrap gap-1.5 border-t border-dashed border-ad-edge pt-3">
            {TILE_LINEAGE.rainshift.map((c, i) => <Chip key={i} kind={c.kind}>{lineageLabel(c)}</Chip>)}
          </div>
        </div>
      </div>
    </section>
  )
}
