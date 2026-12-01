# 11 Yield benchmark (EVAL_PLAN sections 2 and 4)

Generated 2026-12-01T23:29:59 by `pipeline/11_bench_yield.py`. Numbers: `artifacts/benchmarks/yield_kharif.json`, `yield_rabi.json`.

## Plain-language summary

**Kharif.** Honest (forward-chaining, train on earlier years only, test 2010-2024, 9,445 district-years): LightGBM MAE 15.85 pp vs predict-nothing 16.50 pp (skill 3.9 %), rank correlation rho 0.288 (within-year 0.254), bad-year AUC 0.639. The shipped ensemble is MAE 16.06, rho 0.253. Best naive baseline by MAE is B1 persistence at 15.82 pp (persistence B1: MAE 15.82, rho 0.236; rain-only B3: MAE 18.51, rho 0.095). LOYO as shipped (all years, 2003-2024): LightGBM MAE 16.00, rho 0.314; LOYO-minus-forward rho gap on the same 2010-2024 rows: 0.015.

Stacking gate (kharif): **ADOPT**. Forward: stacked MAE 15.80 vs shipped 16.06, rho 0.292 vs 0.253; mean analog weight 0.022 (forward), 0.001 (LOYO).

**Rabi.** Honest (forward-chaining, train on earlier years only, test 2010-2024, 6,763 district-years): LightGBM MAE 17.67 pp vs predict-nothing 18.23 pp (skill 3.1 %), rank correlation rho 0.274 (within-year 0.293), bad-year AUC 0.612. The shipped ensemble is MAE 17.84, rho 0.225. Best naive baseline by MAE is B1 persistence at 17.09 pp (persistence B1: MAE 17.09, rho 0.296; rain-only B3: MAE 20.20, rho 0.103). LOYO as shipped (all years, 2003-2024): LightGBM MAE 17.39, rho 0.324; LOYO-minus-forward rho gap on the same 2010-2024 rows: 0.046.

Stacking gate (rabi): **ADOPT**. Forward: stacked MAE 17.68 vs shipped 17.84, rho 0.271 vs 0.225; mean analog weight 0.025 (forward), 0.000 (LOYO).

Important reading notes (apply to every number below):

- All weather features are the **realised** season weather (and realised ENSO), not forecasts issued before the season. The benchmark therefore measures how well observed weather plus last year's yield explain the yield deviation; a true pre-season forecast would be weaker. See the leakage audit.
- Static structure features (irrigated share, groundwater stress, small/marginal share, top-crop share, rabi share) were built from the whole period and are not rebuilt per fold (flagged, not fixed). The ablation shows how much the model leans on them.
- Forward-chaining trains on fewer years early on (2003-2009 for the 2010 test year), so it is harder than LOYO by construction; the LOYO-vs-forward gap mixes leakage and smaller training sets.
- Ensemble weights in forward mode come from inner leave-one-year-out predictions on the training years only (1 seed), the final members use 3 seeds, as shipped. The analog member is re-fitted per fold with years < Y only.

## Kharif

Panel: 13,306 district-years with target, 689 districts, years 2003-2024.

### Reproduction of the shipped LOYO numbers (all rows)

| member | rows | MAE | rho |
|---|---|---|---|
| pred_lgbm | 13,306 | 16.07 | 0.312 |
| pred_analog | 13,267 | 17.86 | 0.082 |
| pred_ensemble | 13,306 | 16.36 | 0.287 |
| predict 0 | - | 17.02 | - |

### Forward-chaining 2010-2024 (headline) (9,445 rows)

| model | MAE | RMSE | skill vs B0 | pooled rho | within-year rho | AUC (bad yr) | recall@top20% |
|---|---|---|---|---|---|---|---|
| B0 predict 0 (trend) | 16.50 | 24.85 | 0.0 % | 0.000 | 0.000 | 0.500 | 0.200 |
| B1 persistence | 15.82 | 24.16 | 4.1 % | 0.236 | 0.233 | 0.621 | 0.318 |
| B2 district climatology | 18.33 | 26.63 | -11.1 % | -0.028 | -0.019 | 0.453 | 0.190 |
| B3 rain-only | 18.51 | 27.07 | -12.2 % | 0.095 | 0.084 | 0.538 | 0.267 |
| B4 state mean | 17.54 | 25.39 | -6.3 % | -0.028 | -0.015 | 0.448 | 0.157 |
| analog (ENSO beta) | 17.68 | 26.59 | -7.1 % | 0.057 | 0.037 | 0.544 | 0.287 |
| LightGBM | 15.85 | 23.38 | 3.9 % | 0.288 | 0.254 | 0.639 | 0.336 |
| shipped ensemble (1/MAE) | 16.06 | 24.08 | 2.7 % | 0.253 | 0.223 | 0.631 | 0.317 |
| stacked (NNLS) | 15.80 | 23.35 | 4.2 % | 0.292 | 0.256 | 0.641 | 0.339 |

Block bootstrap over test years (1000 draws, seed 11), 90 % CI of the difference:

