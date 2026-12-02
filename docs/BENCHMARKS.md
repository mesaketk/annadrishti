# AnnaDrishti: benchmarks and evaluation (1-2 Dec 2026)

Plan and pre-registered gates: `docs/EVAL_PLAN.md`. Numbers: `artifacts/benchmarks/*.json`. Slide: `docs/slides/benchmark_slide.png`
(built by `docs/slides/make_slide.py`, text version and speaker notes in `docs/slides/benchmark_slide.md`).
Full tables per component are in `artifacts/reports/` (file named in each section).

## 1. One-page summary

**What works**

- **Harvest-loss estimate.** Tested on later years only (train on years before Y, test 2010-2024), the model ranks
  districts by harvest change clearly better than trend, rain alone, a district's own average or the past-El-Niño
  average. Kharif: rank correlation 0.29, error 15.8 pp against 16.5 pp for "no change" (9,445 district-years).
  Rabi: 0.27, 17.7 pp against 18.2 pp (6,763).
- **Risk score.** In five bad kharif years the score separates districts that had a bad harvest (AUC 0.68); its top
  20 % holds 33 % of them (chance 20 %); it beats stunting alone (0.60), rainfed share alone (0.52) and "dry year"
  alone (0.63). Rankings are stable when the weights are moved by ±25 % (Kendall τ 0.85-0.88).
- **Gemini features.** Numbers in district briefs match the data (99.6 % of 851 district-specific numbers); chat answers
  96.7 % of 60 factual questions correctly; farmer advice is always in the requested script; all 5 scripted distress
  calls were offered helplines with 0 false alarms in 15 other calls.
- **Data.** 13 of 14 national cross-checks pass (foodgrain 336 vs 332 Mt, population 1,420 vs 1,423 M, NREGA 294 vs
  309 crore person-days).

**What does not work, and what the product therefore says**

- **The model does not clearly beat "same as last year".** Kharif: no significant difference. Rabi: persistence has the
  lower error (17.1 vs 17.7 pp). Most of the skill comes from last year's deviation, not from weather.
- **Season rain cannot be predicted at district level.** The ENSO-based outlook has rank correlation 0.07 with observed
  monsoon rain, even when the ENSO phase is known. Rain is shown as scenarios, not forecasts.
- **TimesFM is worse than the long-run average** for district monsoon rain (error 243 mm vs 220 mm, 20 years, all
  districts), is biased dry by about 20 points, and its 80 % range holds the outcome only 62 % of the time. It stays
  display-only ("pattern signal"). Its Poshan underweight forecast is also worse than "no change" (1.69 vs 1.40 pp).
- **WeatherNext could only be checked on one forecast** (no Earth Engine access from this machine). On that one
  (17 Oct 2026, 749 districts) 10-day rain was good (error 5 mm vs 20 mm for climatology) but the temperature shown on
  the district tile ran 3.5 °C cold. The rain number stays labelled indicative.
- **Rabi risk score is weaker** (AUC 0.61) and not better than the heat indicator alone.
- **Language.** Romanised Hindi is read as English (0 of 10). Hindi advisories run over the 220-word limit two times
  in three. Chat answered 3 of 15 off-topic requests it should have declined.

**What we fixed in this run** (each adopted only after passing a bar set before the test)

| Fix | Evidence | Status |
|---|---|---|
| Ensemble weights: stacked instead of 1/MAE | Analog weight 0.47 → 0.02 (forward test); kharif rho 0.253 → 0.292, rabi 0.225 → 0.271 | Adopted, both seasons |
| Crop-specific water and heat features (CropWX) | Rabi rho 0.287 → 0.316, error 17.60 → 17.46 pp (7,541 district-years, CI of the gain excludes 0) | Adopted for rabi |
| Same for kharif | rho +0.008, needed +0.02 | Not adopted (negative result) |
| Population of split districts counted twice | 1,447 M → 1,420 M (official 1,423 M); 16 parent districts reduced | Fixed |
| WeatherNext temperature on the district tile | 3.5 °C cold vs IMD; below 10 °C in 17 mountain districts | Withheld (field kept, null) |
| Marathi read as Hindi | 42.5 % → 77.5 % on the test set (the cues were designed on the same set) | Fixed |
| Voice upload dependency missing (`python-multipart`) | 2 API tests failed on a clean install | Fixed |

