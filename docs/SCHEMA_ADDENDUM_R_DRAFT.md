# Addendum R (draft): counselling voice agent, multi-crop, knowledge base

All changes are additive. Existing tools, response shapes and WebSocket frame types are unchanged.

## R1. New Gemini Live tools (`api/live_tools.py`, declared in `api/live.py`)

All are read-only. Results are compact JSON, remembered for the grounding check (`check_grounding`) like every other tool.
Each carries pre-rounded `*_rounded` numbers, a plain-language `say_hint`, and a `note` when data is missing. When the
farmer profile is non-empty, every result (except `remember_farmer`, `offer_support`, `handoff`) also carries
`farmer_profile`.

| tool | args | main result fields |
|---|---|---|
| `remember_farmer` | `crops: string[]` (max 5), `stage: planning\|sown\|mixed`, `water: string`, `holding: string`, `worry: string` | `profile{crops,stage,water,water_class,holding,worry}`, `still_to_ask[]`. Merges with earlier calls. Also emits the `profile` frame. |
| `get_crop_facts` | `crops: string[]` (default: profile crops, else top 3 of the season) | `crops[]{crop, in_district_main_crops, seasons{kharif\|rabi{rank_in_season, of_season_crops, area_share_percent(_rounded), area_ha, yield_t_ha}}, district_irrigated_share_percent_rounded, economics{year,cost_c2_per_ha,value_per_ha,margin_per_ha,yield_q_ha}, group, group_harvest_change_in_past_el_nino_years_percent, say_hint}`, `note`. |
| `get_weather_now` | none | `rain_last_30_days{mm,vs_normal_percent(_rounded),direction}` (CHIRPS), `rain_next_7_days{mm,ifs_mm,aifs_mm,label,window,issued,source}` (ECMWF IFS/AIFS via Open-Meteo; `forecast_caution` unless `label == "forecast"`), `vegetation`, `soil_moisture`, `say_hint`. |
| `get_season_risk` | none | `call` (Act now / Watch / Low risk), `say_plain`, `score_out_of_100`, `rank`, `districts_ranked`, `model_expected_harvest_change_percent`, `past_el_nino_years_harvest_change_percent` (+ `_rounded`, `_direction`), `why_top_reasons[]` (top 3 driver labels), `confidence{level,band_stability,band_stability_percent_rounded,margin,nearest_line,side,model_agreement,reasons[],what_it_means}` or `{"available": false}`, `confidence_say_hint`, `how_it_did_in_past_bad_years` (from `kpis.confidence_meta.season_note[kind].text` when present). |
| `get_actions` | none | `actions[]{action, quantity, unit, for, why, why_source?}` from `risk[key].actions` (only values > 0) with `why` from `risk[key].actions_why[action].why`, else a reason derived from the record's own expected harvest change and top driver (`why_source: "derived from the district's own numbers"`); `lead_dates`, `priority_rank_in_state`. |
| `get_past_years` | `crop?` | `years[]{year, enso_phase?, rain_vs_normal_percent, foodgrain_yield_vs_trend_percent, ...}` (hindcast + history year file), `crop_group_in_past_el_nino_years`, `foodgrain_in_el_nino_years_percent`. Yields are for all foodgrains, not per crop. |
| `get_water_and_markets` | none | `groundwater{premonsoon_depth_m, decline_m_per_yr, stress_index_0_to_100, as_of_year}`, `prices{crop, price_change_in_past_el_nino_years_percent, price_volatility_index, note}` (no daily mandi prices), `food_balance{self_sufficiency_ratio, share_depending_on_pds_percent_rounded}`. |
| `search_knowledge` | `query` (required), `crop?`, `topic?` | `results[]{id,crop,topic,stage,text,source,source_url,review_status}` (top 4), `instruction`, `note` when no hit. |
| `farmer_advice` (extended) | adds `crops: string[]` (max 5); `crop` still accepted; profile crops used when none passed | unchanged fields describe the first crop (`crop`, `advice_lines`, `followup_questions`). With more than one crop also `crops[]`, `shared_lines[]`, `per_crop[]{crop, advice_lines[]}`. |

Confidence wording (per the coordinator): it is how steady the band is when the score's weights are varied plus whether the
model and the past El Nino average agree. It is not the probability of a bad harvest.

Tone: the system instruction forbids "risk / danger / threat" (and Hindi/Marathi equivalents) in speech; the tools return
`say_plain` ("needs attention this season", "worth keeping an eye on", "looks comfortable").

## R2. New WebSocket frame

`{"type":"profile","crops":["Wheat","Gram"],"stage":"planning"|"sown"|"mixed"|null,"water":string|null,"holding":string|null,"worry":string|null}`

Sent right after the `step` frame of every `remember_farmer` call, carrying the full merged profile (not a delta). `crops`
is always an array. `step` frames for the new tools use tools names above; `STEP_LABELS` gives readable labels. The mock
path (`MOCK_LLM=1`) emits `profile` when the typed text names a crop.

## R3. `crops` on the farmer profile (`FarmerProfile`)

`profile.crops?: string[]` (max 5 items, each max 40 chars, same pattern as `crop`). When present it wins over `crop`,
and `crop` in the resolved profile (`grounding.profile`) is its first item. `grounding.profile.crops` is present only when
more than one crop is resolved (single-crop responses are byte-identical to before). The advisory cache / audio variant key
includes the sorted crop set when there are several crops. The prompt asks for one shared outlook bullet, one bullet per
crop, then common actions (`MULTIPLE CROPS` block in `personalize.profile_block`); the mock advisory (en, hi) adds one bullet
per extra crop. `PROMPT_VERSION` is unchanged (single-crop prompts are unchanged).

## R4. Knowledge base (`api/kb/*.json`, `api/knowledge.py`)

Files: `cereals.json, millets.json, pulses.json, oilseeds_cash.json, schemes_climate.json` (JSON arrays). Entry:

```
{"id","crop","topic","stage","text_en","source_title","source_url","review_status"}
```

- `crop`: rice, wheat, maize, jowar, bajra, ragi, gram, tur, moong, urad, lentil, mustard, groundnut, soybean, cotton,
  sugarcane, or `all`.
- `topic`: sowing, variety, water, drought, heat, excess_rain, pest, harvest_storage (also storage), pmfby, kcc, pm_kisan,
  pds, helpline, advisory_service, contingency, irrigation_scheme.
- `stage`: pre-sowing, sowing, vegetative, flowering, grain-filling, harvest, post-harvest, any.
- `review_status`: `"machine-drafted from cited source; needs agronomist review"` for drafted entries, `"reviewed"` for the
  reviewed `advice_lines.py` lines, which `knowledge.load()` adds at runtime (placeholder-free lines only).
- Numbers appear only where the cited page has them and keep their conditions (region, variety).

Retrieval: `knowledge.search(query, crop=None, topic=None, k=4)`, pure-Python BM25 with light stemming, topic hints from the
query, boost for the named crop, exclusion of other crops' entries, small boost for `reviewed` entries. No network, no new
dependencies. `knowledge.stats()` reports size.
