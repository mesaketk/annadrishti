// Four national farm schemes, each with what it gives and where to apply. Standing policy facts, not district data;
// links go to the national portals (no district-specific office directory exists in our data).
import { useState } from 'react'
import type { Lang } from '../../types'
import { t } from '../drawer/i18n'
import { Icon, type IconName } from '../ui'
import { CARD, cx } from '../ui/m3'

const ITEMS: { k: string; icon: IconName; href: string }[] = [
  { k: 'pmfby', icon: 'shield', href: 'https://pmfby.gov.in/' },
  { k: 'pmksy', icon: 'water_drop', href: 'https://pmksy.gov.in/' },
  { k: 'nfsm', icon: 'grass', href: 'https://www.nfsm.gov.in/' },
  { k: 'pmddky', icon: 'agriculture', href: 'https://agriwelfare.gov.in/' },
]

export default function Schemes({ lang }: { lang: Lang }) {
  const [open, setOpen] = useState<string | null>(null)
  return (
    <section aria-labelledby="schemes-h" className={cx(CARD, '!rounded-m3-lg p-4')} data-testid="schemes">
      <h3 id="schemes-h" className="mb-2 md-title-large text-on-surface">{t(lang, 'schemes.title')}</h3>
      <ul className="divide-y divide-outline-variant">
        {ITEMS.map((i) => {
          const on = open === i.k
          return (
            <li key={i.k}>
              <button type="button" aria-expanded={on} onClick={() => setOpen(on ? null : i.k)} className="md-state md-focus flex min-h-16 w-full items-center gap-4 py-3 text-left text-on-surface">
                <span aria-hidden className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary-container text-on-primary-container"><Icon name={i.icon} size={22} /></span>
                <span className="min-w-0 flex-1">
                  <span className="block md-title-medium">{t(lang, `scheme.${i.k}`)}</span>
                  <span className="block md-body text-muted">{t(lang, `scheme.${i.k}.d`)}</span>
                </span>
                <Icon name="expand_more" size={22} className={`shrink-0 text-on-surface-variant transition-transform ${on ? 'rotate-180' : ''}`} />
              </button>
              {on && (
                <div className="mb-3 ml-14 rounded-m3-md bg-surface-container-low p-3">
                  <div className="md-label-large text-on-surface">{t(lang, 'schemes.where')}</div>
                  <p className="mt-1 md-body text-on-surface">{t(lang, `scheme.${i.k}.w`)}</p>
                  <a href={i.href} target="_blank" rel="noopener noreferrer" className="mt-2 inline-flex min-h-[44px] items-center gap-1 md-label-large text-on-surface underline underline-offset-2">
                    {i.href.replace(/^https:\/\/(www\.)?/, '').replace(/\/$/, '')}<Icon name="arrow_outward" size={18} />
                  </a>
                </div>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}