| comparison (a minus b) | MAE diff [90% CI] | pooled rho diff [90% CI] | within-year rho diff [90% CI] | AUC diff [90% CI] | verdict (MAE / rho) |
|---|---|---|---|---|---|
| lgbm vs B0 | -0.649 [-1.091, -0.234] | 0.288 [0.235, 0.340] | 0.254 [0.212, 0.297] | 0.139 [0.103, 0.167] | a better / a better |
| lgbm vs B1 persistence | 0.030 [-0.425, 0.443] | 0.053 [-0.020, 0.123] | 0.020 [-0.046, 0.088] | 0.018 [-0.027, 0.053] | n.s. / n.s. |
| lgbm vs B2 district climatology | -2.477 [-3.134, -1.855] | 0.316 [0.240, 0.391] | 0.273 [0.214, 0.339] | 0.185 [0.137, 0.230] | a better / a better |
| lgbm vs B3 rain-only | -2.655 [-3.070, -2.232] | 0.193 [0.145, 0.239] | 0.169 [0.133, 0.207] | 0.101 [0.069, 0.128] | a better / a better |
| lgbm vs B4 state mean | -1.693 [-2.323, -1.093] | 0.316 [0.223, 0.399] | 0.268 [0.195, 0.344] | 0.191 [0.139, 0.236] | a better / a better |
| lgbm vs analog | -1.827 [-2.398, -1.243] | 0.232 [0.170, 0.296] | 0.217 [0.159, 0.276] | 0.094 [0.063, 0.125] | a better / a better |
| shipped ensemble vs lgbm | 0.205 [-0.100, 0.523] | -0.035 [-0.061, -0.008] | -0.031 [-0.055, -0.005] | -0.008 [-0.023, 0.007] | n.s. / b better |
| stacked vs shipped ensemble | -0.252 [-0.543, 0.045] | 0.038 [0.012, 0.063] | 0.033 [0.007, 0.058] | 0.010 [-0.004, 0.025] | n.s. / a better |
| stacked vs lgbm | -0.046 [-0.087, -0.011] | 0.004 [0.001, 0.007] | 0.002 [0.001, 0.004] | 0.002 [0.001, 0.004] | a better / a better |

### LOYO restricted to the same 2010-2024 rows (9,445 rows)

| model | MAE | RMSE | skill vs B0 | pooled rho | within-year rho | AUC (bad yr) | recall@top20% |
|---|---|---|---|---|---|---|---|
| B0 predict 0 (trend) | 16.50 | 24.85 | 0.0 % | 0.000 | 0.000 | 0.500 | 0.200 |
| B1 persistence | 15.84 | 24.18 | 4.0 % | 0.235 | 0.233 | 0.621 | 0.318 |
| B2 district climatology | 17.83 | 26.01 | -8.1 % | -0.122 | -0.097 | 0.392 | 0.143 |
| B3 rain-only | 17.77 | 25.69 | -7.7 % | 0.034 | 0.034 | 0.501 | 0.242 |
| B4 state mean | 17.28 | 25.32 | -4.7 % | -0.115 | -0.060 | 0.391 | 0.093 |
| analog (ENSO beta) | 17.51 | 26.55 | -6.1 % | 0.071 | 0.053 | 0.564 | 0.316 |
| LightGBM | 15.64 | 23.22 | 5.2 % | 0.303 | 0.275 | 0.646 | 0.346 |
| shipped ensemble (1/MAE) | 15.92 | 24.01 | 3.5 % | 0.273 | 0.245 | 0.645 | 0.346 |
| stacked (NNLS) | 15.65 | 23.22 | 5.2 % | 0.303 | 0.275 | 0.646 | 0.347 |

Block bootstrap over test years (1000 draws, seed 11), 90 % CI of the difference:

| comparison (a minus b) | MAE diff [90% CI] | pooled rho diff [90% CI] | within-year rho diff [90% CI] | AUC diff [90% CI] | verdict (MAE / rho) |
|---|---|---|---|---|---|
| lgbm vs B0 | -0.855 [-1.347, -0.406] | 0.303 [0.238, 0.370] | 0.275 [0.229, 0.322] | 0.146 [0.103, 0.183] | a better / a better |
| lgbm vs B1 persistence | -0.197 [-0.639, 0.244] | 0.068 [-0.006, 0.138] | 0.042 [-0.025, 0.110] | 0.025 [-0.026, 0.065] | n.s. / n.s. |
| lgbm vs B2 district climatology | -2.184 [-2.864, -1.556] | 0.425 [0.319, 0.526] | 0.373 [0.295, 0.454] | 0.254 [0.192, 0.313] | a better / a better |
| lgbm vs B3 rain-only | -2.127 [-2.587, -1.660] | 0.269 [0.198, 0.337] | 0.241 [0.195, 0.286] | 0.145 [0.106, 0.177] | a better / a better |
| lgbm vs B4 state mean | -1.634 [-2.275, -1.056] | 0.419 [0.311, 0.522] | 0.335 [0.259, 0.414] | 0.255 [0.194, 0.309] | a better / a better |
| lgbm vs analog | -1.867 [-2.368, -1.374] | 0.232 [0.186, 0.284] | 0.222 [0.173, 0.273] | 0.082 [0.063, 0.099] | a better / a better |
| shipped ensemble vs lgbm | 0.272 [-0.015, 0.559] | -0.030 [-0.050, -0.013] | -0.030 [-0.050, -0.010] | -0.001 [-0.011, 0.007] | n.s. / b better |
| stacked vs shipped ensemble | -0.269 [-0.556, 0.017] | 0.030 [0.013, 0.050] | 0.030 [0.010, 0.050] | 0.001 [-0.007, 0.011] | n.s. / a better |
| stacked vs lgbm | 0.002 [0.001, 0.005] | -0.000 [-0.000, -0.000] | -0.000 [-0.000, 0.000] | 0.000 [-0.000, 0.000] | b better / b better |

### LOYO, all rows 2003-2024 (as shipped) (13,267 rows)

