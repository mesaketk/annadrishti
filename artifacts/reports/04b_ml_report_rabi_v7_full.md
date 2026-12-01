# 04b ML ensemble report - RABI

Target `ydev_pct`: **rabi-season foodgrain yield deviation** (%) from a Theil-Sen trend on the prior 10 crop years (>= 6 obs), clipped +/-100; crop year Y = rabi sown Oct Y, harvested Mar Y+1; rabi yield = rabi_fg_yield_t_ha (01_crops: cereals + millets + pulses with season label Rabi, >= 500 ha). Panel: **10,606 district-years** (602 districts, 2003-2024). Features (33): ond_anomaly_pct, tmax_febmar_anom, jjas_anomaly_pct, oni_ndj, prev_kharif_dev, prev_rabi_dev, irrigated_share, gw_stress_idx, small_marginal_share, top_crop_share, rabi_share, state, lat, lon, rain_trend_pct_decade, normal_now_mm, normal_shift_pct, elnino_consistency, cwx_wsi, cwx_wsi_rainfed, cwx_irr_share, cwx_heat_dd, cwx_cold_days, cwx_excess_months, cwx_sm_anom, cwx_win_rain_anom, cwx_win_tmax_anom, cwx_wheat_share, cwx_wheat_irr_share, cwx_wheat_heat_dd, cwx_wheat_wsi, cwx_gram_share, cwx_top_crop_share. v9: the `cwx_*` features are the crop-specific water / heat features (CropWX, adopted for rabi after the pre-registered gate). Climate alignment: OND and JJAS anomalies of year Y, Feb-Mar tmax anomaly of Y+1, ONI NDJ of year Y.

Caveat: season labels in APY/UPAG are unreliable in Bihar, Odisha, West Bengal, Assam and Jharkhand (see 01_crops report) - rabi deviations there include label-switch jumps.

## Harness

Leave-one-year-out 2003-2024 exactly as kharif (the following year is dropped from training because its `prev_rabi_dev` contains the held-out target). `analog` = phase beta: held-out El Nino year -> beta(El Nino) (mean rabi deviation in El Nino years minus neutral years, recomputed without the held-out year, clipped, state/national-median imputed), La Nina year -> beta(La Nina), neutral year -> 0; no irrigation buffer (terminal heat hits irrigated wheat). `lgbm` = LightGBM huber, 3-seed mean. TabFM not used. Not a forecasting backtest.

## Pooled results (10,606 held-out district-years)

| model | MAE (pp) | pooled rho | mean within-year rho | mean per-year MAE |
|---|---|---|---|---|
| analog | 19.73 | -0.012 | -0.015 | 19.76 |
| lgbm | 17.28 | 0.339 | 0.335 | 17.33 |
| ensemble | 17.28 | 0.339 | 0.335 | 17.33 |
| (predict 0) | 18.63 | - | - | - |

Ensemble weights (v9 stacked, non-negative least squares on the leave-one-year-out predictions): analog 0.000, lgbm 1.000 (1/MAE weights before v9: analog 0.467, lgbm 0.533; the hindcast ensemble uses nested per-year weights).

## Hindcast crop years

| crop year | phase | n | analog MAE / rho / gap | lgbm MAE / rho / gap | ensemble MAE / rho / gap |
|---|---|---|---|---|---|
| 2009-10 | El Niño | 408 | 17.31 / 0.039 / -0.49 | 16.37 / 0.122 / -4.83 | 16.37 / 0.122 / -4.83 |
| 2015-16 | El Niño | 490 | 20.40 / -0.143 / 8.02 | 15.07 / 0.389 / -14.05 | 15.07 / 0.389 / -14.05 |
| 2021-22 | La Niña | 539 | 16.22 / 0.106 / -5.72 | 13.35 / 0.394 / -19.83 | 13.35 / 0.394 / -19.83 |
| 2022-23 | La Niña | 578 | 20.50 / -0.049 / 6.47 | 17.88 / 0.254 / -17.00 | 17.88 / 0.254 / -17.00 |

## Per-year rho

