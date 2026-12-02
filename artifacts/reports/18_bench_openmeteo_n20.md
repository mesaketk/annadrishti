# 18 ECMWF 7-day outlook via Open-Meteo: hindcast benchmark

## Plain-language summary

IFS monsoon: 7-day rain MAE 31.34 mm vs climatology 29.71 mm; skill -0.055 [-0.214, 0.089]; rank correlation across districts 0.49.
AIFS monsoon: 7-day rain MAE 30.77 mm vs climatology 26.54 mm; skill -0.160 [-0.378, 0.036]; rank correlation across districts 0.60.
Rule 1 (label): indicative. Rule 2 (headline): AIFS. Rule 3 (temperature): hidden.
Truth is IMD district-mean rain compared with a point forecast at the district centroid; this penalises the forecast somewhat, and the sample is 20 districts, not all 753.

## Design and sample

- Sample: 20 of 753 districts, a fixed state-stratified random order (seed 11); any prefix of the order is ~proportionally stratified. The pre-registered minimum of 300 was NOT reached: measured cost is ~65 call-equivalents per district for IFS (17 months merged) + AIFS (8 months) + ERA5; the owner's ~8,000/day budget therefore buys ~120 districts; 300 districts needs ~19,474 (about 3 days), all 753 about 48,880 (about 6 days). Re-run with --fetch --n-districts N on later days to extend from cache.
- Start dates: IFS 2024-06-01..2025-10-16 (34); AIFS 2025-03-01..2025-10-16 (16).
- Call weight measured from the X-RateLimit-Cost header: previous-runs API, 14 hourly variables: 1.4 per location for <=14 days, 1.4*days/14 beyond (8 d = 1.4, 24 d = 2.4); 10 variables = 1.0 per location; ERA5 archive hourly 2 variables: 1.0 per location up to ~70 days, then days/70 (509 d = 7.3, 214 d = 3.06); one-location probes: 1.0. Header X-RateLimit-Cost is recorded per request in artifacts/_om_cache/_ledger.jsonl; ledger per-location costs seen: {"prev_23d": [2.3], "era5_519d": [7.414]}. Calls used by this script: 1436.3 call-equivalents (29 HTTP requests).
- Alignment: IMD rain day d = 24 h to 08:30 IST = 03:00 UTC of d; Open-Meteo hourly precipitation is stamped at the end of the hour, so day d = stamps (d-1) 04Z..d 03Z; forecast day D+k uses precipitation_previous_day<k> and is compared with IMD day D+k. tmax: IST calendar day (stamps (d-1) 19Z..d 18Z) of temperature_2m_previous_day<k>; sensitivities: IMD truth shifted by -1/+1 day (rain), tmax over the rain-day window. Persistence = IMD days D-6..D (day D ends 03Z, 3 h after the 00Z start).
- Truth mismatch: IMD values are district-mean gridded/realtime products; the forecasts are point values at the district centroid (0.25 deg model grid, resampled by Open-Meteo). Point-vs-area differences are not removed.

## 7-day rain total, Truth 1: IMD district daily (district mean) vs centroid point forecast

| Model | Season | starts | MAE mm | clim MAE | skill vs clim (90% CI) | skill vs median-clim | skill vs persist. | Spearman (90% CI) | bias mm | wet hit | wet FA ratio | dry hit | dry FA ratio |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IFS | all | 34 | 18.84 | 19.70 | 0.044 [-0.077, 0.155] | -0.036 | 0.222 | 0.607 [0.543, 0.663] | 5.52 | 82% | 32% | 77% | 15% |
| IFS | monsoon_JJAS | 16 | 31.34 | 29.71 | -0.055 [-0.214, 0.089] | -0.119 | 0.184 | 0.487 [0.376, 0.593] | 10.42 | 84% | 33% | 41% | 52% |
| IFS | non_monsoon | 18 | 7.73 | 10.81 | 0.284 [0.148, 0.415] | 0.184 | 0.332 | 0.714 [0.659, 0.764] | 1.16 | 78% | 29% | 81% | 11% |
| AIFS | all | 15 | 20.00 | 21.07 | 0.051 [-0.132, 0.217] | 0.029 | 0.275 | 0.680 [0.606, 0.742] | 10.15 | 88% | 33% | 63% | 20% |
| AIFS | monsoon_JJAS | 7 | 30.77 | 26.54 | -0.160 [-0.378, 0.036] | -0.170 | 0.208 | 0.601 [0.481, 0.699] | 19.06 | 91% | 31% | 25% | 60% |
| AIFS | non_monsoon | 8 | 10.57 | 16.28 | 0.351 [0.224, 0.462] | 0.323 | 0.404 | 0.750 [0.692, 0.805] | 2.36 | 79% | 38% | 68% | 16% |

