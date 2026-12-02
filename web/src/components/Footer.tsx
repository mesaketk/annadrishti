export default function Footer({ onMethods }: { onMethods: () => void }) {
  return (
    <footer className="hidden shrink-0 border-t border-outline-variant bg-surface-container px-4 py-2 md-body-small text-muted md:block">
      These are scenarios built from past years, not exact forecasts.{' '}
      <button onClick={onMethods} className="font-medium text-primary underline underline-offset-2">Data &amp; methods</button>
      <span className="hidden md:inline"> · Colour-blind-safe palette · Sources: IMD rainfall, NOAA ENSO, agriculture production statistics, national health surveys, Census 2011, FCI stocks, satellite data. <a className="underline" href="https://open-meteo.com/" target="_blank" rel="noreferrer">Weather data by Open-Meteo.com</a> (7-day outlook, ECMWF).</span>
    </footer>
  )
}

/** v2 footer: shown on every screen (also phones), inside the scrolling page. */
export function FooterV2({ onMethods }: { onMethods: () => void }) {
  return (
    <footer className="mt-10 border-t border-ad-rule bg-ad-paper px-4 py-6 text-sm text-ad-muted sm:px-10">
      <div className="mx-auto max-w-[1360px]">
        <p className="m-0">
          Scenarios built from past years, not exact forecasts.{' '}
          <button type="button" onClick={onMethods} className="min-h-[44px] text-ad-ink underline underline-offset-2 hover:text-ad-act active:opacity-70">Data &amp; methods</button>
        </p>
        <p className="m-0 mt-1">Sources: IMD rainfall, NOAA El Niño outlook, crop production statistics, national health surveys, Census, FCI stocks, satellite data. All public. <a className="underline hover:text-ad-act" href="https://open-meteo.com/" target="_blank" rel="noreferrer">Weather data by Open-Meteo.com</a> (7-day outlook, ECMWF).</p>
      </div>
    </footer>
  )
}
