# 04_risk report

Scored districts: **753 / 753** (719 on observed climate + crop data, 34 on imputed data, see the v5 section; unscored -> `band = no_data`, score null: 0). Observed-data screening (pre-v5): no climate: 4; no crops: 24; all-urban / negligible foodgrain area (rural share < 5 % or < 100 ha foodgrain): 7.

## Parameters

- El Nino years used (7): [2002, 2004, 2006, 2009, 2015, 2018, 2023]; neutral (12): [2001, 2003, 2005, 2008, 2012, 2013, 2014, 2016, 2017, 2019, 2024, 2025]; strong analogs: [2002, 2009, 2015].
- v4 scenarios (`<season>:<phase>`): phases are PURE (El Nino weight 1; the v3 `elnino` weighted the analog by p(El Nino) = 0.60); `current` = probability-weighted mix of the lanina / neutral / elnino phase shocks, p kharif kharif_2027 = El Nino 0.60 / neutral 0.34 / La Nina 0.06; p rabi rabi_2026_27 = 1.00 / 0.00 / 0.00 (IRI plume via 08_enso_status.py); the 45 OND-main districts use the rabi-season probabilities for their kharif `current` mix (their NE monsoon is this winter), as v3 did.
- Main rainy season: OND for Tamil Nadu + Puducherry and lgd [503, 515, 517] (Nellore, Chittoor, Prakasam); JJAS elsewhere. OND anomalies are clipped to +/-100 %.
- Beta (yield sensitivity). Spec beta = `foodgrain_elnino_pct`; **used as the mean of the El Nino-year effect and the rain-deficit-year effect (`foodgrain_deficit_year_pct`)** (see 'Investigation log'). Each clipped to (-40.0, 15.0); districts with n < 3 or null take the state median (>= 3 donors) else the national median (-5.63 %). Sources among scored districts: {'district': 652, 'state_median': 66, 'national_median': 1}.
- Shock = clip(beta x f x (0.4 + 0.6 x rainfed_share), -45, +10) with f = max(clip((a_scn - a_neutral) / min(a_elnino - a_neutral, -5), 0, 2), floor x w_el): the share of the district's historical El Nino rainfall departure that the scenario realises (w_el = El Nino weight of the scenario: 0 neutral, 1 for the El Nino phases; floor = 0.5 for JJAS districts, 0 for OND districts). This replaces the spec's `anomaly_scn / anomaly_elnino_hist`, which explodes or flips sign when the historical El Nino anomaly is near zero or wetter than neutral. NE-monsoon districts (OND): El Nino enhances rain -> f = 0 -> no shock -> low exposure, as intended. Neutral shock is 0 by construction. Only losses (shock < 0) raise exposure.
- Percentile normalisation: every scenario's exposure terms are normalised against the **elnino** scenario's distribution (not re-ranked per scenario), so neutral/strong scores genuinely move relative to the fixed band thresholds. S and C terms are rank-normalised over scored districts; missing terms are reweighted per district.
- Bands from tertiles of elnino scores: low < **44.2**, medium 44.2-54.5, high >= **54.5**, applied to all scenarios.
- **v3 override**: the analog shock above is computed, then replaced per district/scenario by the ML ensemble shock (`shock_ensemble_pct`, artifacts/ml_ensemble.parquet) where present; tables below from 'Expected foodgrain yield shock' onward use the ensemble. See the 'v3 - ensemble' section at the end.
- Live NDVI term **used**.

## Score distribution by scenario

| scenario | mean | sd | min | p10 | p25 | median | p75 | p90 | max | high | medium | low |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| neutral | 41.1 | 7.2 | 21.7 | 32.3 | 36.0 | 40.5 | 46.3 | 50.5 | 62.2 | 28 | 206 | 485 |
| elnino | 49.7 | 11.0 | 21.8 | 35.6 | 41.7 | 48.5 | 58.1 | 65.5 | 75.3 | 240 | 239 | 240 |
| elnino_strong | 51.9 | 11.5 | 23.2 | 36.7 | 42.9 | 52.1 | 60.8 | 67.3 | 77.1 | 307 | 210 | 202 |

Expected foodgrain yield shock (%), scored districts:

| scenario | mean | median | p10 | min | share of districts with loss > 5 % |
|---|---|---|---|---|---|
| neutral | -0.2 | -0.6 | -2.2 | -4.2 | 0% |
| elnino | -5.4 | -5.3 | -11.8 | -24.0 | 52% |
| elnino_strong | -7.8 | -6.6 | -17.3 | -31.9 | 58% |

## Top 25 districts, `elnino` scenario

| # | district | state | score | shock % | season | top 3 drivers |
|---|---|---|---|---|---|---|
| 1 | Gumla | Jharkhand | 75.3 | -23.4 | JJAS | Expected foodgrain yield loss 23.4% (ensemble of analog −29.3% and LightGBM −18.0%, spread 11.2 pp); 71% chance of a >10% JJAS rainfall deficit; 92% of cropped area is rainfed |
| 2 | Saraikela-kharsawan | Jharkhand | 75.2 | -17.6 | JJAS | Expected foodgrain yield loss 17.6% (ensemble of analog −17.5% and LightGBM −17.6%, spread 0.1 pp); 86% chance of a >10% JJAS rainfall deficit; 99% of cropped area is rainfed |
| 3 | Kalaburagi | Karnataka | 75.1 | -8.9 | JJAS | Expected foodgrain yield loss 8.9% (ensemble of analog −11.9% and LightGBM −6.2%, spread 5.7 pp); 71% chance of a >10% JJAS rainfall deficit; 83% of cropped area is rainfed |
| 4 | Nandurbar | Maharashtra | 74.3 | -11.9 | JJAS | Expected foodgrain yield loss 11.9% (ensemble of analog −13.3% and LightGBM −10.5%, spread 2.8 pp); 57% chance of a >10% JJAS rainfall deficit; Last JJAS season (2026) rainfall was -39% vs the moving normal |
| 5 | Yadgir | Karnataka | 73.8 | -11.8 | JJAS | Expected foodgrain yield loss 11.8% (ensemble of analog −16.0% and LightGBM −8.1%, spread 7.9 pp); 71% chance of a >10% JJAS rainfall deficit; Last JJAS season (2026) rainfall was -48% vs the moving normal |
| 6 | Bidar | Karnataka | 73.5 | -12.4 | JJAS | Expected foodgrain yield loss 12.4% (ensemble of analog −17.9% and LightGBM −7.6%, spread 10.3 pp); 71% chance of a >10% JJAS rainfall deficit; 89% of cropped area is rainfed |
| 7 | Narayanpet | Telangana | 73.1 | -8.9 | JJAS | Expected foodgrain yield loss 8.9% (ensemble of analog −9.5% and LightGBM −8.4%, spread 1.1 pp); 86% chance of a >10% JJAS rainfall deficit; Last JJAS season (2026) rainfall was -53% vs the moving normal |
| 8 | Devbhumi Dwarka | Gujarat | 73.1 | -10.1 | JJAS | Expected foodgrain yield loss 10.1% (ensemble of analog −10.8% and LightGBM −9.4%, spread 1.4 pp); 71% chance of a >10% JJAS rainfall deficit; Last JJAS season (2026) rainfall was -87% vs the moving normal |
| 9 | Barmer | Rajasthan | 72.7 | -14.7 | JJAS | Expected foodgrain yield loss 14.7% (ensemble of analog −31.7% and LightGBM +0.6%, spread 32.3 pp); 57% chance of a >10% JJAS rainfall deficit; Last JJAS season (2026) rainfall was -40% vs the moving normal |
| 10 | Sahibganj | Jharkhand | 72.7 | -17.8 | JJAS | Expected foodgrain yield loss 17.8% (ensemble of analog −16.9% and LightGBM −18.7%, spread 1.8 pp); 90% of cropped area is rainfed; 57% chance of a >10% JJAS rainfall deficit |
| 11 | Hingoli | Maharashtra | 71.9 | -10.5 | JJAS | Expected foodgrain yield loss 10.5% (ensemble of analog −7.6% and LightGBM −13.1%, spread 5.5 pp); Last JJAS season (2026) rainfall was -48% vs the moving normal; 43% of children under 5 are stunted (NFHS-6) |
| 12 | Ranchi | Jharkhand | 71.5 | -15.3 | JJAS | Expected foodgrain yield loss 15.3% (ensemble of analog −13.4% and LightGBM −17.1%, spread 3.7 pp); 86% chance of a >10% JJAS rainfall deficit; 86% of cropped area is rainfed |
| 13 | Washim | Maharashtra | 71.0 | -8.2 | JJAS | Expected foodgrain yield loss 8.2% (ensemble of analog −2.9% and LightGBM −12.9%, spread 9.9 pp); 57% chance of a >10% JJAS rainfall deficit; 70% of cropped area is rainfed |
| 14 | Jalna | Maharashtra | 71.0 | -14.9 | JJAS | Expected foodgrain yield loss 14.9% (ensemble of analog −16.3% and LightGBM −13.6%, spread 2.6 pp); Last JJAS season (2026) rainfall was -48% vs the moving normal; 57% chance of a >10% JJAS rainfall deficit |
| 15 | Giridih | Jharkhand | 70.7 | -13.2 | JJAS | Expected foodgrain yield loss 13.2% (ensemble of analog −10.1% and LightGBM −16.1%, spread 6.0 pp); 57% chance of a >10% JJAS rainfall deficit; 72% of cropped area is rainfed |
| 16 | Buldana | Maharashtra | 70.6 | -11.6 | JJAS | Expected foodgrain yield loss 11.6% (ensemble of analog −11.5% and LightGBM −11.7%, spread 0.3 pp); 71% chance of a >10% JJAS rainfall deficit; 66% of cropped area is rainfed |
| 17 | Chatra | Jharkhand | 69.8 | -12.9 | JJAS | Expected foodgrain yield loss 12.9% (ensemble of analog −9.1% and LightGBM −16.2%, spread 7.1 pp); 86% chance of a >10% JJAS rainfall deficit; 76% of cropped area is rainfed |
| 18 | Godda | Jharkhand | 69.7 | -14.7 | JJAS | Expected foodgrain yield loss 14.7% (ensemble of analog −11.9% and LightGBM −17.2%, spread 5.3 pp); Last JJAS season (2026) rainfall was -45% vs the moving normal; 40% of children under 5 are stunted (NFHS-6) |
| 19 | Dumka | Jharkhand | 69.5 | -13.7 | JJAS | Expected foodgrain yield loss 13.7% (ensemble of analog −9.1% and LightGBM −17.7%, spread 8.5 pp); 89% of cropped area is rainfed; Last JJAS season (2026) rainfall was -28% vs the moving normal |
| 20 | Parbhani | Maharashtra | 69.5 | -15.1 | JJAS | Expected foodgrain yield loss 15.1% (ensemble of analog −16.0% and LightGBM −14.2%, spread 1.8 pp); 71% chance of a >10% JJAS rainfall deficit; Last JJAS season (2026) rainfall was -40% vs the moving normal |
| 21 | Madhubani | Bihar | 69.3 | -6.5 | JJAS | Expected foodgrain yield loss 6.5% (ensemble of analog −3.6% and LightGBM −9.0%, spread 5.3 pp); 86% chance of a >10% JJAS rainfall deficit; 40% of children under 5 are stunted (NFHS-6) |
| 22 | Pakur | Jharkhand | 69.2 | -12.3 | JJAS | Expected foodgrain yield loss 12.3% (ensemble of analog −6.5% and LightGBM −17.5%, spread 11.0 pp); 91% of cropped area is rainfed; 41% of children under 5 are stunted (NFHS-6) |
| 23 | Wardha | Maharashtra | 69.2 | -13.5 | JJAS | Expected foodgrain yield loss 13.5% (ensemble of analog −14.4% and LightGBM −12.6%, spread 1.8 pp); 57% chance of a >10% JJAS rainfall deficit; Last JJAS season (2026) rainfall was -35% vs the moving normal |
| 24 | Surguja | Chhattisgarh | 69.1 | -12.7 | JJAS | Expected foodgrain yield loss 12.7% (ensemble of analog −12.7% and LightGBM −12.7%, spread 0.0 pp); 86% chance of a >10% JJAS rainfall deficit; 90% of cropped area is rainfed |
| 25 | Kendujhar | Odisha | 69.1 | -12.7 | JJAS | Expected foodgrain yield loss 12.7% (ensemble of analog −10.8% and LightGBM −14.4%, spread 3.6 pp); 90% of cropped area is rainfed; 57% chance of a >10% JJAS rainfall deficit |

