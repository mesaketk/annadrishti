# 16 - TimesFM rainfall and Poshan hindcast (pre-registered, EVAL_PLAN 11a)

## Plain-language summary

- **TimesFM 2.5 univariate**: JJAS MAE 273 mm vs 220 mm for climatology (skill -0.238, 90% CI [-0.305, -0.160]); the p10-p90 interval covered 64% of outcomes (nominal 80%). Pre-registered label: **pattern signal**.
- **TimesFM 3.0 + persisted ONI (headline)**: JJAS MAE 243 mm vs 220 mm for climatology (skill -0.105, 90% CI [-0.148, -0.054]); the p10-p90 interval covered 62% of outcomes (nominal 80%). Pre-registered label: **pattern signal**.
- **TimesFM 3.0 + observed ONI (upper bound, uses future ONI)**: JJAS MAE 243 mm vs 220 mm for climatology (skill -0.104, 90% CI [-0.146, -0.057]); the p10-p90 interval covered 63% of outcomes (nominal 80%). Pre-registered label: **pattern signal**.

Test: every JJAS year 2006-2025 (cutoff December of the previous year, 12-month horizon), 13,800 district-years common to every method. Skill = MAE relative to a climatology built only from earlier years. 'Pattern signal' means the product must not call it a forecast.

## JJAS total, district level

| method | MAE mm | MAE skill vs B-clim (90% CI) | skill vs v7 normal (90% CI) | RMSE mm | mean-of-years Spearman | median district anomaly corr | bias mm | p10-p90 coverage (indep. months) | coverage co-monotonic |
|---|---|---|---|---|---|---|---|---|---|
| B-clim | 220.2 | +0.000 [0.000, 0.000] | +0.035 [0.022, 0.048] | 332.3 | - | - | -30.9 | - | - |
| B-pers | 263.4 | -0.196 [-0.266, -0.127] | -0.154 [-0.215, -0.091] | 391.9 | +0.211 | +0.072 | -5.5 | - | - |
| B-v7-moving-normal | 228.2 | -0.036 [-0.051, -0.023] | +0.000 [0.000, 0.000] | 341.1 | +0.098 | -0.010 | -19.1 | - | - |
| timesfm2.5_univariate | 272.6 | -0.238 [-0.305, -0.160] | -0.195 [-0.268, -0.111] | 410.9 | +0.098 | -0.028 | -193.3 | 64.3% | 94.7% |
| timesfm3.0_oni_persist | 243.4 | -0.105 [-0.148, -0.054] | -0.067 [-0.118, -0.007] | 374.9 | +0.096 | -0.021 | -148.5 | 62.2% | 92.3% |
| timesfm3.0_oni_perfect | 243.2 | -0.104 [-0.146, -0.057] | -0.066 [-0.115, -0.011] | 374.6 | +0.096 | -0.027 | -147.6 | 63.1% | 92.7% |

Rule verdicts:

| variant | skill > 0 and CI excludes 0 | coverage within 65-90% | label |
|---|---|---|---|
| timesfm2.5_univariate | False | False | **pattern signal** |
| timesfm3.0_oni_persist | False | False | **pattern signal** |
| timesfm3.0_oni_perfect | False | False | **pattern signal** |

All-India mean JJAS anomaly vs B-clim per year, actual and forecast:

| year | actual % | uni % | persist-ONI % | observed-ONI % |
|---|---|---|---|---|
| 2006 | +11.4 | -29.6 | -21.6 | -21.3 |
| 2007 | +18.3 | -18.4 | -13.9 | -13.2 |
| 2008 | +16.3 | -23.9 | -11.7 | -12.0 |
| 2009 | -16.1 | -19.1 | -9.5 | -7.6 |
| 2010 | +19.0 | -25.1 | -17.4 | -17.4 |
| 2011 | +25.3 | -22.9 | -10.8 | -12.1 |
| 2012 | +5.8 | -19.3 | -11.7 | -12.5 |
| 2013 | +9.2 | -21.1 | -15.1 | -14.9 |
| 2014 | -11.5 | -20.1 | -16.1 | -16.0 |
| 2015 | -8.6 | -18.5 | -15.7 | -15.7 |
| 2016 | +1.2 | -23.4 | -16.7 | -15.7 |
| 2017 | +3.0 | -21.1 | -16.4 | -16.4 |
| 2018 | -2.2 | -20.5 | -15.2 | -15.5 |
| 2019 | +9.7 | -19.8 | -14.2 | -13.5 |
| 2020 | +11.3 | -19.0 | -14.9 | -13.5 |
| 2021 | +6.2 | -14.6 | -10.6 | -11.0 |
| 2022 | +7.3 | -16.3 | -14.2 | -14.4 |
| 2023 | -3.7 | -13.9 | -10.2 | -11.4 |
| 2024 | +9.6 | -15.1 | -13.0 | -12.3 |
| 2025 | +10.8 | -12.1 | -10.8 | -10.6 |