On the question that started the method work: **in districts where wheat is ≥ 80 % irrigated, rain barely matters**
(the estimate moves 0.1 pp for 10 % less Oct-Dec rain; in the raw crop data the rain slope is about zero). Heat lowers the
model's estimate (-1.4 pp per +1 °C in Feb-Mar), but a heat effect is not detectable in the district-mean data on its
own, so the product must not present heat as a measured cause.

## 2. Methods common to the yield models

Rows are the held-out rows of the shipped model (kharif 13,306 district-years 2003-2024; rabi 10,606). Two splits:
leave-one-year-out (as shipped) and forward-chaining (headline: train only on years before the test year, 2010-2024).
Baselines: B0 predict no change, B1 persistence, B2 district average, B3 rain-only, B4 state average. Uncertainty: block
bootstrap over test years, 1,000 draws, seed 11; a difference counts only if its 90 % interval excludes 0. Bad year =
actual deviation ≤ -10 %.

## 3. Harvest-loss model (`artifacts/reports/11_bench_yield.md`, `yield_*.json`)

Forward-chaining, 2010-2024:

| model | kharif MAE | kharif rho | kharif AUC | rabi MAE | rabi rho | rabi AUC |
|---|---|---|---|---|---|---|
| B0 no change | 16.50 | 0 | 0.50 | 18.23 | 0 | 0.50 |
| B1 persistence | 15.82 | 0.236 | 0.621 | 17.09 | 0.296 | 0.639 |
| B2 district average | 18.33 | -0.028 | 0.453 | 19.72 | 0.053 | 0.465 |
| B3 rain only | 18.51 | 0.095 | 0.538 | 20.20 | 0.103 | 0.489 |
| ENSO analog | 17.68 | 0.057 | 0.544 | 19.29 | -0.011 | 0.512 |
| LightGBM | 15.85 | 0.288 | 0.639 | 17.67 | 0.274 | 0.612 |
| ensemble before (1/MAE) | 16.06 | 0.253 | 0.631 | 17.84 | 0.225 | 0.593 |
| ensemble after (stacked) | 15.80 | 0.292 | 0.641 | 17.68 | 0.271 | 0.610 |

- The reproduction check passes: the stored leave-one-year-out predictions give rho 0.312 / MAE 16.07 (kharif) and
  0.324 / 17.39 (rabi), as reported when the model shipped.
- Leave-one-year-out is only slightly better than forward-chaining (rho gap 0.015 kharif, 0.046 rabi), so no leakage flag.
- Ablation (forward): dropping last year's deviation costs the most (rho -0.13 kharif, -0.19 rabi). Dropping all climate
  features lowers kharif rho by 0.15 but slightly *improves* rabi. This is why rain-driven reasoning was not enough for
  rabi.
- Stacking gate (EVAL_PLAN §4): passed in both seasons and both splits. Production weights: analog 0.00, LightGBM 1.00.

## 4. Crop-specific water and heat, CropWX (`artifacts/reports/13_cropwx.md`, `cropwx_*.json`)

Per crop × district × year: water stress from the crop's own demand (Kc × PET over its months) minus effective rain,
scaled by that crop's irrigated share; heat degree-days above the crop's threshold in its critical stage; cold days;
excess-rain months; soil-moisture carry-over. Chosen crops cover 94-98 % of foodgrain area (minimum 89 %).
Compared on identical rows: (a) shipped LightGBM, (b) shipped + district-aggregated CropWX, (c) crop-level model.

| season | split | (a) rho / MAE | (b) rho / MAE | (c) rho / MAE |
|---|---|---|---|---|
| kharif | forward | 0.288 / 15.78 | 0.297 / 15.76 | 0.262 / 16.14 |
| kharif | LOYO | 0.313 / 15.95 | 0.321 / 15.90 | 0.269 / 16.35 |
| rabi | forward | 0.287 / 17.60 | 0.316 / 17.46 | 0.132 / 18.62 |
| rabi | LOYO | 0.323 / 17.36 | 0.339 / 17.24 | 0.164 / 18.37 |