State mean elnino score (>= 5 scored districts), top 10:

| state | districts | mean score |
|---|---|---|
| Jharkhand | 24 | 68.4 |
| Maharashtra | 34 | 62.5 |
| Bihar | 38 | 61.2 |
| Odisha | 30 | 58.9 |
| Telangana | 32 | 56.9 |
| Chhattisgarh | 28 | 56.7 |
| Karnataka | 31 | 56.2 |
| Rajasthan | 33 | 54.4 |
| Madhya Pradesh | 52 | 53.7 |
| Gujarat | 33 | 51.7 |

## Hindcast (does the model's ranking line up with what actually happened?)

Method: the *actual* main-season rainfall anomaly of year Y is the 'forecast' (same shock formula; El Nino/neutral deficit probability by that year's ENSO phase; antecedent = anomaly of Y-1). Sensitivity (beta, S) and capacity (C) are today's values, so this is **not** a clean out-of-sample test (beta is fitted on all years including Y; NFHS-6 is later than Y). Actual = % deviation of foodgrain yield from a Theil-Sen linear trend fitted on the 10 years before Y (>= 6 obs), clipped +/-100 %. A good model has **negative** rho (high predicted risk -> negative deviation). `rho_dryness` is the baseline using raw dryness (-anomaly) alone.

| year | ENSO | all-India anomaly % | n | rho (score) | rho (exposure only) | rho (dryness only) | top-tercile mean dev % | bottom-tercile mean dev % | gap (top - bottom) |
|---|---|---|---|---|---|---|---|---|---|
| 2009 | El Niño | -12.4 | 574 | -0.263 | -0.29 | -0.141 | -12.26 | 2.12 | -14.38 |
| 2014 | Neutral | -11.9 | 608 | -0.085 | -0.188 | -0.356 | -4.49 | -0.99 | -3.5 |
| 2015 | El Niño | -6.7 | 614 | -0.528 | -0.501 | -0.239 | -25.87 | 1.27 | -27.14 |
| 2023 | El Niño | -3.7 | 679 | -0.282 | -0.334 | -0.08 | -10.78 | -0.81 | -9.97 |

## Regional sanity check (elnino rank out of 719; 1 = highest risk)

| region | district | rank | percentile | score | band | shock % | beta | beta src | main driver |
|---|---|---|---|---|---|---|---|---|---|
| Marathwada (Beed spelled 'Bid') | Bid | 129 | 82% | 61.6 | high | -10.8 | -6.8 | district | Expected foodgrain yield loss 10.8% (ensemble of analog −5.4% and LightGBM −15.6%, spread 10.1 pp) |
| Marathwada (Beed spelled 'Bid') | Latur | 52 | 93% | 67.6 | high | -17.2 | -26.8 | district | Expected foodgrain yield loss 17.2% (ensemble of analog −21.2% and LightGBM −13.6%, spread 7.6 pp) |
| Marathwada (Beed spelled 'Bid') | Osmanabad | 81 | 89% | 64.7 | high | -14.0 | -20.2 | district | Expected foodgrain yield loss 14.0% (ensemble of analog −16.3% and LightGBM −11.9%, spread 4.4 pp) |
| Marathwada (Beed spelled 'Bid') | Jalna | 14 | 98% | 71.0 | high | -14.9 | -20.4 | district | Expected foodgrain yield loss 14.9% (ensemble of analog −16.3% and LightGBM −13.6%, spread 2.6 pp) |
| Vidarbha | Yavatmal | 65 | 91% | 66.2 | high | -9.5 | -7.6 | district | Expected foodgrain yield loss 9.5% (ensemble of analog −6.1% and LightGBM −12.5%, spread 6.4 pp) |
| Vidarbha | Amravati | 42 | 94% | 67.9 | high | -8.7 | -4.6 | district | Expected foodgrain yield loss 8.7% (ensemble of analog −3.8% and LightGBM −13.1%, spread 9.2 pp) |
| Vidarbha | Akola | 58 | 92% | 67.0 | high | -10.5 | -9.2 | district | Expected foodgrain yield loss 10.5% (ensemble of analog −7.6% and LightGBM −13.2%, spread 5.6 pp) |
| Bundelkhand | Jhansi | 517 | 28% | 42.9 | low | -4.5 | -3.5 | district | 71% chance of a >10% JJAS rainfall deficit |
| Bundelkhand | Lalitpur | 430 | 40% | 46.5 | medium | -7.2 | -6.0 | district | Expected foodgrain yield loss 7.2% (ensemble of analog −4.0% and LightGBM −10.0%, spread 6.0 pp) |
| Bundelkhand | Chhatarpur | 206 | 71% | 56.4 | high | -8.4 | -11.2 | district | Expected foodgrain yield loss 8.4% (ensemble of analog −8.1% and LightGBM −8.7%, spread 0.6 pp) |
| Bundelkhand | Tikamgarh | 328 | 55% | 50.5 | medium | -5.4 | -13.1 | district | Expected foodgrain yield loss 5.4% (ensemble of analog −8.7% and LightGBM −2.4%, spread 6.2 pp) |
| Rayalaseema | Anantpur | 222 | 69% | 55.5 | high | -5.2 | -6.9 | district | 71% chance of a >10% JJAS rainfall deficit |
| Rayalaseema | Kurnool | 80 | 89% | 65.2 | high | -9.0 | -14.0 | district | Expected foodgrain yield loss 9.0% (ensemble of analog −12.2% and LightGBM −6.0%, spread 6.2 pp) |
| KBK Odisha | Kalahandi | 235 | 67% | 54.7 | high | -11.1 | -29.3 | district | Expected foodgrain yield loss 11.1% (ensemble of analog −11.5% and LightGBM −10.8%, spread 0.7 pp) |
| KBK Odisha | Balangir | 62 | 92% | 66.6 | high | -11.9 | -28.1 | district | Expected foodgrain yield loss 11.9% (ensemble of analog −26.9% and LightGBM −5.2%, spread 21.7 pp) |
| KBK Odisha | Koraput | 124 | 83% | 61.9 | high | -10.3 | -17.3 | district | Expected foodgrain yield loss 10.3% (ensemble of analog −6.1% and LightGBM −12.1%, spread 6.1 pp) |
| South Rajasthan | Banswara | 54 | 93% | 67.5 | high | -10.6 | -13.9 | district | Expected foodgrain yield loss 10.6% (ensemble of analog −10.4% and LightGBM −10.9%, spread 0.5 pp) |
| South Rajasthan | Dungarpur | 134 | 82% | 61.0 | high | -5.8 | -14.6 | district | Expected foodgrain yield loss 5.8% (ensemble of analog −11.4% and LightGBM −0.8%, spread 10.6 pp) |
| South Rajasthan | Udaipur | 130 | 82% | 61.4 | high | -8.2 | -5.6 | district | Expected foodgrain yield loss 8.2% (ensemble of analog −4.2% and LightGBM −10.0%, spread 5.8 pp) |

Regional mean percentile (100 % = riskiest): Marathwada (Beed spelled 'Bid'): 91%; Vidarbha: 92%; Bundelkhand: 49%; Rayalaseema: 79%; KBK Odisha: 81%; South Rajasthan: 85%

## Investigation log (data checked before any weight change; component weights 0.45/0.30/0.25 and term weights are UNCHANGED from the spec)

1. First run (spec beta = El Nino-year effect only, no floor): Beed ('Bid', lgd 470) ranked ~596/726 and Banswara/Koraput were mid-table with shock 0. Data check: Beed's El Nino-year effect is **+4.7 %** because 2006 and 2018 (ONI El Nino years that were *not* monsoon-deficit years; yields 0.83 and 0.34 t/ha) offset the real droughts, while its rain-deficit-year effect (2002, 2004, 2009, 2012, 2014, 2015, 2023) is **-18.3 %**. Latur: -31.9 / -21.6. Jhansi: +1.0 / -8.0. Koraput and Banswara have El Nino-year JJAS rainfall *wetter* than neutral in this 7-year IMD sample (+2.0 vs -1.9; +2.4 vs +0.7) so a pure rainfall-gated shock is 0 even though yields fall in El Nino years. Both are small-sample (n = 7) artefacts, not weights. **Fix = estimator change, not weight change:** beta = mean(El Nino effect, deficit-year effect), and a JJAS floor of 0.5 on the realised share of the El Nino effect.
2. Top-5 included Mumbai (rank 3), Mumbai Suburban (65), Hyderabad (99): their latest 'crop' rows are 3 ha / 100 ha / 37 ha (1997-98, 2016-17, 1999-00). Districts with rural share < 5 % or < 100 ha foodgrain are now `no_data` (reason `negligible_agriculture`).
3. Alternatives tried (regional mean percentile, 100 % = riskiest; Marathwada / Vidarbha / Bundelkhand / Rayalaseema / KBK / S.Rajasthan): spec beta, no floor 64/58/45/83/74/74; spec beta, floor 0.5 62/51/43/82/81/84; blend, no floor 80/71/48/80/75/73; **blend, floor 0.5 (chosen) 79/69/46/78/87/82**. Hindcast rho improved or held in all four years in the chosen setting (spec-only: -0.25, +0.02, -0.50, -0.17). These comparisons pre-date the live-NDVI term (gee_live.json arrived later); the final percentile line below includes it and is the one to quote.
4. Bundelkhand remains mid-table: Jhansi and Lalitpur are canal-irrigated (Jhansi irrigated share 59 %, yields rising 1.2 -> 2.2 t/ha) with small El Nino/deficit effects (+1.0 / -8.0 %); the data do not support a high exposure there. Reported as a genuine divergence from the prior, not tuned away.

## Caveats

- Shocks use historical El Nino-minus-neutral yield deviations (analogs, not causal); irrigated districts show weak signals; beta is clipped and sometimes imputed (see `beta_source`).
- 'Exposure' for OND-main districts uses NE-monsoon rainfall; El Nino typically enhances it, so they score low on exposure. Their Kharif (JJAS) risk is not modelled separately.
- Hindcast is an in-sample sanity check, not skill validation.
- pmfby_gap_farmers: cultivators_est = pop_2026 x worker_participation x cultivator share of workers (Census 2011 ratios); PMFBY farmer_count is farmer-seasons so is halved to approximate unique farmers. Indicative only.
- women_anaemia_target uses NFHS-5 (NFHS-6 district fact sheets carry no anaemia); anganwadi_children uses NFHS-6 stunting else NFHS-5.
- fodder_flag = band high and (millets + cash-crop area) / gross cropped area > 0.3.
- Actions zero (not null) when not triggered by band (seed bank: low band; NREGA: not high); null when inputs are missing.
- UPAG-sourced latest years cover major crops only; gross_cropped_area_ha (and thus seed_bank_ha) is a lower bound there. Split-parent districts have overstated population.
- Consistency check vs climate parquet (JJAS districts): max |El Nino mean anomaly diff| 13.06 pp, max |deficit prob diff| nan.


---

## v2 — extra sources (price spike, groundwater, Poshan live)

Inputs: `artifacts/extra_district.parquet` (ICRISAT farm-harvest prices, CGWB/state-board groundwater, Poshan Tracker). Component weights 0.45/0.30/0.25 and all earlier term definitions, the beta estimator, the JJAS floor and the live-NDVI handling are UNCHANGED. Bands are re-derived from the new elnino tertiles; hindcast is recomputed with the new terms.

### New terms

- **price_spike_risk** (exposure): rank-normalise(0.5 x clip(price_elnino_spike_pct, 0, +40)/40 + 0.5 x price_volatility_idx), needs both inputs. Effective weight 0.10 inside exposure; the existing terms (incl. live NDVI) are scaled by 0.90 (raw weight 0.1278 against raw sum 1.15). Same value in every scenario (like S and C).
- **groundwater_stress** (sensitivity): `gw_stress_idx` (0-1 rank of depth + 10-yr deepening), effective weight 0.10; other S terms scaled by 0.90.
- **poshan_underweight_live** (capacity deficit): rank-normalised `poshan_underweight_pct` (Poshan Tracker, latest month), effective weight 0.10; other C terms scaled by 0.90. Poshan reads ~18 pp lower than NFHS-6 on average (administrative, integer-rounded) but ranks correlate (Spearman 0.61); only the rank enters the score.
- Missing term -> dropped and the rest of that component reweighted (never imputed as 0). Coverage among scored districts: price_spike_risk (E) 719/719; groundwater_stress (S) 719/719; poshan_underweight_live (C) 719/719.
- **Honest note on prices.** In this data the El Nino-year farm-harvest price effect is *negative on the median* (median spike -4.3 pp, 75th percentile +0.8 pp; farm-gate prices were below their log-linear trend in El Nino years, i.e. no widespread price spike). Only positive spikes count (clip at 0), so roughly three quarters of districts get zero from the spike half and the term is driven mostly by price volatility. It is a market-instability proxy for farm-gate price shocks, not a food-price inflation forecast, and it uses the district's main foodgrain only (ICRISAT ends 2020; 511/753 districts have a price series).

### Bands and score distribution

- Thresholds (elnino tertiles): v1 low < 44.69, high >= 55.75  ->  v2 low < **44.2**, high >= **54.5**.
- Band counts (scored districts), v1 -> v2: neutral: 16/181/522 -> 28/206/485 (high/medium/low); elnino: 240/239/240 -> 240/239/240 (high/medium/low); elnino_strong: 362/175/182 -> 307/210/202 (high/medium/low).
- Spearman correlation of elnino scores v1 vs v2: **0.836** (n = 719).
- Band moves elnino, v1 -> v2 (rows v1): high: 180 high, 53 medium, 7 low; medium: 60 high, 130 medium, 49 low; low: 0 high, 56 medium, 184 low.

### Hindcast rho (score vs actual yield deviation; more negative is better), v1 -> v2

| year | rho v1 | rho v2 | rho exposure-only v1 | v2 | top-bottom tercile gap v1 | v2 |
|---|---|---|---|---|---|---|
| 2009 | -0.302 | -0.263 | -0.29 | -0.29 | -16.19 | -14.38 |
| 2014 | -0.113 | -0.085 | -0.243 | -0.188 | -6.74 | -3.5 |
| 2015 | -0.511 | -0.528 | -0.445 | -0.501 | -27.06 | -27.14 |
| 2023 | -0.288 | -0.282 | -0.326 | -0.334 | -11.38 | -9.97 |

Caveat: the new terms are contemporary snapshots (prices fitted on 1990-2020 El Nino years that include 2009/2015; groundwater mostly 2019; Poshan 2023-26), so the hindcast is even less out-of-sample than before.

### Top 25 (elnino), before vs after — 7 of 25 unchanged

| v2 # | district | state | v2 score | v1 rank | v1 score | new-term contribution (pts) |
|---|---|---|---|---|---|---|
| 1 | Gumla | Jharkhand | 75.3 | 48 | 65.6 | 8.8 |
| 2 | Saraikela-kharsawan | Jharkhand | 75.2 | 11 | 70.1 | 3.6 |
| 3 | Kalaburagi | Karnataka | 75.1 | 33 | 66.6 | 8.6 |
| 4 | Nandurbar | Maharashtra | 74.3 | 2 | 72.7 | 9.1 |
| 5 | Yadgir | Karnataka | 73.8 | 56 | 64.8 | 7.5 |
| 6 | Bidar | Karnataka | 73.5 | 55 | 64.9 | 7.9 |
| 7 | Narayanpet | Telangana | 73.1 | 115 | 61.4 | 8.1 |
| 8 | Devbhumi Dwarka | Gujarat | 73.1 | 7 | 70.9 | 7.6 |
| 9 | Barmer | Rajasthan | 72.7 | 5 | 71.5 | 8.2 |
| 10 | Sahibganj | Jharkhand | 72.7 | 21 | 67.7 | 3.3 |
| 11 | Hingoli | Maharashtra | 71.9 | 82 | 63.0 | 8.1 |
| 12 | Ranchi | Jharkhand | 71.5 | 130 | 60.6 | 7.0 |
| 13 | Washim | Maharashtra | 71.0 | 155 | 59.0 | 7.9 |
| 14 | Jalna | Maharashtra | 71.0 | 68 | 63.9 | 7.0 |
| 15 | Giridih | Jharkhand | 70.7 | 28 | 66.8 | 8.4 |
| 16 | Buldana | Maharashtra | 70.6 | 62 | 64.6 | 6.6 |
| 17 | Chatra | Jharkhand | 69.8 | 92 | 62.5 | 4.8 |
| 18 | Godda | Jharkhand | 69.7 | 134 | 60.3 | 7.3 |
| 19 | Dumka | Jharkhand | 69.5 | 17 | 68.6 | 7.2 |
| 20 | Parbhani | Maharashtra | 69.5 | 135 | 60.1 | 6.4 |
| 21 | Madhubani | Bihar | 69.3 | 40 | 66.2 | 5.1 |
| 22 | Pakur | Jharkhand | 69.2 | 43 | 66.0 | 4.5 |
| 23 | Wardha | Maharashtra | 69.2 | 124 | 60.9 | 6.2 |
| 24 | Surguja | Chhattisgarh | 69.1 | 64 | 64.2 | 6.0 |
| 25 | Kendujhar | Odisha | 69.1 | 6 | 71.5 | 5.7 |

Dropped out of the v1 top 25: Balangir (Odisha, v1 #1 -> v2 #61), Korba (Chhattisgarh, v1 #3 -> v2 #37), Nuapada (Odisha, v1 #4 -> v2 #77), Baudh (Odisha, v1 #8 -> v2 #126), Kolar (Karnataka, v1 #9 -> v2 #106), Kandhamal (Odisha, v1 #10 -> v2 #82), Bilaspur (Chhattisgarh, v1 #12 -> v2 #143), Sheohar (Bihar, v1 #13 -> v2 #65), Narayanpur (Chhattisgarh, v1 #14 -> v2 #67), Gaurela-Pendra-Marwahi (Chhattisgarh, v1 #15 -> v2 #124), Mandla (Madhya Pradesh, v1 #16 -> v2 #39), Anugul (Odisha, v1 #18 -> v2 #55), Saran (Bihar, v1 #19 -> v2 #27), Gopalganj (Bihar, v1 #20 -> v2 #73), Bhagalpur (Bihar, v1 #22 -> v2 #274), Mayurbhanj (Odisha, v1 #23 -> v2 #75), Udalguri (Assam, v1 #24 -> v2 #36), Deogarh (Odisha, v1 #25 -> v2 #35).

Biggest rank movers (elnino, v1 -> v2):

- up: Aravalli (Gujarat) #614 -> #266; Harda (Madhya Pradesh) #664 -> #330; Dhaulpur (Rajasthan) #644 -> #335; Kota (Rajasthan) #660 -> #383; Bid (Maharashtra) #390 -> #128; Bundi (Rajasthan) #565 -> #306; Tonk (Rajasthan) #414 -> #162; Sehore (Madhya Pradesh) #677 -> #426
- down: Dharmapuri (Tamil Nadu) #90 -> #576; Namakkal (Tamil Nadu) #217 -> #688; Karur (Tamil Nadu) #188 -> #648; Champawat (Uttarakhand) #254 -> #671; Salem (Tamil Nadu) #199 -> #615; Vellore (Tamil Nadu) #34 -> #425; Tumakuru (Karnataka) #175 -> #549; Almora
 (Uttarakhand) #302 -> #673

Median absolute rank change: 74; 90th percentile: 194 (of 719).

### Regional mean percentile (elnino, 100 % = riskiest), v1 -> v2

| region | v1 | v2 | mean new-term contribution (pts) | all-district mean (pts) | drivers of the move |
|---|---|---|---|---|---|
| Marathwada (Beed spelled 'Bid') | 74% | 91% | 6.6 | 4.8 | mean rank-z: price 0.84, groundwater 0.66, poshan 0.35 (0.5 = average) |
| Vidarbha | 71% | 93% | 7.4 | 4.8 | mean rank-z: price 0.81, groundwater 0.83, poshan 0.48 (0.5 = average) |
| Bundelkhand | 42% | 50% | 4.1 | 4.8 | mean rank-z: price 0.14, groundwater 0.49, poshan 0.78 (0.5 = average) |
| Rayalaseema | 83% | 79% | 6.3 | 4.8 | mean rank-z: price 0.92, groundwater 0.64, poshan 0.08 (0.5 = average) |
| KBK Odisha | 84% | 81% | 5.2 | 4.8 | mean rank-z: price 0.60, groundwater 0.29, poshan 0.67 (0.5 = average) |
| South Rajasthan | 81% | 86% | 5.2 | 4.8 | mean rank-z: price 0.35, groundwater 0.49, poshan 0.86 (0.5 = average) |

### State-level shift (elnino score, mean v2 - v1, states with >= 5 scored districts)

| state | n | mean score change | median Poshan underweight % | mean Poshan rank-z | price coverage | groundwater coverage |
|---|---|---|---|---|---|---|
| Uttarakhand | 13 | -8.4 | 6 | 0.25 | 100% | 100% |
| Tamil Nadu | 36 | -6.6 | 4 | 0.17 | 100% | 100% |
| Jammu & Kashmir | 19 | -6.2 | 1 | 0.09 | 100% | 100% |
| Andhra Pradesh | 26 | -6.1 | 4 | 0.17 | 100% | 100% |
| Meghalaya | 11 | -5.0 | 4 | 0.17 | 100% | 100% |
| Tripura | 8 | +2.7 | 18 | 0.82 | 100% | 100% |
| Rajasthan | 33 | +4.6 | 14 | 0.62 | 100% | 100% |
| Telangana | 32 | +4.9 | 18 | 0.81 | 100% | 100% |
| Jharkhand | 24 | +5.1 | 16 | 0.73 | 100% | 100% |
| Maharashtra | 34 | +6.2 | 8 | 0.46 | 100% | 100% |

Reading the swings: the largest negative shift is Andhra Pradesh (most new AP districts - Annamayya, Sri Sathya Sai, Palnadu, Konaseema, Bapatla, Eluru, Kakinada - drop 100-300 ranks). The cause is the Poshan term, not a change in climate or crop exposure: AP districts report very low underweight on Poshan Tracker (median 4 % vs ~10 % nationally; NFHS-6 shows ~30 %), so their rank-z on this term is near the bottom and the capacity deficit falls; the split districts also have no price or groundwater series (name match only), so nothing offsets it. This is partly a state reporting-practice effect (Poshan is administrative and integer-rounded), i.e. a bias, not necessarily better nutrition. Not tuned away; if it matters for allocation, consider a within-state rank or an NFHS-calibrated adjustment for the Poshan term in a later version. As of this run, regions in the sanity check moved by <= 6 points of percentile (Vidarbha +6, Marathwada +3, Rayalaseema +2, Bundelkhand/KBK/South Rajasthan -1 to 0); none lost its prior ordering: Bundelkhand stays mid-table because its price term is low (rank-z 0.11) and its irrigated profile is unchanged.


---

## v3 - ensemble (analog + LightGBM expected yield shock)

Inputs: `artifacts/ml_ensemble.parquet` (04b: lgd x scenario predictions of the foodgrain yield deviation, `shock_analog_pct`, `shock_lgbm_pct`, `shock_ensemble_pct`, `spread_pct`) and `artifacts/_ml_loyo_preds.parquet` (leave-one-year-out predictions for the hindcast). `expected_yield_shock_pct` of every scenario is now the **ensemble** shock (weights analog 0.47 / LightGBM 0.53, inverse pooled out-of-sample MAE; TabFM not available) for 719/719 (neutral), 719/719 (elnino), 719/719 (elnino_strong) scored districts; the rest fall back to the analog formula. The analog value is kept as `expected_yield_shock_analog_pct`. Exposure percentiles are re-referenced to the new elnino shock distribution; component weights, S and C terms, the live-NDVI term and the in-sample hindcast formula are UNCHANGED; group shocks keep the analog group/foodgrain beta ratios (ratio 1 when |beta| < 2 pp, clipped +/-3) scaled to the new foodgrain shock.

### Expected yield shock (%), scored districts (v2 analog -> v3 ensemble)

| scenario | mean v2 | mean v3 | production-weighted national v2 | v3 | median v3 | share with loss > 5 % v2 -> v3 | mean analog-LightGBM spread (pp) |
|---|---|---|---|---|---|---|---|
| neutral | 0.00 | -0.16 | 0.00 | -0.28 | -0.60 | 0% -> 0% | 3.0 |
| elnino | -4.36 | -5.35 | -4.47 | -5.78 | -5.25 | 37% -> 52% | 4.6 |
| elnino_strong | -7.11 | -7.79 | -7.14 | -8.08 | -6.65 | 46% -> 58% | 6.1 |

Note: the neutral scenario is no longer exactly zero (LightGBM carries district-level structure such as the previous-year deviation and state effects; analog neutral stays 0 by construction).

### Bands and score distribution

- Thresholds (elnino tertiles): v2 low < 44.59, high >= 55.23  ->  v3 low < **44.2**, high >= **54.5**.
- Band counts (scored districts), v2 -> v3 (high/medium/low): neutral: 17/201/501 -> 28/206/485; elnino: 240/239/240 -> 240/239/240; elnino_strong: 366/174/179 -> 307/210/202.
- Spearman correlation of elnino scores v2 vs v3: **0.863** (n = 719).
- Band moves elnino, v2 -> v3 (rows v2): high: 189 high, 47 medium, 4 low; medium: 51 high, 140 medium, 48 low; low: 0 high, 52 medium, 188 low.

### Top 25 (elnino), v2 -> v3 - 9 of 25 unchanged

| v3 # | district | state | v3 score | v2 rank | v2 score | shock v3 % (analog / LightGBM) |
|---|---|---|---|---|---|---|
| 1 | Gumla | Jharkhand | 75.3 | 21 | 67.9 | -23.4 (-29.3 / -18.0) |
| 2 | Saraikela-kharsawan | Jharkhand | 75.2 | 14 | 68.9 | -17.6 (-17.5 / -17.6) |
| 3 | Kalaburagi | Karnataka | 75.1 | 16 | 68.5 | -8.9 (-11.9 / -6.2) |
| 4 | Nandurbar | Maharashtra | 74.3 | 1 | 74.5 | -11.9 (-13.3 / -10.5) |
| 5 | Yadgir | Karnataka | 73.8 | 51 | 64.6 | -11.8 (-16.0 / -8.1) |
| 6 | Bidar | Karnataka | 73.5 | 31 | 66.4 | -12.4 (-17.9 / -7.6) |
| 7 | Narayanpet | Telangana | 73.1 | 90 | 62.3 | -8.9 (-9.5 / -8.4) |
| 8 | Devbhumi Dwarka | Gujarat | 73.1 | 5 | 70.5 | -10.1 (-10.8 / -9.4) |
| 9 | Barmer | Rajasthan | 72.7 | 2 | 72.5 | -14.7 (-31.7 / 0.6) |
| 10 | Sahibganj | Jharkhand | 72.7 | 56 | 64.2 | -17.8 (-16.9 / -18.7) |
| 11 | Hingoli | Maharashtra | 71.9 | 43 | 64.8 | -10.5 (-7.6 / -13.1) |
| 12 | Ranchi | Jharkhand | 71.5 | 102 | 61.6 | -15.3 (-13.4 / -17.1) |
| 13 | Washim | Maharashtra | 71.0 | 109 | 61.0 | -8.2 (-2.9 / -12.9) |
| 14 | Jalna | Maharashtra | 71.0 | 53 | 64.5 | -14.9 (-16.3 / -13.6) |
| 15 | Giridih | Jharkhand | 70.7 | 15 | 68.5 | -13.2 (-10.1 / -16.1) |
| 16 | Buldana | Maharashtra | 70.6 | 47 | 64.7 | -11.6 (-11.5 / -11.7) |
| 17 | Chatra | Jharkhand | 69.8 | 106 | 61.1 | -12.9 (-9.1 / -16.2) |
| 18 | Godda | Jharkhand | 69.7 | 101 | 61.6 | -14.7 (-11.9 / -17.2) |
| 19 | Dumka | Jharkhand | 69.5 | 13 | 69.0 | -13.7 (-9.1 / -17.7) |
| 20 | Parbhani | Maharashtra | 69.5 | 121 | 60.6 | -15.1 (-16.0 / -14.2) |
| 21 | Madhubani | Bihar | 69.3 | 45 | 64.7 | -6.5 (-3.6 / -9.0) |
| 22 | Pakur | Jharkhand | 69.2 | 61 | 63.9 | -12.3 (-6.5 / -17.5) |
| 23 | Wardha | Maharashtra | 69.2 | 108 | 61.0 | -13.5 (-14.4 / -12.6) |
| 24 | Surguja | Chhattisgarh | 69.1 | 67 | 63.8 | -12.7 (-12.7 / -12.7) |
| 25 | Kendujhar | Odisha | 69.1 | 8 | 69.5 | -12.7 (-10.8 / -14.4) |

Dropped out of the v2 top 25: Balangir (Odisha, v2 #3 -> v3 #61), Kandhamal (Odisha, v2 #4 -> v3 #82), Narayanpur (Chhattisgarh, v2 #6 -> v3 #67), Gaurela-Pendra-Marwahi (Chhattisgarh, v2 #7 -> v3 #124), Mandla (Madhya Pradesh, v2 #9 -> v3 #39), Bilaspur (Chhattisgarh, v2 #10 -> v3 #143), Nuapada (Odisha, v2 #11 -> v3 #77), Sheohar (Bihar, v2 #12 -> v3 #65), Palamu (Jharkhand, v2 #17 -> v3 #62), Korba (Chhattisgarh, v2 #18 -> v3 #37), Kolar (Karnataka, v2 #19 -> v3 #106), Bhagalpur (Bihar, v2 #20 -> v3 #274), Chitrakoot (Uttar Pradesh, v2 #22 -> v3 #120), Kumuram Bheem Asifabad (Telangana, v2 #23 -> v3 #33), Saran (Bihar, v2 #24 -> v3 #27), Dindori (Madhya Pradesh, v2 #25 -> v3 #30).

Biggest rank movers (elnino, v2 -> v3):

- up: Aravalli (Gujarat) #628 -> #266; Harda (Madhya Pradesh) #639 -> #330; Kota (Rajasthan) #668 -> #383; Dhaulpur (Rajasthan) #619 -> #335; Bundi (Rajasthan) #572 -> #306; Nandyal (Andhra Pradesh) #458 -> #200; North Goa (Goa) #696 -> #468; Mahisagar (Gujarat) #506 -> #278
- down: Dharmapuri (Tamil Nadu) #104 -> #576; Champawat (Uttarakhand) #253 -> #671; Karur (Tamil Nadu) #234 -> #648; Namakkal (Tamil Nadu) #281 -> #688; Salem (Tamil Nadu) #214 -> #615; Tumakuru (Karnataka) #150 -> #549; Almora
 (Uttarakhand) #282 -> #673; Vellore (Tamil Nadu) #55 -> #425

Median absolute rank change: 64; 90th percentile: 174 (of 719).

### Regional mean percentile (elnino, 100 % = riskiest), v2 -> v3

| region | v2 | v3 | mean shock v2 analog % | mean shock v3 ensemble % |
|---|---|---|---|---|
| Marathwada (Beed spelled 'Bid') | 77% | 91% | -14.8 | -14.2 |
| Vidarbha | 78% | 93% | -5.8 | -9.6 |
| Bundelkhand | 41% | 50% | -5.8 | -6.4 |
| Rayalaseema | 85% | 79% | -8.7 | -7.1 |
| KBK Odisha | 84% | 81% | -14.8 | -11.1 |
| South Rajasthan | 81% | 86% | -8.7 | -8.2 |

State-level shift (elnino score, mean v3 - v2, states with >= 5 scored districts): largest falls Uttarakhand -8.4; Tamil Nadu -6.5; Jammu & Kashmir -5.5; Meghalaya -4.3; largest rises Maharashtra +5.3; Jharkhand +5.0; Telangana +4.0; Rajasthan +3.8.

### Hindcast: in-sample score vs out-of-sample shock models

Two different tests share these four years. **In-sample (04_risk)**: the risk *score* built from the *actual* rainfall anomaly of year Y with betas fitted on all years incl. Y -> rho = Spearman(score, actual deviation), **negative = good**. **Out-of-sample (04b leave-one-year-out)**: models that never saw year Y predict the foodgrain yield deviation -> rho = Spearman(predicted shock, actual deviation), **positive = good**; gap = mean actual deviation of the worst-predicted tercile minus the best-predicted tercile, **negative = good**. Not a forecasting backtest (training includes future years). Pooled over all 22 held-out years: LightGBM rho 0.314 / MAE 16.00 pp, analog rho 0.082 / MAE 17.86 pp, ensemble rho 0.289 / MAE 16.29 pp, predict-0 MAE 16.96 pp.

| year | ENSO | in-sample score rho v2 | v3 | in-sample gap v2 | v3 | OOS rho analog | OOS rho LightGBM | OOS rho ensemble | OOS gap analog | OOS gap LightGBM | OOS gap ensemble |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2009 | El Niño | -0.298 | -0.263 | -15.92 | -14.38 | 0.182 | 0.284 | 0.329 | -9.96 | -17.0 | -17.39 |
| 2014 | Neutral | -0.119 | -0.085 | -7.82 | -3.5 | 0.205 | 0.387 | 0.384 | -12.06 | -19.93 | -21.37 |
| 2015 | El Niño | -0.517 | -0.528 | -27.41 | -27.14 | 0.309 | 0.356 | 0.425 | -14.43 | -12.87 | -20.38 |
| 2023 | El Niño | -0.287 | -0.282 | -10.97 | -9.97 | 0.081 | 0.257 | 0.228 | -0.75 | -11.83 | -9.79 |

### Caveats (v3)

- LightGBM beats the analog out of sample (pooled rho 0.31 vs 0.08) but its skill comes largely from `prev_year_ydev` (persistence of the deviation), state effects and ONI; the scenario predictions hold the previous-year deviation at the actual 2024 value, so the three scenarios differ only through rainfall/heat/ONI features.
- LightGBM scenario predictions are not rank-identical to the analog (Spearman 0.60 elnino); the ensemble is the compromise, weights from pooled MAE, not tuned per district. Spread = max - min of members; large spread = low confidence.
- Out-of-sample rho is a ranking skill for the *foodgrain yield deviation*; it does not validate the 0-100 risk score, which also contains sensitivity and capacity terms.
- TimesFM rainfall/Poshan forecasts are display-only and do not enter the score (no district-level skill, hindcast rho ~0).


---

## v4 — seasons (every year, every season: rabi + kharif, five scenarios each)

Outlook as of 2026-11-30: seasons **rabi_2026_27** (sowing now) and **kharif_2027**; ENSO phase probabilities (IRI plume via `08_enso_status.py`): rabi_2026_27 El Nino 1.00 / neutral 0.00 / La Nina 0.00; kharif_2027 0.60 / 0.34 / 0.06.

### What changed

- **Scenario keys** `<season>:<phase>` for phase in lanina, neutral, elnino, elnino_strong, current (10 keys). The old keys `neutral | elnino | elnino_strong` are aliases of `kharif_2027:*` (same objects in `risk_district.json` / `districts.json`).
- **Phases are pure.** v3's `elnino` weighted the analog member by p(El Nino) = 0.60 (while LightGBM was already pure El Nino); the analog is now computed for the pure phase in 04b (El Nino weight 1) and the probability weighting lives only in `current`. Consequence (measured at the v3 -> v4 switch): kharif `elnino` analog shocks are larger (mean -4.48 % vs -2.75 %) and so is the ensemble (-5.52 % vs -4.70 %); `neutral` and `elnino_strong` are numerically unchanged (LightGBM members are bit-identical). Hindcast formula unchanged (its exposure percentiles are re-referenced to the new elnino distribution, so rho moved by <= 0.011).
- **`current`** = probability-weighted mix of the lanina / neutral / elnino phase **shocks** (`p_by_season`), then scored (not a mix of scores). Rabi `current` equals rabi `elnino` while p(El Nino) = 1.00 (the very-strong event is only represented in `elnino_strong`, a stress test of the 2002/2009/2015 analogs).
- **Kharif La Nina = flood scenario** (Addendum F): shock = beta of La Nina years (foodgrain deviation, La Nina-year minus neutral-year mean, clipped, imputed) only where the district's La Nina-year main-season rain anomaly is > +15 % **and** beta < 0; otherwise benign (0). Ensemble gated the same way (04b). Flood-flagged districts: **74**. The hazard term is the share of La Nina years with > +15 % rain (`rain_excess_risk`, flood-flagged districts only, 0 elsewhere), referenced to the El Nino deficit-probability distribution so the two hazards are on one scale.
- **Rabi** (rabi_2026_27; crop year Y = rabi sown Oct Y, harvested Mar Y+1): shock from `ml_ensemble_rabi.parquet` (04b --season rabi; analog phase-beta + LightGBM, weights analog 0.47 / LightGBM 0.53). Exposure = 0.5 x expected rabi yield loss (percentile vs the rabi El Nino distribution; zero loss -> 0) + 0.3 x terminal-heat hazard (share of the phase's winters with Feb-Mar tmax anomaly >= +0.5 C; percentile vs rabi El Nino) + 0.2 x weak previous kharif (rank of -(2024 kharif deviation), the latest observed; the unobserved 2026 kharif is not available) [+ live NDVI, price term as kharif]. OND rainfall anomaly is a LightGBM feature (residual soil moisture) but not a separate exposure term: OND % anomalies are unstable where normals are tiny (e.g. Nandurbar: most years below -80 %). Groundwater stress sits in the shared sensitivity component. S and C are shared with kharif.
- **Eligibility**: rabi score only where rabi foodgrain area >= 2,000 ha in >= 3 of the years 2018-2024, median >= 2,000 ha and >= 5 % of foodgrain area: **547 of 719** scored districts; negligible_rabi_foodgrain: 158, rabi_season_label_gap: 14 are `no_data` for rabi (`rabi_season_label_gap` = Odisha, Kerala, Dadra-Nagar Haveli: the APY/UPAG season labels carry no Rabi rows in most years).
- **Bands**: the same thresholds for every season and scenario = tertiles of `kharif_2027:elnino` (low < 44.2, high >= 54.5); exposure percentiles use each season's own El Nino distribution as reference, so rabi El Nino exposure is spread like kharif El Nino exposure and the seasons are comparable as *relative* vulnerability, not as absolute tonnes lost (rabi shocks are milder: mean rabi El Nino ensemble shock -1.30 % vs kharif -5.35 %).
- **Rabi LightGBM shocks are relative to the district's own neutral-winter prediction** (04b): the raw prediction is a deviation from a lagged trailing trend (mean +5 pp; `prev_rabi_dev` is the strongest feature), so the level is not a shock; neutral = 0 by construction.

### Band counts by scenario (scored districts; thresholds fixed from kharif elnino)

| scenario | high | medium | low | no_data | mean score | mean shock % |
|---|---|---|---|---|---|---|
| kharif_2027:lanina | 6 | 145 | 602 | 0 | 37.0 | -0.08 |
| kharif_2027:neutral | 29 | 212 | 512 | 0 | 40.9 | -0.16 |
| kharif_2027:elnino | 244 | 245 | 264 | 0 | 49.3 | -5.25 |
| kharif_2027:elnino_strong | 312 | 217 | 224 | 0 | 51.5 | -7.64 |
| kharif_2027:current | 144 | 241 | 368 | 0 | 45.6 | -3.23 |
| rabi_2026_27:lanina | 89 | 245 | 401 | 18 | 43.9 | 1.00 |
| rabi_2026_27:neutral | 49 | 257 | 429 | 18 | 42.1 | 0.00 |
| rabi_2026_27:elnino | 210 | 259 | 266 | 18 | 47.5 | -1.01 |
| rabi_2026_27:elnino_strong | 405 | 198 | 132 | 18 | 54.7 | -3.00 |
| rabi_2026_27:current | 210 | 259 | 266 | 18 | 47.5 | -1.01 |

### Kharif: v3 -> v4 (old keys neutral / elnino / elnino_strong)

- Thresholds (elnino tertiles): v3 low < 45.28, high >= 55.23 -> v4 low < **44.2**, high >= **54.5**.
- Band counts (high/medium/low), v3 -> v4: neutral: 34/182/503 -> 28/206/485; elnino: 240/239/240 -> 240/239/240; elnino_strong: 359/166/194 -> 307/210/202.
- Spearman of elnino scores v3 vs v4: **0.887**; top-25 overlap 9 of 25; median |rank change| 59 of 719. (The v2 -> v3 comparison earlier in this report is computed against the frozen v2 baseline and now includes this v4 change.)

### Kharif La Nina (flood scenario): 6 high, 141 medium, 572 low

Only flood-flagged districts carry a shock; the rest score on shared S and C. Top 10:

| # | district | state | score | shock % | La Nina flood-year share | flagged |
|---|---|---|---|---|---|---|
| 1 | Yadgir | Karnataka | 72.1 | -9.3 | 0.71 | True |
| 2 | Kalaburagi | Karnataka | 68.1 | -2.2 | 0.86 | True |
| 3 | Perambalur | Tamil Nadu | 59.3 | -6.7 | 0.71 | True |
| 4 | Narayanpet | Telangana | 58.9 | 0.0 | 0.71 | True |
| 5 | Warangal Rural | Telangana | 57.5 | -7.3 | 0.71 | True |
| 6 | Gadag | Karnataka | 54.8 | 0.0 | 1.00 | True |
| 7 | Sri Sathya sai | Andhra Pradesh | 53.5 | 0.0 | 0.86 | True |
| 8 | Nandurbar | Maharashtra | 52.9 | 0.0 | 0.29 | False |
| 9 | Washim | Maharashtra | 52.5 | 0.0 | 0.29 | False |
| 10 | Jogulamba Gadwal | Telangana | 52.4 | 0.0 | 0.71 | True |

### Rabi El Nino (rabi_2026_27:elnino): top 15 of 547 rabi-scored districts

| # | district | state | score | kharif elnino score | rabi shock % (analog / LightGBM) | heat-winter share | irrigated share | rabi share of foodgrain prod | top drivers |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Kalaburagi | Karnataka | 80.5 | 75.1 | -13.2 (-20.0 / -7.3) | 0.57 | 0.17 | 0.16 | Expected rabi foodgrain yield loss 13.2% (ensemble of analog −20.0% and LightGBM −7.3%, spread 12.7 pp); 57% of comparable winters had terminal heat (Feb-Mar max temperature >= +0.5 C above normal); Last observed kharif (2024) foodgrain yield was -54% vs trend (income and seed carry-over into rabi) |
| 2 | Purbi Singhbhum | Jharkhand | 76.1 | 68.6 | -5.0 (-9.8 / -0.7) | 0.43 | 0.02 | 0.06 | Expected rabi foodgrain yield loss 5.0% (ensemble of analog −9.8% and LightGBM −0.7%, spread 9.1 pp); 43% of comparable winters had terminal heat (Feb-Mar max temperature >= +0.5 C above normal); 98% of cropped area is rainfed |
| 3 | Narayanpet | Telangana | 75.0 | 73.1 | -9.2 (-16.4 / -2.9) | 0.57 | 0.54 | 0.37 | Expected rabi foodgrain yield loss 9.2% (ensemble of analog −16.4% and LightGBM −2.9%, spread 13.5 pp); 57% of comparable winters had terminal heat (Feb-Mar max temperature >= +0.5 C above normal); Last observed kharif (2024) foodgrain yield was -15% vs trend (income and seed carry-over into rabi) |
| 4 | Giridih | Jharkhand | 74.0 | 70.7 | -8.3 (-17.7 / 0.0) | 0.43 | 0.28 | 0.31 | Expected rabi foodgrain yield loss 8.3% (ensemble of analog −17.7% and LightGBM 0.0%, spread 17.7 pp); 43% of comparable winters had terminal heat (Feb-Mar max temperature >= +0.5 C above normal); Last observed kharif (2024) foodgrain yield was -25% vs trend (income and seed carry-over into rabi) |
| 5 | Yadgir | Karnataka | 73.8 | 73.8 | -7.7 (-9.2 / -6.3) | 0.57 | 0.48 | 0.04 | Expected rabi foodgrain yield loss 7.7% (ensemble of analog −9.2% and LightGBM −6.3%, spread 3.0 pp); 57% of comparable winters had terminal heat (Feb-Mar max temperature >= +0.5 C above normal); 45% of children under 5 are stunted (NFHS-6) |
| 6 | Gumla | Jharkhand | 73.4 | 75.3 | -7.6 (-15.0 / -1.2) | 0.29 | 0.08 | 0.08 | Expected rabi foodgrain yield loss 7.6% (ensemble of analog −15.0% and LightGBM −1.2%, spread 13.8 pp); 92% of cropped area is rainfed; Last observed kharif (2024) foodgrain yield was -25% vs trend (income and seed carry-over into rabi) |
| 7 | Jalna | Maharashtra | 73.1 | 71.0 | -10.3 (-21.4 / -0.6) | 0.43 | 0.34 | 0.61 | Expected rabi foodgrain yield loss 10.3% (ensemble of analog −21.4% and LightGBM −0.6%, spread 20.8 pp); 43% of comparable winters had terminal heat (Feb-Mar max temperature >= +0.5 C above normal); Last observed kharif (2024) foodgrain yield was -33% vs trend (income and seed carry-over into rabi) |
| 8 | Bidar | Karnataka | 72.6 | 73.5 | -8.6 (-11.4 / -6.1) | 0.57 | 0.11 | 0.43 | Expected rabi foodgrain yield loss 8.6% (ensemble of analog −11.4% and LightGBM −6.1%, spread 5.2 pp); 57% of comparable winters had terminal heat (Feb-Mar max temperature >= +0.5 C above normal); 89% of cropped area is rainfed |
| 9 | Pashchimi Singhbhum | Jharkhand | 72.6 | 66.8 | -7.5 (-15.6 / -0.3) | 0.29 | 0.01 | 0.09 | Expected rabi foodgrain yield loss 7.5% (ensemble of analog −15.6% and LightGBM −0.3%, spread 15.4 pp); 99% of cropped area is rainfed; 51% of children under 5 are stunted (NFHS-6) |
| 10 | Jamtara | Jharkhand | 72.4 | 67.7 | -8.8 (-18.2 / -0.5) | 0.43 | 0.11 | 0.25 | Expected rabi foodgrain yield loss 8.8% (ensemble of analog −18.2% and LightGBM −0.5%, spread 17.7 pp); 43% of comparable winters had terminal heat (Feb-Mar max temperature >= +0.5 C above normal); 89% of cropped area is rainfed |
| 11 | Koppal | Karnataka | 71.9 | 67.8 | -8.3 (-12.0 / -5.0) | 0.57 | 0.40 | 0.17 | Expected rabi foodgrain yield loss 8.3% (ensemble of analog −12.0% and LightGBM −5.0%, spread 7.1 pp); 57% of comparable winters had terminal heat (Feb-Mar max temperature >= +0.5 C above normal); Last observed kharif (2024) foodgrain yield was -21% vs trend (income and seed carry-over into rabi) |
| 12 | Gadag | Karnataka | 71.3 | 63.9 | -15.3 (-27.6 / -4.5) | 0.43 | 0.24 | 0.29 | Expected rabi foodgrain yield loss 15.3% (ensemble of analog −27.6% and LightGBM −4.5%, spread 23.1 pp); 43% of comparable winters had terminal heat (Feb-Mar max temperature >= +0.5 C above normal); 76% of cropped area is rainfed |
| 13 | Khunti | Jharkhand | 71.1 | 68.6 | -16.3 (-34.3 / -0.5) | 0.29 | 0.10 | 0.25 | Expected rabi foodgrain yield loss 16.3% (ensemble of analog −34.3% and LightGBM −0.5%, spread 33.8 pp); 90% of cropped area is rainfed; 36% of children under 5 are stunted (NFHS-6) |
| 14 | Ranchi | Jharkhand | 70.8 | 71.5 | -11.3 (-37.9 / 0.4) | 0.29 | 0.14 | 0.21 | Expected rabi foodgrain yield loss 11.3% (ensemble of analog −37.9% and LightGBM +0.4%, spread 38.3 pp); 86% of cropped area is rainfed; Last observed kharif (2024) foodgrain yield was -34% vs trend (income and seed carry-over into rabi) |
| 15 | Raichur | Karnataka | 70.4 | 62.0 | -7.9 (-11.5 / -4.7) | 0.57 | 0.50 | 0.18 | Expected rabi foodgrain yield loss 7.9% (ensemble of analog −11.5% and LightGBM −4.7%, spread 6.8 pp); 57% of comparable winters had terminal heat (Feb-Mar max temperature >= +0.5 C above normal); 46% of children under 5 are stunted (NFHS-6) |

Rabi El Nino band counts: high 150, medium 200, low 197. States (>= 8 rabi-scored districts), mean scores and components:

| state | n | high (rabi) | mean rabi score | mean kharif score | mean exposure rabi / kharif | mean S | mean C | mean rabi shock % | mean analog shock % |
|---|---|---|---|---|---|---|---|---|---|
| Jharkhand | 24 | 21 | 64.9 | 68.4 | 0.63 / 0.71 | 0.63 | 0.71 | -5.08 | -11.31 |
| Karnataka | 24 | 17 | 60.0 | 58.2 | 0.70 / 0.66 | 0.50 | 0.55 | -5.87 | -6.73 |
| Telangana | 32 | 22 | 59.0 | 56.9 | 0.71 / 0.67 | 0.45 | 0.54 | -8.46 | -15.97 |
| Maharashtra | 33 | 18 | 53.4 | 62.6 | 0.52 / 0.72 | 0.56 | 0.53 | -1.97 | -5.08 |
| Andhra Pradesh | 26 | 12 | 52.4 | 46.6 | 0.65 / 0.52 | 0.51 | 0.32 | -6.13 | -7.41 |
| Madhya Pradesh | 52 | 20 | 50.9 | 53.7 | 0.52 / 0.58 | 0.39 | 0.64 | -5.28 | -11.93 |
| Tamil Nadu | 31 | 8 | 50.3 | 37.0 | 0.58 / 0.29 | 0.54 | 0.31 | -2.27 | -1.92 |
| Jammu & Kashmir | 10 | 3 | 49.4 | 38.9 | 0.49 / 0.26 | 0.63 | 0.34 | -4.27 | -10.80 |
| Bihar | 38 | 6 | 49.2 | 61.2 | 0.36 / 0.62 | 0.50 | 0.73 | 2.88 | 2.88 |
| Gujarat | 33 | 9 | 48.9 | 51.7 | 0.48 / 0.54 | 0.40 | 0.60 | -1.80 | -4.45 |
| West Bengal | 15 | 3 | 48.7 | 43.6 | 0.47 / 0.36 | 0.50 | 0.50 | -0.28 | -2.73 |
| Assam | 19 | 2 | 47.3 | 50.1 | 0.27 / 0.33 | 0.62 | 0.66 | 4.91 | 5.33 |
| Uttar Pradesh | 75 | 5 | 44.7 | 49.4 | 0.40 / 0.50 | 0.41 | 0.58 | -0.99 | -2.33 |
| Chhattisgarh | 11 | 2 | 44.6 | 50.8 | 0.35 / 0.49 | 0.54 | 0.50 | -0.49 | -3.79 |
| Rajasthan | 32 | 1 | 40.1 | 53.9 | 0.32 / 0.62 | 0.40 | 0.55 | 2.53 | 3.02 |
| Uttarakhand | 13 | 0 | 34.8 | 34.4 | 0.31 / 0.30 | 0.51 | 0.21 | 5.39 | 6.02 |
| Manipur | 9 | 0 | 34.2 | 43.2 | 0.18 / 0.38 | 0.62 | 0.30 | 3.36 | 3.50 |
| Himachal Pradesh | 10 | 0 | 33.2 | 35.6 | 0.25 / 0.30 | 0.57 | 0.20 | 6.54 | 7.74 |
| Haryana | 22 | 0 | 28.2 | 36.0 | 0.27 / 0.44 | 0.27 | 0.33 | 2.44 | 2.50 |
| Punjab | 23 | 0 | 25.6 | 30.9 | 0.25 / 0.37 | 0.23 | 0.30 | 1.73 | 1.40 |

Evidence on terminal heat (within-district OLS: change in rabi yield deviation, pp, per +1 C of Feb-Mar tmax anomaly; 2003-2024; states with >= 8 districts):

| state | districts | district-years | pp per +1 C |
|---|---|---|---|
| Karnataka | 30 | 587 | -18.5 |
| Tripura | 8 | 78 | -16.1 |
| Andhra Pradesh | 13 | 286 | -11.5 |
| Assam | 27 | 543 | -10.0 |
| Himachal Pradesh | 12 | 247 | -4.9 |
| West Bengal | 21 | 399 | -4.0 |
| Maharashtra | 34 | 721 | -4.0 |
| Uttarakhand | 13 | 283 | -3.8 |
| Bihar | 38 | 829 | -3.4 |
| Manipur | 9 | 72 | -2.7 |
| Telangana | 32 | 263 | -2.5 |
| Madhya Pradesh | 51 | 1012 | -2.4 |
| Gujarat | 33 | 556 | -1.1 |
| Rajasthan | 33 | 715 | -0.7 |
| Arunachal Pradesh | 8 | 61 | -0.5 |
| Jammu & Kashmir | 11 | 173 | -0.4 |
| Punjab | 22 | 426 | -0.3 |
| Haryana | 22 | 445 | -0.0 |
| Jharkhand | 24 | 359 | +0.4 |
| Uttar Pradesh | 75 | 1577 | +0.9 |
| Nagaland | 11 | 169 | +1.0 |
| Chhattisgarh | 25 | 377 | +4.4 |
| Tamil Nadu | 29 | 194 | +6.0 |

**Honest reading on the wheat belt.** The expectation that heat-sensitive irrigated wheat districts (Punjab / Haryana / UP / MP) would rise sharply in the rabi ranking is **not** borne out by the data: in the district panel the Feb-Mar tmax anomaly explains rabi yield deviations mainly in Karnataka, Andhra Pradesh, Assam, Maharashtra, Bihar and West Bengal (slopes above), and is flat in Punjab / Haryana / Uttar Pradesh / Rajasthan (irrigated, administratively smooth yields; March-2022 heat is not visible in district APY numbers), and El Nino winters were not systematically hotter or lower-yielding there (analog shocks near zero or positive). Those states also have low sensitivity and capacity-deficit components (high self-sufficiency, low malnutrition), so their scores stay low: mean rabi / kharif scores Haryana 28 / 36 (0 high of 22); Madhya Pradesh 51 / 54 (20 high of 52); Punjab 26 / 31 (0 high of 23); Rajasthan 40 / 54 (1 high of 32); Uttar Pradesh 45 / 49 (5 high of 75). The rabi high-risk set is led by Jharkhand, Karnataka, Telangana, Andhra Pradesh and tribal / peninsular Madhya Pradesh and Maharashtra, where heat sensitivity, rainfed share and malnutrition coincide. Rabi exposure of Punjab and Haryana is modestly higher than their kharif exposure (they gain a heat-hazard and a weak-carryover share), but not enough to move them out of the low band. Not tuned: reporting this as the data say.

### Rabi hindcast (leave-one-year-out ensemble shock -> score; crop year Y = rabi Y-(Y+1))

Method: for crop year Y the predicted shock is the leave-one-year-out ensemble prediction (04b rabi; the model never saw Y) minus the pooled mean of the LOYO LightGBM predictions (level de-bias), the heat hazard is the *observed* Feb-Mar tmax >= +0.5 C indicator of Y+1, the carry-over term is the same-year kharif deviation, S and C are today's values. rho = Spearman(score, actual rabi deviation), **negative = good**; `rho heat only` = Spearman(Feb-Mar tmax anomaly, actual deviation) as a naive baseline; OOS columns are Spearman(predicted shock, actual), positive = good. 2021-22 is the crop year of the March-2022 heatwave (the brief's '2022-23 (heat March 2022)' refers to the harvest year; both 2021-22 and 2022-23 are shown). Not a forecasting backtest.

| crop year | ENSO | n | mean all-India Feb-Mar tmax anom C | rho (score) | rho (exposure only) | rho heat only | top-bottom tercile gap pp | OOS rho analog | OOS rho LightGBM | OOS rho ensemble |
|---|---|---|---|---|---|---|---|---|---|---|
| 2009-10 | El Niño | 361 | 1.49 | -0.081 | -0.117 | -0.03 | -3.19 | 0.039 | 0.133 | 0.122 |
| 2015-16 | El Niño | 441 | 1.14 | -0.267 | -0.266 | -0.336 | -12.04 | -0.143 | 0.379 | 0.215 |
| 2021-22 | La Niña | 487 | 0.3 | -0.145 | -0.276 | -0.238 | -8.97 | 0.106 | 0.368 | 0.346 |
| 2022-23 | La Niña | 514 | 0.23 | -0.105 | -0.158 | -0.157 | -4.7 | -0.049 | 0.261 | 0.174 |

The score has the right sign in 4 of 4 winters (rho -0.27 to -0.08) but is weaker than kharif (-0.53 to -0.09); in 2009-10 (97% of districts), 2015-16 (96% of districts) nearly every district was a 'heat winter' (Feb-Mar tmax anomaly >= +0.5 C), so the heat term does not discriminate there; the discrimination comes from the LightGBM shock and S / C.

### Caveats (v4)

- Rabi skill is modest: pooled leave-one-year-out LightGBM rho 0.32 / MAE 17.4 pp vs predict-0 MAE 18.6 pp; the analog (ENSO phase beta) has **no** out-of-sample skill (rho -0.01, MAE 19.7 pp, worse than predict-0) but carries 0.47 of the ensemble weight (inverse-MAE, as kharif) - it is the interpretable ENSO signal, and its disagreement with LightGBM is the `spread` confidence flag.
- Rabi yields use the APY/UPAG `season` label; Bihar, Odisha, West Bengal, Assam and Jharkhand shift area between seasons across years (Odisha has no Rabi rows in most years -> `no_data`); their rabi deviations include label-switch jumps. UPAG 2023+ covers major crops only.
- Scenario rows use phase-year means of the climate features; the 2026-27 event (ONI NDJ about +2.5 expected) is outside any observed winter, so `elnino_strong` is an analog stress test, not a forecast of the realised event. `prev_kharif_dev` / `prev_rabi_dev` in the scenario rows are the 2024 values.
- Season probabilities beyond the IRI plume horizon are not available: kharif 2027 uses the MJJ-2027 plume (La Nina / neutral split from the previous release ratio); OND-main (Tamil Nadu etc.) districts use the rabi-season probabilities for their kharif `current` mix.
- The kharif ML target remains the all-season foodgrain deviation (kharif-dominated) - Addendum F's 'kharif-season foodgrain yield deviation' split is available (`kharif_fg_*` columns) but the kharif hindcast and models were deliberately left unchanged.
- La Nina rabi shocks are *gains* on average (mean ensemble +0.97 pp; analog -0.75); only losses raise exposure, so rabi La Nina scores reflect the heat-hazard / carry-over terms and S / C, not a crop loss.


---

## v5 — imputation (`pipeline/03c_impute.py`, SCHEMA Addendum G)

### What changed

- **Overlay, never overwrite.** Every layer is filled from `artifacts/imputed_district.parquet` only where it is null (60 columns touched; method tags and per-district map in `imputed_district.json`; details and validation in `reports/03c_impute_report.md`). Sources: neighbours (touching polygons, border-weighted median, same state first), state / national median as last resort, state NFHS-5 -> NFHS-6 ratio, parent district for post-2011 splits, Earth Engine (WorldPop population, CHIRPS island climate, MODIS-NDVI rabi share).
- **Existing districts are not re-ranked by imputed ones.** Percentile ranks use the *observed* population of each term (`elig_ref`: 719 districts, imputed entries of a term excluded from its reference) and the band thresholds are still the tertiles of the observed kharif elnino scores (low < **44.2**, high >= **54.5**; v4: low < 44.9, high >= 55.4 - the shift is the effect of newly filled price / groundwater / NFHS terms on the 719 observed districts).
- **Newly scored, regular model (10 districts):** split children / new districts whose crop structure is the parent's (area share), and island districts with CHIRPS climate. Their shock is the analog formula (no 04b model row) with state-median beta where needed.
- **Consumption side (24 districts: Delhi x11, Mumbai x2, Kolkata, Chennai, Hyderabad, Chandigarh, Srinagar, The Nilgiris, Mahe, Yanam, Lakshadweep, South Andaman, Nicobars):** exposure = mean exposure of the donor districts (same state if >= 3 scored, else the touching districts found by breadth-first search, topped up with the 5 nearest by centroid for islands), expected shock = donors' mean shock, sensitivity = low self-sufficiency of the donor pool x 0.5 + PDS dependency x 0.5 (no crop-structure terms), capacity as usual (NFHS, Poshan, climate vulnerability, PDS). Actions that need local production (grain pre-position, seed bank, NREGA, fodder, PMFBY) are null; child / women-anaemia targets are computed. `risk.*.imputed = true`, `imputed_from = urban_consumption_side`.
- **Rabi without a 04b model row (164 districts: negligible-rabi and season-label-gap, rabi share of foodgrain area >= 0.5%):** the rabi shock of every phase is the border-weighted median of the touching districts' model shocks (`expected_shock_source = neighbours`, `imputed_from = neighbours_exposure`); the heat-hazard term uses the district's own Feb-Mar temperature. Season-label-gap districts (Odisha, Kerala, DNH) also get their rabi foodgrain area / production from the NDVI estimate (`ee_rabi_ndvi`; map R2 is only ~0.24, see 03c report) instead of the under-reported APY rows. The 18 districts below the 0.5% rabi-share floor stay `no_data` for rabi (`negligible_rabi_foodgrain`).
- **Flags.** `risk.<key>.imputed = true` (+ `imputed_from`, `imputed_share`) when the exposure is imputed (consumption side / neighbour rabi shock / imputed climate / parent crop structure) or imputed inputs carry >= 25% of the score weight (`imputed_inputs`); `data_quality.imputed` {dotted path: source} and `imputed_count` list every imputed entry incl. `risk.<key>`.

### no_data and band counts, before -> after

| scenario | before (high/medium/low/no_data) | after |
|---|---|---|
| kharif_2027:neutral | 25/182/512/34 | 29/212/512/0 |
| kharif_2027:elnino | 240/239/240/34 | 244/245/264/0 |
| kharif_2027:current | 126/253/340/34 | 144/241/368/0 |
| rabi_2026_27:neutral | 20/194/333/206 | 49/257/429/18 |
| rabi_2026_27:elnino | 135/196/216/206 | 210/259/266/18 |
| rabi_2026_27:current | 135/196/216/206 | 210/259/266/18 |

Kharif elnino `no_data`: 34 -> 0; rabi elnino `no_data`: 206 -> 18 (negligible_rabi_foodgrain: 18).

### Stability of the districts that were already scored (elnino)

- **kharif**: n = 719, Spearman before vs after = **0.906**, mean |score change| 3.81 pts (max 16.3), 171 band moves (24 %), top-25 overlap 8 of 25. Band matrix (rows before, columns after; high/medium/low): high: 195/45/0; medium: 44/154/41; low: 1/40/199.
- **rabi**: n = 547, Spearman before vs after = **0.948**, mean |score change| 2.55 pts (max 14.9), 82 band moves (15 %), top-25 overlap 20 of 25. Band matrix (rows before, columns after; high/medium/low): high: 120/14/1; medium: 29/158/9; low: 1/28/187.

Largest kharif elnino score changes among observed districts (cause = terms that were missing and are now estimated, mostly price / groundwater / NFHS): Baloda Bazar (Chhattisgarh) 63.7 -> 47.4; Almora
 (Uttarakhand) 50.2 -> 34.0; Nandyal (Andhra Pradesh) 44.1 -> 56.6; Bilaspur (Chhattisgarh) 72.8 -> 60.4; Sri Sathya sai (Andhra Pradesh) 48.3 -> 60.5; Gaurela-Pendra-Marwahi (Chhattisgarh) 74.0 -> 61.9; Narayanpet (Telangana) 61.2 -> 73.1; Dharmapuri (Tamil Nadu) 51.8 -> 39.9.

### Consumption-side districts (kharif elnino): score vs the donors they inherit exposure from

| district | state | score | band | exposure | sensitivity | capacity | donors (n) | donor mean score | donor mean exposure |
|---|---|---|---|---|---|---|---|---|---|
| Srinagar | Jammu & Kashmir | 27.0 | low | 0.23 | 0.36 | 0.24 | 19 | 37.2 | 0.23 |
| Chandigarh | Chandigarh | 19.8 | low | 0.31 | 0.09 | 0.14 | 8 | 29.0 | 0.31 |
| Central | Delhi | 36.5 | low | 0.43 | 0.30 | 0.33 | 12 | 40.8 | 0.43 |
| East | Delhi | 36.7 | low | 0.43 | 0.33 | 0.30 | 9 | 43.1 | 0.43 |
| New Delhi | Delhi | 37.6 | low | 0.44 | 0.30 | 0.35 | 8 | 41.3 | 0.44 |
| North | Delhi | 41.0 | low | 0.46 | 0.33 | 0.43 | 3 | 40.1 | 0.46 |
| North East | Delhi | 52.8 | medium | 0.44 | 0.73 | 0.44 | 5 | 44.4 | 0.44 |
| North West | Delhi | 32.8 | low | 0.43 | 0.14 | 0.36 | 11 | 37.3 | 0.43 |
| South | Delhi | 38.8 | low | 0.43 | 0.35 | 0.36 | 7 | 40.4 | 0.43 |
| South West | Delhi | 29.9 | low | 0.43 | 0.09 | 0.31 | 9 | 37.0 | 0.43 |
| West | Delhi | 37.6 | low | 0.45 | 0.22 | 0.44 | 8 | 37.6 | 0.45 |
| Kolkata | West Bengal | 32.1 | low | 0.35 | 0.31 | 0.28 | 22 | 43.9 | 0.35 |
| Mumbai | Maharashtra | 68.8 | high | 0.72 | 0.84 | 0.45 | 34 | 62.5 | 0.72 |
| Mumbai Suburban | Maharashtra | 54.9 | high | 0.72 | 0.39 | 0.43 | 34 | 62.5 | 0.72 |
| Hyderabad | Telangana | 41.6 | low | 0.67 | 0.10 | 0.34 | 32 | 56.9 | 0.67 |
| Lakshadweep | Lakshadweep | 60.9 | high | 0.45 | 0.99 | 0.44 | 5 | 48.7 | 0.45 |
| Chennai | Tamil Nadu | 27.4 | low | 0.29 | 0.33 | 0.18 | 36 | 37.8 | 0.29 |
| The Nilgiris | Tamil Nadu | 35.4 | low | 0.29 | 0.50 | 0.30 | 36 | 37.8 | 0.29 |
| Mahe | Puducherry | 38.1 | low | 0.41 | 0.52 | 0.15 | 8 | 47.4 | 0.41 |
| Yanam | Puducherry | 46.2 | medium | 0.40 | 0.55 | 0.45 | 8 | 42.8 | 0.40 |
| South Andaman | Andaman & Nicobar | 27.1 | low | 0.33 | 0.29 | 0.14 | 5 | 41.7 | 0.33 |
| Nicobars | Andaman & Nicobar | 26.5 | low | 0.25 | 0.23 | 0.34 | 5 | 37.1 | 0.25 |
| South East | Delhi | 38.4 | low | 0.42 | 0.32 | 0.39 | 8 | 42.1 | 0.42 |
| Shahdara | Delhi | 42.7 | low | 0.44 | 0.48 | 0.34 | 5 | 44.4 | 0.44 |

### Flags

- kharif elnino: 753 scored; flagged `imputed`: 57 (urban_consumption_side: 24, imputed_inputs: 23, parent_split_area_share: 9, ee_chirps: 1); the other 696 are scored on observed inputs (some single terms may still be estimated and carry the `(estimated)` tag in their driver label).
- rabi elnino: 735 scored; flagged `imputed`: 206 (neighbours_exposure: 154, urban_consumption_side: 24, imputed_inputs: 18, parent_split_area_share: 9, ee_chirps: 1); the other 529 are scored on observed inputs (some single terms may still be estimated and carry the `(estimated)` tag in their driver label).

### Caveats (v5)

- Imputed values are *typical for the area*, not local measurements: the leave-one-out table in the 03c report shows the neighbour method beats a state median clearly for nutrition, rainfed / small-holding shares and groundwater depth, and not at all for NFHS-5 wasting, the price indices, groundwater decline and PDS tonnes per person (spatially noisy). About 600 entries (mostly price / groundwater) fall back to the national median because whole states (NE hills, Himachal, Uttarakhand) have no data.
- Consumption-side scores are a *supply-chain exposure proxy*, not a crop-yield risk; Mumbai scores high because Maharashtra's donors are high, Delhi low-to-medium because Haryana / UP / Rajasthan districts are. Lakshadweep (donors = 5 nearest Kerala-coast districts, no touching land) and the Andamans are the least certain.
- Rabi band of the 154 neighbour-shock districts inherits the neighbours' *model* shock; for districts with almost no rabi cropping (Arunachal, Mizoram, Nagaland, Chhattisgarh Bastar) it is a notional exposure of a minor activity - read together with `season_context.rabi.share_of_foodgrain_prod`. The NDVI rabi-share map has R2 ~ 0.24, so imputed rabi production for the 14 season-label-gap districts is indicative.
- WorldPop population (calibrated to the census-based level by the state median ratio) fills the 22 post-2011 districts; split PARENTS still carry pre-split census populations and crop totals (unchanged known caveat), so a parent / child pair double counts a little in national totals.
- `districts.json` grew from 14.9 to ~16.9 MB (the 06_export size guard `MAX_MB` is raised from 15 to 17): 188 more districts have a rabi risk block.

---

## v6 — season outlook (`season_outlook`, SCHEMA Addendum I)

- `season_outlook[season][phase]` for 753 / 753 districts (every district with a climate record, observed or imputed), 5 phases x 2 seasons; `kpis.season_outlook_national` = cropped-area-weighted means (gross cropped area) of the same fields.
- Kharif: `rain_anom_pct` = the scenario anomaly used in the exposure terms (main-season: JJAS, or OND for the 45 OND-main districts - their rain_window is Oct–Dec and TimesFM JJAS fields are null); `p_deficit_gt10` = share of El Nino years with a > 10 % deficit (strong analog: mean of that and the strong-analog share, as in the exposure hazard; neutral: climatological share of all 2000-2025 years; La Nina: share of La Nina years > +15 % = the flood share, as the contract says; current: probability-weighted TRUE deficit share of the three phases); `tmax_anom_c` = JJAS tmax anomaly of the phase's years (neutral 0); `onset_delay_days` = phase-year mean onset day minus all-year mean (02_climate onset: first day after 1 Jun with 7-day rain >= 50 mm); TimesFM fields display-only.
- Rabi: `rain_anom_pct` = mean OND anomaly of the phase's crop years (the `rain_anomaly_pct` of the rabi scenario); `tmax_anom_c` = Feb\u2013Mar tmax anomaly of the FOLLOWING year (crop year Y -> Feb\u2013Mar Y+1) averaged over the phase's years (strong: 2002 / 2009 / 2015) - the same series as the rabi score's terminal-heat hazard (`risk.*.tmax_febmar_anomaly_c`); neutral 0; La Nina -0.3 C **assumption**, not data. NOTE: this differs from `climate.tmax_febmar_elnino_anomaly_c` (same calendar year, national El Nino mean +0.53 C vs -0.17 C here); per coordinator decision the outlook matches the score.
- `plain` sentence: probability word from `enso_status.p_by_season` of the phase (>= 0.8 very likely, 0.5–0.8 likely, 0.1–0.5 possible; **< 0.1 is written 'in <phase> years (unlikely this season)'**, an addition so a 0 % phase is not called possible; the strong El Nino analog carries no probability word); `current` uses the dominant phase's probability and the probability-weighted numbers. The head line follows the phrasing rule (El Nino kharif -> weak monsoon; La Nina -> heavy rain / flooding; neutral -> near-normal; El Nino rabi -> dry / warm winter) but only where the district's own record supports it (kharif El Nino: rain <= -5 % or deficit chance >= 50 %; La Nina: flood share >= 25 % or rain >= +5 %; rabi: dry <= -5 %, wet >= +5 %, warm >= +0.3 C, cool <= -0.3 C), otherwise a near-normal wording is used.

| season | phase | rain % | p deficit | tmax C | onset d | plain |
|---|---|---|---|---|---|---|
| kharif_2027 | lanina | 10.4 | 0.42 | -0.18 | -2.5 | Heavy rain / flooding possible in La Niña years here (unlikely this season): about 10 % more rain than normal, 4 in 10 La Niña years had flood-level excess rain |
| kharif_2027 | neutral | 6.8 | 0.39 | 0.0 | -0.3 | Near-normal season possible: about 7 % more rain than normal, a serious deficit hits about 4 in 10 years |
| kharif_2027 | elnino | -9.2 | 0.57 | 0.23 | 3.2 | Weak monsoon likely: about 9 % less rain than normal, 6 in 10 chance of a serious deficit |
| kharif_2027 | elnino_strong | -18.5 | 0.63 | 0.66 | 6.9 | In a strong El Niño, weak monsoon: about 18 % less rain than normal, 6 in 10 chance of a serious deficit |
| kharif_2027 | current | -2.5 | 0.5 | 0.13 | 1.9 | Weak monsoon likely: rain close to normal on average, 5 in 10 chance of a serious deficit |
| rabi_2026_27 | lanina | -2.9 |  | -0.3 |  | Cool winter in La Niña years (unlikely this season): Oct–Dec rain close to normal and cooler Feb–Mar |
| rabi_2026_27 | neutral | -9.8 |  | 0.0 |  | Dry winter in neutral years (unlikely this season): less Oct–Dec rain and Feb–Mar temperatures close to normal |
| rabi_2026_27 | elnino | -24.0 |  | -0.1 |  | Dry winter very likely: less Oct–Dec rain and Feb–Mar temperatures close to normal |
| rabi_2026_27 | elnino_strong | -21.7 |  | 0.67 |  | In a strong El Niño, dry, warm winter: less Oct–Dec rain and hotter Feb–Mar (about +0.7 °C) |
| rabi_2026_27 | current | -24.0 |  | -0.1 |  | Dry winter very likely: less Oct–Dec rain and Feb–Mar temperatures close to normal |

Labels: every user-facing 'MGNREGA' is now 'NREGA' (actions CSV header `nrega_persondays`, report text); JSON keys keep `mgnrega_persondays`.


---

## v7 — regime shift

v7 inputs: kharif moving-baseline anomalies + pooled El Nino / La Nina responses (gate passed); rabi moving-baseline OND anomalies + pooled responses (gate passed). Skill table v6 vs v7, consistency counts and the LightGBM changes are in `04b_ml_report.md` / `04b_ml_report_rabi.md`; method in `docs/RISK_MODEL.md` section 11.

### kharif_2027:current

Band counts v6 -> v7: high 134 -> 144, medium 257 -> 241, low 362 -> 368, no_data 0 -> 0

Band moves (rows v6, columns v7):

| v6 \ v7 | low | medium | high |
|---|---|---|---|
| low | 313 | 49 | 0 |
| medium | 55 | 162 | 40 |
| high | 0 | 30 | 104 |

Score change v6 -> v7 over 753 districts: mean -0.30, mean |change| 3.32, Spearman rho 0.900.

Top 10 by score, v6: Kendujhar, Balangir, Gumla, Bilaspur, Nandurbar, Devbhumi Dwarka, Kandhamal, Nuapada, Palamu, Korba

Top 10 by score, v7: Saraikela-kharsawan, Gumla, Sahibganj, Yadgir, Nandurbar, Dumka, Ranchi, Narayanpet, Giridih, Pashchimi Singhbhum

In both: 2; entered: Dumka, Giridih, Narayanpet, Pashchimi Singhbhum, Ranchi, Sahibganj, Saraikela-kharsawan, Yadgir; left: Balangir, Bilaspur, Devbhumi Dwarka, Kandhamal, Kendujhar, Korba, Nuapada, Palamu.

### kharif_2027:elnino

Band counts v6 -> v7: high 242 -> 244, medium 247 -> 245, low 264 -> 264, no_data 0 -> 0

Band moves (rows v6, columns v7):

| v6 \ v7 | low | medium | high |
|---|---|---|---|
| low | 228 | 36 | 0 |
| medium | 36 | 172 | 39 |
| high | 0 | 37 | 205 |

Score change v6 -> v7 over 753 districts: mean -0.03, mean |change| 3.46, Spearman rho 0.925.

Top 10 by score, v6: Bilaspur, Nandurbar, Balangir, Korba, Kendujhar, Dindori, Palamu, Narayanpur, Gaurela-Pendra-Marwahi, Devbhumi Dwarka

Top 10 by score, v7: Gumla, Saraikela-kharsawan, Kalaburagi, Nandurbar, Yadgir, Bidar, Narayanpet, Devbhumi Dwarka, Barmer, Sahibganj

In both: 2; entered: Barmer, Bidar, Gumla, Kalaburagi, Narayanpet, Sahibganj, Saraikela-kharsawan, Yadgir; left: Balangir, Bilaspur, Dindori, Gaurela-Pendra-Marwahi, Kendujhar, Korba, Narayanpur, Palamu.

### rabi_2026_27:current

Band counts v6 -> v7: high 190 -> 210, medium 248 -> 259, low 297 -> 266, no_data 18 -> 18

Band moves (rows v6, columns v7):

| v6 \ v7 | low | medium | high |
|---|---|---|---|
| low | 253 | 43 | 1 |
| medium | 12 | 202 | 34 |
| high | 1 | 14 | 175 |

Score change v6 -> v7 over 735 districts: mean -0.01, mean |change| 2.25, Spearman rho 0.959.

Top 10 by score, v6: Kalaburagi, Giridih, Gumla, Purbi Singhbhum, Simdega, Jamtara, Dadra & Nagar Haveli, Yadgir, Narayanpet, Kendujhar

Top 10 by score, v7: Kalaburagi, Purbi Singhbhum, Narayanpet, Giridih, Yadgir, Gumla, Jalna, Bidar, Pashchimi Singhbhum, Jamtara

In both: 7; entered: Bidar, Jalna, Pashchimi Singhbhum; left: Dadra & Nagar Haveli, Kendujhar, Simdega.

### Regional sanity (kharif El Nino score percentile among scored districts, mean of the listed districts; higher = riskier)

| region | v6 | v7 |
|---|---|---|
| Marathwada | 77 | 91 |
| Vidarbha | 87 | 93 |
| Bundelkhand | 45 | 51 |
| Rayalaseema | 81 | 80 |
| KBK Odisha | 88 | 81 |
| South Rajasthan | 79 | 86 |