### Rain skill vs climatology by lead day (daily totals, climatology +-7 d), IMD truth

| Model | Season | D+1 | D+2 | D+3 | D+4 | D+5 | D+6 | D+7 |
|---|---|---|---|---|---|---|---|---|
| IFS | all | 0.09 | 0.07 | 0.02 | -0.09 | -0.04 | -0.06 | -0.10 |
| IFS | monsoon_JJAS | 0.10 | 0.00 | -0.07 | -0.20 | -0.04 | -0.07 | -0.20 |
| IFS | non_monsoon | 0.08 | 0.25 | 0.20 | 0.17 | -0.05 | -0.04 | 0.21 |
| AIFS | all | 0.16 | 0.10 | 0.02 | 0.11 | -0.06 | -0.04 | -0.04 |
| AIFS | monsoon_JJAS | 0.20 | -0.00 | -0.10 | 0.03 | -0.10 | -0.15 | -0.09 |
| AIFS | non_monsoon | 0.07 | 0.31 | 0.16 | 0.23 | 0.01 | 0.17 | 0.06 |

### Mean daily maximum temperature (7-day mean), IMD truth

| Model | Season | MAE C | clim MAE | skill vs clim (90% CI) | bias C (90% CI) | Spearman | persist. MAE |
|---|---|---|---|---|---|---|---|
| IFS | all | 2.70 | 1.38 | -0.949 [-1.113, -0.795] | -1.74 [-1.93, -1.57] | 0.654 | 1.44 |
| IFS | monsoon_JJAS | 2.67 | 1.40 | -0.911 [-1.141, -0.722] | -1.84 [-2.12, -1.59] | 0.565 | 1.50 |
| IFS | non_monsoon | 2.72 | 1.37 | -0.984 [-1.269, -0.726] | -1.66 [-1.90, -1.42] | 0.733 | 1.40 |
| AIFS | all | 2.86 | 1.47 | -0.951 [-1.264, -0.699] | -2.13 [-2.34, -1.94] | 0.687 | 1.56 |
| AIFS | monsoon_JJAS | 2.49 | 1.35 | -0.842 [-1.219, -0.586] | -1.96 [-2.25, -1.73] | 0.648 | 1.50 |
| AIFS | non_monsoon | 3.18 | 1.56 | -1.034 [-1.553, -0.655] | -2.29 [-2.58, -2.04] | 0.721 | 1.60 |

## 7-day rain total, Truth 2: ERA5 at the same centroids (Open-Meteo)

Climatology here is the IMD district-mean climatology (an ERA5 climatology was not fetched: cost), so 'skill vs clim' mixes products and is shown only for completeness; skill vs persistence (ERA5-based) is the cleaner column.

| Model | Season | starts | MAE mm | clim MAE | skill vs clim (90% CI) | skill vs median-clim | skill vs persist. | Spearman (90% CI) | bias mm | wet hit | wet FA ratio | dry hit | dry FA ratio |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IFS | all | 34 | 18.30 | 24.71 | 0.259 [0.181, 0.325] | 0.252 | 0.418 | 0.711 [0.656, 0.762] | -3.67 | 86% | 17% | 85% | 18% |
| IFS | monsoon_JJAS | 16 | 30.69 | 39.99 | 0.233 [0.139, 0.309] | 0.222 | 0.393 | 0.644 [0.543, 0.731] | -6.65 | 89% | 16% | 54% | 39% |
| IFS | non_monsoon | 18 | 7.29 | 11.13 | 0.345 [0.170, 0.474] | 0.347 | 0.496 | 0.771 [0.712, 0.829] | -1.02 | 73% | 22% | 90% | 16% |
| AIFS | all | 15 | 16.19 | 23.92 | 0.323 [0.231, 0.411] | 0.338 | 0.517 | 0.794 [0.744, 0.840] | 3.40 | 90% | 21% | 70% | 13% |
| AIFS | monsoon_JJAS | 7 | 24.37 | 33.29 | 0.268 [0.145, 0.357] | 0.286 | 0.520 | 0.742 [0.665, 0.815] | 5.68 | 99% | 17% | 36% | 0% |
| AIFS | non_monsoon | 8 | 9.03 | 15.72 | 0.425 [0.254, 0.556] | 0.436 | 0.509 | 0.840 [0.789, 0.887] | 1.42 | 70% | 30% | 78% | 15% |

### Rain skill vs climatology by lead day (daily totals, climatology +-7 d), ERA5 truth