| model | MAE | RMSE | skill vs B0 | pooled rho | within-year rho | AUC (bad yr) | recall@top20% |
|---|---|---|---|---|---|---|---|
| B0 predict 0 (trend) | 16.96 | 25.56 | 0.0 % | 0.000 | 0.000 | 0.500 | 0.200 |
| B1 persistence | 16.32 | 24.85 | 3.7 % | 0.226 | 0.218 | 0.613 | 0.317 |
| B2 district climatology | 18.04 | 26.40 | -6.4 % | -0.087 | -0.062 | 0.400 | 0.153 |
| B3 rain-only | 17.76 | 25.80 | -4.8 % | 0.091 | 0.094 | 0.522 | 0.262 |
| B4 state mean | 17.55 | 25.84 | -3.5 % | -0.071 | -0.019 | 0.397 | 0.107 |
| analog (ENSO beta) | 17.86 | 27.05 | -5.3 % | 0.082 | 0.067 | 0.568 | 0.326 |
| LightGBM | 16.00 | 23.89 | 5.7 % | 0.314 | 0.298 | 0.646 | 0.347 |
| shipped ensemble (1/MAE) | 16.29 | 24.63 | 3.9 % | 0.289 | 0.272 | 0.651 | 0.347 |
| stacked (NNLS) | 16.00 | 23.90 | 5.7 % | 0.314 | 0.298 | 0.647 | 0.348 |

Block bootstrap over test years (1000 draws, seed 11), 90 % CI of the difference:

| comparison (a minus b) | MAE diff [90% CI] | pooled rho diff [90% CI] | within-year rho diff [90% CI] | AUC diff [90% CI] | verdict (MAE / rho) |
|---|---|---|---|---|---|
| lgbm vs B0 | -0.961 [-1.332, -0.604] | 0.314 [0.262, 0.362] | 0.298 [0.260, 0.333] | 0.146 [0.115, 0.173] | a better / a better |
| lgbm vs B1 persistence | -0.328 [-0.661, -0.015] | 0.088 [0.031, 0.145] | 0.080 [0.024, 0.134] | 0.034 [-0.004, 0.067] | a better / a better |
| lgbm vs B2 district climatology | -2.039 [-2.499, -1.574] | 0.401 [0.319, 0.473] | 0.360 [0.306, 0.417] | 0.247 [0.200, 0.287] | a better / a better |
| lgbm vs B3 rain-only | -1.768 [-2.143, -1.390] | 0.223 [0.163, 0.276] | 0.204 [0.167, 0.242] | 0.125 [0.094, 0.149] | a better / a better |
| lgbm vs B4 state mean | -1.551 [-2.005, -1.116] | 0.385 [0.300, 0.461] | 0.317 [0.259, 0.379] | 0.249 [0.202, 0.288] | a better / a better |
| lgbm vs analog | -1.865 [-2.227, -1.508] | 0.232 [0.195, 0.271] | 0.231 [0.192, 0.271] | 0.079 [0.062, 0.093] | a better / a better |
| shipped ensemble vs lgbm | 0.292 [0.082, 0.502] | -0.025 [-0.040, -0.010] | -0.026 [-0.043, -0.008] | 0.005 [-0.004, 0.014] | b better / b better |
| stacked vs shipped ensemble | -0.290 [-0.500, -0.081] | 0.025 [0.010, 0.040] | 0.026 [0.008, 0.043] | -0.005 [-0.014, 0.004] | a better / a better |
| stacked vs lgbm | 0.002 [0.001, 0.003] | -0.000 [-0.000, -0.000] | -0.000 [-0.000, 0.000] | 0.000 [-0.000, 0.000] | b better / b better |

### Per-year (forward): MAE / rho

| year | n | B0 MAE | B1 MAE | B3 MAE | LightGBM MAE | ensemble MAE | LightGBM rho | ensemble rho | stacked rho | B1 rho | B3 rho |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2010 | 582 | 18.00 | 18.41 | 21.04 | 17.52 | 17.97 | 0.166 | 0.152 | 0.166 | 0.031 | 0.100 |
| 2011 | 588 | 22.00 | 20.74 | 21.63 | 19.45 | 20.62 | 0.365 | 0.320 | 0.365 | 0.208 | 0.228 |
| 2012 | 593 | 21.51 | 18.81 | 22.27 | 19.17 | 20.83 | 0.460 | 0.296 | 0.460 | 0.504 | 0.171 |
| 2013 | 601 | 16.73 | 16.22 | 19.39 | 16.46 | 16.70 | 0.150 | 0.145 | 0.150 | 0.203 | 0.071 |
| 2014 | 611 | 20.18 | 18.70 | 21.84 | 18.75 | 19.07 | 0.316 | 0.327 | 0.316 | 0.347 | 0.144 |
| 2015 | 617 | 18.78 | 17.95 | 21.89 | 17.90 | 17.03 | 0.251 | 0.356 | 0.251 | 0.235 | 0.084 |
| 2016 | 618 | 21.42 | 22.49 | 23.95 | 19.62 | 20.75 | 0.403 | 0.324 | 0.403 | -0.064 | 0.042 |
| 2017 | 628 | 14.75 | 14.44 | 16.60 | 14.35 | 14.28 | 0.226 | 0.210 | 0.235 | 0.211 | 0.019 |
| 2018 | 637 | 13.85 | 13.43 | 15.93 | 13.79 | 13.45 | 0.307 | 0.254 | 0.307 | 0.263 | 0.040 |
| 2019 | 643 | 13.85 | 13.65 | 17.43 | 14.58 | 14.71 | 0.130 | 0.059 | 0.130 | 0.109 | -0.044 |
| 2020 | 649 | 14.28 | 13.35 | 15.75 | 14.01 | 14.88 | 0.156 | 0.051 | 0.156 | 0.317 | 0.018 |
| 2021 | 653 | 13.18 | 12.63 | 14.65 | 14.09 | 12.92 | 0.312 | 0.330 | 0.328 | 0.231 | 0.268 |
| 2022 | 680 | 14.36 | 13.94 | 15.86 | 14.63 | 14.29 | 0.161 | 0.135 | 0.168 | 0.161 | 0.134 |
| 2023 | 682 | 14.72 | 13.96 | 16.30 | 13.30 | 13.47 | 0.251 | 0.241 | 0.253 | 0.319 | 0.004 |
| 2024 | 663 | 11.74 | 10.40 | 14.84 | 11.61 | 11.59 | 0.149 | 0.141 | 0.150 | 0.426 | -0.015 |

