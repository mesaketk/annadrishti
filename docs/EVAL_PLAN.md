# Evaluation, method-fix and benchmarking plan (autonomous run, Dec 2026)

Owner: Claude (no human review in the loop). Every decision below is pre-registered: thresholds are written here
before any result is seen, and the run follows them mechanically. Deliverables are produced by scripts from
artifacts; no number on the slide is typed by hand.

## 0. Deliverables

| # | Output | Path |
|---|---|---|
| D1 | Benchmark numbers (machine-readable) | `artifacts/benchmarks/*.json` |
| D2 | Full report with methods, tables, failures | `docs/BENCHMARKS.md` |
| D3 | Slide: "Prototype Performance report/Benchmarking" (16:9 PNG + table text + speaker notes) | `docs/slides/benchmark_slide.png`, `docs/slides/benchmark_slide.md` |
| D4 | Method fixes that pass their gates, merged into the pipeline and deployed | `pipeline/*`, `artifacts/*` |
| D5 | Reproducible scripts | `pipeline/11_*.py` … `pipeline/15_*.py`, `api/scripts/eval_genai.py` |

## 1. What is evaluated

| ID | Component | Claim it supports | Primary outcome |
|---|---|---|---|
| M1 | Expected yield shock (analog, LightGBM, ensemble), kharif + rabi | "we know where harvests will fall" | district-year foodgrain yield deviation from trend (`ydev_pct`, existing target) |
| M2 | Risk score / bands | "these districts need to act first" | realised bad years (ydev ≤ −10 %), hindcast years |
| M3 | Season rain outlook (pooled ENSO response) | "rain will be X % below normal" | observed IMD season anomaly |
| M4 | Crop-specific water/heat model (new, §3) | fixes "rain is not the driver for irrigated wheat" | same as M1 |
| M5 | GenAI: department brief, farmer advisory, chat, live voice agent, language auto-detect | "grounded, in the farmer's language, safe" | automatic checks + published benchmarks |
| M6 | Action quantities + data coverage | "the numbers are sane" | cross-checks against official national totals |

## 2. Protocol (applies to M1–M4)

- **Rows.** The held-out rows of the shipped v7 harness: `artifacts/_ml_loyo_preds_v7.parquet` (kharif, 13,306
  district-years 2003–2024) and `_ml_loyo_preds_rabi_v7.parquet` (rabi, 10,606). Any new model is scored on the
  intersection of its rows with these rows, and the comparison always uses the same rows for every model.
- **Two splits.** (a) Leave-one-year-out (LOYO, as shipped; following year dropped for rabi). (b) **Forward-chaining
  (headline):** for each test year Y in 2010–2024, train only on years < Y (for rabi, years < Y with their Y+1 heat
  ≤ Y). LOYO trains on future years, so forward-chaining is the honest number for the slide.