Correlation over years of the all-India mean anomaly: timesfm2.5_univariate -0.25, timesfm3.0_oni_persist -0.06, timesfm3.0_oni_perfect -0.12

## Monthly values by horizon (mm; skill vs B-clim, 90% CI over years)

| variant | horizon | MAE | MAE B-clim | skill vs clim (CI) | skill vs pers | coverage p10-p90 | pinball TimesFM | pinball clim | bias |
|---|---|---|---|---|---|---|---|---|---|
| timesfm2.5_univariate | 1 | 16.4 | 14.2 | -0.160 [-0.211, -0.115] | +0.127 | 85.9% | 5.8 | 4.4 | -0.7 |
| timesfm2.5_univariate | 2 | 17.5 | 17.1 | -0.026 [-0.072, 0.022] | +0.156 | 85.7% | 6.0 | 4.9 | -0.5 |
| timesfm2.5_univariate | 3 | 24.6 | 23.7 | -0.036 [-0.062, -0.012] | +0.183 | 74.2% | 8.1 | 7.5 | -1.0 |
| timesfm2.5_univariate | 4 | 31.9 | 32.0 | +0.002 [-0.047, 0.057] | +0.249 | 70.8% | 10.8 | 10.2 | -3.1 |
| timesfm2.5_univariate | 6 | 81.0 | 84.6 | +0.043 [-0.004, 0.086] | +0.276 | 83.7% | 26.4 | 27.3 | -26.6 |
| timesfm2.5_univariate | 9 | 88.7 | 84.0 | -0.055 [-0.089, -0.019] | +0.194 | 79.3% | 28.0 | 27.8 | -48.9 |
| timesfm2.5_univariate | 12 | 16.6 | 13.7 | -0.213 [-0.276, -0.155] | +0.165 | 84.1% | 6.1 | 4.7 | -4.8 |
| timesfm2.5_univariate | all | 51.8 | 49.4 | -0.047 [-0.069, -0.025] | +0.193 | 82.1% | nan | nan | -19.5 |
| timesfm2.5_univariate | jjas_months | 98.0 | 93.9 | -0.044 [-0.071, -0.015] | +0.193 | 82.1% | 31.2 | 30.9 | -48.0 |
| timesfm3.0_oni_persist | 1 | 14.8 | 14.2 | -0.047 [-0.098, 0.005] | +0.211 | 87.0% | 5.4 | 4.4 | -2.7 |
| timesfm3.0_oni_persist | 2 | 16.1 | 17.1 | +0.057 [-0.018, 0.136] | +0.224 | 87.9% | 5.7 | 4.9 | -4.6 |
| timesfm3.0_oni_persist | 3 | 22.4 | 23.7 | +0.056 [0.006, 0.113] | +0.255 | 89.3% | 7.7 | 7.5 | -9.0 |
| timesfm3.0_oni_persist | 4 | 32.2 | 32.0 | -0.006 [-0.074, 0.061] | +0.243 | 89.5% | 10.6 | 10.2 | -14.5 |
| timesfm3.0_oni_persist | 6 | 83.0 | 84.6 | +0.019 [-0.038, 0.070] | +0.259 | 75.3% | 27.1 | 27.3 | -30.6 |
| timesfm3.0_oni_persist | 9 | 86.2 | 84.0 | -0.026 [-0.057, 0.004] | +0.217 | 77.9% | 27.6 | 27.8 | -36.9 |
| timesfm3.0_oni_persist | 12 | 15.2 | 13.7 | -0.112 [-0.163, -0.067] | +0.235 | 95.3% | 6.1 | 4.7 | -4.9 |
| timesfm3.0_oni_persist | all | 50.1 | 49.4 | -0.014 [-0.032, 0.004] | +0.219 | 83.4% | nan | nan | -18.3 |
| timesfm3.0_oni_persist | jjas_months | 94.8 | 93.9 | -0.010 [-0.032, 0.011] | +0.220 | 74.9% | 30.7 | 30.9 | -37.1 |
| timesfm3.0_oni_perfect | 1 | 14.8 | 14.2 | -0.044 [-0.099, 0.012] | +0.214 | 87.2% | 5.3 | 4.4 | -2.9 |
| timesfm3.0_oni_perfect | 2 | 16.2 | 17.1 | +0.054 [-0.021, 0.134] | +0.222 | 87.9% | 5.7 | 4.9 | -4.7 |
| timesfm3.0_oni_perfect | 3 | 22.5 | 23.7 | +0.052 [0.001, 0.110] | +0.253 | 89.6% | 7.8 | 7.5 | -9.0 |
| timesfm3.0_oni_perfect | 4 | 32.2 | 32.0 | -0.005 [-0.075, 0.063] | +0.244 | 90.2% | 10.6 | 10.2 | -14.3 |
| timesfm3.0_oni_perfect | 6 | 83.2 | 84.6 | +0.017 [-0.039, 0.067] | +0.257 | 75.7% | 27.2 | 27.3 | -30.2 |
| timesfm3.0_oni_perfect | 9 | 86.1 | 84.0 | -0.025 [-0.055, 0.004] | +0.217 | 78.5% | 27.5 | 27.8 | -37.0 |
| timesfm3.0_oni_perfect | 12 | 15.5 | 13.7 | -0.128 [-0.179, -0.079] | +0.224 | 95.4% | 6.1 | 4.7 | -4.6 |
| timesfm3.0_oni_perfect | all | 50.2 | 49.4 | -0.015 [-0.033, 0.003] | +0.218 | 83.9% | nan | nan | -18.1 |
| timesfm3.0_oni_perfect | jjas_months | 94.8 | 93.9 | -0.010 [-0.033, 0.011] | +0.220 | 75.5% | 30.6 | 30.9 | -36.8 |

