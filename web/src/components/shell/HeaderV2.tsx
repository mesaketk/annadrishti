import { useEffect, useRef, useState } from 'react'
import { useStore } from '../../lib/store'
import { usePage, type Page } from '../../lib/route'
import { LANGS } from '../../lib/plain'
import type { Lang } from '../../types'
import Link from './Link'
import { useScenarioQuery } from './useScenarioUrl'

const NAV: { id: 'how' | 'planner' | 'officer' | 'farmer'; label: string }[] = [
  { id: 'how', label: 'How it works' }, { id: 'planner', label: 'India' },
  { id: 'officer', label: 'My district' }, { id: 'farmer', label: 'For farmers' },
]
const activeNav = (p: Page) => (p === 'ask' ? 'farmer' : p)

/**
 * v2 header (Main.dc.html): wordmark, four nav links, Data & methods, language.
 * Below 640 px the links collapse into a single "Menu" button so phone screens (farmer voice) keep their space.
 * The voice screen has its own language switch, so the header one is hidden there.
 */
export default function HeaderV2({ onMethods }: { onMethods: () => void }) {
  const { page } = usePage()
  const { language, setLanguage, mock, myLgd } = useStore()
  const q = useScenarioQuery()
  const here = activeNav(page)
  const [open, setOpen] = useState(false)
  const menuRef = useRef<HTMLDivElement>(null)
  const btnRef = useRef<HTMLButtonElement>(null)
  const showLang = page !== 'ask'
  const href = (id: (typeof NAV)[number]['id']) =>
    id === 'how' ? '/how' : id === 'planner' ? `/planner${q}` : id === 'officer' ? `${myLgd != null ? `/district/${myLgd}` : '/officer'}${q}` : '/farmer'

  // close the phone menu on navigation, Escape or a click outside
  useEffect(() => { setOpen(false) }, [page])
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') { setOpen(false); btnRef.current?.focus() } }
    const onDown = (e: PointerEvent) => {
      const t = e.target as Node
      if (!menuRef.current?.contains(t) && !btnRef.current?.contains(t)) setOpen(false)
    }
    window.addEventListener('keydown', onKey)
    window.addEventListener('pointerdown', onDown)
    return () => { window.removeEventListener('keydown', onKey); window.removeEventListener('pointerdown', onDown) }
  }, [open])

  const langSelect = (
    <label className="relative inline-flex min-h-[44px] items-center text-ad-muted has-[:focus-visible]:outline has-[:focus-visible]:outline-[3px] has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-ad-model">
      <span className="sr-only">Language</span>
      <select value={language} onChange={(e) => setLanguage(e.target.value as Lang)} className="min-h-[44px] cursor-pointer appearance-none bg-transparent pr-4 text-ad-muted hover:text-ad-ink focus:outline-none">
        {LANGS.map((l) => <option key={l.id} value={l.id}>{l.native}</option>)}
      </select>
      <span aria-hidden className="pointer-events-none absolute right-0 text-xs">&#9662;</span>
    </label>
  )
  const currentLabel = NAV.find((n) => n.id === here)?.label

  return (
    <header className="relative z-30 shrink-0 bg-ad-card">
      <div className="mx-auto flex max-w-[1360px] items-center gap-x-10 px-4 sm:flex-wrap sm:px-10">
        <Link href="/how" className="flex min-h-[44px] items-center gap-2.5 py-3 no-underline" aria-label="AnnaDrishti, how it works">
          {/* mark: an eye whose iris is a grain of rice, in field green */}
          <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden className="shrink-0">
            <path d="M2.5 16C6.5 9 11 6 16 6s9.5 3 13.5 10C25.5 23 21 26 16 26S6.5 23 2.5 16z" fill="rgb(var(--ad-rgb-brand, 31 92 56))" />
            <ellipse cx="16" cy="16" rx="4.2" ry="6.6" transform="rotate(28 16 16)" fill="rgb(var(--ad-rgb-watch))" />
            <path d="M14.2 12.6c1.3 1.6 1.9 3.6 1.8 6.6" stroke="rgb(var(--ad-rgb-brand, 31 92 56))" strokeWidth="1.2" fill="none" strokeLinecap="round" />
          </svg>
          <span className="font-display text-[24px] font-bold tracking-[-0.01em] text-ad-ink sm:text-[26px]">AnnaDrishti</span>
          <span lang="hi" className="text-[15px] text-ad-muted">अन्नदृष्टि</span>
        </Link>

        {/* tablet / desktop: inline links */}
        <nav aria-label="Main" className="hidden flex-wrap gap-x-7 sm:flex">
          {NAV.map((n) => {
            const on = here === n.id
            return (
              <Link
                key={n.id} href={href(n.id)} aria-current={on ? 'page' : undefined}
                className={`inline-flex min-h-[44px] items-center border-b-2 pb-[18px] pt-5 no-underline transition-colors duration-100 active:opacity-70 ${on ? 'border-ad-ink font-semibold text-ad-ink' : 'border-transparent text-ad-muted hover:text-ad-ink'}`}
              >{n.label}</Link>
            )
          })}
        </nav>

        <div className="ml-auto hidden items-center gap-x-6 text-sm sm:flex">
          {mock && <span className="text-ad-muted" title="API unreachable: showing generated demo data">demo data</span>}
          <button type="button" onClick={onMethods} aria-haspopup="dialog" className="min-h-[44px] text-ad-muted underline underline-offset-2 hover:text-ad-ink active:opacity-70">Data &amp; methods</button>
          {showLang && langSelect}
        </div>

        {/* phone: one menu button */}
        <button
          ref={btnRef} type="button" onClick={() => setOpen((v) => !v)}
          aria-expanded={open} aria-controls="ad-phone-menu"
          className="ml-auto inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-ad-rule px-3 text-sm font-medium text-ad-ink active:opacity-70 sm:hidden"
        >
          <span>{currentLabel ?? 'Menu'}</span>
          <svg aria-hidden="true" width="14" height="14" viewBox="0 0 14 14"><path d="M2 4h10M2 7h10M2 10h10" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></svg>
          <span className="sr-only">{open ? 'Close menu' : 'Open menu'}</span>
        </button>
      </div>

      {open && (
        <div
          ref={menuRef} id="ad-phone-menu"
          className="absolute inset-x-0 top-full border-b border-ad-rule bg-ad-card px-4 pb-4 pt-2 shadow-[0_8px_24px_rgb(29_26_22/0.12)] sm:hidden"
        >
          <nav aria-label="Main" className="flex flex-col">
            {NAV.map((n) => {
              const on = here === n.id
              return (
                <Link
                  key={n.id} href={href(n.id)} aria-current={on ? 'page' : undefined}
                  className={`flex min-h-[48px] items-center border-b border-ad-rule text-[17px] no-underline ${on ? 'font-semibold text-ad-ink' : 'text-ad-ink-2'}`}
                >{n.label}</Link>
              )
            })}
          </nav>
          <div className="mt-2 flex items-center justify-between gap-4 text-sm">
            <button type="button" onClick={() => { setOpen(false); onMethods() }} aria-haspopup="dialog" className="min-h-[44px] text-ad-muted underline underline-offset-2">Data &amp; methods</button>
            {showLang && langSelect}
          </div>
          {mock && <p className="mt-1 text-xs text-ad-muted">Showing generated demo data (API unreachable).</p>}
        </div>
      )}
      <div className="ad-brandbar" aria-hidden />
    </header>
  )
}