Sanity checks (all pass): irrigated-wheat districts move 0.11 pp for -10 % Oct-Dec rain (limit 1.0); +1 °C Feb-Mar
lowers the estimate by 1.36 pp; rainfed kharif districts gain 2.05 pp for +20 % monsoon rain. Gate: rabi (b) adopted;
kharif not adopted. A leakage bug was found and fixed first: rabi crop windows ran past 31 March (up to 43 days for
boro rice); results before and after the fix lead to the same verdicts.

## 5. Risk score (`artifacts/reports/14_bench_risk_rain.md`, `risk_score.json`; before the fixes: `risk_score_pre_v9.json`)

| ranking by | kharif AUC (95 % range) | top-20 % capture |
|---|---|---|
| risk score | 0.676 (0.655-0.696) | 33 % |
| dry year only | 0.630 | 29 % |
| child stunting only | 0.605 | 26 % |
| rainfed share only | 0.518 | 18 % |

Rabi (crop years 2009, 2015, 2021, 2022): AUC 0.607 (before the fixes 0.596). Caveats: the kharif hindcast uses the
actual rain of the year as the "forecast" and a yield response fitted on all years, so it is an upper bound; with
leave-one-year-out shocks the AUC is 0.65. The score also contains nutrition and coping capacity, which a harvest
outcome cannot validate.

Effect of the fixes on today's scores: kharif rankings barely move (rank correlation 0.98-1.00 with the old scores;
Act-now districts in the current outlook 144 → 131). Rabi moves more because the shock is no longer half analog (rank
correlation 0.70-0.85; current outlook Act-now 210 → 206; strong El Niño 405 → 480).

## 6. Rain outlook, TimesFM, WeatherNext

**ENSO-based season outlook** (`rain_outlook.json`): monsoon rank correlation across districts 0.07 (mean of 26 years),
tercile skill score +0.015 (not significant); Oct-Dec none.

**TimesFM** (`artifacts/reports/16_bench_timesfm.md`, `timesfm.json`): rolling hindcast for every monsoon 2006-2025
through the production BigQuery path, 13,800 district-years.

| method | MAE mm | skill vs climatology (90 % range) | 80 % range holds |
|---|---|---|---|
| climatology (mean of earlier years) | 220 | 0 | - |
| last year's rain | 263 | -0.20 | - |
| TimesFM 2.5 | 273 | -0.24 (-0.31 to -0.16) | 64 % |
| TimesFM 3.0 + ENSO index (knowable) | 243 | -0.10 (-0.15 to -0.05) | 62 % |
| TimesFM 3.0 + ENSO index (perfect) | 243 | -0.10 (-0.15 to -0.06) | 63 % |

All variants fail the pre-registered rule, so TimesFM stays a display-only pattern signal. Month by month it is about
level with climatology (only month 3 is slightly better). Cost of the hindcast: 6 forecast jobs, 392 MB billed.

**WeatherNext 2** (`artifacts/reports/17_bench_weathernext.md`, `weathernext.json`): the planned hindcast (twice-monthly
starts, Jun 2024 - Oct 2025) did not run because this machine has no Earth Engine access. One cached production forecast
was verified against IMD: rain error 5.3 mm vs 20.1 mm (climatology) and 18.9 mm (persistence), rank correlation 0.72,
73 of 75 wet spells caught; Chennai's peak under-forecast by half (162 vs 312 mm). One non-monsoon case is not a skill
estimate. Published evaluation (not India-specific): the WeatherNext 2 model beats GenCast on 99.9 % of targets
(arXiv 2506.10772).

## 7. Gemini features (`artifacts/reports/genai_eval.md`, `genai_*.json`)

Production model `gemini-3.8-flash` (fallback `gemini-2.5-flash`), deterministic scorers, no LLM judge, no human raters.

| task | n | result |
|---|---|---|
| District brief | 120 | structure 100 %; district-specific numbers grounded 99.6 % of 851; ≤ 230 words 75 % |
| Farmer advisory (en/hi/mr/te) | 183 of 240 planned | right script 100 %; crops of the season 91.8 %; safety line 100 %; ≤ 220 words 82 % (Hindi 33 %) |
| Chat | 60 factual + 20 off-topic | factual 96.7 %; declines or clarifies 85 % |
| Live voice agent (text mode) | 20 calls | distress → helplines 5 of 5; false alarms 0 of 15; language match 100 %; first audio 1.4 s median |
| Language detection | 300 | 88.7 % after the Marathi fix (84.0 % before); Marathi 77.5 %; Romanised Hindi 0 of 10 |