## Poshan underweight % (6-month horizon, rolling origin)

6 origins (cutoffs 202503-202508), 742 districts, 26,423 district-horizon rows; truth = observed (non-interpolated) values only.

- MAE (pp): TimesFM 1.691, persistence 1.399, drift 1.628
- skill vs persistence -0.209 (origin-block 90% CI [-0.254, -0.171]; district-bootstrap CI [-0.232, -0.189]); skill vs drift -0.039 [-0.106, 0.017]
- bias (pp): TimesFM +1.014, persistence +0.759; p10-p90 coverage 56.5%; pinball 0.633

| horizon | MAE TimesFM | MAE persistence | skill | n |
|---|---|---|---|---|
| 1 | 0.772 | 0.572 | -0.348 | 4414 |
| 2 | 1.191 | 0.945 | -0.260 | 4411 |
| 3 | 1.527 | 1.256 | -0.216 | 4405 |
| 4 | 1.878 | 1.563 | -0.201 | 4400 |
| 5 | 2.231 | 1.888 | -0.182 | 4396 |
| 6 | 2.552 | 2.174 | -0.174 | 4397 |

6 overlapping origins (Mar-Aug 2025 cutoffs); series are ~24 integer-rounded monthly points; the origin-block CI is wide and the origins are not independent. No pre-registered label rule exists for Poshan; descriptive only.

## Self-checks

1. Four 07-report years with the fixed 2000-24 normal (07 definition); ours / 07 report:

| year | uni corr | uni RMSE | cov corr (observed ONI) | cov RMSE | climatology RMSE |
|---|---|---|---|---|---|
| 2009 | +0.23 / +0.23 | 29.5 / 29.5 | +0.17 / +0.17 | 27.6 / 27.6 | 29.5 / 29.5 |
| 2015 | -0.04 / -0.04 | 30.3 / 30.3 | +0.04 / +0.04 | 27.1 / 27.1 | 26.7 / 26.7 |
| 2023 | +0.07 / +0.07 | 28.3 / 28.3 | -0.06 / -0.06 | 26.9 / 26.9 | 23.6 / 23.6 |
| 2025 | +0.19 / +0.19 | 41.0 / 41.0 | +0.26 / +0.26 | 39.1 / 39.1 | 35.6 / 35.6 |

