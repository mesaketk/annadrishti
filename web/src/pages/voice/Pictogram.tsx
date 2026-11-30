import type { PictureId } from '../../lib/voice'

/** Simple line pictograms, drawn in currentColor. No emoji. */
export default function Pictogram({ id, size = 44 }: { id: PictureId; size?: number }) {
  const p = { width: size, height: size, viewBox: '0 0 48 48', fill: 'none', stroke: 'currentColor', strokeWidth: 2.4, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const, 'aria-hidden': true }
  switch (id) {
    case 'sow_on_time':
      return <svg {...p}><path d="M24 44V20" /><path d="M24 22c0-6 4-10 10-10 0 6-4 10-10 10z" /><path d="M24 28c0-6-4-10-10-10 0 6 4 10 10 10z" /><path d="M24 34c0-5 4-8 9-8 0 5-4 8-9 8z" /><circle cx="38" cy="38" r="6" /><path d="M38 35v3l2 1.5" /></svg>
    case 'save_water':
      return <svg {...p}><path d="M22 6c6 8 11 13 11 20a11 11 0 0 1-22 0c0-7 5-12 11-20z" /><path d="M17 28a5 5 0 0 0 5 5" /><path d="M40 14v14M35 24l5 5 5-5" /></svg>
    case 'insurance':
      return <svg {...p}><path d="M24 5l15 5v12c0 10-6 17-15 21C15 39 9 32 9 22V10l15-5z" /><path d="M17 24l5 5 9-10" /></svg>
    case 'dry_spell':
      return <svg {...p}><circle cx="24" cy="15" r="6" /><path d="M24 3v3M12 15H9M39 15h-3M15.5 6.5l2 2M32.5 6.5l-2 2" /><path d="M5 43h38" /><path d="M8 43l4-6 3 3 4-7 3 5 4-4 3 5 4-3 3 7" /></svg>
    case 'heat':
      return <svg {...p}><path d="M20 28V8a4 4 0 0 1 8 0v20a8 8 0 1 1-8 0z" /><path d="M24 14v18" /><path d="M35 12h6M35 20h6M35 28h6" /></svg>
  }
}
