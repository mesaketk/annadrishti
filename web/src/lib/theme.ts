// AnnaDrishti "Field report" palette, hex mirror for MapLibre paint and Recharts props.
// Same keys as the generated lib/m3.ts, so `export { M3 } from './theme'` in m3.ts is a drop-in swap.
/** "Field report" palette (Nov 2026). Kept for rollback; see USE_KHET below. */
export const M3_FIELD = {
  "primary": "#1D1A16",
  "onPrimary": "#FBF8F2",
  "primaryContainer": "#EAE3D6",
  "onPrimaryContainer": "#1D1A16",
  "secondary": "#5C554B",
  "onSecondary": "#FFFFFF",
  "secondaryContainer": "#1D1A16",
  "onSecondaryContainer": "#FBF8F2",
  "tertiary": "#234A7A",
  "onTertiary": "#FFFFFF",
  "tertiaryContainer": "#DCE5F0",
  "onTertiaryContainer": "#10284A",
  "error": "#9E3B1E",
  "onError": "#FFFFFF",
  "errorContainer": "#F2D9CF",
  "onErrorContainer": "#6E2410",
  "background": "#F3EEE4",
  "onBackground": "#1D1A16",
  "surface": "#F3EEE4",
  "surfaceDim": "#E3DACA",
  "surfaceBright": "#FBF8F2",
  "surfaceContainerLowest": "#FFFFFF",
  "surfaceContainerLow": "#FBF8F2",
  "surfaceContainer": "#F3EEE4",
  "surfaceContainerHigh": "#EAE3D6",
  "surfaceContainerHighest": "#E3DACA",
  "onSurface": "#1D1A16",
  "surfaceVariant": "#EAE3D6",
  "onSurfaceVariant": "#5C554B",
  "outline": "#8C8273",
  "outlineVariant": "#D8CFBF",
  "inverseSurface": "#1D1A16",
  "inverseOnSurface": "#FBF8F2",
  "inversePrimary": "#F2C98A",
  "surfaceTint": "#1D1A16",
  "shadow": "#1D1A16",
  "scrim": "#1D1A16",
  "low": "#5C554B",
  "onLow": "#FFFFFF",
  "lowContainer": "#EFE9DD",
  "onLowContainer": "#3B352E",
  "lowFill": "#E8DDC7",
  "watch": "#8A5A00",
  "onWatch": "#FFFFFF",
  "watchContainer": "#F6E3BF",
  "onWatchContainer": "#4A3000",
  "watchFill": "#E1A23C",
  "act": "#9E3B1E",
  "onAct": "#FFFFFF",
  "actContainer": "#F2D9CF",
  "onActContainer": "#6E2410",
  "actFill": "#9E3B1E",
  "elninoShade": "#F2D9CF",
  "nodata": "#D3CABB"
} as const

/** Named tokens for new code. Brick/amber/sand mean risk only; blue means a model or a what-if. */
export const AD_FIELD = {
  "paper": "#F3EEE4",
  "card": "#FBF8F2",
  "band": "#EAE3D6",
  "rule": "#D8CFBF",
  "edge": "#8C8273",
  "ink": "#1D1A16",
  "ink2": "#3B352E",
  "muted": "#5C554B",
  "act": "#9E3B1E",
  "watch": "#E1A23C",
  "watchInk": "#8A5A00",
  "low": "#E8DDC7",
  "nodata": "#D3CABB",
  "model": "#234A7A",
  "done": "#2F5D3A",
  "highlight": "#F2C98A"
} as const

// ---- "Khet" skin (Dec 2026), mirrors src/theme/khet.css. Set USE_KHET = false (and drop the css import) to roll back.
export const USE_KHET = true
const M3_KHET: Partial<Record<keyof typeof M3_FIELD, string>> = {
  primary: '#13241A', primaryContainer: '#E7ECE2', onPrimaryContainer: '#13241A', secondary: '#55635A', secondaryContainer: '#13241A',
  onSecondaryContainer: '#FFFFFF', tertiary: '#2C3E91', tertiaryContainer: '#E0E4F6', onTertiaryContainer: '#141E52',
  error: '#B0361C', errorContainer: '#F7DCD2', onErrorContainer: '#6E1E0C', background: '#F4F6F1', onBackground: '#13241A',
  surface: '#F4F6F1', surfaceDim: '#DCE2D6', surfaceBright: '#FFFFFF', surfaceContainerLowest: '#FFFFFF', surfaceContainerLow: '#FAFBF8',
  surfaceContainer: '#F4F6F1', surfaceContainerHigh: '#E7ECE2', surfaceContainerHighest: '#DCE2D6', onSurface: '#13241A',
  surfaceVariant: '#E7ECE2', onSurfaceVariant: '#55635A', outline: '#7D8A76', outlineVariant: '#D3DBCB', inverseSurface: '#13241A',
  inversePrimary: '#F5D27A', surfaceTint: '#13241A', shadow: '#13241A', scrim: '#13241A',
  low: '#55635A', lowContainer: '#E9EFE3', onLowContainer: '#28382C', lowFill: '#DCE6D3',
  watch: '#7A5300', watchContainer: '#FAE9C2', watchFill: '#E3A21A',
  act: '#B0361C', actContainer: '#F7DCD2', onActContainer: '#6E1E0C', actFill: '#B0361C', elninoShade: '#F7DCD2', nodata: '#D2D7CD',
}
const AD_KHET: Partial<Record<keyof typeof AD_FIELD, string>> = {
  paper: '#F4F6F1', card: '#FFFFFF', band: '#E7ECE2', rule: '#D3DBCB', edge: '#7D8A76', ink: '#13241A', ink2: '#2D3D32',
  muted: '#55635A', act: '#B0361C', watch: '#E3A21A', watchInk: '#7A5300', low: '#DCE6D3', nodata: '#D2D7CD',
  model: '#2C3E91', done: '#1F6B3A', highlight: '#F5D27A',
}
export const M3: Record<keyof typeof M3_FIELD, string> = USE_KHET ? { ...M3_FIELD, ...M3_KHET } : M3_FIELD
/** Named tokens for new code. Sindoor/turmeric/pale green mean risk only; indigo means a model or a what-if. */
export const AD: Record<keyof typeof AD_FIELD, string> = USE_KHET ? { ...AD_FIELD, ...AD_KHET } : AD_FIELD