### Stacking gate (EVAL_PLAN section 4, applied literally)

Rule: adopt if (pooled MAE <= shipped - 0.05 pp OR rho >= shipped + 0.01) in BOTH splits AND stacked MAE <= best single member MAE + 0.05 pp in both splits (EVAL_PLAN s.4).

| split | shipped MAE | stacked MAE | shipped rho | stacked rho | LightGBM MAE | analog MAE | MAE better by >= 0.05 | rho better by >= 0.01 | not worse than best member + 0.05 | split pass |
|---|---|---|---|---|---|---|---|---|---|---|
| loyo_all | 16.288 | 15.998 | 0.289 | 0.314 | 15.996 | 17.861 | True | True | True | True |
| forward | 16.055 | 15.804 | 0.253 | 0.292 | 15.850 | 17.677 | True | True | True | True |

**Verdict: ADOPT stacking.** Mean NNLS weight on the analog: forward 0.022, LOYO 0.001; shipped 1/MAE analog weight (forward mean) 0.469. stacked = w*analog + (1-w)*lgbm (no analog-halving, rows with a missing analog use lgbm); shipped ensemble = 1/MAE weights with the analog weight halved where the ENSO response is inconsistent.

NNLS analog weight by forward test year: 2010: 0.00, 2011: 0.00, 2012: 0.00, 2013: 0.00, 2014: 0.00, 2015: 0.00, 2016: 0.00, 2017: 0.07, 2018: 0.00, 2019: 0.00, 2020: 0.00, 2021: 0.07, 2022: 0.07, 2023: 0.09, 2024: 0.02

### Feature-group ablation (forward, LightGBM, 1 seed; drop the group and refit)

| variant | features left | MAE | skill vs B0 | pooled rho | within-year rho | delta rho vs full | delta MAE vs full |
|---|---|---|---|---|---|---|---|
| full (1 seed) | 22 | 16.02 | 2.9 % | 0.277 | 0.252 | 0.000 | 0.00 |
| drop rain | 17 | 16.29 | 1.3 % | 0.221 | 0.196 | -0.057 | 0.27 |
| drop temperature | 20 | 15.96 | 3.3 % | 0.278 | 0.249 | 0.001 | -0.06 |
| drop enso_oni | 21 | 16.06 | 2.7 % | 0.247 | 0.247 | -0.030 | 0.04 |
| drop lagged_deviation | 21 | 16.73 | -1.4 % | 0.150 | 0.138 | -0.127 | 0.71 |
| drop static_structure | 13 | 15.82 | 4.1 % | 0.301 | 0.268 | 0.023 | -0.19 |
| drop v7_rain_trend | 18 | 16.05 | 2.7 % | 0.271 | 0.249 | -0.006 | 0.03 |
| drop all climate (rain+temperature+ENSO+v7) | 10 | 16.29 | 1.3 % | 0.131 | 0.151 | -0.146 | 0.27 |
| climate only (drop lagged+static) | 12 | 16.75 | -1.5 % | 0.162 | 0.129 | -0.115 | 0.73 |

### Leakage audit

| feature | latest data used for predicted season Y | verdict | flag |
|---|---|---|---|
| jjas_anomaly_pct | Sep Y (v7 moving baseline: only years < Y) | OK: realised in-season weather (<= season end) |  |
| ond_anomaly_pct | Dec Y | BORDERLINE: Oct-Dec Y rain; for JJAS-main districts it falls at / after kharif harvest (Oct-Dec). Realised, not forecast | FLAG |
| main_anom_pct | Sep Y (JJAS-main) / Dec Y (OND-main: Tamil Nadu, Puducherry + 3 districts) | OK for JJAS-main; OND-main = season end |  |
| dry_spells | Sep Y | OK: realised in-season |  |
| onset_day | Jun-Jul Y | OK |  |
| tmax_jjas_anom | Sep Y; anomaly vs a fixed 2000-2024 normal | OK in time; normal built from the whole period (includes years > Y): mild | FLAG |
| tmax_febmar_anom | Mar Y (kharif panel: before sowing); anomaly vs fixed 2000-2024 normal | OK in time; whole-period normal: mild | FLAG |
| oni_jja_son | Nov Y (mean ONI JJA..SON of year Y) | OK: <= season end; realised, not the forecast issued at sowing |  |
| prev_year_ydev | Y-1 (Theil-Sen deviation of year Y-1, trend from years < Y-1) | OK |  |
| irrigated_share | crops_latest.parquet: latest-year / whole-period value | STATIC WHOLE-PERIOD: built with data after Y for most test years | FLAG |
| small_marginal_share | agri-census snapshot (static) | STATIC WHOLE-PERIOD | FLAG |
| gw_stress_idx | groundwater snapshot (static, latest) | STATIC WHOLE-PERIOD | FLAG |
| simpson_div | crop-year Y area mix (year-specific), gaps filled with the district median over ALL years then the latest value | CONCURRENT + whole-period fill: sown-area mix of the predicted year itself | FLAG |
| top_crop_share | same as simpson_div | CONCURRENT + whole-period fill | FLAG |
| state, main_season_ond, lat, lon | static geography | OK (time-invariant) |  |
| rain_trend_pct_decade, normal_now_mm, normal_shift_pct | years < Y only (Theil-Sen of the 15 previous years; mean of earlier years); homogenisation ratio of the 1990s data uses the 2000-2020 overlap | OK (past-only); the 1990s rescaling ratio uses the whole 2000-2020 overlap: negligible |  |
| elnino_consistency | pooled El Nino response from event years < Y | OK (past-only) |  |
| target (trend) | Theil-Sen trend of the 10 previous crop years | OK (past-only) |  |
| analog: DEFICIT_YEARS list | hard-coded deficit years 2002,04,09,12,14,15,23 chosen with hindsight; betas use only years < Y in forward mode | HINDSIGHT in the choice of which years count as deficit years (the list includes years > Y); static rainfed_share multiplier (latest) | FLAG |

