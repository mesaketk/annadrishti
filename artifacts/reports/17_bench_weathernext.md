# 17 WeatherNext 2 benchmark (EVAL_PLAN 11b)

## Plain-language summary

- **The pre-registered hindcast could not be run.** This machine has no Earth Engine login, and the service-account key was refused (project `ee-chvi`: caller lacks permission to use it; project `aibuildercup-511905`: not registered for Earth Engine). No access control was worked around. See "Needs from Saket".
- **What was done instead (the fallback):** the cached production snapshot for init 2026-10-17 was checked against IMD observed rain and tmax for the window that has since passed. The 2026-11-30 snapshot cannot be checked yet (its window is 1-10 Dec 2026; observations end 30 Nov).
- **This is one forecast, not a skill estimate.** n = 1 init (749 districts, strongly spatially correlated). It cannot test the monsoon rule at all (an October init is non-monsoon).
- **Rule verdict: the 10-day rain number stays labelled "indicative".** The rule needs monsoon MAE skill vs climatology with a 90 % CI above 0 over many inits; that evidence does not exist yet.
- **What the single case shows:** rain over 18-27 Oct 2026 was forecast well (MAE 5.3 mm vs 13.0 mm for median climatology; Spearman 0.72; 73 of 75 districts with a >= 50 mm total flagged), although the heaviest totals (Tamil Nadu / Puducherry coast, 190-310 mm observed) were under-forecast by roughly half (about 150 mm). The `wn_10d_tmax_c` value, however, is **not a comparable maximum temperature**: it is 3.5 C too low on average and 20-25 C too low in Himalayan districts (e.g. Leh -4.5 C vs 21.6 C observed). It should not be shown as a district maximum temperature.

## Setup

| item | value |
|---|---|
| Forecast | cached production snapshot `artifacts/_gee_cache/weathernext_2026-10-17.json`, WeatherNext 2, init 2026-10-17 00 UTC, 64 members, leads 6-240 h, ensemble mean of member totals (rain) / of member maxima (tmax) |
| Truth | IMD district daily series from the 02_climate caches (`artifacts/_climate_cache/rain_2026_rt334.npz`, `tmax_2026_rt333.npz`, provisional real-time files for 2026) |
| Alignment | forecast covers 00 UTC 17 Oct to 00 UTC 27 Oct; IMD rain day d = 24 h to 03 UTC of d, so IMD days 18-27 Oct (3 h offset) chosen. Sensitivity: days 17-26 Oct gives MAE 6.5 mm, Spearman 0.72 |
| Climatology | same 10-day calendar window, 2000-2023 IMD (24 years) |
| Persistence | the 10 IMD days ending on init day (8-17 Oct) |
| CI | 90 % percentile CI, **bootstrap over states** (1,000, seed 11) because a single init cannot be block-bootstrapped over inits; not the pre-registered CI |

## Rain, init 2026-10-17 (non-monsoon, n = 749 districts, 1 init)

| metric | value |
|---|---|
| MAE forecast | 5.34 mm |
| MAE mean-climatology / median-climatology / persistence / all-zero | 20.10 / 13.02 / 18.88 / 15.98 mm |
| MAE skill vs mean-climatology (90 % CI, state bootstrap) | 0.73 (0.67 to 0.80) |
| MAE skill vs median-climatology (stronger baseline for skewed rain) | 0.59 |
| MAE skill vs persistence | 0.72 |
| Spearman across districts (forecast vs obs; climatology vs obs) | 0.72 ; 0.43 |
| Bias | -0.03 mm (mean obs 15.98, mean forecast 16.49); mean forecast where obs < 5 mm is 2.6 mm |
| Wet spell (>= 50 mm): hit rate / false-alarm ratio / false-alarm rate | 0.973 (73/75 events) / 0.039 / 0.004 |
| Dry spell (< 5 mm): hit rate / false-alarm ratio / false-alarm rate | 0.877 / 0.035 / 0.123 |
| Spread-skill ratio, p10-p90 coverage, CRPS skill | not computable: snapshot holds only the ensemble mean |
| Under-forecast of the peak | Chennai 312 obs vs 162 fcst, Puducherry 269 vs 151, Nagapattinam 242 vs 149 |

Monsoon (Jun-Sep) results: **none** (no monsoon init available). Non-monsoon is the single case above.

## Maximum temperature, init 2026-10-17 (n = 747)

Production statistic = mean over members of the 10-day max of 6-hourly instantaneous 2 m T (00/06/12/18 UTC, i.e. it misses the ~08-09 UTC afternoon peak), averaged over the district polygon at 27.8 km. Compared with the max over the 10 IMD daily tmax values (IMD 1 degree grid).

