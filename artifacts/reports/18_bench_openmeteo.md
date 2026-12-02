# 18 ECMWF 7-day outlook via Open-Meteo: hindcast benchmark

## Plain-language summary

IFS monsoon: 7-day rain MAE 38.23 mm vs climatology 35.96 mm; skill -0.063 [-0.162, 0.028]; rank correlation across districts 0.61.
AIFS monsoon: 7-day rain MAE 31.47 mm vs climatology 33.42 mm; skill 0.058 [-0.024, 0.145]; rank correlation across districts 0.72.
Rule 1 (label): indicative. Rule 2 (headline): AIFS. Rule 3 (temperature): hidden.
Truth is IMD district-mean rain compared with a point forecast at the district centroid; this penalises the forecast somewhat; sample = 753 of 753 districts.

## Design and sample

- Sample: 753 of 753 districts, a fixed state-stratified random order (seed 11); any prefix of the order is ~proportionally stratified. Budget / access: measured cost ~65 call-equivalents per district (IFS 17 monthly requests + AIFS 8 + ERA5 1); all 753 = ~48,880. Access: customer hosts with an API key read from env var open_met_key (value never recorded).
- Start dates: IFS 2024-06-01..2025-10-16 (34); AIFS 2025-03-01..2025-10-16 (16).
- Call weight measured from the X-RateLimit-Cost header: previous-runs API, 14 hourly variables: 1.4 per location for <=14 days, 1.4*days/14 beyond (8 d = 1.4, 24 d = 2.4); 10 variables = 1.0 per location; ERA5 archive hourly 2 variables: 1.0 per location up to ~70 days, then days/70 (509 d = 7.3, 214 d = 3.06); one-location probes: 1.0. Header X-RateLimit-Cost is recorded per request in artifacts/_om_cache/_ledger.jsonl; ledger per-location costs seen: {"prev_23d": [2.3], "era5_519d": [7.414]}. Calls used by this script: 48880.4 call-equivalents (988 HTTP requests).
- Alignment: IMD rain day d = 24 h to 08:30 IST = 03:00 UTC of d; Open-Meteo hourly precipitation is stamped at the end of the hour, so day d = stamps (d-1) 04Z..d 03Z; forecast day D+k uses precipitation_previous_day<k> and is compared with IMD day D+k. tmax: IST calendar day (stamps (d-1) 19Z..d 18Z) of temperature_2m_previous_day<k>; sensitivities: IMD truth shifted by -1/+1 day (rain), tmax over the rain-day window. Persistence = IMD days D-6..D (day D ends 03Z, 3 h after the 00Z start).
- Truth mismatch: IMD values are district-mean gridded/realtime products; the forecasts are point values at the district centroid (0.25 deg model grid, resampled by Open-Meteo). Point-vs-area differences are not removed.

## 7-day rain total, Truth 1: IMD district daily (district mean) vs centroid point forecast

| Model | Season | starts | MAE mm | clim MAE | skill vs clim (90% CI) | skill vs median-clim | skill vs persist. | Spearman (90% CI) | bias mm | wet hit | wet FA ratio | dry hit | dry FA ratio |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IFS | all | 34 | 22.85 | 22.63 | -0.010 [-0.083, 0.072] | -0.060 | 0.208 | 0.673 [0.639, 0.706] | 6.72 | 86% | 29% | 83% | 15% |
| IFS | monsoon_JJAS | 16 | 38.23 | 35.96 | -0.063 [-0.162, 0.028] | -0.094 | 0.146 | 0.612 [0.564, 0.657] | 12.47 | 90% | 28% | 47% | 51% |
| IFS | non_monsoon | 18 | 9.18 | 10.79 | 0.149 [0.065, 0.253] | 0.046 | 0.375 | 0.727 [0.689, 0.763] | 1.61 | 74% | 36% | 88% | 10% |
| AIFS | all | 15 | 20.78 | 23.56 | 0.118 [0.041, 0.193] | 0.116 | 0.317 | 0.739 [0.693, 0.778] | 8.10 | 91% | 29% | 70% | 11% |
| AIFS | monsoon_JJAS | 7 | 31.47 | 33.42 | 0.058 [-0.024, 0.145] | 0.052 | 0.294 | 0.719 [0.667, 0.770] | 14.65 | 97% | 29% | 20% | 38% |
| AIFS | non_monsoon | 8 | 11.43 | 14.93 | 0.234 [0.130, 0.339] | 0.239 | 0.368 | 0.757 [0.683, 0.812] | 2.38 | 76% | 30% | 79% | 10% |

### Rain skill vs climatology by lead day (daily totals, climatology +-7 d), IMD truth