| Model | Season | D+1 | D+2 | D+3 | D+4 | D+5 | D+6 | D+7 |
|---|---|---|---|---|---|---|---|---|
| IFS | all | 0.20 | 0.16 | 0.12 | 0.07 | 0.03 | 0.04 | -0.04 |
| IFS | monsoon_JJAS | 0.21 | 0.14 | 0.12 | 0.03 | 0.02 | 0.03 | -0.09 |
| IFS | non_monsoon | 0.17 | 0.25 | 0.12 | 0.22 | 0.06 | 0.08 | 0.12 |
| AIFS | all | 0.35 | 0.33 | 0.17 | 0.20 | 0.13 | 0.17 | 0.13 |
| AIFS | monsoon_JJAS | 0.37 | 0.25 | 0.10 | 0.16 | 0.16 | 0.12 | 0.10 |
| AIFS | non_monsoon | 0.29 | 0.47 | 0.29 | 0.28 | 0.06 | 0.26 | 0.18 |

### Mean daily maximum temperature (7-day mean), ERA5 truth

| Model | Season | MAE C | clim MAE | skill vs clim (90% CI) | bias C (90% CI) | Spearman | persist. MAE |
|---|---|---|---|---|---|---|---|
| IFS | all | 1.29 | 2.27 | 0.432 [0.375, 0.488] | -0.86 [-1.02, -0.70] | 0.923 | 1.51 |
| IFS | monsoon_JJAS | 1.42 | 2.15 | 0.338 [0.235, 0.422] | -0.99 [-1.25, -0.71] | 0.896 | 1.51 |
| IFS | non_monsoon | 1.17 | 2.38 | 0.507 [0.444, 0.563] | -0.75 [-0.96, -0.54] | 0.947 | 1.50 |
| AIFS | all | 1.44 | 2.51 | 0.424 [0.374, 0.479] | -1.27 [-1.47, -1.08] | 0.916 | 1.66 |
| AIFS | monsoon_JJAS | 1.32 | 2.29 | 0.424 [0.365, 0.476] | -1.13 [-1.44, -0.89] | 0.907 | 1.56 |
| AIFS | non_monsoon | 1.55 | 2.70 | 0.425 [0.347, 0.499] | -1.40 [-1.66, -1.17] | 0.925 | 1.75 |

## AIFS minus IFS on common start dates (IMD truth)

| Season | common starts | MAE AIFS | MAE IFS | diff (AIFS-IFS) mm, 90% CI | skill diff, 90% CI | Spearman diff | tmax MAE diff C |
|---|---|---|---|---|---|---|---|
| monsoon_JJAS | 7 | 30.77 | 32.92 | -2.148 [-4.152, 0.117] | 0.081 [-0.005, 0.146] | 0.178 [0.149, 0.216] | -0.119 [-0.417, 0.183] |
| all | 15 | 20.00 | 21.27 | -1.266 [-2.907, 0.333] | 0.060 [-0.016, 0.132] | 0.093 [0.052, 0.133] | 0.156 [-0.077, 0.376] |
| non_monsoon | 8 | 10.57 | 11.07 | -0.495 [-2.702, 1.384] | 0.030 [-0.084, 0.168] | 0.018 [-0.016, 0.056] | 0.398 [0.151, 0.650] |

## One-day-shift sensitivity of the rain alignment (IMD truth, 7-day total)

| Model | Season | primary MAE (skill) | truth shifted -1 d | truth shifted +1 d |
|---|---|---|---|---|
| IFS | all | 18.84 (0.044) | 19.51 (0.037) | 19.63 (0.001) |
| IFS | monsoon_JJAS | 31.34 (-0.055) | 32.73 (-0.047) | 32.43 (-0.107) |
| IFS | non_monsoon | 7.73 (0.284) | 7.75 (0.259) | 8.26 (0.255) |
| AIFS | all | 20.00 (0.051) | 20.28 (0.008) | 21.25 (0.023) |
| AIFS | monsoon_JJAS | 30.77 (-0.160) | 31.50 (-0.214) | 32.83 (-0.195) |
| AIFS | non_monsoon | 10.57 (0.351) | 10.47 (0.331) | 11.12 (0.335) |

## Pre-registered rules (applied literally)

- **rule_1_label**: indicative. AIFS monsoon (JJAS) 7-day rain MAE skill vs IMD climatology = -0.160, 90% CI [-0.378, 0.036] over 7 start dates. 'forecast' needs skill > 0 with the CI lower bound > 0.
- **rule_2_headline_model**: headline = AIFS. On 7 common monsoon start dates AIFS-IFS rain MAE = -2.148 mm, 90% CI [-4.152, 0.117]. AIFS is the headline only if the CI lower bound is <= 0 (not significantly worse); lower bound = -4.152. The other model is the cross-check.
- **rule_3_temperature**: hidden. AIFS tmax (all 15 start dates, IMD truth): MAE 2.86 C vs climatology MAE 1.47 C, skill -0.951 90% CI [-1.264, -0.699] (condition 'lower than climatology, CI excluding 0': NOT met); mean bias -2.13 C (condition |bias| <= 1.5 C: NOT met).

