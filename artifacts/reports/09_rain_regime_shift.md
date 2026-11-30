# 09 — Has district rainfall shifted, and does it hurt our forecasts?

Data: IMD 0.25° gridded rainfall aggregated to districts, 2000–2025 (June–September total). Independent 1990s baseline: ICRISAT district rainfall (IMD-based), 1990–1999.

## 1. Trends 2000–2025

- Districts analysed: 749. Significant trend (Mann–Kendall p<0.05): **192** (144 wetter, 48 drier).
- Median trend: +4.5 % of normal per decade (10th–90th percentile -10.8 to +21.0).
- Late (2013–25) vs early (2000–12) mean shifted by more than 15 % in **311** districts.

States by median trend (% of normal per decade; districts with a significant wetter / drier trend):

| State | Districts | Median trend | Sig. wetter | Sig. drier |
|---|---|---|---|---|
| Mizoram | 11.0 | -11.6 | 2.0 | 6.0 |
| Manipur | 16.0 | -8.2 | 0.0 | 2.0 |
| Bihar | 38.0 | -7.5 | 0.0 | 6.0 |
| Odisha | 30.0 | -5.2 | 0.0 | 2.0 |
| Arunachal Pradesh | 25.0 | -5.2 | 1.0 | 8.0 |
| Uttar Pradesh | 75.0 | -4.6 | 2.0 | 8.0 |
| Nagaland | 12.0 | -4.0 | 0.0 | 0.0 |
| West Bengal | 23.0 | -2.6 | 0.0 | 3.0 |
| Punjab | 23.0 | +9.3 | 4.0 | 1.0 |
| Gujarat | 33.0 | +9.4 | 5.0 | 0.0 |
| Himachal Pradesh | 12.0 | +11.7 | 7.0 | 0.0 |
| Karnataka | 31.0 | +12.4 | 7.0 | 0.0 |
| Madhya Pradesh | 52.0 | +12.8 | 21.0 | 0.0 |
| Telangana | 33.0 | +14.3 | 15.0 | 0.0 |
| Tamil Nadu | 38.0 | +16.3 | 15.0 | 0.0 |
| Rajasthan | 33.0 | +23.0 | 23.0 | 0.0 |

## 2. Did dry places get wetter and wet places drier?

Spearman ρ between the 1990s rainfall level and the 2000–2025 trend: **-0.41** (p=1.69e-22, n=534). Negative means drier districts trended wetter and wetter districts drier.

| 1990s rainfall group | Districts | Median 1990s JJAS (mm) | Median trend (%/decade) | Trending wetter | Sig. wetter | Sig. drier |
|---|---|---|---|---|---|---|
| driest third (1990s) | 178 | 459 | +12.4 | 87 % | 28 % | 2 % |
| middle third | 178 | 847 | +3.6 | 63 % | 18 % | 6 % |
| wettest third (1990s) | 178 | 1263 | +0.8 | 56 % | 10 % | 8 % |

## 3. Is the El Niño response stable?

District mean JJAS anomaly in early El Niño years (2002, 2004, 2006, 2009) vs late ones (2015, 2018, 2023): Spearman ρ **-0.12** (p=0.00105, n=749); same sign in 55 % of districts.

## 4. Does a shift-aware baseline predict harvest losses better?

Spearman ρ between the rain anomaly and the detrended foodgrain yield deviation (positive = more rain, better harvest). Same rows for all three, 2010–2024.

| Baseline | Pooled ρ | Years it beats the fixed baseline |
|---|---|---|
| Fixed 2000–2024 mean (today) | +0.155 | — |
| Trailing 10-year mean | +0.151 | 6 of 15 |
| Trailing 15-year linear trend | +0.163 | 9 of 15 |

Per year:

| Year | n | Fixed | Trailing 10 yr | Trend 15 yr |
|---|---|---|---|---|
| 2010 | 582 | +0.14 | +0.14 | +0.13 |
| 2011 | 588 | +0.19 | +0.18 | +0.33 |
| 2012 | 593 | +0.00 | +0.03 | +0.12 |
| 2013 | 601 | -0.06 | -0.06 | -0.04 |
| 2014 | 611 | +0.37 | +0.34 | +0.30 |
| 2015 | 617 | +0.28 | +0.25 | +0.19 |
| 2016 | 618 | +0.27 | +0.27 | +0.34 |
| 2017 | 628 | +0.08 | +0.07 | +0.07 |
| 2018 | 637 | +0.28 | +0.26 | +0.29 |
| 2019 | 643 | +0.00 | +0.01 | +0.03 |
| 2020 | 649 | -0.01 | +0.01 | +0.02 |
| 2021 | 653 | +0.09 | +0.08 | +0.11 |
| 2022 | 680 | +0.09 | +0.10 | +0.09 |
| 2023 | 682 | +0.09 | +0.08 | +0.05 |
| 2024 | 663 | -0.11 | -0.13 | -0.13 |

_Caveats: 26 years is short for trend detection; IMD gridded data changes station density over time; the 1990s baseline is a different product (ICRISAT district rainfall), used only to rank districts dry → wet._
