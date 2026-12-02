# Data contract — `artifacts/districts.json`

Array of objects, one per district polygon in `INDIA_DISTRICTS.geojson`, keyed by **`lgd`** (= `Dist_LGD`). Missing → `null`, never 0.

```jsonc
{
  "lgd": 486, "district": "Nandurbar", "state": "Maharashtra", "census11": "497",
  "centroid": [74.24, 21.37],
  "population_2011": 1648295, "population_2026": 1910000,
  "children_u5_est": 190000,
  "crops": {                                   // latest year with full coverage (APY 2022‑23 or UPAG)
    "year": "2022-23",
    "gross_cropped_area_ha": 512000,
    "top": [{"crop":"Jowar","share":0.22,"yield_t_ha":0.9}, ...],    // top 5 by area
    "groups": {"cereals":{"area_ha":..., "prod_t":...}, "pulses":{...}, "oilseeds":{...}, "millets":{...}, "cash":{...}},
    "foodgrain_prod_t": 310000,
    "simpson_div": 0.71, "top_crop_share": 0.22, "kharif_rabi_ratio": 2.1,
    "yield_cv10": 0.31,
    "irrigated_share": 0.14, "rainfed_share": 0.86,
    "small_marginal_share": 0.62
  },
  "food_balance": {
    "requirement_t": 341000,                   // pop_2026 × 180 kg cereal‑equivalent/yr (ICMR‑NIN)
    "edible_prod_t": 271000,                   // foodgrain × 0.875
    "self_sufficiency": 0.79,
    "pds_dependency": 0.41                     // PDS rice+wheat distributed (annual, latest) / requirement
  },
  "nutrition": {                               // NFHS, percentages
    "nfhs5": {"year":"2019-21","stunting":...,"wasting":...,"underweight":...,"child_anaemia":...,"women_anaemia":...,"women_bmi_low":...},
    "nfhs6": {"year":"2023-24", ...}           // null if missing
  },
  "climate": {
    "jjas_normal_mm": 820,
    "jjas_anomaly_pct": {"2014":-18,"2015":-27,"2023":-9, ...},   // 2000‑2025 (IMD)
    "elnino_mean_anomaly_pct": -16, "neutral_mean_anomaly_pct": 2, "lanina_mean_anomaly_pct": 9,
    "tmax_anomaly_c": {"2015":0.8, ...},
    "clim_vuln_index": 0.61,                   // IDP/DST composite 0‑1 if present
    "live": {"ndvi_anom": -0.08, "chirps_30d_anom_pct": -22, "wn_10d_rain_mm": 14, "as_of":"2026-10-17"}   // optional
  },
  "yield_sensitivity": {                       // deviation from trend, El Niño‑deficit years vs neutral
    "foodgrain_elnino_pct": -14, "n_elnino_years": 5,
    "by_group": {"cereals":-12,"pulses":-21,"oilseeds":-18,"millets":-6}
  },
  "risk": {
    "neutral":  {"score":31,"band":"low","exposure":0.2,"sensitivity":0.6,"capacity":0.4,"expected_yield_shock_pct":-2,"drivers":[{"name":"rainfed_share","contrib":0.18}, ...]},
    "elnino":   {"score":78,"band":"high", ...},
    "elnino_strong": {...}
  },
  "hindcast": {"2015": {"predicted_score":74, "actual_foodgrain_yield_dev_pct":-23}, "2014":{...}, "2023":{...}}
}
```

`artifacts/kpis.json`: `{ "as_of", "enso": {"state":"El Niño","nino34":2.1,"p_historic_ond":0.83,"source":"NOAA CPC 2026-10-08"}, "central_pool": {"date","rice_lmt","wheat_lmt","total_lmt","norm_lmt","months_of_offtake"}, "scenario_counts": {"elnino":{"high":..,"medium":..,"low":..}}, "people_in_high_risk": ..., "children_u5_in_high_risk": .. }`

`artifacts/timeseries/{lgd}.json`: `{ "yield": {"foodgrain_t_ha": {"2000":..}, "by_group": {...}}, "rain_jjas_mm": {...}, "oni_phase": {"2000":"La Niña", ...}, "nfhs": [...], "pds_monthly": [{"date","rice_t","wheat_t"}] }`

Scenario definitions: `neutral` = climatology; `elnino` = district El Niño‑year mean anomaly, weighted by CPC probabilities; `elnino_strong` = mean of 2002/2009/2015 analogs.
Risk bands: score ≥ 67 high, 34‑66 medium, < 34 low (tertiles of elnino scenario fixed as thresholds so scenarios are comparable).