## QC (uniform, disclosed)

- a (model, start date) is dropped from rain AND tmax-paired comparisons if its district-median 7-day rain total exceeds 3.0x the ERA5 district-median total (and 100.0 mm). Chosen AFTER seeing results: AIFS init 2025-08-01 (cumulative values, e.g. 84, 170, 264 ... mm per day) was inflating AIFS monsoon MAE x3. Unscreened numbers are reported under no_qc.
- masked: {"AIFS": [{"start": "2025-08-01", "district_median_fcst_total_mm": 532.5, "district_median_era5_total_mm": 43.8}]}
- without QC (monsoon rain): {"IFS": {"n_starts": 16, "mae_mm": 31.343699148282173, "mae_skill_vs_clim": -0.05489527642524239, "ci90": [-0.2139404031022911, 0.08933658083119024], "bias_mm": 10.418745895903555}, "AIFS": {"n_starts": 8, "mae_mm": 100.5657358118077, "mae_skill_vs_clim": -2.4977492943571136, "ci90": [-6.1371308522496335, -0.04431144967735444], "bias_mm": 90.3182095138752}}
- without QC, paired AIFS-IFS monsoon: {"n_common_starts": 8, "mae_diff_aifs_minus_ifs_mm": 67.36725060467376, "mae_diff_ci90": [-3.2912764427308, 205.94585044875694], "mae_aifs_mm": 100.5657358118077, "mae_ifs_mm": 33.19848520713393, "skill_diff_aifs_minus_ifs": -2.343081879361242, "skill_diff_ci90": [-6.089648702215928, 0.12464551093660706], "spearman_diff_aifs_minus_ifs": 0.1730334216680186, "spearman_diff_ci90": [0.14783099870491836, 0.2078216002086778], "tmax_mae_diff_aifs_minus_ifs_c": -0.14734644481114045, "tmax_mae_diff_ci90": [-0.38412813104902055, 0.12540919634274006]}

## Self-checks

- hand_recompute: {"district": {"lgd": 299, "name": "Dima Hasao"}, "start": "2024-07-16", "loop_rain_daily_mm": [6.3, 2.1, 6.9, 15.0, 2.7, 0.9, 7.2], "vector_rain_daily_mm": [6.3, 2.1, 6.9, 15.0, 2.7, 0.9, 7.2], "rain_match": true, "tmax_match": true, "loop_forecast_7d_total_mm": 41.1, "imd_obs_7d_total_mm": 24.807, "abs_error_mm": 16.293, "note_previous_day1_vs_live_forecast": "NOT CHECKED: comparing previous_day1 with yesterday's live forecast needs a live call archived yesterday; none was stored, and today's live run is a different (newer) run"}
- alignment_note: "IMD rain day d = 24 h to 08:30 IST = 03:00 UTC of d; Open-Meteo hourly precipitation is stamped at the end of the hour, so day d = stamps (d-1) 04Z..d 03Z; forecast day D+k uses precipitation_previous_day<k> and is compared with IMD day D+k. tmax: IST calendar day (stamps (d-1) 19Z..d 18Z) of temperature_2m_previous_day<k>; sensitivities: IMD truth shifted by -1/+1 day (rain), tmax over the rain-day window. Persistence = IMD days D-6..D (day D ends 03Z, 3 h after the 00Z start)."

## Limitations

- Reconstructed fixed-start forecasts: day D+k comes from the run k days earlier (Previous Runs API), so within a day the hours may come from the nearest run to that lead, not exactly the 00 UTC run of D.
- Sample of 20 of 753 districts (fixed random, state-stratified); results are district-level means over the sample, state-level conclusions are weak.
- Only 34 (IFS) and 16 (AIFS) start dates, 1st and 16th of each month: monsoon bootstrap uses few blocks (16 IFS, 8 AIFS, 8 common); CIs are wide and the 90% CI of a skill difference is only informative for large effects.
- Point-vs-area truth: IMD district mean vs centroid point; ERA5 is itself a model product and shares ECMWF physics with IFS/AIFS (so ERA5-truth skill is flattered).
- Climatology is a mean of 24 years (2000-2023); the mean is a weak baseline for skewed rain, so skill vs the median climatology is also reported.
- AIFS archive covers only Mar-Oct 2025 (one monsoon): its non-monsoon skill is from Mar-May and Oct only.
- previous_day1 vs yesterday's live forecast could not be checked (no archived live call).

## Attribution

- Weather data by Open-Meteo.com (https://open-meteo.com)
- ECMWF IFS and AIFS open data, CC BY 4.0 (European Centre for Medium-Range Weather Forecasts)
- ERA5: Generated using Copernicus Climate Change Service information (ECMWF reanalysis), via Open-Meteo
