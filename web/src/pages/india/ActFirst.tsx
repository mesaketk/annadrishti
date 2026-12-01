import type { KeyboardEvent } from 'react'
import Link from '../../components/shell/Link'
import { useScenario } from '../../lib/useScenario'
import type { Band } from '../../types'
import type { IndiaRow } from './useIndiaActions'
import { signedPct } from './units'

export const districtHref = (lgd: number, season: string | null, phase: string) => `/district/${lgd}${season ? `?season=${encodeURIComponent(season)}&phase=${encodeURIComponent(phase)}` : ''}`

const BAR: Record<string, string> = { high: 'bg-ad-act', medium: 'bg-ad-watch', low: 'bg-ad-low shadow-[inset_0_0_0_1px_#C2CDB9]' }
export const ScoreBar = ({ score, band }: { score: number | null; band: Band | null }) => (
  <span className="flex items-center gap-2">
    <span aria-hidden className="h-2 flex-1 overflow-hidden rounded bg-ad-low/60">
      <span className={`block h-full ${BAR[band ?? ''] ?? 'bg-ad-nodata'}`} style={{ width: `${Math.max(0, Math.min(100, score ?? 0))}%` }} />
    </span>
    <span className="w-8 text-[13px] tabular-nums text-ad-muted">{score == null ? '–' : Math.round(score)}</span>
  </span>
)

function arrow(e: KeyboardEvent<HTMLTableElement>) {
  if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return
  const links = [...e.currentTarget.querySelectorAll<HTMLAnchorElement>('a[data-row]')]
  const i = links.indexOf(document.activeElement as HTMLAnchorElement)
  if (i < 0) return
  e.preventDefault()
  links[Math.max(0, Math.min(links.length - 1, i + (e.key === 'ArrowDown' ? 1 : -1)))]?.focus()
}

export default function ActFirst({ rows }: { rows: IndiaRow[] }) {
  const { season, phase } = useScenario()
  const top = rows.filter((r) => r.rank != null).slice(0, 8)
  return (
    <table className="mt-4 w-full border-t-2 border-ad-ink text-left" onKeyDown={arrow}>
      <caption className="sr-only">Highest-risk districts, ranked. Press Enter on a district to open it; arrow keys move between rows.</caption>
      <thead>
        <tr className="border-b border-ad-rule text-[13px] font-normal text-ad-muted">
          <th scope="col" className="w-9 py-2.5 pr-4 font-normal">#</th>
          <th scope="col" className="py-2.5 pr-4 font-normal">District</th>
          <th scope="col" className="w-24 py-2.5 pr-4 text-right font-normal">Harvest</th>
          <th scope="col" className="w-[132px] py-2.5 font-normal">Risk score</th>
        </tr>
      </thead>
      <tbody>
        {top.map((r) => (
          <tr key={r.lgd} className="relative min-h-[44px] border-b border-ad-rule transition-colors hover:bg-ad-band/60 active:bg-ad-band">
            <td className="py-3 pr-4 font-display text-[20px] text-ad-muted">{r.rank}</td>
            <td className="min-w-0 py-3 pr-4">
              <Link
                data-row href={districtHref(r.lgd, season, phase)}
                className="block font-semibold text-ad-ink no-underline after:absolute after:inset-0 after:content-[''] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-ad-model"
              >{r.district}</Link>
              <span className="block text-[14px] text-ad-muted">{r.state}</span>
            </td>
            <td className={`py-3 pr-4 text-right font-semibold tabular-nums ${r.shock != null && r.shock < 0 ? 'text-ad-act' : ''}`}>{signedPct(r.shock)}</td>
            <td className="py-3"><ScoreBar score={r.score} band={r.band} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