## Addendum A — actions (pre‑positioning planner)
Each `risk.{scenario}` object also carries an `actions` block (computed deterministically in 04_risk.py; null where inputs missing):
```jsonc
"actions": {
  "grain_preposition_t": 41000,        // max(0, deficit_t_scn − deficit_t_neutral): extra rice/wheat/millet to pre‑position via PDS/OMSS
  "pulses_preposition_t": 3100,        // pulses_prod × |pulses shock| × 0.875
  "anganwadi_children": 91000,         // children_u5_est × stunting% (NFHS‑6 else 5) — supplementary‑nutrition top‑up target
  "women_anaemia_target": 310000,      // women 15‑49 ≈ pop_2026 × 0.26 × women_anaemia%
  "seed_bank_ha": 88000,               // 0.2 × rainfed_share × gross_cropped_area_ha, only if band ≠ low — short‑duration/millet seed
  "mgnrega_persondays": 5265486,       // v8: work-days to keep ready this year = district normal NREGA year (MoRD MIS, median FY 2018-19/19-20/22-23/23-24) + nrega_extra_pd; only if band == high
  "nrega_extra_pd": 11576,             // v8 (additive): part above a normal year = normal year × fitted response (%/1 % harvest loss) × annual harvest loss vs neutral
  "pmfby_gap_farmers": 120000,         // max(0, holdings_est − pmfby_farmers) if both known
  "fodder_flag": true,                 // band high and millets/cash share > 0.3
  "lead": {"rabi_2026_27": "by 2026-11-15", "kharif_2027": "by 2027-05-15"},
  "priority_rank_state": 3, "priority_rank_national": 41
}
```
`artifacts/actions_{scenario}.csv` — flat table (state, district, lgd, score, band, the fields above) for download.
`artifacts/kpis.json` adds `actions_total` per scenario (sums of the above) and `top_states` (sum grain_preposition_t by state, top 10).

## Addendum B — API additions
- `GET /api/actions?scenario=&state=&band=&format=json|csv` → ranked rows (from actions_{scenario}.csv) and `kpis.actions_total`.
- `POST /api/state_brief` {state, scenario} → Gemini markdown: state‑level pre‑positioning plan (top districts, quantities, timeline, who does what: Food & Civil Supplies, WCD/ICDS, Agriculture, Rural Development/MGNREGA, Health).
- `POST /api/advisory/{lgd}/audio` {language, scenario} → audio/wav (or mp3) of the farmer advisory, generated with Gemini TTS (`gemini-2.5-flash-preview-tts`, `response_modalities=["AUDIO"]`, voice e.g. "Kore"; PCM 24 kHz → wrap as WAV). Cache to artifacts/_audio_cache/{lgd}_{lang}_{scenario}.wav. 503 if no key; with MOCK_LLM=1 return a 1‑second silent WAV.

## Addendum C — personalised advisories
`POST /api/advisory/{lgd}` body gains optional fields (all strings; defaults in brackets):
```jsonc
{
  "audience": "farmer" | "official",
  "language": "en|hi|mr|te|bn|ta|kn|gu|or",
  "scenario": "neutral|elnino|elnino_strong",
  // farmer profile (audience=farmer)
  "profile": {
    "holding": "marginal" | "small" | "medium_large",        // <1 ha, 1-2 ha, >2 ha  [small]
    "water":   "rainfed" | "partial" | "irrigated",          // [rainfed]
    "crop":    "<one of district top crops or 'other'>",     // main kharif/rabi crop  [district top crop]
    "livestock": true | false,                               // [false]
    "tenant":  true | false                                  // sharecropper/tenant → insurance & credit caveats [false]
  },
  // official role (audience=official)
  "department": "collector" | "food_civil_supplies" | "agriculture" | "wcd_icds" | "rural_development" | "health" | "animal_husbandry"   // [collector]
}
```
Response unchanged (`{markdown, model, grounding, cached}`); grounding gains `profile`/`department`. Cache key includes them. `/api/advisory/{lgd}/audio` accepts the same `profile` + `language`.

