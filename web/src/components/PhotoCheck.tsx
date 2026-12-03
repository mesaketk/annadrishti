import { useEffect, useRef, useState } from 'react'
import type { Lang } from '../types'
import Markdown from './advisory/Markdown'

// Crop photo check (POST /api/diagnose/{lgd}): Gemini reads the photo, the server looks up the knowledge base and the
// district's weather, and Gemini writes the advice from those. English and Hindi labels; other languages fall back to
// English labels (the advice itself comes back in the chosen language). Hindi needs native-speaker review.
type Key = 'title' | 'sub' | 'take' | 'pick' | 'again' | 'working' | 'looks' | 'sure' | 'low' | 'medium' | 'high' | 'seen'
  | 'do' | 'based' | 'guidance' | 'notplant' | 'error' | 'limit' | 'note' | 'also' | 'privacy' | 'videos' | 'finding' | 'more' | 'vnote'
const S: Record<'en' | 'hi', Record<Key, string>> = {
  en: {
    title: 'Check a crop photo', sub: 'Take a photo of the sick leaf or plant. Gemini reads it and answers from your district’s data.',
    take: 'Take a photo', pick: 'Choose a photo', again: 'Check another photo', working: 'Looking at your photo…',
    looks: 'It may be', sure: 'How sure', low: 'Not sure', medium: 'Fairly sure', high: 'Quite sure', seen: 'What the photo shows',
    do: 'What to do now', based: 'What this answer used', guidance: 'Guidance from',
    notplant: 'This photo does not seem to show a crop. Take a close, clear photo of the leaf or plant in daylight.',
    error: 'Could not check the photo. Please try again.', limit: 'Too many requests just now. Please wait a minute and try again.',
    note: 'A photo reading is a suggestion, not a confirmed diagnosis. Show the plant to your Krishi Vigyan Kendra or call the Kisan Call Centre',
    also: 'Could also be', privacy: 'The photo is not stored.',
    videos: 'Suggested videos', finding: 'Looking for videos…', more: 'More videos on YouTube',
    vnote: 'Found with Google Search. Only channels of public institutions (ICAR, Krishi Vigyan Kendras, agricultural universities, Doordarshan) are suggested.',
  },
  hi: {
    title: 'फसल की फोटो जाँचें', sub: 'बीमार पत्ती या पौधे की फोटो लें। Gemini उसे देखकर आपके ज़िले के आँकड़ों से जवाब देता है।',
    take: 'फोटो लें', pick: 'फोटो चुनें', again: 'दूसरी फोटो जाँचें', working: 'आपकी फोटो देखी जा रही है…',
    looks: 'यह हो सकता है', sure: 'कितना पक्का', low: 'पक्का नहीं', medium: 'काफ़ी हद तक', high: 'लगभग पक्का', seen: 'फोटो में क्या दिखा',
    do: 'अभी क्या करें', based: 'इस जवाब में क्या इस्तेमाल हुआ', guidance: 'सलाह का स्रोत',
    notplant: 'इस फोटो में फसल नहीं दिख रही। दिन की रोशनी में पत्ती या पौधे की पास से साफ़ फोटो लें।',
    error: 'फोटो की जाँच नहीं हो पाई। कृपया फिर कोशिश करें।', limit: 'अभी बहुत अनुरोध हैं। एक मिनट रुककर फिर कोशिश करें।',
    note: 'फोटो से मिली जानकारी एक सुझाव है, पक्की पहचान नहीं। पौधा अपने कृषि विज्ञान केंद्र को दिखाएँ या किसान कॉल सेंटर पर फोन करें',
    also: 'यह भी हो सकता है', privacy: 'फोटो सहेजी नहीं जाती।',
    videos: 'सुझाए गए वीडियो', finding: 'वीडियो खोजे जा रहे हैं…', more: 'YouTube पर और वीडियो',
    vnote: 'Google Search से मिले। केवल सरकारी संस्थाओं के चैनल (ICAR, कृषि विज्ञान केंद्र, कृषि विश्वविद्यालय, दूरदर्शन) सुझाए जाते हैं।',
  },
}
const s = (lang: Lang, k: Key) => (lang === 'hi' ? S.hi : S.en)[k]

interface Reading { crop: string; problem: string; category: string; confidence: 'low' | 'medium' | 'high'; seen: string; other_possible?: string[] }
interface Fact { label: string; value: string; source?: string | null }
interface Guide { id: string; crop: string; topic: string; source?: string | null; source_url?: string | null }
interface Result { is_plant: boolean; reading: Reading | null; advice_markdown: string | null; facts_used: Fact[]; guidance: Guide[]; model: string; kcc_phone: string }

interface Video { url: string; title: string; channel?: string | null }
interface Learn { videos: Video[]; video_search_url: string; search_html: string | null }

