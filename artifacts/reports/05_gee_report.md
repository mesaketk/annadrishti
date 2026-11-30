# 05_gee_live report

Generated 2026-11-30T14:23:16 - as_of 2026-11-30 - runtime of this invocation 339s (cached layers make reruns near-instant).

## Coverage and India-wide (unweighted district) stats
| field | non-null | mean | median | min | max |
|---|---|---|---|---|---|
| ndvi_anom | 751/753 | 0.047 | 0.048 | -0.214 | 0.291 |
| chirps_30d_mm | 753/753 | 199.049 | 183.200 | 11.000 | 542.900 |
| chirps_30d_anom_pct | 753/753 | -3.857 | -9.800 | -84.100 | 188.100 |
| soilm_anom | 752/753 | -0.032 | -0.034 | -0.187 | 0.097 |
| wn_10d_rain_mm | 753/753 | 7.955 | 0.900 | 0.000 | 105.000 |
| wn_10d_tmax_c | 753/753 | 25.273 | 26.400 | -7.000 | 33.300 |
| wn_init | 753/753 | - | - | - | - |

## WeatherNext
{
  "dataset": "projects/gcp-public-data-weathernext/assets/weathernext_2_0_0",
  "model": "WeatherNext 2",
  "asset": "projects/gcp-public-data-weathernext/assets/weathernext_2_0_0",
  "init": "2026-11-30T00:00:00Z",
  "lead_hours": [
    6,
    240
  ],
  "members_used": 64,
  "aggregation": "mean over members of per-member (sum of precip leads<=240h; max of 6h-instantaneous 2m T)"
}

## Other sources
```
{
  "ndvi_anom": {
    "dataset": "MODIS/061/MOD13Q1 NDVI",
    "units": "fraction vs mean",
    "latest_composite": "2026-11-01",
    "window": [
      "2026-10-01",
      "2026-11-01"
    ],
    "clim_years": "2015-2024",
    "note": "(latest 32-day mean - same-window mean 2015-2024)/same-window mean; 1 km reduce"
  },
  "chirps_30d": {
    "dataset": "UCSB-CHG/CHIRPS/DAILY precipitation",
    "window": [
      "2026-09-01",
      "2026-09-30"
    ],
    "clim_years": "2001-2024",
    "note": "30-day sum (mm) and % anomaly vs same window mean 2001-2024; anom null where climatology < 5 mm"
  },
  "soilm_anom": {
    "dataset": "ECMWF/ERA5_LAND/MONTHLY_AGGR volumetric_soil_water_layer_1",
    "month": "2026-10",
    "clim_years": "2001-2024",
    "units": "m3/m3 (absolute anomaly)",
    "note": "SMAP SPL4SMGP/007 deprecated/empty; ERA5-Land used instead"
  }
}
```

## Sample districts
| lgd | district | ndvi_anom | chirps_30d_mm | chirps_30d_anom_pct | soilm_anom | wn_10d_rain_mm | wn_10d_tmax_c |
|---|---|---|---|---|---|---|---|
| 486 | Nandurbar (Maharashtra) | -0.0659 | 123.4 | -41.2 | -0.0923 | 0.0 | 28.8 |
| 673 | Morbi (Gujarat) | 0.0353 | 121.1 | -2.9 | -0.0328 | 0.0 | 29.5 |
| 191 | Begusarai (Bihar) | 0.0521 | 151.5 | -31.3 | -0.0017 | 0.6 | 25.9 |
| 502 | Anantpur (Andhra Pradesh) | 0.0333 | 121.1 | -4.6 | -0.1074 | 1.2 | 31.0 |
| 441 | Banas Kantha (Gujarat) | 0.0655 | 131.4 | -11.6 | -0.028 | 0.1 | 27.8 |