Forward rows need no dropped training year in either season: a training row for sowing/crop year y <= Y-1 uses data up to Dec y (kharif) or Mar y+1 (rabi), all before test season Y starts, so the shipped LOYO rule 'drop Y+1' is unnecessary when only earlier years train.

| member | LOYO rho (2010-24 rows) | forward rho | gap | LOYO within-year rho | forward within-year rho | LOYO MAE | forward MAE | flag > 0.10 |
|---|---|---|---|---|---|---|---|---|
| LightGBM | 0.303 | 0.288 | 0.015 | 0.275 | 0.254 | 15.64 | 15.85 |  |
| shipped ensemble (1/MAE) | 0.273 | 0.253 | 0.019 | 0.245 | 0.223 | 15.92 | 16.06 |  |
| analog (ENSO beta) | 0.071 | 0.057 | 0.015 | 0.053 | 0.037 | 17.51 | 17.68 |  |
| stacked (NNLS) | 0.303 | 0.292 | 0.011 | 0.275 | 0.256 | 15.65 | 15.80 |  |
| B1 persistence | 0.235 | 0.236 | -0.000 | 0.233 | 0.233 | 15.84 | 15.82 |  |
| B3 rain-only | 0.034 | 0.095 | -0.061 | 0.034 | 0.084 | 17.77 | 18.51 |  |

## Rabi

Panel: 10,606 district-years with target, 602 districts, years 2003-2024.

### Reproduction of the shipped LOYO numbers (all rows)

| member | rows | MAE | rho |
|---|---|---|---|
| pred_lgbm | 10,606 | 17.39 | 0.324 |
| pred_analog | 10,606 | 19.73 | -0.012 |
| pred_ensemble | 10,606 | 17.89 | 0.258 |
| predict 0 | - | 18.63 | - |

### Forward-chaining 2010-2024 (headline) (6,763 rows)

| model | MAE | RMSE | skill vs B0 | pooled rho | within-year rho | AUC (bad yr) | recall@top20% |
|---|---|---|---|---|---|---|---|
| B0 predict 0 (trend) | 18.23 | 27.74 | 0.0 % | 0.000 | 0.000 | 0.500 | 0.200 |
| B1 persistence | 17.09 | 25.88 | 6.3 % | 0.296 | 0.281 | 0.639 | 0.315 |
| B2 district climatology | 19.72 | 28.23 | -8.2 % | 0.053 | 0.064 | 0.465 | 0.177 |
| B3 rain-only | 20.20 | 30.14 | -10.8 % | 0.103 | 0.106 | 0.489 | 0.199 |
| B4 state mean | 19.17 | 27.34 | -5.1 % | 0.063 | 0.090 | 0.469 | 0.195 |
| analog (ENSO beta) | 19.29 | 28.50 | -5.8 % | -0.011 | 0.005 | 0.512 | 0.212 |
| LightGBM | 17.67 | 25.35 | 3.1 % | 0.274 | 0.293 | 0.612 | 0.289 |
| shipped ensemble (1/MAE) | 17.84 | 26.15 | 2.1 % | 0.225 | 0.260 | 0.593 | 0.273 |
| stacked (NNLS) | 17.68 | 25.36 | 3.0 % | 0.271 | 0.292 | 0.610 | 0.284 |

Block bootstrap over test years (1000 draws, seed 11), 90 % CI of the difference:

| comparison (a minus b) | MAE diff [90% CI] | pooled rho diff [90% CI] | within-year rho diff [90% CI] | AUC diff [90% CI] | verdict (MAE / rho) |
|---|---|---|---|---|---|
| lgbm vs B0 | -0.562 [-1.014, -0.065] | 0.274 [0.214, 0.334] | 0.293 [0.255, 0.331] | 0.112 [0.071, 0.153] | a better / a better |
| lgbm vs B1 persistence | 0.584 [0.102, 1.053] | -0.022 [-0.081, 0.043] | 0.012 [-0.052, 0.088] | -0.027 [-0.070, 0.008] | b better / n.s. |
| lgbm vs B2 district climatology | -2.052 [-2.457, -1.597] | 0.221 [0.170, 0.267] | 0.228 [0.172, 0.281] | 0.147 [0.109, 0.186] | a better / a better |
| lgbm vs B3 rain-only | -2.533 [-3.011, -2.067] | 0.172 [0.110, 0.233] | 0.187 [0.128, 0.241] | 0.123 [0.085, 0.164] | a better / a better |
| lgbm vs B4 state mean | -1.495 [-1.880, -1.051] | 0.211 [0.145, 0.275] | 0.203 [0.120, 0.283] | 0.142 [0.103, 0.188] | a better / a better |
| lgbm vs analog | -1.617 [-2.315, -0.880] | 0.285 [0.205, 0.374] | 0.288 [0.246, 0.330] | 0.100 [0.044, 0.159] | a better / a better |
| shipped ensemble vs lgbm | 0.170 [-0.174, 0.472] | -0.049 [-0.098, -0.010] | -0.033 [-0.062, -0.009] | -0.019 [-0.049, 0.006] | n.s. / b better |
| stacked vs shipped ensemble | -0.163 [-0.452, 0.176] | 0.046 [0.008, 0.091] | 0.032 [0.009, 0.060] | 0.017 [-0.006, 0.047] | n.s. / a better |
| stacked vs lgbm | 0.008 [-0.008, 0.029] | -0.004 [-0.007, -0.000] | -0.001 [-0.002, 0.000] | -0.001 [-0.003, 0.000] | n.s. / b better |

