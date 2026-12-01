// Line icons for the How page (24×24, stroke = currentColor). Drawn here so they work inside SVG diagrams.
import type { SVGProps } from 'react'

export const GLYPH = {
  rain: 'M7 15a4 4 0 1 1 1.2-7.8A5 5 0 0 1 17.6 8.4 3.5 3.5 0 0 1 17 15H7z M9 18.5v2 M13 18.5v2 M17 18.5v2',
  satellite: 'M9.5 9.5l5 5 M6 6l3 3-3 3-3-3z M15 15l3 3-3 3-3-3z M11 13l2-2 M16 4.5a3.5 3.5 0 0 1 3.5 3.5 M16 1.5A6.5 6.5 0 0 1 22.5 8',
  leaf: 'M5 19c0-8.3 5.7-14 14-14 0 8.3-5.7 14-14 14z M5 19l8-8',
  drop: 'M12 3c4 5 6 8 6 11a6 6 0 0 1-12 0c0-3 2-6 6-11z M9 15a3 3 0 0 0 3 3',
  wave: 'M2 13c2.5-3 5-3 7.5 0s5 3 7.5 0 3.5-2 5-1 M2 18c2.5-3 5-3 7.5 0s5 3 7.5 0 3.5-2 5-1 M17 3.5a2.5 2.5 0 1 0 .01 0',
  wheat: 'M12 21V9 M12 9C10 8 9 6 9 3.5c2 1 3 3 3 5.5zm0 0c2-1 3-3 3-5.5-2 1-3 3-3 5.5z M12 15c-2.2-.8-4-2.5-4-5 2.2.8 4 2.5 4 5zm0 0c2.2-.8 4-2.5 4-5-2.2.8-4 2.5-4 5z',
  rupee: 'M7 4h10 M7 8.5h10 M8 4c6.5 0 6.5 9 0 9h-1l8 8',
  well: 'M4 9h16 M6 9v11h12V9 M12 3v6 M9 3h6 M9 15c1-.8 2-.8 3 0s2 .8 3 0',
  bag: 'M6 8h12l-1.2 12H7.2z M9 8V6.5a3 3 0 0 1 6 0V8 M10 13h4',
  store: 'M3 10l9-6 9 6v10H3z M8 20v-6h8v6 M8 17h8',
  heart: 'M12 20s-7.5-4.6-7.5-10.2A4.2 4.2 0 0 1 12 7.3a4.2 4.2 0 0 1 7.5 2.5C19.5 15.4 12 20 12 20z M8 12h2.5l1-2 1.5 4 1-2H16',
  child: 'M12 7.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z M7 11h10 M12 10v6 M12 16l-3 5 M12 16l3 5',
  people: 'M9 8.5a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M3 20c0-4 2.7-7 6-7s6 3 6 7 M16.5 9.5a2.5 2.5 0 1 0 0-5 M17.5 13c2.2.5 3.5 3 3.5 6',
  thermo: 'M14 14.3V5a2 2 0 0 0-4 0v9.3a4 4 0 1 0 4 0z M12 9v7',
  db: 'M12 4c4.4 0 7 1.2 7 2.7S16.4 9.5 12 9.5 5 8.2 5 6.7 7.6 4 12 4z M5 6.7v10.6C5 18.8 7.6 20 12 20s7-1.2 7-2.7V6.7 M5 12c0 1.5 2.6 2.7 7 2.7s7-1.2 7-2.7',
  globe: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M3 12h18 M12 3c3 3.2 3 14.8 0 18 M12 3c-3 3.2-3 14.8 0 18',
  spark: 'M12 2.5c.9 5.2 4 8.3 9.5 9.5-5.5 1.2-8.6 4.3-9.5 9.5-.9-5.2-4-8.3-9.5-9.5 5.5-1.2 8.6-4.3 9.5-9.5z',
  trend: 'M3 20h18 M4 16l4.5-5 4 3 6.5-8 M15 6h4v4',
  tree: 'M12 3.5v4 M12 7.5L6.5 13 M12 7.5l5.5 5.5 M6.5 13v4.5 M17.5 13v4.5 M12 2.5a1 1 0 1 0 .01 0 M6.5 19a1.5 1.5 0 1 0 .01 0 M17.5 19a1.5 1.5 0 1 0 .01 0',
  sunCloud: 'M8 6.5a3 3 0 0 1 5.6-1.2 M5.5 3l.8 1.3 M3 7.5l1.4.3 M7.5 18a4 4 0 1 1 1-7.9 5 5 0 0 1 9.4 1.3A3.3 3.3 0 0 1 17.5 18z',
  speaker: 'M4 9h4l5-4v14l-5-4H4z M16 9a4 4 0 0 1 0 6 M18.5 6.5a7.5 7.5 0 0 1 0 11',
  map: 'M3 6.5l6-3 6 3 6-3v14l-6 3-6-3-6 3z M9 3.5v14 M15 6.5v14',
  brief: 'M6 3h9l4 4v14H6z M14 3v5h5 M9 13h7 M9 17h5',
  farmer: 'M12 10a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M5.5 5h13 M8 5l1-2.5h6L16 5 M5 21c0-5 3-8 7-8s7 3 7 8',
  play: 'M8 5v14l11-7z',
  pause: 'M8 5v14 M16 5v14',
} as const
export type GlyphId = keyof typeof GLYPH

/** Icon as an SVG <path> group positioned at (x, y) centre — for use inside a parent <svg>. */
export function GlyphAt({ id, x, y, size = 24, ...rest }: { id: GlyphId; x: number; y: number; size?: number } & SVGProps<SVGGElement>) {
  const s = size / 24
  return (
    <g transform={`translate(${x - size / 2} ${y - size / 2}) scale(${s})`} fill="none" stroke="currentColor" strokeWidth={1.8 / Math.max(s, 0.6)}
      strokeLinecap="round" strokeLinejoin="round" aria-hidden {...rest}>
      <path d={GLYPH[id]} />
    </g>
  )
}

/** Standalone icon. */
export function Glyph({ id, size = 24, className = '' }: { id: GlyphId; size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden className={className}>
      <path d={GLYPH[id]} />
    </svg>
  )
}
