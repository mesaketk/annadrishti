// "Tested, with limits": only values present in kpis.models are shown; a missing number hides its row.
import type { Kpis } from '../../types'

type Rec = Record<string, unknown>
const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
const str = (v: unknown): string | null => (typeof v === 'string' && v.trim() ? v.trim() : null)
const f1 = (v: number) => v.toFixed(1)

function skill(block: unknown): { mae: number; zero: number; rho: number | null; n: number | null } | null {
  const t = (block as Rec | undefined)?.skill_table
  if (!Array.isArray(t)) return null
  const lg = t.find((r: Rec) => r?.model === 'lgbm') as Rec | undefined
  const z = t.find((r: Rec) => r?.model === 'zero') as Rec | undefined
  const mae = num(lg?.mae), zero = num(z?.mae)
  if (mae == null || zero == null) return null
  return { mae, zero, rho: num(lg?.rho), n: num(lg?.n) }
}

export default function TestedLimits({ kpis, onMethods }: { kpis: Kpis | null; onMethods?: () => void }) {
  const m = (kpis as unknown as { models?: Rec } | null)?.models
  type Sk = NonNullable<ReturnType<typeof skill>>
  const rows: [string, Sk][] = []
  const k = skill(m); if (k) rows.push(['Monsoon (kharif)', k])
  const r = skill(m?.rabi); if (r) rows.push(['Winter (rabi)', r])
  const tfm = m?.timesfm as Rec | undefined
  const plainNote = str(m?.skill_note)?.split(/(?<=[.)])\s+(?=[A-Z])/).filter((x) => !/rho|Spearman|tercile/i.test(x)).join(' ') || null
  const limits = [plainNote, str(tfm?.caveat)].filter((x): x is string => !!x)
  if (!rows.length && !limits.length) return null
  return (
    <section aria-labelledby="how-tested" className="flex flex-col gap-4 rounded-2xl border border-ad-rule bg-ad-card p-5 sm:p-6" data-testid="tested-limits">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <h2 id="how-tested" className="m-0 font-display text-[clamp(26px,3vw,36px)] font-medium">Tested, with limits</h2>
        {onMethods && <button type="button" onClick={onMethods} className="min-h-[44px] text-[16px] font-semibold text-ad-ink underline underline-offset-2 hover:text-ad-act focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ad-model">How we tested this</button>}
      </div>
      {rows.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2">
          {rows.map(([name, s]) => (
            <div key={name} className="rounded-xl bg-ad-paper p-4">
              <div className="text-[13px] font-semibold uppercase tracking-[0.08em] text-ad-muted">Harvest model · {name}</div>
              <p className="m-0 mt-2 text-[18px] leading-snug">Tested on years it had not seen, it missed the actual harvest change by <b>{f1(s.mae)}</b> points on average. Guessing “no change” misses by <b>{f1(s.zero)}</b>.</p>
              {s.rho != null && <p className="m-0 mt-1 text-[15px] text-ad-muted">Rank agreement with what happened: {s.rho.toFixed(2)}{s.n != null ? ` · ${s.n.toLocaleString('en-IN')} district-years` : ''}</p>}
            </div>
          ))}
        </div>
      )}
      {limits.length > 0 && (
        <div>
          <h3 className="m-0 text-[16px] font-semibold">Limits</h3>
          <ul className="m-0 mt-2 list-disc space-y-1.5 pl-5 text-[16px] leading-snug text-ad-ink-2">
            {limits.map((x) => <li key={x}>{x}</li>)}
          </ul>
        </div>
      )}
    </section>
  )
}