| crop year | phase | n | analog | lgbm | ensemble |
|---|---|---|---|---|---|
| 2003 | Neutral | 364 | - | 0.260 | 0.260 |
| 2004 | El Niño | 411 | -0.202 | 0.514 | 0.514 |
| 2005 | Neutral | 411 | - | 0.378 | 0.378 |
| 2006 | El Niño | 443 | 0.043 | 0.327 | 0.327 |
| 2007 | La Niña | 444 | 0.029 | 0.418 | 0.418 |
| 2008 | Neutral | 444 | - | 0.435 | 0.435 |
| 2009 | El Niño | 408 | 0.039 | 0.122 | 0.122 |
| 2010 | La Niña | 457 | 0.202 | 0.196 | 0.196 |
| 2011 | La Niña | 461 | -0.183 | 0.345 | 0.345 |
| 2012 | Neutral | 461 | - | 0.507 | 0.507 |
| 2013 | Neutral | 468 | - | 0.175 | 0.175 |
| 2014 | Neutral | 476 | - | 0.385 | 0.385 |
| 2015 | El Niño | 490 | -0.143 | 0.389 | 0.389 |
| 2016 | Neutral | 495 | - | 0.281 | 0.281 |
| 2017 | Neutral | 507 | - | 0.386 | 0.386 |
| 2018 | El Niño | 528 | -0.087 | 0.385 | 0.385 |
| 2019 | Neutral | 531 | - | 0.242 | 0.242 |
| 2020 | La Niña | 542 | 0.143 | 0.283 | 0.283 |
| 2021 | La Niña | 539 | 0.106 | 0.394 | 0.394 |
| 2022 | La Niña | 578 | -0.049 | 0.254 | 0.254 |
| 2023 | El Niño | 582 | -0.080 | 0.346 | 0.346 |
| 2024 | Neutral | 566 | - | 0.337 | 0.337 |

## LightGBM feature importance (gain %)

| feature | gain % |
|---|---|
| prev_rabi_dev | 29.8 |
| state | 15.1 |
| prev_kharif_dev | 9.4 |
| oni_ndj | 7.4 |
| tmax_febmar_anom | 5.5 |
| jjas_anomaly_pct | 4.7 |
| cwx_win_tmax_anom | 3.7 |
| cwx_wheat_wsi | 1.8 |
| ond_anomaly_pct | 1.7 |
| cwx_win_rain_anom | 1.6 |
| cwx_sm_anom | 1.6 |
| cwx_irr_share | 1.6 |
| rain_trend_pct_decade | 1.4 |
| lat | 1.3 |
| cwx_wheat_heat_dd | 1.3 |
| lon | 1.2 |
| cwx_gram_share | 1.1 |
| cwx_wheat_irr_share | 1.1 |
| cwx_wsi_rainfed | 1.1 |
| normal_now_mm | 1.0 |
| cwx_wsi | 0.9 |
| cwx_wheat_share | 0.9 |
| cwx_heat_dd | 0.9 |
| small_marginal_share | 0.7 |
| irrigated_share | 0.7 |
| rabi_share | 0.6 |
| cwx_top_crop_share | 0.5 |
| top_crop_share | 0.5 |
| cwx_cold_days | 0.3 |
| gw_stress_idx | 0.3 |
| normal_shift_pct | 0.3 |
| cwx_excess_months | 0.1 |
| elnino_consistency | 0.1 |

## Scenario predictions (547 rabi-eligible scored districts)

| scenario | analog | lgbm (vs neutral) | lgbm raw | ensemble | spread | ONI NDJ | phase years |
|---|---|---|---|---|---|---|---|
| neutral | 0.00 | 0.00 | 3.57 | 0.00 | 0.00 | -0.16 | [2001, 2003, 2005, 2008, 2012, 2013, 2014, 2016, 2017, 2019, 2024] |
| lanina | -0.75 | 2.77 | 6.34 | 2.77 | 7.81 | -1.07 | [2000, 2007, 2010, 2011, 2020, 2021, 2022] |
| elnino | -3.44 | -0.39 | 3.17 | -0.39 | 6.37 | 1.40 | [2002, 2004, 2006, 2009, 2015, 2018, 2023] |
| elnino_strong | -5.66 | -2.85 | 0.72 | -2.85 | 7.10 | 1.72 | [2002, 2009, 2015] |

LightGBM scenario shocks are **relative to the same district's neutral-winter prediction** (the raw prediction is the deviation from a lagged trailing trend, mean about +5 pp, dominated by the carried-over 2024 deviation; subtracting the neutral row removes that level and the persistence term so the shock is the climate / ENSO-attributable part, neutral = 0 as for the analog). Pooled mean of the leave-one-year-out LightGBM predictions (the level used to de-bias the 04_risk rabi hindcast): +3.47 pp.

## Honest conclusion

- Pooled MAE: lgbm 17.28 pp, analog 19.73 pp, predict-0 18.63 pp; within-year rank skill rho: lgbm 0.335, analog -0.015.
- Scenario rows are phase-year means of the climate features, so they shrink towards the mean; the ONI NDJ of the 2026-27 event (about +2.5) is outside the training range of any winter, and the strong scenario mainly differs through the analog beta.
- `prev_kharif_dev` / `prev_rabi_dev` in the scenario rows are the last observed (crop year 2024) deviations, not the unobserved 2026 values.