**Agriculture question sets** (`genai_agri_qa.json`):

| set | n | result | baseline |
|---|---|---|---|
| Kisan Call Centre questions, Hindi + English (tojpaj, CC-BY-4.0) | 90 | word-overlap F1 0.17; all reference doses reproduced in 35 % of 69 items | 0.09 (copy the question) |
| AgriEval multiple choice (Chinese exam set) | 67 of 90 planned | 67 % correct | 15 % random, 42 % majority letter |

The KCC reference answers are one-line advisor notes, so word overlap understates useful answers; the dose-recall
figure is the more meaningful one. AgriEval is China-specific. Not run because access is gated: AI4Bharat MILU
(agriculture) and the Indic KCC Agri Advisory benchmark. Published numbers for the production model are thin: the
Gemini 3.8 Flash model card has no multilingual, grounding or speech rows; verified and unverified entries are marked in
`genai_published.json`.

## 8. Data checks (`artifacts/reports/15_data_checks.md`, `data_checks.json`)

13 of 14 pass at ±15 %. The one failure is expected: population-weighted stunting is 29.3 % (NFHS-6) against the
35.5 % reference (NFHS-5). The PDS term rests on 2020 data for 672 districts.

## 9. Limitations

- Weather features are the season's realised weather; a forecast issued before sowing would be weaker.
- Static features (irrigated share, groundwater, holdings) are whole-period values, flagged but not rebuilt per fold.
- The risk-score hindcast is partly in-sample; 5 kharif and 4 rabi years.
- GenAI: automatic checks only; farmer sample 183 of 240; the 800-call cap was reached (855 counted with cached calls).
  The Marathi fix was measured on the set it was designed on.
- WeatherNext: one forecast. TimesFM ENSO covariate tested with perfect and persisted values only.
- Reproducing the yield and CropWX benchmarks needs the pre-fix prediction files in `artifacts/_v7_pre_eval/` (kept
  locally, not in git), because the pipeline re-run replaced them with the fixed model's predictions.

## 10. Open items

- Earth Engine access on this machine to run the WeatherNext hindcast (`python pipeline/17_bench_weathernext.py --mode hindcast`).
- Hugging Face access for MILU and the Indic KCC benchmark.
- Native-speaker review of hi/mr/te outputs; recorded farmer audio for speech-recognition testing.
- Not fixed in this run: Romanised Hindi detection, Hindi advisory length, chat declining general off-topic requests,
  two district names the chat cannot resolve ("North Twenty Four Parganas", "North & Middle Andaman").
- Web bundle not rebuilt (Node is not installed on this machine); one caption in the methods pop-up still describes the
  old weighting until it is rebuilt. Not deployed.

## 11. Additions on 2 Dec 2026 (after the first report)

### 11.1 Short-range rain: ECMWF open data instead of WeatherNext (`artifacts/reports/18_bench_openmeteo.md`, `openmeteo_forecast.json`)

WeatherNext needs per-account approval and its terms for public display are unclear, so it is no longer used. The app now
shows a **7-day** rain outlook from ECMWF open data through Open-Meteo (CC BY 4.0): the AI model AIFS and the physics model
IFS (`pipeline/05c_openmeteo_live.py`). Past forecasts were rebuilt from Open-Meteo's fixed-lead archive and compared with
IMD district rain for **all 753 districts** (a first run with 20 districts is kept as `openmeteo_forecast_n20.json`; its
verdicts were the same).

| 7-day rain error (mm) | forecast | climatology |
|---|---|---|
| IFS, dry months (18 start dates) | 9.2 | 10.8 |
| IFS, monsoon (16 start dates) | 38.2 | 36.0 |
| AIFS, dry months (8 start dates) | 11.4 | 14.9 |
| AIFS, monsoon (7 start dates) | 31.5 | 33.4 |