/** Suggested videos for the problem the photo check found (POST /api/learn_more). Loads after the advice is shown. */
function SuggestedVideos({ lang, crop, problem }: { lang: Lang; crop: string; problem: string }) {
  const [data, setData] = useState<Learn | null>(null)
  const [busy, setBusy] = useState(true)
  useEffect(() => {
    let live = true
    setBusy(true); setData(null)
    const ctl = new AbortController(); const timer = setTimeout(() => ctl.abort(), 16000)
    const fallback: Learn = { videos: [], search_html: null, video_search_url: `https://www.youtube.com/results?search_query=${encodeURIComponent(`${crop} ${problem} farmer advice`.trim())}` }
    fetch('/api/learn_more', { method: 'POST', signal: ctl.signal, headers: { 'content-type': 'application/json' }, body: JSON.stringify({ crop, problem, language: lang }) })
      .then((r) => (r.ok ? r.json() : fallback)).then((j) => { if (live) setData(j as Learn) })
      .catch(() => { if (live) setData(fallback) }).finally(() => { clearTimeout(timer); if (live) setBusy(false) })
    return () => { live = false; clearTimeout(timer); ctl.abort() }
  }, [lang, crop, problem])
  if (busy) return <p role="status" className="text-[15px] text-ad-muted motion-safe:animate-pulse">{s(lang, 'finding')}</p>
  if (!data) return null
  return (
    <div data-testid="photo-videos">
      <p className="text-[14px] uppercase tracking-wide text-ad-muted">{s(lang, 'videos')}</p>
      <ul className="mt-1.5 space-y-2">
        {data.videos.map((v) => (
          <li key={v.url}>
            <a href={v.url} target="_blank" rel="noopener noreferrer" className="flex min-h-[48px] items-center gap-3 rounded-xl border border-ad-rule p-2.5 text-ad-ink no-underline">
              <span aria-hidden className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-ad-model text-white">▶</span>
              <span className="min-w-0"><span className="block text-[16px] font-medium leading-snug">{v.title}</span>
                {v.channel && <span className="block text-[14px] text-ad-muted">{v.channel} · YouTube</span>}</span>
            </a>
          </li>
        ))}
        <li><a href={data.video_search_url} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-[44px] items-center text-[16px] font-medium text-ad-model underline">{s(lang, 'more')}</a></li>
      </ul>
      {data.videos.length > 0 && <p className="mt-1 text-[13px] text-ad-muted">{s(lang, 'vnote')}</p>}
      {/* Google's own search-suggestion block, required next to results grounded with Google Search; sandboxed, no scripts */}
      {data.videos.length > 0 && data.search_html && <iframe title="Google Search suggestions" sandbox="allow-popups allow-popups-to-escape-sandbox" srcDoc={data.search_html} className="mt-2 h-[52px] w-full border-0" />}
    </div>
  )
}

/** Downscale to at most `max` px on the long side and re-encode as JPEG, so a phone photo uploads fast on a slow link. */
async function shrink(file: File, max = 1280): Promise<Blob> {
  const url = URL.createObjectURL(file)
  try {
    const img = await new Promise<HTMLImageElement>((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = bad; i.src = url })
    const k = Math.min(1, max / Math.max(img.naturalWidth, img.naturalHeight))
    const c = document.createElement('canvas')
    c.width = Math.max(1, Math.round(img.naturalWidth * k)); c.height = Math.max(1, Math.round(img.naturalHeight * k))
    c.getContext('2d')!.drawImage(img, 0, 0, c.width, c.height)
    const blob = await new Promise<Blob | null>((ok) => c.toBlob(ok, 'image/jpeg', 0.85))
    return blob ?? file
  } catch { return file } finally { URL.revokeObjectURL(url) }
}

function CameraGlyph({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M4 8h3l1.5-2h7L17 8h3v11H4z" /><circle cx="12" cy="13" r="3.5" />
    </svg>
  )
}

