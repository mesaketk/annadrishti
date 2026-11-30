import type { Lang } from '../types'

// needs native-speaker review (all non-English strings)
const TITLE: Record<Lang, string> = {
  en: 'Talk to the advisor', hi: 'सलाहकार से बात करें', mr: 'सल्लागाराशी बोला', te: 'సలహాదారుతో మాట్లాడండి',
  bn: 'পরামর্শদাতার সঙ্গে কথা বলুন', ta: 'ஆலோசகருடன் பேசுங்கள்', kn: 'ಸಲಹೆಗಾರರೊಂದಿಗೆ ಮಾತನಾಡಿ', gu: 'સલાહકાર સાથે વાત કરો',
  or: 'ପରାମର୍ଶଦାତାଙ୍କ ସହ କଥା ହୁଅନ୍ତୁ',
} as Record<Lang, string>
const SUB: Record<Lang, string> = {
  en: 'Speak in your language. It answers from your district’s data.', hi: 'अपनी भाषा में बोलिए। जवाब आपके ज़िले के आँकड़ों से।',
  mr: 'तुमच्या भाषेत बोला. उत्तर तुमच्या जिल्ह्याच्या आकडेवारीतून.', te: 'మీ భాషలో మాట్లాడండి. మీ జిల్లా సమాచారం నుంచి జవాబు.',
  bn: 'নিজের ভাষায় বলুন। উত্তর আসবে আপনার জেলার তথ্য থেকে।', ta: 'உங்கள் மொழியில் பேசுங்கள். உங்கள் மாவட்டத் தரவிலிருந்து பதில்.',
  kn: 'ನಿಮ್ಮ ಭಾಷೆಯಲ್ಲಿ ಮಾತನಾಡಿ. ನಿಮ್ಮ ಜಿಲ್ಲೆಯ ಮಾಹಿತಿಯಿಂದ ಉತ್ತರ.', gu: 'તમારી ભાષામાં બોલો. જવાબ તમારા જિલ્લાના આંકડામાંથી.',
  or: 'ନିଜ ଭାଷାରେ କୁହନ୍ତୁ। ଉତ୍ତର ଆପଣଙ୍କ ଜିଲ୍ଲାର ତଥ୍ୟରୁ।',
} as Record<Lang, string>
/** Short label for the bottom bar. */
export const TALK: Record<Lang, string> = {
  en: 'Talk', hi: 'बात करें', mr: 'बोला', te: 'మాట్లాడండి', bn: 'কথা বলুন', ta: 'பேசுங்கள்', kn: 'ಮಾತನಾಡಿ', gu: 'વાત કરો', or: 'କଥା ହୁଅନ୍ତୁ',
} as Record<Lang, string>

export function MicGlyph({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden>
      <rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
    </svg>
  )
}

/** The farmer page's first action: a voice call with the advisor (it speaks first and follows the farmer's language). */
export default function TalkButton({ lang, lgd }: { lang: Lang; lgd: number | null | undefined }) {
  return (
    <a href={`/farmer/ask${lgd != null ? `?lgd=${lgd}` : ''}`} data-testid="talk-button"
      className="flex min-h-[80px] items-center gap-4 rounded-2xl bg-ad-model px-5 py-4 text-white no-underline focus-visible:outline focus-visible:outline-[3px] focus-visible:outline-offset-2 focus-visible:outline-ad-ink">
      <span className="grid h-14 w-14 shrink-0 place-items-center rounded-full bg-white/15"><MicGlyph /></span>
      <span className="min-w-0">
        <span className="block text-[21px] font-semibold leading-tight" lang={lang}>{TITLE[lang] ?? TITLE.en}</span>
        <span className="mt-0.5 block text-[15px] leading-snug text-white/85" lang={lang}>{SUB[lang] ?? SUB.en}</span>
      </span>
    </a>
  )
}