| Model | Season | D+1 | D+2 | D+3 | D+4 | D+5 | D+6 | D+7 |
|---|---|---|---|---|---|---|---|---|
| IFS | all | 0.09 | 0.05 | -0.02 | -0.04 | -0.11 | -0.14 | -0.12 |
| IFS | monsoon_JJAS | 0.08 | 0.02 | -0.06 | -0.09 | -0.12 | -0.20 | -0.19 |
| IFS | non_monsoon | 0.14 | 0.13 | 0.09 | 0.09 | -0.08 | 0.02 | 0.12 |
| AIFS | all | 0.16 | 0.13 | 0.11 | 0.09 | 0.05 | 0.08 | 0.06 |
| AIFS | monsoon_JJAS | 0.18 | 0.12 | 0.10 | 0.06 | 0.08 | 0.03 | 0.05 |
| AIFS | non_monsoon | 0.12 | 0.18 | 0.13 | 0.13 | 0.00 | 0.16 | 0.09 |

### Mean daily maximum temperature (7-day mean), IMD truth

| Model | Season | MAE C | clim MAE | skill vs clim (90% CI) | bias C (90% CI) | Spearman | persist. MAE |
|---|---|---|---|---|---|---|---|
| IFS | all | 2.55 | 1.31 | -0.940 [-1.116, -0.765] | -1.86 [-2.05, -1.67] | 0.765 | 1.49 |
| IFS | monsoon_JJAS | 2.58 | 1.37 | -0.889 [-1.136, -0.683] | -1.92 [-2.21, -1.61] | 0.695 | 1.51 |
| IFS | non_monsoon | 2.52 | 1.27 | -0.989 [-1.295, -0.711] | -1.81 [-2.06, -1.58] | 0.827 | 1.47 |
| AIFS | all | 2.64 | 1.43 | -0.848 [-1.121, -0.630] | -2.25 [-2.43, -2.05] | 0.780 | 1.60 |
| AIFS | monsoon_JJAS | 2.39 | 1.35 | -0.763 [-1.119, -0.514] | -2.04 [-2.29, -1.83] | 0.745 | 1.50 |
| AIFS | non_monsoon | 2.86 | 1.49 | -0.916 [-1.327, -0.599] | -2.43 [-2.70, -2.21] | 0.810 | 1.69 |

## 7-day rain total, Truth 2: ERA5 at the same centroids (Open-Meteo)

Climatology here is the IMD district-mean climatology (an ERA5 climatology was not fetched: cost), so 'skill vs clim' mixes products and is shown only for completeness; skill vs persistence (ERA5-based) is the cleaner column.

| Model | Season | starts | MAE mm | clim MAE | skill vs clim (90% CI) | skill vs median-clim | skill vs persist. | Spearman (90% CI) | bias mm | wet hit | wet FA ratio | dry hit | dry FA ratio |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IFS | all | 34 | 20.11 | 24.67 | 0.185 [0.133, 0.237] | 0.172 | 0.341 | 0.740 [0.707, 0.770] | 2.55 | 86% | 19% | 88% | 16% |
| IFS | monsoon_JJAS | 16 | 33.29 | 39.68 | 0.161 [0.095, 0.220] | 0.158 | 0.302 | 0.680 [0.630, 0.732] | 5.19 | 89% | 17% | 59% | 42% |
| IFS | non_monsoon | 18 | 8.39 | 11.33 | 0.260 [0.174, 0.329] | 0.217 | 0.449 | 0.792 [0.759, 0.825] | 0.21 | 77% | 27% | 92% | 12% |
| AIFS | all | 15 | 15.95 | 25.04 | 0.363 [0.330, 0.402] | 0.372 | 0.497 | 0.839 [0.809, 0.864] | 4.54 | 93% | 16% | 74% | 6% |
| AIFS | monsoon_JJAS | 7 | 23.64 | 36.16 | 0.346 [0.311, 0.388] | 0.359 | 0.502 | 0.808 [0.766, 0.838] | 7.65 | 97% | 15% | 29% | 7% |
| AIFS | non_monsoon | 8 | 9.23 | 15.31 | 0.397 [0.329, 0.493] | 0.401 | 0.485 | 0.867 [0.833, 0.894] | 1.81 | 82% | 21% | 81% | 6% |

### Rain skill vs climatology by lead day (daily totals, climatology +-7 d), ERA5 truth

