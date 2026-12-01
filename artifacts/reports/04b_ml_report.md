# 04b ML ensemble report

Target `ydev_pct`: foodgrain yield deviation (%) from a Theil-Sen trend fitted on the prior 10 crop years (>= 6 obs), clipped +/-100 -- identical to the 04_risk hindcast `actual_dev`. Panel: **13,306 district-years** (689 districts, 2003-2024; no target before 2003 because the trend needs 6 prior years from 1997, so the 2002 fold is empty). Features (22): jjas_anomaly_pct, ond_anomaly_pct, main_anom_pct, dry_spells, onset_day, tmax_jjas_anom, tmax_febmar_anom, oni_jja_son, prev_year_ydev, irrigated_share, simpson_div, top_crop_share, small_marginal_share, gw_stress_idx, state, main_season_ond, lat, lon, rain_trend_pct_decade, normal_now_mm, normal_shift_pct, elnino_consistency (`main_anom_pct` = the district's main-season anomaly, OND for TN/Puducherry/Nellore/Chittoor/Prakasam, added so the ML models see the same driver as the analog).

## Harness

Leave-one-year-out over 2003-2024 (held-out year predicted by a model trained on all other years, except Y+1 which is dropped because its `prev_year_ydev` feature contains Y's target). This is **not** a forecasting backtest: training includes future years, which is the right design for 'does the model generalise to an unseen monsoon' but flatters models that learn secular structure. `analog` = 04_risk formula `clip(beta x f x (0.4+0.6 rainfed))` with beta, El Nino/neutral anomaly means recomputed excluding the held-out year (from this same ydev panel, so betas are noisier than the shipped ones: ydev starts 2003 -> El Nino years 2004/06/09/15/18/23). `analog_shipped` uses the shipped `beta_used_pct` (computed on all years incl. the held-out one: **optimistic/leaky**, reference only). `lgbm` = LightGBM huber, 3-seed mean, early stopping on 1/6 of training years held out. `tabfm` = TabFM zero-shot regression -- **NOT AVAILABLE**: disabled via --no-tabfm

Sign conventions: rho = Spearman(predicted shock, actual deviation), **positive = good**; tercile gap = mean actual dev of worst-predicted tercile minus best-predicted tercile, **negative = good** (same sign as 04_risk's top-minus-bottom).

## Pooled results (13,267 held-out district-years from 22 folds (2003-2024) where every member has a prediction)

| model | MAE (pp) | pooled rho | mean within-year rho | mean per-year MAE |
|---|---|---|---|---|
| analog | 17.86 | 0.082 | 0.067 | 18.02 |
| analog_shipped | 17.57 | 0.141 | 0.109 | 17.74 |
| lgbm | 16.00 | 0.314 | 0.296 | 16.20 |
| ensemble | 16.00 | 0.314 | 0.296 | 16.20 |
| (predict 0) | 16.96 | - | - | - |
| (predict global mean) | 17.14 | - | - | - |

All 13,306 rows / 23 folds, models without the TabFM CPU restriction:

| model | MAE (pp) | pooled rho | mean within-year rho |
|---|---|---|---|
| analog | 17.86 | 0.082 | 0.067 |
| analog_shipped | 17.57 | 0.141 | 0.109 |
| lgbm | 16.07 | 0.312 | 0.296 |
| ensemble | 16.07 | 0.311 | 0.296 |
| (predict 0) | 17.02 | - | - |

## Hindcast years (the 4 years 04_risk reports)

| year | phase | n | analog MAE / rho / gap | lgbm MAE / rho / gap | tabfm MAE / rho / gap | ensemble MAE / rho / gap |
|---|---|---|---|---|---|---|
| 2009 | El Niño | 577 | 16.73 / 0.182 / -9.96 | 15.86 / 0.284 / -17.00 | - | 15.86 / 0.284 / -17.00 |
| 2014 | Neutral | 613 | 20.17 / 0.205 / -12.06 | 18.36 / 0.387 / -19.93 | - | 18.36 / 0.387 / -19.93 |
| 2015 | El Niño | 620 | 16.50 / 0.309 / -14.43 | 16.33 / 0.356 / -12.87 | - | 16.33 / 0.356 / -12.87 |
| 2023 | El Niño | 685 | 14.92 / 0.081 / -0.75 | 13.53 / 0.257 / -11.83 | - | 13.53 / 0.257 / -11.83 |

## Per-year rho (all folds)

| year | phase | n | analog | analog_shipped | lgbm | tabfm | ensemble |
|---|---|---|---|---|---|---|---|
| 2003 | Neutral | 474 | 0.043 | 0.028 | 0.417 | - | 0.417 |
| 2004 | El Niño | 533 | -0.030 | 0.189 | 0.305 | - | 0.305 |
| 2005 | Neutral | 557 | 0.189 | 0.112 | 0.435 | - | 0.435 |
| 2006 | El Niño | 560 | 0.001 | 0.050 | 0.238 | - | 0.237 |
| 2007 | La Niña | 560 | 0.118 | 0.119 | 0.414 | - | 0.414 |
| 2008 | Neutral | 561 | 0.164 | 0.116 | 0.334 | - | 0.334 |
| 2009 | El Niño | 577 | 0.182 | 0.349 | 0.284 | - | 0.284 |
| 2010 | La Niña | 583 | 0.079 | 0.076 | 0.224 | - | 0.224 |
| 2011 | La Niña | 590 | 0.080 | 0.145 | 0.403 | - | 0.405 |
| 2012 | Neutral | 595 | -0.053 | 0.068 | 0.477 | - | 0.477 |
| 2013 | Neutral | 603 | 0.007 | -0.101 | 0.150 | - | 0.150 |
| 2014 | Neutral | 613 | 0.205 | 0.207 | 0.387 | - | 0.387 |
| 2015 | El Niño | 620 | 0.309 | 0.513 | 0.356 | - | 0.356 |
| 2016 | Neutral | 621 | 0.016 | -0.045 | 0.344 | - | 0.341 |
| 2017 | Neutral | 631 | 0.092 | -0.006 | 0.286 | - | 0.286 |
| 2018 | El Niño | 640 | 0.029 | 0.205 | 0.273 | - | 0.273 |
| 2019 | Neutral | 646 | -0.101 | -0.124 | 0.092 | - | 0.092 |
| 2020 | La Niña | 652 | -0.125 | -0.167 | 0.172 | - | 0.172 |
| 2021 | La Niña | 656 | 0.014 | 0.113 | 0.360 | - | 0.360 |
| 2022 | La Niña | 683 | 0.102 | 0.148 | 0.161 | - | 0.161 |
| 2023 | El Niño | 685 | 0.081 | 0.401 | 0.257 | - | 0.257 |
| 2024 | Neutral | 666 | 0.064 | -0.007 | 0.142 | - | 0.142 |

## Per-year MAE

| year | analog | lgbm | tabfm | ensemble |
|---|---|---|---|---|
| 2003 | 22.88 | 21.30 | - | 21.30 |
| 2004 | 20.00 | 17.58 | - | 17.58 |
| 2005 | 17.03 | 14.93 | - | 14.93 |
| 2006 | 19.85 | 18.10 | - | 18.10 |
| 2007 | 17.67 | 14.67 | - | 14.67 |
| 2008 | 17.67 | 16.38 | - | 16.38 |
| 2009 | 16.73 | 15.86 | - | 15.86 |
| 2010 | 20.05 | 17.27 | - | 17.27 |
| 2011 | 23.07 | 18.97 | - | 18.98 |
| 2012 | 22.62 | 18.79 | - | 18.80 |
| 2013 | 18.83 | 16.32 | - | 16.32 |
| 2014 | 20.17 | 18.36 | - | 18.36 |
| 2015 | 16.50 | 16.33 | - | 16.33 |
| 2016 | 22.70 | 20.62 | - | 20.63 |
| 2017 | 15.87 | 14.09 | - | 14.09 |
| 2018 | 15.05 | 13.82 | - | 13.82 |
| 2019 | 15.83 | 14.66 | - | 14.66 |
| 2020 | 16.99 | 14.13 | - | 14.13 |
| 2021 | 14.02 | 14.25 | - | 14.25 |
| 2022 | 15.46 | 14.67 | - | 14.67 |
| 2023 | 14.92 | 13.53 | - | 13.53 |
| 2024 | 12.50 | 11.73 | - | 11.73 |

## LightGBM feature importance (gain %, final model on all years, 3-seed sum)

| feature | gain % |
|---|---|
| prev_year_ydev | 27.8 |
| state | 21.2 |
| oni_jja_son | 12.0 |
| main_anom_pct | 7.8 |
| tmax_jjas_anom | 5.7 |
| tmax_febmar_anom | 5.4 |
| ond_anomaly_pct | 4.8 |
| rain_trend_pct_decade | 2.7 |
| lat | 2.3 |
| jjas_anomaly_pct | 2.1 |
| normal_now_mm | 1.8 |
| onset_day | 1.2 |
| irrigated_share | 1.2 |
| simpson_div | 1.0 |
| gw_stress_idx | 0.7 |
| lon | 0.7 |
| top_crop_share | 0.6 |
| small_marginal_share | 0.5 |
| dry_spells | 0.3 |
| normal_shift_pct | 0.2 |
| elnino_consistency | 0.1 |
| main_season_ond | 0.0 |

## Ensemble weights

| member | weight (v9: stacked, non-negative least squares on the leave-one-year-out predictions; hindcast uses nested per-year weights) |
|---|---|
| analog | 0.000 |
| lgbm | 1.000 |
| tabfm | null (unavailable) |

## Scenario predictions (today)

753 scored districts x 4 scenarios (v4: analog member = pure phases, El Nino p = 1; `lanina` follows the flood rule: analog = beta_LaNina only where La Nina-year rain > +15 % and beta_LaNina < 0, ensemble gated the same way - 75 flood-flagged districts). Mean shock % and member spread:

| scenario | analog | lgbm | tabfm | ensemble | spread |
|---|---|---|---|---|---|
| neutral | 0.00 | -0.17 | - | -0.17 | 2.91 |
| elnino | -4.34 | -5.98 | - | -5.98 | 4.44 |
| elnino_strong | -7.08 | -8.16 | - | -8.16 | 5.87 |
| lanina | -0.61 | 4.94 | - | -0.00 | 5.91 |

Rank correlation of analog with other members across districts: {"elnino": {"shock_lgbm_pct": 0.589}, "elnino_strong": {"shock_lgbm_pct": 0.644}, "lanina": {"shock_lgbm_pct": -0.148}, "neutral": {"shock_lgbm_pct": 0.0}}

## Honest conclusion

- Pooled MAE: best = **lgbm** (16.00 pp) vs analog 17.86 pp, predict-0 16.96 pp. Within-year ranking (what the risk score needs): best mean rho = **lgbm** (0.296) vs analog 0.067.
- ML members see year-specific weather (dry spells, onset, heat, previous-year yield) and the district's static structure, so they can rank districts within a year; the analog uses one anomaly and a fixed per-district beta and is blind to everything else. The ML advantage is largest where the analog's beta is noisy (few El Nino years, 6 in the ydev panel).
- Caveats: (1) LOYO trains on future years (not a true forecast skill estimate); (2) yield deviation is noisy and partially reporting-error driven (clip +/-100), so absolute MAE floors are high; (3) scenario rows are synthetic composites (El Nino-year mean dry spells/onset/tmax, ONI +1.5/+2.2) that average out year-specific extremes, so ML scenario shocks are shrunk towards the mean vs. any real year; (4) the ML models extrapolate `oni_jja_son`=2.2 using only 2015/2023 (~1.0-2.0) so strong scenario is mostly the rainfall-anomaly channel; (5) the analog n=719 scored districts, ML trained on all districts with a target; (6) trailing Theil-Sen detrending means a target year following a drop has an inflated deviation (mean reversion) which prev_year_ydev partly exploits -- it is a legitimate predictor but not climate-driven.
- Sample sizes: 13,306 train rows overall, ~578 per held-out year, hindcast years n = 577, 613, 620, 685.
- TabFM: unavailable (disabled via --no-tabfm); `tabfm` slot is null and ensemble = analog + lgbm.

## v7 — regime shift

v7 replaces the fixed 2000-2024 rainfall baseline by a moving one (Theil-Sen line of the previous 15 years, only if p < 0.1; JJAS and OND panel extended back to 1990 with homogenised ICRISAT data), uses pooled (region-shrunk, recency-weighted) El Nino / La Nina / strong-El Nino responses instead of plain means, adds four LightGBM features (`rain_trend_pct_decade`, `normal_now_mm`, `normal_shift_pct`, `elnino_consistency`, all from past years only) and halves the analog weight in districts whose response is inconsistent. Same harness (leave-one-year-out, 3 seeds, huber).

### Skill, v6 vs v7 (kharif, ensemble = what ships; same held-out rows; out-of-sample)

| member | pooled rho v6 | pooled rho v7 | MAE v6 (pp) | MAE v7 (pp) | rows |
|---|---|---|---|---|---|
| ensemble | 0.277 | 0.311 | 16.38 | 16.07 | 13306 |
| lgbm | 0.303 | 0.312 | 16.14 | 16.07 | 13306 |
| analog | 0.077 | 0.082 | 17.71 | 17.86 | 13267 |

Gate: adopt v7 if pooled rho does not drop by more than 0.005 and MAE does not rise by more than 0.1 pp (ensemble). Delta rho +0.0339, delta MAE -0.314 pp -> **ADOPTED**.

Per-year ensemble rho / MAE (v6 -> v7):

| year | n | rho v6 | rho v7 | MAE v6 | MAE v7 |
|---|---|---|---|---|---|
| 2003 | 474 | 0.22 | 0.42 | 22.10 | 21.30 |
| 2004 | 533 | 0.17 | 0.30 | 18.31 | 17.58 |
| 2005 | 557 | 0.40 | 0.43 | 15.54 | 14.93 |
| 2006 | 560 | 0.14 | 0.24 | 18.53 | 18.10 |
| 2007 | 560 | 0.41 | 0.41 | 15.55 | 14.67 |
| 2008 | 561 | 0.33 | 0.33 | 16.80 | 16.38 |
| 2009 | 577 | 0.33 | 0.28 | 15.47 | 15.86 |
| 2010 | 583 | 0.20 | 0.22 | 18.02 | 17.27 |
| 2011 | 590 | 0.34 | 0.40 | 20.40 | 18.98 |
| 2012 | 595 | 0.36 | 0.48 | 20.21 | 18.80 |
| 2013 | 603 | 0.16 | 0.15 | 16.57 | 16.32 |
| 2014 | 613 | 0.47 | 0.39 | 18.24 | 18.36 |
| 2015 | 620 | 0.40 | 0.36 | 16.18 | 16.33 |
| 2016 | 621 | 0.22 | 0.34 | 21.55 | 20.63 |
| 2017 | 631 | 0.29 | 0.29 | 14.07 | 14.09 |
| 2018 | 640 | 0.22 | 0.27 | 13.68 | 13.82 |
| 2019 | 646 | 0.03 | 0.09 | 14.83 | 14.66 |
| 2020 | 652 | 0.07 | 0.17 | 15.12 | 14.13 |
| 2021 | 656 | 0.36 | 0.36 | 12.97 | 14.25 |
| 2022 | 683 | 0.17 | 0.16 | 14.27 | 14.67 |
| 2023 | 685 | 0.22 | 0.26 | 13.64 | 13.53 |
| 2024 | 666 | 0.15 | 0.14 | 11.76 | 11.73 |

v7 has the higher rho in 14 of 22 held-out years.

### Districts by ENSO-response consistency (pooled over event years up to the latest complete year; share of events with the sign of the district mean: >= 75 % consistent, 50-75 % mixed, < 50 % inconsistent)

| season / phase | consistent | mixed | inconsistent |
|---|---|---|---|
| jjas elnino | 212 | 433 | 104 |
| jjas lanina | 120 | 516 | 113 |
| ond elnino | 184 | 487 | 78 |
| ond lanina | 62 | 510 | 177 |

Scenario rows with the analog weight halved (this season, El Nino / strong / La Nina rows): 0.

### Gain share of the four new features (final LightGBM, %)

| feature | gain % |
|---|---|
| rain_trend_pct_decade | 2.7 |
| normal_now_mm | 1.8 |
| normal_shift_pct | 0.2 |
| elnino_consistency | 0.1 |

Honest reading: the new rain layer does not lower out-of-sample skill, so v7 ships for this season. The El Nino response of a district is only 10 past events, so any per-district number remains uncertain; the pooling mainly makes it stabler, not more accurate. All skill numbers are leave-one-year-out (not a forecast backtest).