### LOYO restricted to the same 2010-2024 rows (6,763 rows)

| model | MAE | RMSE | skill vs B0 | pooled rho | within-year rho | AUC (bad yr) | recall@top20% |
|---|---|---|---|---|---|---|---|
| B0 predict 0 (trend) | 18.23 | 27.74 | 0.0 % | 0.000 | 0.000 | 0.500 | 0.200 |
| B1 persistence | 17.12 | 25.93 | 6.1 % | 0.293 | 0.281 | 0.637 | 0.309 |
| B2 district climatology | 19.49 | 27.81 | -6.9 % | 0.007 | 0.017 | 0.427 | 0.135 |
| B3 rain-only | 20.31 | 54.56 | -11.4 % | 0.080 | 0.074 | 0.472 | 0.192 |
| B4 state mean | 18.90 | 27.09 | -3.6 % | 0.034 | 0.075 | 0.440 | 0.103 |
| analog (ENSO beta) | 19.25 | 28.60 | -5.6 % | -0.025 | -0.008 | 0.509 | 0.216 |
| LightGBM | 17.17 | 24.81 | 5.8 % | 0.320 | 0.316 | 0.634 | 0.325 |
| shipped ensemble (1/MAE) | 17.52 | 25.82 | 3.9 % | 0.268 | 0.273 | 0.616 | 0.298 |
| stacked (NNLS) | 17.17 | 24.81 | 5.8 % | 0.320 | 0.316 | 0.634 | 0.325 |

Block bootstrap over test years (1000 draws, seed 11), 90 % CI of the difference:

| comparison (a minus b) | MAE diff [90% CI] | pooled rho diff [90% CI] | within-year rho diff [90% CI] | AUC diff [90% CI] | verdict (MAE / rho) |
|---|---|---|---|---|---|
| lgbm vs B0 | -1.061 [-1.492, -0.601] | 0.320 [0.248, 0.386] | 0.316 [0.276, 0.355] | 0.134 [0.078, 0.183] | a better / a better |
| lgbm vs B1 persistence | 0.048 [-0.393, 0.479] | 0.027 [-0.043, 0.093] | 0.035 [-0.035, 0.105] | -0.004 [-0.059, 0.041] | n.s. / n.s. |
| lgbm vs B2 district climatology | -2.321 [-2.956, -1.773] | 0.314 [0.227, 0.395] | 0.299 [0.225, 0.371] | 0.207 [0.151, 0.262] | a better / a better |
| lgbm vs B3 rain-only | -3.136 [-4.355, -2.150] | 0.240 [0.157, 0.324] | 0.242 [0.171, 0.308] | 0.161 [0.110, 0.211] | a better / a better |
| lgbm vs B4 state mean | -1.724 [-2.317, -1.205] | 0.286 [0.198, 0.364] | 0.241 [0.160, 0.325] | 0.194 [0.139, 0.252] | a better / a better |
| lgbm vs analog | -2.081 [-2.863, -1.314] | 0.345 [0.248, 0.435] | 0.324 [0.268, 0.377] | 0.125 [0.059, 0.185] | a better / a better |
| shipped ensemble vs lgbm | 0.350 [0.045, 0.659] | -0.052 [-0.089, -0.018] | -0.043 [-0.077, -0.014] | -0.018 [-0.037, -0.001] | b better / b better |
| stacked vs shipped ensemble | -0.350 [-0.659, -0.045] | 0.052 [0.018, 0.089] | 0.043 [0.014, 0.077] | 0.018 [0.001, 0.037] | a better / a better |
| stacked vs lgbm | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | n.s. / n.s. |

### LOYO, all rows 2003-2024 (as shipped) (10,606 rows)

| model | MAE | RMSE | skill vs B0 | pooled rho | within-year rho | AUC (bad yr) | recall@top20% |
|---|---|---|---|---|---|---|---|
| B0 predict 0 (trend) | 18.63 | 28.00 | 0.0 % | 0.000 | 0.000 | 0.500 | 0.200 |
| B1 persistence | 17.65 | 26.50 | 5.3 % | 0.261 | 0.232 | 0.624 | 0.309 |
| B2 district climatology | 19.65 | 27.93 | -5.5 % | 0.001 | 0.019 | 0.421 | 0.137 |
| B3 rain-only | 20.26 | 46.85 | -8.7 % | 0.065 | 0.063 | 0.470 | 0.193 |
| B4 state mean | 19.13 | 27.38 | -2.7 % | 0.009 | 0.058 | 0.427 | 0.093 |
| analog (ENSO beta) | 19.73 | 29.24 | -5.9 % | -0.012 | -0.008 | 0.510 | 0.210 |
| LightGBM | 17.39 | 25.21 | 6.7 % | 0.324 | 0.320 | 0.638 | 0.334 |
| shipped ensemble (1/MAE) | 17.89 | 26.38 | 4.0 % | 0.258 | 0.264 | 0.611 | 0.298 |
| stacked (NNLS) | 17.39 | 25.21 | 6.7 % | 0.324 | 0.320 | 0.638 | 0.334 |

Block bootstrap over test years (1000 draws, seed 11), 90 % CI of the difference:

