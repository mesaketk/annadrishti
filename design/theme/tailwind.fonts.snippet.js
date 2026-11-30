// tailwind.config.js -> theme.extend.fontFamily (replace the existing `sans` entry, add `display`)
fontFamily: {
  sans: ['Inter', 'Noto Sans Devanagari', 'Noto Sans Telugu', 'Noto Sans Tamil', 'Noto Sans Bengali',
    'Noto Sans Kannada', 'Noto Sans Gujarati', 'Noto Sans Oriya', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
  display: ['Newsreader', 'Georgia', 'serif'],
},
// optional: named tokens alongside the M3 roles (opacity modifiers keep working)
// colors: { ad: Object.fromEntries(['paper','card','band','rule','edge','ink','ink-2','muted','act','watch','watch-ink','low','nodata','model','done','highlight']
//   .map((n) => [n, `rgb(var(--ad-rgb-${n}) / <alpha-value>)`])) },