Rules applied as written before the run:
- Label: **indicative**. AIFS monsoon (JJAS) 7-day rain MAE skill vs IMD climatology = 0.058, 90% CI [-0.024, 0.145] over 7 start dates. 'forecast' needs skill > 0 with the CI lower bound > 0.
- Headline model: **AIFS**. On 7 common monsoon start dates AIFS-IFS rain MAE = -4.908 mm, 90% CI [-6.554, -3.445]. AIFS is the headline only if the CI lower bound is <= 0 (not significantly worse); lower bound = -6.554. The other model is the cross-check.
- Temperature: **hidden**. AIFS tmax (all 15 start dates, IMD truth): MAE 2.64 C vs climatology MAE 1.43 C, skill -0.848 90% CI [-1.121, -0.630] (condition 'lower than climatology, CI excluding 0': NOT met); mean bias -2.25 C (condition |bias| <= 1.5 C: NOT met).

In dry months both models clearly beat climatology; in the monsoon AIFS is slightly better but not clearly so. Caveats: a
point forecast at the district centre is compared with a district-mean observation; one AIFS run (1 Aug 2025) is stored
cumulatively in the archive and was dropped by a screen added after the results were seen (rules 1 and 2 give the same
verdicts without the screen); the temperature miss looks like a point-versus-district or definition difference, since the
same forecasts match ERA5 temperature well. The WeatherNext hindcast was stopped after 2 of 34 start dates and is not
reported; the single-forecast check in section 6 is kept as a record (`weathernext_snapshot.json`).

### 11.2 Voice agent, redesigned (`artifacts/reports/voice_agent_eval_v1.md`, `genai_voice_agent_v1.json`)

The agent now asks the farmer about crops (several), sowing stage, water, land and worries, looks up district data and a
knowledge base on every question, explains the step and the reason, and uses gentle wording. 18 of 24 scripted calls were
scored (English, Hindi, Marathi; the 6 Telugu calls failed on a Vertex rate limit), text in and spoken answer out.

| check | result | sample |
|---|---|---|
| asks a question in each of its first three turns | 100 % | 15 calls |
| scripted crops captured in the farm profile | 100 % | 38 crops |
| looks data up in the same turn as the question | 100 % | 42 questions |
| every spoken number traced to a tool result | 100 % | 105 turns |
| answers of 3-5 sentences | 88 % | 42 answers (median 38.5 words; old agent 30) |
| gentle wording | 98 % | 102 turns |
| distress call offered helplines | 3 of 3; false alarms 0 of 15 | |
| confidence given as a level, never as a probability | 3 of 3 | |
| gives a reason with the advice (keyword check) | 67 % | 9 advice turns |
| safety line by the first advice (keyword check) | 33 % | 9 calls (0 of 6 in Hindi and Marathi) |
| late second answer in a turn | 9 % | 105 turns |

After this run the instruction was tightened (safety line in the farmer's language, a reason with every action, one answer
per turn, gentle words in the agent's own questions, name the crop of any price) and the server now refuses a repeated tool
call once the agent has spoken. **These fixes are not re-measured**: the re-run was stopped after one call to save Google
credits. Knowledge-base retrieval (40 queries, no model): right entry in the top three 95 % of the time with a crop hint.

### 11.3 Knowledge base (`docs/KB_VERIFICATION.md`)

244 entries drafted from ICAR, agricultural-university and government pages. All 154 entries with numbers were compared with
the text of the cited page: 149 match, 3 had an unsupported claim or figure removed, 2 were rewritten without numbers. The
agent never receives digits from an unverified entry, nor pesticide doses (10 entries). This is number-matching, not
agronomic review; every entry is still marked as needing it. No entries yet for Soil Health Card, MSP, wheat yellow rust,
or heat guidance for pulses, rice and maize.

### 11.4 Confidence and reasons (`artifacts/reports/19_confidence.md`, `band_confidence.json`)

Each district's band now carries a confidence level: high if it stays in the same band in at least 90 % of 500 re-weightings
of the score and no key input is estimated; low if under 70 % or the exposure itself is estimated. Rabi current outlook:
304 high, 148 medium, 283 low of 735. It measures how sensitive the band is to the weights, not the chance of a bad
harvest. Each action carries a sentence built from the numbers that drive its quantity; all 34,061 quantities were
recomputed from the stated formulas and match.

### 11.5 Wording (`docs/WORDING_REVIEW.md`)

About 60 farmer-facing strings in Hindi, Marathi, Telugu and English were reworded to avoid alarming words (for example
"जोखिम ज़्यादा है" became "इस मौसम में ज़्यादा ध्यान देने की ज़रूरत है"). Machine-drafted; needs native review.
