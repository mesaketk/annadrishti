# UI redesign handoff: "Field report" (Nov 2026)

This is the plan for turning the redesign into code. It was written in a design session (Claude, Cowork). The design lives in `design/` and on the canvas: https://claude.ai/code/artifact/943a43ab-407c-496e-bb06-245bdeb048d7 (private to Saket).

## Why

Hackathon judges said the UI looked like "AI slop" and was hard to use, with too many dropdowns. The old header held about 9 controls: role, Now/History, language, season, the "What if the weather is…" select, Map/Prepare, Actions, and Methods. The officer view added district and department selects. Every surface used the same pale green Material tint.

The pitch must show, quickly and without jargon, **how many public datasets and several AI models combine into one clear answer per district**. Interactivity matters more than the number of features.

## What's in `design/`

| Path | What |
|---|---|
| `prototypes/*.dc.html` | One HTML file per screen (Claude Design canvas format). Read them as the visual and behaviour spec. Inline styles hold the exact values. The `<script type="text/x-dc">` block holds the state and sample data. They won't run outside the canvas. |
| `prototypes/canvas.json` | Canvas index: page and order of each screen. Page **demo** is the pitch. |
| `assets/*.svg` | Choropleth maps from real data (Rabi 2026-27, current and neutral; Karnataka with Kalaburagi outlined). Design reference only; the app keeps MapLibre. |
| `scripts/make_maps.py` | Regenerates those SVGs from `web/public/districts.geojson` and `artifacts/districts.json`. |
| `theme/` | Drop-in theme: `annadrishti.css`, `theme.ts`, the Tailwind font snippet, and `APPLY.md`. **Do this first.** |

## Priority order

Stop when time runs out. Each phase is shippable on its own.

### Phase 0: Theme (about 30 min). Spec: `prototypes/Style.dc.html`, steps: `theme/APPLY.md`
- Apply as `APPLY.md` describes: one `@import` line, an `m3.ts` re-export, fonts in `index.html`, and the `fontFamily` block in Tailwind.
- Done when `npm run build` passes and the app shows paper `#F3EEE4`, ink text, Inter, and Newsreader on headlines.
- Rules to keep everywhere:
  - Brick `#9E3B1E`, amber `#E1A23C` and sand `#E8DDC7` mean **risk only**.
  - Blue `#234A7A` means **AI model, what-if, or keyboard focus**.
  - No gradients, no emoji, and shadows only on floating layers.

### Phase 1: The four pitch screens (canvas page "Pitch demo")

**1. How it works.** Spec: `prototypes/Story.dc.html`. New route `/how`; link it from the header.
- Three columns:
  - Data in: 14 chips in 3 groups.
  - BigQuery bar plus 5 model buttons: WeatherNext 2, harvest model (LightGBM), TimesFM, Gemini, Gemini voice.
  - People get: 3 cards linking to `/planner`, `/officer`, `/farmer`.
- Selecting a model fills the datasets it reads (ink fill) and the outputs it feeds, and dims the rest. Default selection is LightGBM. A dark bar at the bottom shows one plain fact.
- Put the graph in a config file (e.g. `web/src/lib/lineage.ts`) so screens 1 and 3 share it.
- Facts that quote numbers must come from `kpis` / `districts` at runtime, not hard-coded text.
- Honesty: TimesFM is labelled "a second opinion; not in the risk score", as in `docs/RISK_MODEL.md`.
- `docs/PITCH.md` says "11 public sources"; the design says 14. Count again from `pipeline/` and make the deck and the app agree.

**2. India page (planner).** Spec: `prototypes/Main.dc.html`. Interaction spec: `MapFlow.dc.html`, `AskFlow.dc.html`.
- Header:
  - Wordmark, then nav links **India · My district · For farmers** (these replace the RolePicker modal and the role menu), then Data & methods and the language switch.
  - Keep `RolePicker.tsx`; just stop opening it by default.
- Scenario line:
  - Season as a 2-tab control.
  - Then a sentence: "Assuming **El Niño holds**. What if instead: a normal year · a strong El Niño like 2015" (links, not a `<select>`).
  - Choosing a what-if shows a persistent blue bar, "Showing a normal year… Back to the El Niño outlook". Put the scenario in the URL.
- Headline sentence built from `kpis.by_season_scenario[season][phase]`:
  - `counts.high` districts
  - `people_in_high_risk`
  - `children_u5_in_high_risk`
  - top 4 states by high-band count (from `/api/actions`)
- Map: layer choice cut to three tabs (Risk this season · Rain outlook · Child nutrition). Keep the other layers in code; take them out of the default UI.
- "Act first": top 8 from `/api/actions`, sorted by `priority_rank_national`. Columns: rank, district/state, harvest change, score bar. Each row opens the district.
- "What to prepare": 5 totals from `actions_total` (grain, pulses, seed-bank ha, anganwadi children, MGNREGA person-days), plus a CSV download.
- Ask box: inline under the list instead of the floating "Spark" button. Reuse `/api/chat`.
  - The answer is a short memo: a sentence, a table, the source line, and Show on map / Copy / Not right?
  - While waiting, show the real function-call steps with Stop.
- Remove the "At a glance" tile row from the default view.