export default function PhotoCheck({ lang, lgd, scenario }: { lang: Lang; lgd: number; scenario?: string }) {
  const cam = useRef<HTMLInputElement>(null)
  const lib = useRef<HTMLInputElement>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [res, setRes] = useState<Result | null>(null)
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview) }, [preview])
  useEffect(() => { setRes(null); setErr(null); setPreview(null) }, [lgd])

  const onFile = async (file: File | undefined) => {
    if (!file) return
    setErr(null); setRes(null); setBusy(true)
    try {
      const blob = await shrink(file)
      setPreview(URL.createObjectURL(blob))
      const fd = new FormData()
      fd.append('photo', blob, 'photo.jpg'); fd.append('language', lang)
      if (scenario) fd.append('scenario', scenario)
      const r = await fetch(`/api/diagnose/${lgd}`, { method: 'POST', body: fd })
      if (r.status === 429) { setErr(s(lang, 'limit')); return }
      if (!r.ok) { setErr(s(lang, 'error')); return }
      setRes((await r.json()) as Result)
    } catch { setErr(s(lang, 'error')) } finally { setBusy(false) }
  }
  const pickBtn = 'inline-flex min-h-[48px] flex-1 items-center justify-center gap-2 rounded-xl px-4 text-[17px] font-semibold focus-visible:outline focus-visible:outline-[3px] focus-visible:outline-offset-2 focus-visible:outline-ad-ink disabled:opacity-60'
  const rd = res?.reading

  return (
    <section aria-label={s(lang, 'title')} data-testid="photo-check" className="rounded-2xl border border-ad-rule bg-ad-paper p-4 text-ad-ink" lang={lang === 'hi' ? 'hi' : 'en'}>
      <div className="flex items-center gap-4">
        <span className="grid h-14 w-14 shrink-0 place-items-center rounded-full bg-ad-model/10 text-ad-model"><CameraGlyph /></span>
        <div className="min-w-0">
          <h2 className="text-[21px] font-semibold leading-tight">{s(lang, 'title')}</h2>
          <p className="mt-0.5 text-[15px] leading-snug text-ad-muted">{s(lang, 'sub')}</p>
        </div>
      </div>
      <input ref={cam} type="file" accept="image/*" capture="environment" className="hidden" data-testid="photo-camera" onChange={(e) => { void onFile(e.target.files?.[0]); e.target.value = '' }} />
      <input ref={lib} type="file" accept="image/jpeg,image/png,image/webp" className="hidden" data-testid="photo-file" onChange={(e) => { void onFile(e.target.files?.[0]); e.target.value = '' }} />
      <div className="mt-4 flex flex-wrap gap-2">
        <button type="button" disabled={busy} onClick={() => cam.current?.click()} className={`${pickBtn} bg-ad-model text-white`}><CameraGlyph size={22} />{res ? s(lang, 'again') : s(lang, 'take')}</button>
        <button type="button" disabled={busy} onClick={() => lib.current?.click()} className={`${pickBtn} border border-ad-ink text-ad-ink`}>{s(lang, 'pick')}</button>
      </div>

      {(preview || busy) && (
        <div className="mt-4 flex items-start gap-3">
          {preview && <img src={preview} alt="" className="h-24 w-24 shrink-0 rounded-xl object-cover" />}
          {busy && <p role="status" aria-live="polite" className="pt-1 text-[16px] text-ad-muted motion-safe:animate-pulse">{s(lang, 'working')}</p>}
        </div>
      )}
      {err && <p role="alert" className="mt-3 text-[16px] font-medium text-ad-act">{err}</p>}

      {res && !res.is_plant && <p role="status" className="mt-3 text-[16px]">{s(lang, 'notplant')}</p>}

      {res && rd && (
        <div className="mt-4 space-y-4" aria-live="polite" data-testid="photo-result">
          <div>
            <p className="text-[14px] uppercase tracking-wide text-ad-muted">{s(lang, 'looks')}</p>
            <p className="text-[22px] font-semibold capitalize leading-tight">{rd.problem}{rd.crop ? <span className="font-normal text-ad-muted"> · {rd.crop}</span> : null}</p>
            <p className="mt-1 text-[15px] text-ad-ink-2">{s(lang, 'sure')}: <b className="font-semibold">{s(lang, rd.confidence)}</b>
              {rd.other_possible?.length ? <> · {s(lang, 'also')}: {rd.other_possible.join(', ')}</> : null}</p>
          </div>
          {rd.seen && <div><p className="text-[14px] uppercase tracking-wide text-ad-muted">{s(lang, 'seen')}</p><p className="text-[16px]">{rd.seen}</p></div>}
          {res.advice_markdown && (
            <div className="rounded-xl bg-ad-band p-3">
              <p className="text-[14px] uppercase tracking-wide text-ad-muted">{s(lang, 'do')}</p>
              <Markdown large lang={lang}>{res.advice_markdown}</Markdown>
            </div>
          )}
          {(res.facts_used.length > 0 || res.guidance.length > 0) && (
            <details className="rounded-xl border border-ad-rule p-3" open data-testid="photo-facts">
              <summary className="cursor-pointer text-[15px] font-semibold">{s(lang, 'based')}</summary>
              <ul className="mt-2 space-y-1.5 text-[14px]" lang="en">
                {res.facts_used.map((f) => (
                  <li key={f.label}><b className="font-semibold">{f.label}:</b> {f.value}{f.source ? <span className="text-ad-muted"> ({f.source})</span> : null}</li>
                ))}
                {res.guidance.map((g) => (
                  <li key={g.id}><b className="font-semibold">{s(lang, 'guidance')}:</b>{' '}
                    {g.source_url ? <a href={g.source_url} target="_blank" rel="noopener noreferrer" className="underline">{g.source ?? g.id}</a> : (g.source ?? g.id)}
                    <span className="text-ad-muted"> ({g.crop}, {g.topic.replace(/_/g, ' ')})</span></li>
                ))}
              </ul>
            </details>
          )}
          {rd.category !== 'healthy' && rd.category !== 'unclear' && rd.problem && <SuggestedVideos lang={lang} crop={rd.crop} problem={rd.problem} />}
          <p className="text-[14px] text-ad-muted">{s(lang, 'note')} ({res.kcc_phone}). {s(lang, 'privacy')} Gemini · {res.model}</p>
        </div>
      )}
    </section>
  )
}
