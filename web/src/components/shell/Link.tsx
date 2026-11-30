import type { AnchorHTMLAttributes } from 'react'
import { navigate } from '../../lib/route'

/** Real <a> that navigates through the History router (modified clicks and new-tab clicks keep native behaviour). */
export default function Link({ href, onClick, ...rest }: AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) {
  return (
    <a
      href={href}
      onClick={(e) => {
        onClick?.(e)
        if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || rest.target === '_blank') return
        e.preventDefault()
        navigate(href)
      }}
      {...rest}
    />
  )
}