| Model | Season | D+1 | D+2 | D+3 | D+4 | D+5 | D+6 | D+7 |
|---|---|---|---|---|---|---|---|---|
| IFS | all | 0.21 | 0.14 | 0.07 | 0.05 | -0.05 | -0.09 | -0.06 |
| IFS | monsoon_JJAS | 0.20 | 0.13 | 0.05 | 0.01 | -0.06 | -0.14 | -0.11 |
| IFS | non_monsoon | 0.22 | 0.18 | 0.14 | 0.18 | -0.00 | 0.08 | 0.11 |
| AIFS | all | 0.35 | 0.35 | 0.27 | 0.27 | 0.16 | 0.20 | 0.16 |
| AIFS | monsoon_JJAS | 0.34 | 0.34 | 0.27 | 0.24 | 0.18 | 0.17 | 0.14 |
| AIFS | non_monsoon | 0.38 | 0.37 | 0.27 | 0.34 | 0.10 | 0.25 | 0.20 |

### Mean daily maximum temperature (7-day mean), ERA5 truth

| Model | Season | MAE C | clim MAE | skill vs clim (90% CI) | bias C (90% CI) | Spearman | persist. MAE |
|---|---|---|---|---|---|---|---|
| IFS | all | 1.32 | 2.42 | 0.454 [0.401, 0.505] | -0.76 [-0.94, -0.56] | 0.925 | 1.54 |
| IFS | monsoon_JJAS | 1.40 | 2.36 | 0.406 [0.317, 0.488] | -0.86 [-1.16, -0.53] | 0.913 | 1.51 |
| IFS | non_monsoon | 1.25 | 2.47 | 0.495 [0.430, 0.555] | -0.66 [-0.93, -0.40] | 0.936 | 1.57 |
| AIFS | all | 1.28 | 2.71 | 0.529 [0.487, 0.573] | -1.13 [-1.30, -0.98] | 0.936 | 1.66 |
| AIFS | monsoon_JJAS | 1.12 | 2.52 | 0.556 [0.514, 0.592] | -1.01 [-1.22, -0.84] | 0.951 | 1.46 |
| AIFS | non_monsoon | 1.42 | 2.88 | 0.508 [0.447, 0.573] | -1.23 [-1.50, -1.05] | 0.923 | 1.83 |

## AIFS minus IFS on common start dates (IMD truth)

| Season | common starts | MAE AIFS | MAE IFS | diff (AIFS-IFS) mm, 90% CI | skill diff, 90% CI | Spearman diff | tmax MAE diff C |
|---|---|---|---|---|---|---|---|
| monsoon_JJAS | 7 | 31.47 | 36.38 | -4.908 [-6.554, -3.445] | 0.147 [0.113, 0.184] | 0.124 [0.089, 0.161] | -0.113 [-0.429, 0.196] |
| all | 15 | 20.78 | 23.82 | -3.035 [-4.254, -1.897] | 0.129 [0.097, 0.158] | 0.074 [0.048, 0.103] | 0.161 [-0.093, 0.404] |
| non_monsoon | 8 | 11.43 | 12.82 | -1.397 [-2.624, -0.213] | 0.094 [0.021, 0.136] | 0.031 [0.004, 0.054] | 0.402 [0.117, 0.715] |

## One-day-shift sensitivity of the rain alignment (IMD truth, 7-day total)

| Model | Season | primary MAE (skill) | truth shifted -1 d | truth shifted +1 d |
|---|---|---|---|---|
| IFS | all | 22.85 (-0.010) | 23.08 (0.017) | 23.46 (-0.076) |
| IFS | monsoon_JJAS | 38.23 (-0.063) | 38.52 (-0.022) | 39.27 (-0.138) |
| IFS | non_monsoon | 9.18 (0.149) | 9.36 (0.139) | 9.41 (0.107) |
| AIFS | all | 20.78 (0.118) | 21.15 (0.123) | 22.13 (0.039) |
| AIFS | monsoon_JJAS | 31.47 (0.058) | 32.05 (0.078) | 33.63 (-0.030) |
| AIFS | non_monsoon | 11.43 (0.234) | 11.62 (0.215) | 12.06 (0.174) |

## Pre-registered rules (applied literally)

- **rule_1_label**: indicative. AIFS monsoon (JJAS) 7-day rain MAE skill vs IMD climatology = 0.058, 90% CI [-0.024, 0.145] over 7 start dates. 'forecast' needs skill > 0 with the CI lower bound > 0.
- **rule_2_headline_model**: headline = AIFS. On 7 common monsoon start dates AIFS-IFS rain MAE = -4.908 mm, 90% CI [-6.554, -3.445]. AIFS is the headline only if the CI lower bound is <= 0 (not significantly worse); lower bound = -6.554. The other model is the cross-check.
- **rule_3_temperature**: hidden. AIFS tmax (all 15 start dates, IMD truth): MAE 2.64 C vs climatology MAE 1.43 C, skill -0.848 90% CI [-1.121, -0.630] (condition 'lower than climatology, CI excluding 0': NOT met); mean bias -2.25 C (condition |bias| <= 1.5 C: NOT met).