- **Baselines (must be beaten to claim skill).** B0 predict 0 (= trend); B1 persistence (last year's deviation ×
  fitted coefficient, fit on train years); B2 district climatology (mean train-year deviation); B3 rain-only
  linear model (season rain anomaly, district fixed slope shrunk to state); B4 state-year mean (oracle-free: the
  state's train-year mean). Report all.
- **Metrics.** MAE and RMSE (pp); MAE skill vs B0 = 1 − MAE/MAE_B0; pooled Spearman ρ and mean within-year ρ;
  bad-year detection (actual ≤ −10 %): ROC-AUC and recall at the top 20 % of predicted losses; per-year table.
- **Uncertainty.** Block bootstrap over test years (1,000 resamples, seed 11). A model "beats" another only if the
  90 % CI of the difference excludes 0; otherwise the report says "no significant difference".
- **Leakage audit (blocking).** For every feature: the latest date of data it uses must be ≤ the end of the season it
  predicts (rabi: harvest in March of Y+1). Static features built from the whole period (irrigated share, small /
  marginal share, groundwater, normals) are rebuilt from years ≤ Y−1 for the forward-chain run, or flagged.
  A model whose forward-chain ρ is more than 0.10 below its LOYO ρ is flagged as leakage-suspect in the report.
- **Determinism.** Fixed seeds; library versions written into every JSON (`meta.versions`).

## 3. Method fix: crop-specific water and heat (M4)

**Problem.** The model reasons at foodgrain level with district rain anomalies as the main driver. Crops differ:
irrigated wheat in Punjab barely depends on rain and is hit by Feb–Mar heat; rainfed gram depends on residual soil
moisture (Oct–Dec rain on top of the monsoon); kharif rice depends on irrigation and on flooding; millets tolerate
dry spells. One rain number cannot represent that.

**Fix (CropWX).**
1. Crops: those that together cover ≥ 85 % of foodgrain area nationally, per season (expected: rice, wheat, maize,
   jowar, bajra, ragi, barley, gram, tur, urad, moong, lentil, rabi jowar). Crop-season yields from
   `data/raw/datasets/01_crop_apy_des` (district × crop × season × year, 1997–2023), harmonised to LGD the same way
   01_crops does.
2. Crop calendar (static table in code, cited: ICAR/IMD agromet crop calendars, FAO GIEWS India calendar):
   sowing, critical stage (flowering / grain fill), harvest months per crop and season; state-level overrides
   where a state's calendar differs by ≥ 1 month (e.g. east-India late wheat, boro rice).
3. Crop irrigated share per district: ICRISAT `cropwise-irrigated-area` / crop area (1966–2020), using only years
   ≤ Y−1 (last available carried forward after 2020).
4. Water stress, per crop × district × year: crop demand Σ Kc·PET over the crop months (FAO-56 Kc per stage; PET =
   ICRISAT monthly PET 1958–2023, extended with the climatological month mean for 2024 if missing) minus effective
   rain (USDA-SCS monthly effective rainfall from IMD rain), normalised: `wsi = max(0, demand − eff_rain)/demand`.
   Rabi crops add the soil-moisture carry-over term: Sep–Oct rain anomaly. **Rainfed exposure = wsi × (1 − irr)**;
   irrigated buffer weakened by groundwater stress: `+ wsi × irr × gw_stress_idx × 0.3` (stated assumption,
   tested in ablation).
5. Heat stress: degree-days above crop thresholds in the critical stage from IMD daily gridded tmax
   (`05_weather_drought_imd/imd_gridded/tmax`, 2000–2025): wheat 34 °C (grain fill, Feb–Mar), gram / lentil 32 °C
   (flowering), rice 35 °C (anthesis), maize 35 °C (tasselling), mustard 30 °C if included. Cold-wave days
   (tmin < 4 °C) for rabi pulses as a secondary term.
6. Excess water: months in the crop window with rain > 150 % of normal (flood / waterlogging).
7. Models compared (same rows, both splits): (a) shipped LightGBM; (b) shipped LightGBM + district-aggregated
   CropWX features (area-weighted across the district's crops of that season); (c) crop-level LightGBM on
   crop-yield deviations, aggregated to district foodgrain deviation with area weights.
8. **Physical sanity checks (blocking, computed on held-out predictions / partial dependence):**
   S1 districts with wheat irrigated share ≥ 0.8: |rabi prediction change| per −10 % Oct–Dec rain ≤ 1.0 pp;
   S2 the same districts: wheat heat degree-days have a negative effect (PD slope < 0);
   S3 kharif districts with rainfed share ≥ 0.7: prediction falls when JJAS rain falls (slope > 0 on rain);
   S4 no feature with future data (leakage audit §2).

**Adoption gate (pre-registered).** Per season, the best of (b)/(c) replaces the shipped LightGBM member only if
ALL hold: forward-chain pooled ρ ≥ shipped + 0.02; forward-chain MAE ≤ shipped + 0.05 pp; LOYO not worse by more
than 0.01 ρ / 0.05 pp; S1–S4 pass. If statistically better but a sanity check fails → not adopted, investigated,
reported. If not better → not adopted; CropWX features are still exported as an explanation layer only if S1–S3
pass (so the UI can say "your wheat is mostly irrigated; heat, not rain, is the risk").

## 4. Ensemble weighting fix (M1)

The shipped ensemble weights members by 1/MAE: the analog member gets ~0.47 weight with ρ ≈ 0 (rabi) / 0.08
(kharif), so the ensemble is worse than LightGBM alone. Candidate: non-negative least-squares stacking of member
predictions, nested (weights for test year Y fit only on other years' out-of-sample predictions), weights summing
to 1. **Gate:** adopt if pooled MAE ≤ shipped − 0.05 pp or ρ ≥ shipped + 0.01 in both splits, and never worse
than the best single member by > 0.05 pp MAE. If the analog weight goes to 0, the analog stays in the product as
the explanation ("in past El Niño years this district lost X %") but not in the number.

## 5. Risk score and bands (M2)

- Outcome years: kharif 2009, 2014, 2015, 2018, 2023; rabi crop years 2009, 2015, 2021, 2022 (existing hindcast
  recompute, leave-year-out shocks). Bad year = actual ≤ −10 %.
- Metrics: ROC-AUC of score for bad-year districts; capture = share of bad-year districts inside the top 20 %
  by score; band lift = P(bad | high) / P(bad | low); compare against single-indicator baselines (rainfed share,
  stunting, random).
- Robustness: 500 Dirichlet perturbations of the component weights (concentration giving ±25 % around 0.45/0.30/0.25
  and the sub-weights) → median Kendall τ of the full ranking and Jaccard overlap of the Act-now set.
- The score also encodes nutrition / capacity, which a yield outcome cannot validate; stated as a limitation.

## 6. Rain outlook (M3)

Hindcast of the season anomaly the method would have issued knowing the ENSO phase (perfect-phase upper bound)
vs climatology (0) and observed IMD, JJAS 2000–2025 and OND 2000–2025, LOYO for the pooled responses: Spearman ρ
across districts per year, sign hit rate, tercile RPSS vs climatology. TimesFM (already display-only) on the same
rows for comparison. Historical IRI probabilities are not stored, so the probability mix itself cannot be
backtested; stated.

## 7. GenAI (M5)

**7a Published benchmarks (cited, not re-run).** For the exact production models (`GEMINI_MODEL`, live model
`gemini-live-2.5-flash-native-audio`, TTS) collect the vendor's published numbers relevant to us: multilingual
understanding, Indic speech recognition (FLEURS / Vistaar WER where published), factuality / grounding. If the
exact model has none, use the nearest model with the gap stated. Every number with a URL.

**7b Published Indic benchmark, small re-run (only if openly accessible without accepting terms):** a stratified
sample (≤ 50 per language, en/hi/mr/te) of an Indic knowledge benchmark's agriculture-related items (e.g.
AI4Bharat MILU agriculture domain) through the production model with the production temperature. If the dataset
is gated, skip and list it under "needs from Saket" (access request), do not work around it.

**7d Agriculture Q&A benchmarks (added on request).** Survey published agri-QA benchmarks (India first: Kisan
Call Centre query logs, KisanVaani, AgriEval, AgXQA, AgroBench, MILU agriculture, others found): what each measures,
languages, licence, open access, published Gemini scores. Run up to two openly downloadable sets with an objective key
(≤ 100 stratified items each, MCQ accuracy or token-F1 / ROUGE-L / exact match; trivial baseline alongside). Gated
sets go to "needs from Saket". Output `artifacts/benchmarks/genai_agri_qa.json`.

**7c Task evals on our system (deterministic scorers; no human labels).** Gold facts come from the artifacts.
- Department brief: 40 districts × 3 departments (stratified by band and state). Scores: section structure
  (Top 3 / Suggested actions / Tell the public), word count ≤ 230, numeric grounding precision (every number in
  the text matches a value in the evidence JSON within rounding), hallucinated-number rate, past-date phrasing.
- Farmer advisory: 30 districts × 4 languages (en/hi/mr/te) × 2 profiles. Scores: output script = requested
  language, every recommended crop ∈ the district's season crops, safety line present, ≤ 220 words, numbers
  grounded.
- Chat: 60 factual questions auto-generated from the artifacts with known answers (stunting %, rank, harvest
  change, band, rain outlook) + 20 out-of-scope questions. Scores: exact-answer accuracy (tolerance ±0.5 unit),
  correct refusal / clarification rate.
- Live voice agent (text mode, `api/scripts/live_smoke.py` path): 20 scripted calls across 4 languages incl.
  5 distress and 5 non-distress controls. Scores: grounded flag rate, reply-language match, tool used for
  numeric answers, distress → `offer_support` recall, false-positive rate, first-audio latency.
- Language auto-detect (`api/langdetect.py`): 300 sentences (9 languages, incl. code-mixed Hinglish and short
  utterances) generated from our own UI strings and advice lines; accuracy and confusion matrix.
- Cost guard: ≤ 800 model calls in total; results cached under `artifacts/benchmarks/genai_cache/`.
- LLM-as-judge is not used for headline numbers (no human calibration available); deterministic checks only.

## 8. Data quality and action sanity (M6)

Coverage per field; imputed share; national cross-checks with tolerance ±15 %: foodgrain production (sum vs DES
national), population 2026 (vs RGI projection), NREGA baseline (done: 294 vs ~300 crore), children under 5,
anganwadi target vs ICDS beneficiaries if available, PDS rice + wheat vs NFSA allocation. Each failing check is
investigated; fixes follow the same "never delete, gate, document" rules.

## 9. Autonomy rules

1. Pre-registered gates decide adoption. No threshold is changed after results are seen; a missed gate is
   reported as a negative result.
2. Agents own disjoint files (§10). Production pipeline files (`04b`, `04_risk`, `06_export`) are changed only in
   the integration step, after the gates.
3. Never delete files or data; snapshots before any production re-run (`artifacts/_v7_pre_eval/`).
4. Every claim on the slide must trace to a key in `artifacts/benchmarks/*.json`.
5. Stop conditions: a script crashes three times on the same step → write the failure into the report and move on;
   any external access requiring keys / terms → record under "needs from Saket", do not bypass.
6. After integration: API tests, web build, local check of the India / district / farmer pages, then upload
   artifacts, deploy, verify the live bundle and API numbers, commit and push as the user.

## 10. Work split

| Agent | Scope | Writes |
|---|---|---|
| A yield-bench | §2 baselines, both splits, bootstrap, §4 stacking | `pipeline/11_bench_yield.py`, `artifacts/benchmarks/yield_*.json`, `artifacts/reports/11_bench_yield.md` |
| B cropwx | §3 features, models (b)(c), sanity checks, gate verdict | `pipeline/12_cropwx_features.py`, `pipeline/13_cropwx_model.py`, `artifacts/cropwx_*.parquet`, `artifacts/benchmarks/cropwx_*.json`, `artifacts/reports/13_cropwx.md` |
| C risk-rain-data | §5, §6, §8 | `pipeline/14_bench_risk_rain.py`, `pipeline/15_data_checks.py`, `artifacts/benchmarks/{risk,rain,data}_*.json`, reports |
| D genai | §7 | `api/scripts/eval_genai.py`, `artifacts/benchmarks/genai_*.json`, `artifacts/reports/genai_eval.md` |
| main | integration (§3/§4 gates → `04b`/`04_risk`), `docs/BENCHMARKS.md`, slide, deploy | production files, docs, slide |
