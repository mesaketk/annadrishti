// Tiny History-API router (no react-router dependency).
// v2 pages: /how  /planner  /officer  /district/:lgd  /farmer  /farmer/ask[/:lgd]   (query: ?season=&phase=)
// v1 (rollback, `?ui=v1`): the old shell, /farmer /officer /planner only.
import { useSyncExternalStore } from 'react'

export type Role = 'farmer' | 'officer' | 'planner'
/** Coarse route (old API): 'farmer' also covers /farmer/ask, 'officer' also covers /district/:lgd; /how reads as 'root'. Use usePage() for the full page. */
export type Route = Role | 'root'
export const ROLES: Role[] = ['farmer', 'officer', 'planner']
export const isRole = (x: unknown): x is Role => ROLES.includes(x as Role)

export type Page = 'root' | 'how' | 'planner' | 'officer' | 'farmer' | 'ask'
export interface PageInfo { page: Page; lgd: number | null }

const EVT = 'annadrishti:nav'
const LS_UI = 'annadrishti.ui'
const LS_LAST = 'annadrishti.last'
const lsGet = (k: string): string | null => { try { return window.localStorage.getItem(k) } catch { return null } }
const lsSet = (k: string, v: string) => { try { window.localStorage.setItem(k, v) } catch { /* private mode */ } }

// ---- UI version flag: new UI by default; `?ui=v1` (persisted) renders the old shell; `?ui=v2` switches back.
export type UiVersion = 'v1' | 'v2'
export function uiVersion(): UiVersion {
  try {
    const q = new URLSearchParams(window.location.search).get('ui')
    if (q === 'v1' || q === 'v2') { lsSet(LS_UI, q); return q }
  } catch { /* no window */ }
  return lsGet(LS_UI) === 'v1' ? 'v1' : 'v2'
}

export function parsePath(pathname: string): PageInfo {
  const [a = '', b = '', c = ''] = pathname.replace(/\/+$/, '').split('/').slice(1)
  const n = (x: string) => { const v = Number(x); return Number.isInteger(v) && v > 0 ? v : null }
  if (a === 'how') return { page: 'how', lgd: null }
  if (a === 'planner') return { page: 'planner', lgd: null }
  if (a === 'officer') return { page: 'officer', lgd: null }
  if (a === 'district') return { page: 'officer', lgd: n(b) }
  if (a === 'farmer') return b === 'ask' ? { page: 'ask', lgd: n(c) } : { page: 'farmer', lgd: null }
  return { page: 'root', lgd: null }
}

const pageCache = { key: '', val: { page: 'root', lgd: null } as PageInfo }
export const currentPage = (): PageInfo => {
  const p = window.location.pathname
  if (pageCache.key !== p) { pageCache.key = p; pageCache.val = parsePath(p) }
  return pageCache.val
}
export const currentRoute = (): Route => {
  const { page } = currentPage()
  return page === 'ask' ? 'farmer' : page === 'how' ? 'root' : page
}

/** Remember where the visitor was, so "/" can return there. */
export function rememberLast() {
  const { page } = currentPage()
  if (page !== 'root') lsSet(LS_LAST, window.location.pathname + window.location.search)
}
export const lastPath = (): string | null => {
  const v = lsGet(LS_LAST)
  return v && v.startsWith('/') && parsePath(v.split('?')[0]).page !== 'root' ? v : null
}

/** Accepts a full path ('/how', '/district/538?season=…'), or an old role name / '/' for the old API. */
export function navigate(to: string, replace = false) {
  const path = to === '/' || to.startsWith('/') ? to : `/${to}`
  if (window.location.pathname + window.location.search === path) return
  if (replace) window.history.replaceState(null, '', path)
  else window.history.pushState(null, '', path)
  window.dispatchEvent(new Event(EVT))
}
/** Replace only the query string (no history entry, no route change). */
export function replaceQuery(mutate: (q: URLSearchParams) => void) {
  const q = new URLSearchParams(window.location.search)
  mutate(q)
  const s = q.toString()
  const next = window.location.pathname + (s ? `?${s}` : '')
  if (next !== window.location.pathname + window.location.search) { window.history.replaceState(null, '', next); rememberLast() }
}

const subscribe = (cb: () => void) => {
  window.addEventListener('popstate', cb)
  window.addEventListener(EVT, cb)
  return () => { window.removeEventListener('popstate', cb); window.removeEventListener(EVT, cb) }
}
export const useRoute = (): Route => useSyncExternalStore(subscribe, currentRoute, () => 'root' as Route)
export const usePage = (): PageInfo => useSyncExternalStore(subscribe, currentPage, () => ({ page: 'root', lgd: null }) as PageInfo)