Department focus (prompt must tailor sections + the 5 actions to the mandate; cite the same evidence):
| department | lens | action menu |
|---|---|---|
| collector | whole picture, coordination, timeline | all, prioritised |
| food_civil_supplies | PDS allocation/offtake, pds_dependency, grain_preposition_t, OMSS, storage | advance lifting, FPS stock checks, inter-district movement, price monitoring |
| agriculture | crop mix, rainfed share, β, seed_bank_ha, PMFBY gap, contingency plan | seed banks, short-duration varieties, sowing advisories, PMFBY drive, KVK demos |
| wcd_icds | stunting/wasting/underweight, anganwadi_children, THR, growth monitoring | THR front-loading, SAM screening, hot-cooked meals, VHSND |
| rural_development | mgnrega_persondays, water conservation, migration risk | work-demand surge, farm ponds/bunds, drought-proofing, wage timeliness |
| health | child + women anaemia, low BMI, diarrhoea/heat season | IFA/deworming camps, SAM referral, heat/water advisories |
| animal_husbandry | fodder_flag, millet/cash share, livestock density if known | fodder banks, cattle camps, silage, vaccination |

Farmer profile effects: marginal + rainfed → zero-cost practices, PDS/MGNREGA linkages, intercropping; medium_large + irrigated → protective-irrigation scheduling, crop diversification, water budgeting; livestock → fodder/pasture + dual-purpose crops (jowar/bajra); tenant → PMFBY needs land record/consent, note alternatives; crop → specific substitution/variety advice for that crop (e.g. paddy→short-duration varieties or shift to millets; cotton→intercrop pulses; soybean→moong/urad in delay).