| comparison (a minus b) | MAE diff [90% CI] | pooled rho diff [90% CI] | within-year rho diff [90% CI] | AUC diff [90% CI] | verdict (MAE / rho) |
|---|---|---|---|---|---|
| lgbm vs B0 | -1.243 [-1.647, -0.864] | 0.324 [0.273, 0.376] | 0.320 [0.283, 0.355] | 0.138 [0.098, 0.176] | a better / a better |
| lgbm vs B1 persistence | -0.257 [-0.596, 0.090] | 0.063 [0.006, 0.119] | 0.087 [0.036, 0.137] | 0.014 [-0.026, 0.049] | n.s. / a better |
| lgbm vs B2 district climatology | -2.263 [-2.748, -1.786] | 0.323 [0.255, 0.387] | 0.300 [0.251, 0.347] | 0.218 [0.177, 0.259] | a better / a better |
| lgbm vs B3 rain-only | -2.870 [-3.720, -2.130] | 0.259 [0.185, 0.332] | 0.257 [0.205, 0.309] | 0.168 [0.131, 0.208] | a better / a better |
| lgbm vs B4 state mean | -1.741 [-2.189, -1.317] | 0.315 [0.246, 0.380] | 0.262 [0.209, 0.314] | 0.212 [0.168, 0.253] | a better / a better |
| lgbm vs analog | -2.335 [-2.991, -1.759] | 0.336 [0.263, 0.410] | 0.328 [0.269, 0.385] | 0.128 [0.081, 0.175] | a better / a better |
| shipped ensemble vs lgbm | 0.501 [0.261, 0.772] | -0.066 [-0.101, -0.034] | -0.055 [-0.090, -0.024] | -0.027 [-0.044, -0.012] | b better / b better |
| stacked vs shipped ensemble | -0.501 [-0.772, -0.261] | 0.066 [0.034, 0.101] | 0.055 [0.024, 0.090] | 0.027 [0.012, 0.044] | a better / a better |
| stacked vs lgbm | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | n.s. / n.s. |

### Per-year (forward): MAE / rho

| year | n | B0 MAE | B1 MAE | B3 MAE | LightGBM MAE | ensemble MAE | LightGBM rho | ensemble rho | stacked rho | B1 rho | B3 rho |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2012 | 461 | 19.31 | 16.59 | 21.58 | 17.36 | 17.54 | 0.496 | 0.496 | 0.496 | 0.532 | 0.009 |
| 2013 | 468 | 15.15 | 14.82 | 18.71 | 17.27 | 15.43 | 0.127 | 0.127 | 0.127 | 0.204 | -0.013 |
| 2014 | 476 | 23.97 | 23.84 | 27.36 | 24.57 | 24.01 | 0.314 | 0.314 | 0.314 | 0.137 | 0.197 |
| 2015 | 490 | 18.03 | 15.54 | 22.09 | 17.44 | 18.66 | 0.337 | 0.182 | 0.327 | 0.317 | 0.130 |
| 2016 | 495 | 19.66 | 21.13 | 22.94 | 19.46 | 19.19 | 0.301 | 0.301 | 0.301 | -0.066 | 0.010 |
| 2017 | 507 | 15.66 | 14.97 | 17.18 | 14.73 | 14.92 | 0.315 | 0.315 | 0.315 | 0.306 | 0.010 |
| 2018 | 528 | 15.65 | 15.06 | 17.20 | 14.47 | 15.69 | 0.307 | 0.146 | 0.307 | 0.224 | 0.116 |
| 2019 | 531 | 19.94 | 19.63 | 21.20 | 19.29 | 19.41 | 0.189 | 0.189 | 0.189 | 0.094 | 0.185 |
| 2020 | 542 | 16.52 | 15.41 | 18.52 | 15.97 | 15.95 | 0.266 | 0.275 | 0.267 | 0.298 | 0.085 |
| 2021 | 539 | 14.47 | 12.98 | 15.89 | 14.24 | 14.57 | 0.347 | 0.287 | 0.347 | 0.364 | 0.293 |
| 2022 | 578 | 17.94 | 17.17 | 19.18 | 18.23 | 18.22 | 0.210 | 0.183 | 0.210 | 0.255 | 0.200 |
| 2023 | 582 | 20.29 | 18.63 | 20.88 | 18.96 | 19.47 | 0.318 | 0.279 | 0.318 | 0.410 | 0.055 |
| 2024 | 566 | 20.54 | 16.73 | 20.91 | 18.20 | 19.04 | 0.281 | 0.281 | 0.281 | 0.572 | 0.098 |

### Stacking gate (EVAL_PLAN section 4, applied literally)

Rule: adopt if (pooled MAE <= shipped - 0.05 pp OR rho >= shipped + 0.01) in BOTH splits AND stacked MAE <= best single member MAE + 0.05 pp in both splits (EVAL_PLAN s.4).

| split | shipped MAE | stacked MAE | shipped rho | stacked rho | LightGBM MAE | analog MAE | MAE better by >= 0.05 | rho better by >= 0.01 | not worse than best member + 0.05 | split pass |
|---|---|---|---|---|---|---|---|---|---|---|
| loyo_all | 17.890 | 17.390 | 0.258 | 0.324 | 17.390 | 19.725 | True | True | True | True |
| forward | 17.842 | 17.679 | 0.225 | 0.271 | 17.672 | 19.289 | True | True | True | True |

**Verdict: ADOPT stacking.** Mean NNLS weight on the analog: forward 0.025, LOYO 0.000; shipped 1/MAE analog weight (forward mean) 0.481. stacked = w*analog + (1-w)*lgbm (no analog-halving, rows with a missing analog use lgbm); shipped ensemble = 1/MAE weights with the analog weight halved where the ENSO response is inconsistent.

NNLS analog weight by forward test year: 2010: 0.00, 2011: 0.00, 2012: 0.00, 2013: 0.00, 2014: 0.02, 2015: 0.07, 2016: 0.03, 2017: 0.21, 2018: 0.02, 2019: 0.00, 2020: 0.01, 2021: 0.00, 2022: 0.00, 2023: 0.00, 2024: 0.00

### Feature-group ablation (forward, LightGBM, 1 seed; drop the group and refit)