| metric | value |
|---|---|
| MAE forecast / climatology / persistence | 3.52 / 1.19 / 1.04 C |
| MAE skill vs climatology (state bootstrap 90 % CI) | -1.97 (-2.87 to -1.36), i.e. far worse than climatology |
| Bias (forecast - observed 10-day max) | -3.45 C (vs observed mean of daily max: -2.34 C); median district -2.5 C |
| Spearman across districts | 0.73 (climatology 0.65) |
| Forecast < 10 C | 17 districts (Leh -4.5, Lahul & Spiti -2.6, Kargil 0.2, Kinnaur 1.9 ... vs observed 22-27 C) |
| |error| > 5 C | 102 districts |
| Worst states (median bias) | Ladakh -24, Sikkim -14.6, J&K -10.3, Arunachal -9.7, HP -8.1, Uttarakhand -7.3 |

Interpretation (not tested): the instantaneous-time sampling explains roughly 1-3 C; the large Himalayan errors fit the district mean including very high terrain against IMD's valley-station-based 1 degree grid. Ranking (Spearman 0.73) carries some information; the degrees Celsius do not.

## Self-checks

- Production reproduction for 5 districts through this script's own Earth Engine path: **not possible** (no access).
- Hand check: Anantnag (lgd 1), IMD daily rain 18-27 Oct = 1.44, 0, 0, 0, 0, 0, 0.19, 1.05, 0, 0 -> sum 2.68 mm, equals the script value; forecast was 7.78 mm.
- Metric code (ensemble CRPS) sanity-checked on synthetic data (calibrated 2.7 vs biased 24.8). The hindcast and member-based metrics were otherwise **not executed on real data**.
- Observed rain district means were read from the existing caches, not recomputed from raw `.grd`.

## Published WeatherNext 2 evaluation (pages opened)

| claim | source | status |
|---|---|---|
| FGN CRPS better than GenCast on 99.9 % of targets, mean 6.5 %, max 18 %; ensemble-mean RMSE better on 100 %, mean 5.8 % (2023 test year, HRES-fc0 truth) | https://arxiv.org/abs/2506.10772 , numbers in https://arxiv.org/html/2506.10772v1 | verified |
| vs ECMWF ENS: CRPS better on 99.3 % of targets, mean 10.8 %, max 27.7 % (GenCast vs ENS: 96.5 %, 4.7 %) | https://arxiv.org/html/2506.10772v1 | verified |
| 0.25 degree, 6-hourly, 15 days, 64 members; precip is 6 h accumulation in m; archive from 2022; WeatherNext 3 now recommended for new work | https://developers.google.com/weathernext/guides/models-wn2 | verified |
| Beats WeatherNext Gen on 99.9 % of variables and lead times, 8x faster; no rain/tropics/India verification | https://blog.google/technology/google-deepmind/weathernext-2 | verified |
| Precipitation excluded from the main paper figures for doubt over ground-truth quality; precip RMSE/CRPS/SEEPS in Appendix A.5.2 | https://arxiv.org/html/2506.10772v1 | exclusion verified; the precip numbers were not read (unverified) |
| TC track skill: about 24 h gain over GenCast at 3-5.5 d | https://arxiv.org/html/2506.10772v1 | verified |
| Any India-specific or tropical-rainfall verification | none found | unverified |

The published skill is for global fields against reanalysis/analysis, not for district rain over India against IMD.

## Limitations

- n = 1 forecast; wet-spell statistics rest on 75 spatially clustered events from one NE-monsoon rain episode. Do not read the 0.73 skill as a general skill estimate.
- Mean-climatology is a weak baseline for skewed 10-day rain; the median-climatology skill (0.59) is the fairer figure.
- Provenance: the cache files all carry the same file-modification time (copied together), so it is not verifiable from disk that the 2026-10-17 snapshot was pulled on that date; the init time inside is 2026-10-17 00 UTC and the WeatherNext archive init is a real forecast either way.
- IMD real-time 2026 rain and tmax are provisional, and tmax is on a 1 degree grid.
- `pipeline/17_bench_weathernext.py --mode hindcast` is written but unexecuted on real Earth Engine data.
- CHIRPS second truth not implemented.

## Needs from Saket

1. Run `earthengine authenticate` once on this machine with the account that has WeatherNext (Earth Engine) access, then `python pipeline/17_bench_weathernext.py --mode hindcast` (16 members by default; ~34 inits; caches every init under `artifacts/_gee_cache/wn_hindcast/`); or
2. grant the service account in `aibuildercup-*.json` the `serviceusage.serviceUsageConsumer` role on `ee-chvi` plus Earth Engine / WeatherNext access, or register `aibuildercup-511905` for Earth Engine and WeatherNext.