Batched forecasts vs the production `backtest_rain_timesfm` rows (read-only): timesfm2.5_univariate: n=35,952, median |diff| 0.000 mm, max 0.00 mm, corr 1.00000; timesfm3.0_oni_perfect: n=35,952, median |diff| 0.000 mm, max 0.00 mm, corr 1.00000

2. Hand recomputation with plain loops (district 375, JJAS 2015): climatology 1073.03 mm (code 1073.03), actual 1041.03 (code 1041.03), persist-ONI forecast 1018.43 (code 1018.43); match = True.

## Cost and jobs

6 AI.FORECAST jobs (limit 45) plus 3 input-table jobs; AI.FORECAST bytes processed 372,839,270, billed 392,167,424, slot-ms 14,316,250; errors: 0.

| job | bytes processed | bytes billed | slot ms | secs |
|---|---|---|---|---|
| input_uni | 5,608,464 | 10,485,760 | 9,112 | 1.7 |
| input_cov_persist | 5,703,504 | 20,971,520 | 18,244 | 6.0 |
| input_cov_perfect | 5,613,456 | 20,971,520 | 17,838 | 5.2 |
| fc_uni | 72,041,416 | 72,351,744 | 1,120,833 | 54.9 |
| fc_persist | 98,979,568 | 99,614,720 | 4,196,702 | 251.3 |
| fc_perfect | 98,979,568 | 99,614,720 | 4,525,311 | 308.8 |
| fc_perfect_duplicate | 98,979,568 | 99,614,720 | 4,013,790 | 224.1 |
| fc_poshan | 1,929,575 | 10,485,760 | 158,392 | 60.1 |
| fc_poshan_duplicate | 1,929,575 | 10,485,760 | 301,222 | 89.7 |

## Published references

| claim | source | status |
|---|---|---|
| TimesFM paper abstract: zero-shot performance of the pretrained patched-decoder model comes close to supervised per-dataset models; works across history lengths, horizons and granularities. | https://arxiv.org/abs/2310.10688 | verified (abstract page opened; result tables not opened, no numbers quoted) |
| TimesFM 2.5 model card (Hugging Face) lists GiftEvalPretrain as a pre-training source and reports no evaluation numbers. | https://huggingface.co/google/timesfm-2.5-200m-pytorch | verified (page opened) |
| Google Research blog on TimesFM 3: states rank 1 among pre-trained foundation models on GIFT-Eval, FEV-Bench and Time (point and probabilistic), best average rank in multivariate mode; charts only, no numbers in the text, covariate gains not quantified; not a rainfall or monsoon test. | https://research.google/blog/timesfm-3-a-zero-shot-foundation-model-for-multivariate-forecasting/ | verified as a vendor claim (page opened); numbers not confirmed |
| BigQuery docs: TimesFM 3.0 in AI.FORECAST supports past and future covariates and multivariate targets; 2.0/2.5 do not. | https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-forecast | partly verified (seen through search-result summary of the docs pages; reference page not read line by line) |
| GIFT-Eval leaderboard entry for TimesFM 2.5 (MASE/CRPS/rank). | https://huggingface.co/spaces/Salesforce/GIFT-Eval | UNVERIFIED: page opened but the leaderboard table did not render; no number quoted |

## Limitations

- 20 test years, one monsoon drives all districts, so the effective sample is nearer 20 than the district-year count; the bootstrap blocks by year for this reason.
- JJAS interval is built from monthly 80% bounds assuming independent months (production convention); the co-monotonic column is the opposite extreme.
- TimesFM output is the 50% quantile; right-skewed monthly rain makes the sum of medians low against means (see bias).
- ONI scenarios: persistence = last knowable ONI; observed = perfect foresight. No archived real ENSO forecast was available.
- All origins of a variant are one AI.FORECAST job with a composite series id; compared with production backtest rows above.
- TimesFM 3.0 covariate path is Preview.

## Needs from Saket

- Billing: the project is a BigQuery sandbox; all annadrishti tables (including bench_*) auto-expire 2026-12-16 unless billing is enabled. The hindcast is cached in artifacts/timesfm_hindcast.parquet so the analysis re-runs without BigQuery.
- TimesFM 3.0 multivariate is Preview and token billing starts 2026-12-01: confirm cost and terms before wider use of the covariate variant.
- An archived real ENSO forecast (IRI/CPC plume as issued each December) is not stored, so the covariate was tested with perfect-ONI and persistence-ONI only; an operational forecast would sit between them.
- Pre-2000 monthly district rainfall would give longer context for the early origins.