| variant | features left | MAE | skill vs B0 | pooled rho | within-year rho | delta rho vs full | delta MAE vs full |
|---|---|---|---|---|---|---|---|
| full (1 seed) | 18 | 17.70 | 2.9 % | 0.279 | 0.280 | 0.000 | 0.00 |
| drop rain | 16 | 17.95 | 1.6 % | 0.255 | 0.286 | -0.025 | 0.25 |
| drop temperature | 17 | 17.37 | 4.8 % | 0.295 | 0.303 | 0.016 | -0.33 |
| drop enso_oni | 17 | 17.62 | 3.4 % | 0.284 | 0.285 | 0.005 | -0.07 |
| drop lagged_deviation | 16 | 19.05 | -4.5 % | 0.090 | 0.110 | -0.189 | 1.35 |
| drop static_structure | 10 | 17.72 | 2.8 % | 0.278 | 0.289 | -0.002 | 0.03 |
| drop v7_rain_trend | 14 | 17.73 | 2.8 % | 0.283 | 0.285 | 0.004 | 0.03 |
| drop all climate (rain+temperature+ENSO+v7) | 10 | 17.34 | 4.9 % | 0.297 | 0.317 | 0.018 | -0.35 |
| climate only (drop lagged+static) | 8 | 19.06 | -4.5 % | 0.041 | 0.055 | -0.238 | 1.36 |

### Leakage audit

| feature | latest data used for predicted season Y | verdict | flag |
|---|---|---|---|
| ond_anomaly_pct | Dec Y (v7 moving baseline: only years < Y) | OK: realised in-season (sowing Oct Y) |  |
| jjas_anomaly_pct | Sep Y | OK: previous monsoon, before sowing |  |
| tmax_febmar_anom | Mar Y+1 (= harvest month), anomaly vs fixed 2000-2024 normal | OK <= season end, but it is REALISED terminal heat, unknowable at sowing; whole-period normal: mild | FLAG |
| oni_ndj | Jan Y+1 (NDJ) | OK <= season end; realised ENSO state |  |
| prev_kharif_dev | kharif deviation of year Y (harvest Oct-Dec Y) | OK <= season end but only known after rabi sowing (Dec Y) |  |
| prev_rabi_dev | rabi deviation of year Y-1 (harvest Mar Y) | OK |  |
| irrigated_share, small_marginal_share, top_crop_share | crops_latest / census snapshot, latest value | STATIC WHOLE-PERIOD | FLAG |
| gw_stress_idx | groundwater snapshot (latest) | STATIC WHOLE-PERIOD | FLAG |
| rabi_share | median of crop years 2018-2024 (rabi / total foodgrain area) | STATIC WHOLE-PERIOD: uses years > Y for test years before 2024 | FLAG |
| state, lat, lon | static geography | OK |  |
| rain_trend_pct_decade, normal_now_mm, normal_shift_pct, elnino_consistency | years < Y only (as kharif, OND series) | OK (past-only) |  |
| target (trend) | Theil-Sen trend of the 10 previous rabi crop years | OK (past-only) |  |
| analog (phase betas) | El Nino / La Nina minus neutral deviations, years < Y in forward mode | OK in forward mode (shipped LOYO uses all other years incl. future) |  |

Forward rows need no dropped training year in either season: a training row for sowing/crop year y <= Y-1 uses data up to Dec y (kharif) or Mar y+1 (rabi), all before test season Y starts, so the shipped LOYO rule 'drop Y+1' is unnecessary when only earlier years train.

| member | LOYO rho (2010-24 rows) | forward rho | gap | LOYO within-year rho | forward within-year rho | LOYO MAE | forward MAE | flag > 0.10 |
|---|---|---|---|---|---|---|---|---|
| LightGBM | 0.320 | 0.274 | 0.046 | 0.316 | 0.293 | 17.17 | 17.67 |  |
| shipped ensemble (1/MAE) | 0.268 | 0.225 | 0.043 | 0.273 | 0.260 | 17.52 | 17.84 |  |
| analog (ENSO beta) | -0.025 | -0.011 | -0.015 | -0.008 | 0.005 | 19.25 | 19.29 |  |
| stacked (NNLS) | 0.320 | 0.271 | 0.050 | 0.316 | 0.292 | 17.17 | 17.68 |  |
| B1 persistence | 0.293 | 0.296 | -0.002 | 0.281 | 0.281 | 17.12 | 17.09 |  |
| B3 rain-only | 0.080 | 0.103 | -0.023 | 0.074 | 0.106 | 20.31 | 20.20 |  |

## Method notes and deviations

- B1: through-origin OLS coefficient of the deviation on last year's deviation (train rows); rows with no previous deviation predict 0.
- B3: per district a_d + b_d * season rain anomaly (kharif `main_anom_pct`, rabi `ond_anomaly_pct`); b_d = w*b_district + (1-w)*b_state with w = n/(n+8), b_state = within-district pooled OLS slope of the state; the intercept is the district mean (so B3 contains B2).
- B2 / B4: unseen district falls back to the state mean, then 0. In LOYO every baseline is trained on all years except Y and Y+1 (as the shipped LightGBM).
- Analog in forward mode: betas, neutral-year means and (kharif) the deficit-year contrast use only years < Y; the pooled El Nino response and the inconsistency label already use events before Y. Difference to shipped LOYO: shipped betas use all other years, including future ones.
- Ensemble/stack weights in forward mode from inner leave-one-year-out predictions inside years < Y (1 seed, same hyper-parameters). In LOYO the stack weight for year Y is fitted on the other years' shipped out-of-sample predictions (these were produced by models that saw Y; mild optimism for the stack, none for the shipped ensemble weights which are global).
- Bootstrap resamples whole test years; pooled rho/AUC are recomputed on the concatenated rows of the drawn years. B0 has constant predictions: rho 0, AUC 0.5, recall 0.2 by convention.
- Versions: python 3.11.9, lightgbm 4.6.0, scikit-learn 1.3.0, scipy 1.11.4, numpy 1.26.4, pandas 2.0.3. Runtime 3.2 min.