**3. District, "behind every number".** Spec: `prototypes/Trace.dc.html`. Full version: `District.dc.html`. Interactions: `BriefFlow.dc.html`.
- Header: district name, an "Act now · #N in India" badge, and a switch "Where does each number come from?" (off by default; turning it on is the demo moment).
- Six number tiles. Map the fields from `artifacts/districts.json` under `key = ${season}:${phase}` (see `docs/SCHEMA.md`):

  | Tile | Field | Lineage |
  |---|---|---|
  | Band and rank | `risk[key].band`, `risk[key].actions.priority_rank_national` | data: all sources via BigQuery · formula: exposure / sensitivity / capacity |
  | Harvest change | `risk[key].expected_yield_shock_pct` (`expected_shock_source`) | AI: LightGBM + analog ensemble · data: IMD rain, crop yields, El Niño outlook |
  | Rain, last 30 days | `climate.live.chirps_30d_anom_pct` | data: CHIRPS via Earth Engine |
  | Next 10 days | `climate.live.wn_10d_rain_mm`, `wn_10d_tmax_c` | AI: WeatherNext 2 |
  | Stunting | `nutrition.nfhs6.stunting` (fall back to nfhs5) | data: NFHS, Poshan Tracker |
  | Pulses to move | `risk[key].actions.pulses_preposition_t`, `lead` | AI: harvest model · data: population, crop yields |

- With the switch on, each tile shows chips:
  - DATA: outlined, ink.
  - AI: filled, blue.
  - FORMULA: sand.
- The brief card uses the existing department briefing (`/api/advisory`). It gets chips "Gemini wrote it from these numbers" and "Gemini voice reads it" (`/api/advisory/{lgd}/audio`).
- Officer view: the **department dropdown becomes filter chips** above an action list, with a Track button per row. The list holds 7 actions with quantities; see `District.dc.html`. Track shows a toast with Undo and reuses `lib/tracker.ts`.
- The text on this screen in `Trace.dc.html` is illustrative. Use the real Gemini output.

**4. Farmer voice.** Spec: `prototypes/Voice.dc.html`. All 7 states: `VoiceFlow.dc.html`. Concept: `VoiceConcept.dc.html`.
- Phone screen with one 104 px hold-to-talk button. The states are:
  - **idle**: speaks a greeting, shows 3 example questions.
  - **listening**: live transcript, animated rings.
  - **confirm**: repeats back crop + district, big Yes / No buttons.
  - **thinking**: says "OK, let me check" at once.
  - **speaking**: picture card + captions highlighted line by line; Replay / Slower / Share.
  - **follow-up**: 2 suggestions + "talk to a person" (Kisan Call Centre 1800-180-1551).
  - **missed**: after a second miss, offers the call centre.
- Suggested backend: new `POST /api/voice/{lgd}`. It takes recorded audio (MediaRecorder) and sends it to Gemini (audio in), using the same function-calling tools as `/api/chat`. It returns `{heard, confirm_prompt, answer_text, audio}` and reuses the TTS path in `api/llm.py`. Keep the existing rate limiter.
- Numbers only from data. Advice lines should come from a reviewed list, not be invented by the model.
- Link it from the farmer bottom bar ("Ask" tab).
- The Hindi copy in the prototype needs a native-speaker check.

### Phase 2: only if there is time
- The per-control state spec (`States.dc.html`): hover, pressed, focus, working, done, unavailable for every control. Feedback rules:
  - Every press changes something on screen within 0.1 s.
  - Anything over 1 s says what it is doing in words.
  - Over 10 s, offer Stop.
  - Never clear typed text on an error.
- Farmer screens: `FarmerStart.dc.html` and `Farmer.dc.html`.
- Voice outside the app: missed-call line, WhatsApp, an opt-in call before sowing (`VoiceConcept.dc.html`). **Not for the hackathon build.**

## Constraints

- **Delete nothing** (the owner's standing preference). Stop using old components rather than removing them. If it helps, put the new UI behind a flag (e.g. `VITE_UI=v2`) for easy rollback.
- Keep the API contract backward compatible. Add endpoints; don't change existing response shapes.
- Respect the caveats in `README.md`: these are scenarios, not forecasts; TimesFM is display-only; the hindcast skill is modest. Every screen keeps the line "Scenarios built from past years, not exact forecasts."
- Accessibility:
  - Real `<button>`, `<a>` and `<label>` elements.
  - Touch targets of at least 44 px (56 px on farmer screens).
  - Text contrast at least 4.5:1 (the theme values pass).
  - Risk colours differ by lightness.
  - `prefers-reduced-motion` respected.
- Secrets: `.env` and `aibuildercup-*.json` are git-ignored. Keep it that way.

## Verifying

- `cd web && npm run build` (runs `tsc --noEmit` plus Vite).
- Run locally: `MOCK_LLM=1 uvicorn api.main:app --port 8080`, then click through `/how` → `/planner` → a district → the sources switch → `/farmer` voice.
- Compare against the prototypes side by side. Headline figures for Rabi 2026-27 with the current outlook:
  - 190 Act-now districts
  - 35.4 crore people
  - 2.7 crore children under five
  - Kalaburagi ranked #1, harvest −16%
  - pulses 3,356 t