## QC (uniform, disclosed)

- a (model, start date) is dropped from rain AND tmax-paired comparisons if its district-median 7-day rain total exceeds 3.0x the ERA5 district-median total (and 100.0 mm). Chosen AFTER seeing results: AIFS init 2025-08-01 (cumulative values, e.g. 84, 170, 264 ... mm per day) was inflating AIFS monsoon MAE x3. Unscreened numbers are reported under no_qc.
- masked: {"AIFS": [{"start": "2025-08-01", "district_median_fcst_total_mm": 588.5999999999999, "district_median_era5_total_mm": 46.1}]}
- without QC (monsoon rain): {"IFS": {"n_starts": 16, "mae_mm": 38.23018874438799, "mae_skill_vs_clim": -0.06322294737247813, "ci90": [-0.16205925745699973, 0.028358276070894], "bias_mm": 12.472937271324957}, "AIFS": {"n_starts": 8, "mae_mm": 113.70055973848034, "mae_skill_vs_clim": -2.1718756018878476, "ci90": [-5.679790283493314, 0.11389391972529928], "bias_mm": 98.96861167833168}}
- without QC, paired AIFS-IFS monsoon: {"n_common_starts": 8, "mae_diff_aifs_minus_ifs_mm": 76.23100255352298, "mae_diff_ci90": [-5.8874946650479645, 238.3920614360318], "mae_aifs_mm": 113.70055973848034, "mae_ifs_mm": 37.46955718495734, "skill_diff_aifs_minus_ifs": -2.1265968933056856, "skill_diff_ci90": [-5.681723428214699, 0.16857947252736794], "spearman_diff_aifs_minus_ifs": 0.12447806125679908, "spearman_diff_ci90": [0.09575620847611788, 0.15671168915471484], "tmax_mae_diff_aifs_minus_ifs_c": -0.14075156055632104, "tmax_mae_diff_ci90": [-0.4000524039831617, 0.13892757380167622]}

## Self-checks

- hand_recompute: {"district": {"lgd": 299, "name": "Dima Hasao"}, "start": "2024-07-16", "loop_rain_daily_mm": [6.3, 2.1, 6.9, 15.0, 2.7, 0.9, 7.2], "vector_rain_daily_mm": [6.3, 2.1, 6.9, 15.0, 2.7, 0.9, 7.2], "rain_match": true, "tmax_match": true, "loop_forecast_7d_total_mm": 41.1, "imd_obs_7d_total_mm": 24.807, "abs_error_mm": 16.293, "note_previous_day1_vs_live_forecast": "NOT CHECKED: comparing previous_day1 with yesterday's live forecast needs a live call archived yesterday; none was stored, and today's live run is a different (newer) run"}
- alignment_note: "IMD rain day d = 24 h to 08:30 IST = 03:00 UTC of d; Open-Meteo hourly precipitation is stamped at the end of the hour, so day d = stamps (d-1) 04Z..d 03Z; forecast day D+k uses precipitation_previous_day<k> and is compared with IMD day D+k. tmax: IST calendar day (stamps (d-1) 19Z..d 18Z) of temperature_2m_previous_day<k>; sensitivities: IMD truth shifted by -1/+1 day (rain), tmax over the rain-day window. Persistence = IMD days D-6..D (day D ends 03Z, 3 h after the 00Z start)."

## Limitations

- Reconstructed fixed-start forecasts: day D+k comes from the run k days earlier (Previous Runs API), so within a day the hours may come from the nearest run to that lead, not exactly the 00 UTC run of D.
- Sample of 753 of 753 districts (fixed random, state-stratified); results are district-level means over the sample, state-level conclusions are weak.
- Only 34 (IFS) and 16 (AIFS) start dates, 1st and 16th of each month: monsoon bootstrap uses few blocks (16 IFS, 8 AIFS, 8 common); CIs are wide and the 90% CI of a skill difference is only informative for large effects.
- Point-vs-area truth: IMD district mean vs centroid point; ERA5 is itself a model product and shares ECMWF physics with IFS/AIFS (so ERA5-truth skill is flattered).
- Climatology is a mean of 24 years (2000-2023); the mean is a weak baseline for skewed rain, so skill vs the median climatology is also reported.
- AIFS archive covers only Mar-Oct 2025 (one monsoon): its non-monsoon skill is from Mar-May and Oct only.
- previous_day1 vs yesterday's live forecast could not be checked (no archived live call).

## Attribution

- Weather data by Open-Meteo.com (https://open-meteo.com)
- ECMWF IFS and AIFS open data, CC BY 4.0 (European Centre for Medium-Range Weather Forecasts)
- ERA5: Generated using Copernicus Climate Change Service information (ECMWF reanalysis), via Open-Meteo