## Addendum D — extra sources (artifacts/extra_district.parquet, keyed by lgd)
- `price_volatility_idx` (0-1 rank), `price_elnino_spike_pct` (ICRISAT farm-harvest prices: mean % change in El Niño years vs trend for the district's main foodgrain), `price_series_json`
- `poshan_underweight_pct`, `poshan_stunted_pct`, `poshan_wasted_pct`, `poshan_as_of` (latest month, Poshan Tracker) — live malnutrition
- `gw_premonsoon_depth_m`, `gw_decline_10y_m_per_yr`, `gw_stress_idx` (0-1 rank) — groundwater resilience
- `coc_json`: state×crop cost of cultivation + value for the district's top crops (for farmer economics in Gemini)
Risk model: add `price_spike_risk` (weight 0.10 inside exposure, renormalise), `groundwater_stress` (0.10 inside sensitivity), prefer Poshan live underweight as an extra capacity term (0.10) when present. Drivers get labels. Export into SCHEMA blocks: `markets`, `groundwater`, `nutrition.poshan_live`, `crops.economics`.

## Addendum E — model ensemble block (per district)
```jsonc
"models": {
  "expected_shock_source": "ensemble",            // what risk.*.expected_yield_shock_pct now uses
  "by_scenario": {"elnino": {"analog": -2.8, "lgbm": -6.5, "ensemble": -4.7, "spread": 5.1}, "neutral": {...}, "elnino_strong": {...}},
  "weights": {"analog": 0.48, "lgbm": 0.52},
  "skill": {"lgbm_rho_loyo": 0.31, "analog_rho_loyo": 0.08, "lgbm_mae": 16.1, "analog_mae": 17.7, "zero_mae": 17.0},
  "timesfm": {"jjas2027_anom_pct": -7.8, "p10": -20.1, "p90": 3.2, "variant": "TimesFM 3.0 + ONI covariate", "district_skill": "none (ρ≈0 vs history); national signal only"}
}
```
`hindcast[year]` gains `predicted_shock_lgbm_oos_pct` (leave-year-out LightGBM prediction for that district-year) and `kpis.hindcast[year]` gains `rho_lgbm_oos`, `rho_analog_oos`, `gap_lgbm_oos`; existing `spearman_rho` is relabelled in UI as "in-sample analog".
`kpis.models` = the skill table + weights + TimesFM national summary.

## Addendum F — seasons & outlook (every year, every season)
The product is a standing early-warning system. Each run is stamped with an `outlook` and scores **two seasons**:
```jsonc
"kpis.outlook": {
  "as_of": "2026-10-17",
  "seasons": [
    {"id": "rabi_2026_27", "label": "Rabi 2026-27", "sowing": "2026-10-15..2026-12-15", "harvest": "2027-03..2027-04", "status": "sowing_now"},
    {"id": "kharif_2027", "label": "Kharif 2027", "sowing": "2027-06..2027-07", "harvest": "2027-10..2027-11", "status": "upcoming"}
  ],
  "enso": {"state": "El Niño", "nino34": 2.1, "source": "NOAA CPC 2026-10-08",
           "p_by_season": {"rabi_2026_27": {"elnino": 1.0, "neutral": 0.0, "lanina": 0.0}, "kharif_2027": {"elnino": 0.61, "neutral": 0.33, "lanina": 0.06}}},
  "default_scenario": {"rabi_2026_27": "elnino", "kharif_2027": "elnino"},
  "refresh": {"enso": "monthly (pipeline/08_enso_status.py)", "live_layers": "daily (05_gee_live.py)", "crops": "annual (DES/UPAG release)", "nutrition": "NFHS round / Poshan monthly"}
}
```
Scenario ids are now `season × phase`: `rabi_2026_27:{lanina,neutral,elnino,elnino_strong}` and `kharif_2027:{lanina,neutral,elnino,elnino_strong}`; plus `current` = probability-weighted mix per season. `risk` object keys use `"<season>:<phase>"`, and for backward compatibility the old keys `neutral|elnino|elnino_strong` remain as aliases of `kharif_2027:*`.

Season physics:
| season | exposure drivers | analog β target | LightGBM target |
|---|---|---|---|
| kharif | JJAS anomaly, dry spells, onset, JJAS tmax | kharif-season foodgrain yield deviation (season column in APY/UPAG) | same |
| rabi | OND anomaly (residual soil moisture), Feb–Mar tmax anomaly (terminal heat), groundwater stress, previous kharif deviation (income/seed carry-over) | rabi-season foodgrain yield deviation (wheat, gram, rabi rice, mustard, barley) | same features |

ENSO phase analogs (monsoon-year): El Niño 2002/04/06/09/15/18/23; La Niña 2000/07/10/11/20/21/22; strong El Niño 2002/09/15. La Niña for kharif = excess-rain/flood exposure where the district's La Niña anomaly is > +15 % **and** yield β in La Niña years is negative (flood-prone districts); otherwise benign.
Rabi El Niño effect = warm, dry winter: use El Niño-year OND anomaly and Feb–Mar tmax anomaly; β from rabi yields in those years.

Actions per season: rabi → timely sowing before 15 Nov, heat-tolerant/early wheat varieties, 1–2 protective irrigations at crown-root/grain-filling, groundwater budgeting, PDS wheat lifting; kharif → existing menu (seed banks, onset, millets/pulses, MGNREGA, fodder). `actions` now carries `season` and the `lead` dates per season.

`kpis` gains `by_season_scenario[season][phase]` (counts, people, children, shock) and keeps `by_scenario` as the kharif alias.
UI: top bar gets a **Season** selector (Rabi 2026-27 · Kharif 2027) and a Scenario selector with four phases + "Current outlook (ENSO-weighted)"; the ENSO chip shows phase probabilities for the selected season; copy says "early warning for the coming season" with the El Niño headline as this season's situation.

## Addendum G — imputation flags
Every numeric field that was imputed is accompanied by a sibling in `data_quality.imputed` map: `{"<dotted.path>": "<source>"}` e.g. `{"nutrition.nfhs6.stunting": "state_median", "markets.price_volatility_idx": "neighbours_knn", "population_2026": "ee_worldpop", "risk.rabi_2026_27:elnino": "neighbours_exposure"}`. `data_quality.imputed_count` = number of entries. The `risk.*.band` for a district whose exposure was imputed is still a real band, with `risk.*.imputed = true`. Districts that still cannot be estimated keep band `no_data`.

## Addendum H — history mode
`GET /api/history` → `{"years": [2003..2024], "enso": {year: {"phase": "El Niño", "oni_jja_son": 1.2, "all_india_jjas_anom_pct": -12.7, "headline": "Deficit monsoon (−12 %) under El Niño; foodgrain yields −6 % vs trend"}}}`
`GET /api/history/{year}` → `{"year": 2015, "enso": {...}, "districts": {lgd: {"rain_anom_pct": -17.2, "ond_anom_pct": ..., "yield_dev_pct": -26.6, "tool_score": 77.6, "tool_band": "high", "lgbm_oos_shock_pct": -11.9, "warned": true, "nfhs_round": "NFHS-4 (2015-16)", "stunting": 45.8}}}`
- `tool_score`/`tool_band`: the hindcast score (same formula as today, that year's actual rainfall as the scenario; structural terms as of today — stated). Available for 2003–2024 (extend 04_risk hindcast loop to all years; cheap).
- `lgbm_oos_shock_pct`: leave‑one‑year‑out LightGBM prediction (artifacts/_ml_loyo_preds.parquet).
- `warned`: tool_band in (medium, high) and yield_dev_pct ≤ −5.
- Files: `artifacts/history/index.json`, `artifacts/history/{year}.json` (≤ 150 KB each). 
UI (History mode in the header, next to Season): year slider + play; layer picks: *What happened: monsoon* · *What happened: harvest* · *What the tool would have said* · *Hit / miss* (green = warned & loss, red = missed loss, grey = no loss); ENSO phase + headline for the year; click district → Trends tab with that year highlighted. Farmer view: "In past El Niño years here…" sentence from the same data.

## Addendum I — feedback round 2 (season crops, season outlook, tracker)
Per district:
```jsonc
"crops.by_season": {
  "kharif": {"top": [{"crop":"Cotton","share":0.37,"yield_t_ha":0.2}, ...], "source": "apy_season_labels" | "crop_calendar"},
  "rabi":   {"top": [{"crop":"Wheat", ...}], "source": ...}
},
"season_outlook": {                       // per season id, per phase (lanina/neutral/elnino/elnino_strong/current)
  "kharif_2027": {"elnino": {"rain_anom_pct": -12, "rain_window": "Jun–Sep", "p_deficit_gt10": 0.71, "tmax_anom_c": 0.6, "heat_window": "Jun–Sep", "onset_delay_days": 6, "timesfm_rain_anom_pct": -5.5, "timesfm_p10": -38, "timesfm_p90": 27, "plain": "Weak monsoon likely: about 12 % less rain than normal, 7 in 10 chance of a serious deficit"}, "current": {...}, ...},
  "rabi_2026_27": {"elnino": {"rain_anom_pct": -8, "rain_window": "Oct–Dec", "tmax_anom_c": 0.9, "heat_window": "Feb–Mar", "plain": "Dry, warm winter very likely: less Oct–Dec rain and hotter Feb–Mar"}, ...}
}
```
`kpis.season_outlook_national[season][phase]` = cropped-area-weighted means of the same fields + `plain`.
Plain phrasing rule (farmer-facing): probability ≥ 0.8 → "very likely", 0.5–0.8 → "likely", else "possible"; El Niño + kharif → "weak monsoon", El Niño + rabi → "dry, warm winter", La Niña + kharif → "heavy rain / flooding", neutral → "near-normal season".
Text: every "MGNREGA" becomes "NREGA" in labels, prompts, CSV headers (keep JSON field names).
Action tracker (web, localStorage for the prototype): `annadrishti.tracker[lgd]` = list of {id, action, dept, due, status: planned|in_progress|done, note, updated_at}; seeded from the district's action card; CSV export; summary counts on the planner.

## Addendum J — redesign endpoints (Nov 2026, additive; existing shapes unchanged)

### `POST /api/chat/stream` (Server-Sent Events)
Same request body as `/api/chat` (`messages, scenario, lgd?, role?, language?`). Response `text/event-stream`, events:
```
event: step   data: {"n":1,"kind":"tool_call","tool":"rank_districts","args":{"metric":"pulses_preposition_t","scenario":"rabi_2026_27:current","top_n":8},"label":"Ranking districts by pulses to move"}
event: step   data: {"n":1,"kind":"tool_result","tool":"rank_districts","summary":"8 districts","lgds":[...]}
event: step   data: {"n":2,"kind":"model","label":"Writing the answer"}
event: answer data: {"reply":"<markdown>","citations":[lgd,...],"model":"gemini-3.8-flash","memo":{"sentence":"...","table":{"columns":[...],"rows":[[...]]} | null,"source":"District data: <tools used>"}}
event: error  data: {"error":"..."}
event: done   data: {}
```
`memo` is derived server-side from the tool results (table rows come from tool output, never from model text). The client can abort the fetch (Stop). Rate limiting identical to `/api/chat`.

### `POST /api/voice/{lgd}` (multipart or JSON)
Request: `audio` (webm/ogg/wav, ≤ 60 s, ≤ 2 MB) **or** `text` (typed fallback), plus `language` (default `hi`), `scenario` (default the season's `current`), `stage` = `ask` | `confirm_yes` | `confirm_no`, `session` (opaque id echoed back).
Response JSON:
```jsonc
{ "session": "...", "stage": "confirm" | "answer" | "missed" | "handoff",
  "heard": "मेरे गेहूँ के लिए क्या करूँ, कलबुर्गी",          // transcript of the audio
  "intent": {"crop": "Wheat", "district_lgd": 571, "question_type": "sowing"},
  "confirm_prompt": "आप कलबुर्गी में गेहूँ के बारे में पूछ रहे हैं, सही?",   // when stage=confirm
  "answer_lines": ["...", "..."],      // ≤ 4 short lines, from the reviewed advice list + district data
  "picture": "sow_on_time" | "save_water" | "insurance" | "dry_spell" | "heat" | null,
  "followups": ["...", "..."],
  "audio_b64": "<wav base64>" | null,  // TTS of confirm_prompt or answer_lines
  "handoff": {"label": "Kisan Call Centre", "phone": "1800-180-1551"} | null,
  "misses": 0 }
```
Advice lines come from `api/advice_lines.py` (a reviewed, versioned list keyed by crop × season × hazard × language) with numbers filled from the district data; Gemini only classifies intent, picks lines and phrases the confirm question. Second consecutive miss → `stage: "handoff"`.

## Addendum K — live voice conversation (Gemini Live, native audio)
Model: `gemini-live-2.5-flash-native-audio` on Vertex AI, location **us-central1** (env `LIVE_MODEL`, `LIVE_LOCATION`; `global`/`asia-south1` return 1008 for this project). Verified 2026-11-30: tool calling + native speech in hi-IN / mr-IN / te-IN, ~4 s to first audio including one tool round trip.

### `WS /api/live/{lgd}?language=hi&scenario=<key>`
Browser never talks to Gemini directly; the server proxies (credentials stay server-side).
Client → server (JSON text frames unless noted):
- binary frame: 16-bit PCM mono **16 kHz** little-endian mic audio, ~40–100 ms per frame
- `{"type":"text","text":"..."}` typed turn (fallback)
- `{"type":"end"}` hang up
Server → client:
- `{"type":"ready","session":"...","language":"hi","district":"Kalaburagi","max_seconds":300}`
- binary frame: 16-bit PCM mono **24 kHz** model speech
- `{"type":"heard","text":"...","final":bool}` farmer's words (input transcription)
- `{"type":"said","text":"...","final":bool}` agent's words (output transcription, for captions)
- `{"type":"step","tool":"farmer_advice","label":"Looking up advice for gram in Kalaburagi"}` when a tool runs
- `{"type":"interrupted"}` farmer barged in → client must stop playback immediately and flush its queue
- `{"type":"turn_done","grounded":true|false,"unverified_numbers":["40"]}` after each agent turn: every number in the agent's transcript is checked against the tool results of the session; any number not found is listed (UI shows "Please verify: this number was not from the data")
- `{"type":"handoff","label":"Kisan Call Centre","phone":"1800-180-1551"}` when the model calls `handoff` or the session ends abnormally
- `{"type":"error","error":"...","fallback":"push_to_talk"}` then close (quota 429/1008, auth, timeout) → UI switches to the existing `/api/voice` flow
- `{"type":"ended","reason":"user"|"timeout"|"limit"}`

Tools available to the live model (server executes, results sent back as tool responses): `get_outlook(lgd?, season?)` (season_outlook plain + rain/heat numbers), `farmer_advice(crop?, question_type, holding?, water?)` → **reviewed lines from `api/advice_lines.py`** filled from district data (the model must speak only these lines, paraphrasing allowed, no new numbers), `get_district_summary(lgd?)` (band, rank, harvest change, stunting), `handoff(reason)`.
System instruction: plain, warm, short (≤ 2 sentences per turn), the farmer's language, ask one clarifying question at a time (crop, district), never invent numbers or advice not returned by a tool, offer the Kisan Call Centre for anything outside farming advice or after two misunderstandings, always end with a short safety line ("This is an early warning from past years, not a certain forecast").
Limits: max 5 min per session, 1 concurrent session per IP, 6 sessions/hour per IP, global `LIVE_DAILY_MINUTES` (default 120). Counted in `/api/health` (`live_minutes_today`). MOCK_LLM: server plays a canned scripted exchange (no Gemini) with real tool results so the UI can be built offline.

## Addendum L — rainfall regime shift (v7 model, Nov 2026; additive fields)
Per district, new block `climate.rain_shift`:
```jsonc
"rain_shift": {
  "jjas_trend_pct_decade": 23.0,        // Sen slope 2000-2025, % of the long-run mean per decade
  "jjas_trend_p": 0.01,                 // Mann-Kendall p-value
  "significant": true,                  // p < 0.05
  "direction": "wetter" | "drier" | "no clear change",
  "normal_fixed_mm": 412,               // 2000-2024 mean (old baseline)
  "normal_now_mm": 498,                 // trend-adjusted normal for the coming season (what "normal" means now)
  "ond_trend_pct_decade": 8.1, "ond_significant": false,
  "elnino_response": {
    "raw_pct": -14.2,                   // old: plain mean of the district's El Niño years
    "pooled_pct": -9.8,                 // new: shrunk toward the region/state, recency-weighted, 1991-2023 El Niño years
    "consistency": "consistent" | "mixed" | "inconsistent",   // sign agreement across past El Niño years
    "n_years": 10,
    "early_pct": -18.0, "late_pct": 2.1 // 1991-2009 vs 2014-2023 means, for the explanation
  },
  "plain": "Rain here has risen about 23 % per decade since 2000; past El Niño years were mixed for this district."
}
```
`risk[key].rain_anomaly_pct` and `season_outlook[..].rain_anom_pct` are now relative to `normal_now_mm` (moving baseline) — field names unchanged. `models` gains `version: "v7"` and `skill_v6_vs_v7` (pooled and per-year out-of-sample ρ/MAE). `kpis.model_change` summarises headline numbers v6 → v7 per season/phase. `data_quality` gains `elnino_response_consistency` (copy of the label) so the UI can say "uncertain".

## Addendum M: automatic language and agent-led calls (additive)

**WS `/api/live/{lgd}`**
- `language=auto` (new value) with optional `hint=<lang>`: the session starts in `hint` (default `hi`) and then follows the
  language the farmer speaks. Detection is deterministic (`api/langdetect.py`: script, then Hindi/Marathi marker words) on
  the input transcript or typed text. Fixed languages behave as before.
- `ready` gains `auto: bool`.
- New frame `{"type": "language", "language": "<code>"}`: sent when auto mode switches language. Clients switch their UI.
- New frame `{"type": "suggestions", "items": [str, ...]}` (≤3): reviewed follow-up questions after `farmer_advice`, in the
  advice language. Clients show them as tappable questions.
- The agent speaks first: on connect the server sends a hidden opening turn; the agent greets, gives the season's main
  point from `get_outlook` and asks one question. Its first frames are therefore `step`/`said`/`turn_done` before any `heard`.
- In auto mode every tool result also carries `reply_language` and `language_note`.

**POST `/api/voice/{lgd}`**
- `language=auto` (new value) with optional `hint`. The reply language is detected from the transcript (`heard`); lines exist
  for en/hi/mr/te, other detected languages get English lines. The response `language` field says which was used, and
  `confirm_yes`/`confirm_no` reuse the language of the question.

## Addendum N — Distress support in the live voice call; shorter department brief (Dec 2026)

**Live call (`WS /api/live/{lgd}`), additive.**
- New tool `offer_support(reason?)`. The agent asks once per call, gently, whether the season is putting a heavy load
  on the family; on yes, or whenever the farmer mentions heavy losses, unpayable debt, hunger, hopelessness or
  self-harm, it calls the tool and speaks the returned `say` text. Distress never goes to `handoff`.
- New server frame, sent right after that tool runs:
  `{"type": "support", "items": [{"id": "kcc", "label": "...", "phone": "1800-180-1551"},
  {"id": "telemanas", "label": "...", "phone": "14416"}, {"id": "emergency", "label": "...", "phone": "112"}]}`.
  Clients that do not know the frame ignore it. The web client shows the items as call buttons.
- Helplines are national and free (Kisan Call Centre, Tele-MANAS, 112). The data has no district office directory;
  the Kisan Call Centre is the route to the district agriculture office.

**`POST /api/advisory` (audience `official`), response shape unchanged.** Prompt `p3` (new cache keys): sections are
`## Top 3 areas to focus` → `## Suggested actions` (five, from the department menu; quantities only from
`risk.<scenario>.actions`; dates past TODAY read "now (was due …)") → `## Tell the public` + one italic caveat line,
≤230 words. Removed: "Why this district is flagged" (the district tiles show it) and the Collector's
"Cross-department timeline" table (its rows were the generic department menu, not district data).

## Addendum O — NREGA work-days from NREGA records (v8, Dec 2026)

`risk.<key>.actions.mgnrega_persondays` keeps its name and type; its meaning changes from a population formula to
"NREGA work-days to keep ready this year" = the district's own normal NREGA year + `nrega_extra_pd` (new, additive).
Source: Ministry of Rural Development, *District-wise MGNREGA Data at a Glance* (data.gov.in resource
ee03643a-ee4c-48c2-ac30-9f2ff26ab722), full-year (March) person-days, FY 2018-19 to 2023-24; normal year = median of the
non-COVID years. 731 of 753 districts have a baseline; national baseline 294.0 crore person-days a year
(official FY totals 2023-24: ~309 crore; 2024-25: ~291 crore). Drought response, district + year fixed effects, COVID years
dropped, harvest anomaly vs the district trend: 0.107 % more work per 1 % harvest loss (SE
0.101; n = 2533 district-years) — not distinguishable from zero, consistent with budget-limited
work provision; so the extra is small. Old v7 formula (pop × agri share × 0.4 × 50 × rainfed share) overstated need ~5×
(254 crore for one Rabi season). Pipeline: `03d_nrega.py` → `04_risk.py` → `06_export.py`; report `artifacts/_nrega_report.json`.

## Addendum P — evaluation fixes (v9, Dec 2026; no field added or removed)

No response shape changes. Values change as follows (details: `docs/RISK_MODEL.md` §13, evidence: `docs/BENCHMARKS.md`).

- `models.weights` / `models.weights_rabi` and `kpis.models.*.weights`: now stacked weights (non-negative least squares
  on leave-one-year-out predictions) instead of 1/MAE. Current values: analog 0.0, lgbm 1.0. Clients must not assume
  both weights are positive.
- `risk.<key>.expected_yield_shock_pct` therefore equals the LightGBM member; `expected_yield_shock_analog_pct` is
  unchanged in meaning and remains the "past El Niño years" explanation.
- Rabi model features (`kpis.models.rabi.feature_importance_gain_pct`) may now include `cwx_*` names (crop-specific
  water / heat features). The object is a name → percent map as before.
- `data_quality.imputed` may carry a new source tag, `parent_minus_split_children`, on `population_2011`,
  `population_2026` and `children_u5_est` for 16 districts that were split after 2011. The web app shows unknown tags as
  plain words, so no client change is needed.
- `ml_ensemble*.parquet` column `analog_weight_halved` is now always false; meta files gain `weights_method`,
  `weights_inv_mae`, `weights_nested_analog_by_year` and (rabi) `cropwx`.
- `climate.live.wn_10d_tmax_c` is now always `null` (the field stays). Checked against IMD it ran about 3.5 °C cold and
  is not a daily maximum (`artifacts/benchmarks/weathernext.json`); the district tile then shows rain only.
  `climate.live.wn_10d_rain_mm` is floored at 0.

## Addendum Q — 7-day outlook from ECMWF open data via Open-Meteo (v10, Dec 2026; additive)

`climate.live` gains `fc_7d_rain_mm` (headline model), `fc_7d_rain_mm_ifs`, `fc_7d_rain_mm_aifs`, `fc_7d_tmax_c` (null
unless the benchmark rule allows it), `fc_model` ("ifs" | "aifs"), `fc_label` ("forecast" | "indicative"), `fc_as_of`,
`fc_window` [first day, last day]. `wn_10d_rain_mm` and `wn_10d_tmax_c` stay in the shape and are null. `kpis` gains
`short_range_forecast` {as_of, window, days, source, attribution, attribution_url, licence, models, headline_model, label,
temperature_shown, point, benchmark}. Wherever the number is shown the credit "Weather data by Open-Meteo.com" must be
visible. Source file: `artifacts/forecast_live.json` (`pipeline/05c_openmeteo_live.py`, daily).

## Addendum R — voice agent tools, profile frame, multi-crop profile (v10; additive)

See `docs/SCHEMA_ADDENDUM_R_DRAFT.md` for the full text. Summary: WS `/api/live/{lgd}` may send a new frame
`{"type":"profile","crops":[...],"stage","water","holding","worry"}`; `step` frames may name the new tools
(`remember_farmer`, `get_crop_facts`, `get_weather_now`, `get_season_risk`, `get_actions`, `get_past_years`,
`get_water_and_markets`, `search_knowledge`); `FarmerProfile` accepts optional `crops: string[]` (max 5; `crop` still
works). Knowledge base: `api/kb/*.json`, served only through `search_knowledge`.

## Addendum S — confidence and reasons (v10; additive)

`risk[key].confidence` = {level: "high"|"medium"|"low", band_stability: 0..1, margin, nearest_line: "watch"|"act_now",
side: "above"|"below", model_agreement: "agree"|"differ"|null, data_flags: object, reasons: string[]};
`risk[key].actions_why` = {<action>: {why: string}}; `kpis.confidence_meta` = {definitions, level_rule, season_note,
n_perturb, action_formulas, source}. Built by `pipeline/19_confidence.py` (run after `04_risk.py`, then `06_export.py`).
Confidence is the stability of the band under re-weighting, not a probability of harvest loss.

`kpis.actions_total_why[<scenario key>][<action>]` = {why: string, n_districts, top_states: string[], top_states_share_pct}: one sentence on how each national "What to prepare" total is worked out (method text plus computed district count and top states), shown under the totals on the India page.
