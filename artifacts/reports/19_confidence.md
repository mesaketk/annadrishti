# 19 - Confidence in the band and reasons for the actions

Generated 2026-12-02T15:20:29 by `pipeline/19_confidence.py`; output `artifacts/band_confidence.json` (9.6 MB, 753 districts, 10 scenario keys).

## Definitions (pre-registered in the script header)

- **band_stability**: share of 500 weight re-draws (Dirichlet, relative SD 0.25 on every weight, seed 11, the scheme of `14_bench_risk_rain.py`) in which the district keeps its band under the shipped fixed thresholds (Watch line 44.77, Act now line 54.64).
- **margin**: score points to the nearest of the two lines.
- **model_agreement**: `agree` if the model shock and the past-ENSO-years analog shock have the same sign (or both within 1.0 pp of zero) and differ by at most 5.0 pp; null for the neutral phase (analog is 0 by construction) or when either is missing. Not part of `level`.
- **data_flags**: imputed and missing terms of the score. Key input imputed = exported `risk[key].imputed`; exposure imputed = consumption-side district, satellite-estimated rainfall history, or neighbour-estimated rabi shock.
- **level**: high if stability >= 0.9 and no key input imputed; low if stability < 0.7 or exposure imputed; otherwise medium.
- **reasons**: at most 3 template sentences (stability; imputation note; distance to the line when margin <= 3.0; model disagreement).
- **actions_why**: one template sentence per action with a non-zero quantity, with the numbers and (in meta) the formula taken from `04_risk.py`; each quantity is recomputed from these inputs and matches the shipped value.

## Season note from the benchmark (read from `artifacts/benchmarks/risk_score.json`)

- **kharif**: In past bad years (district harvest down 10% or more against trend), the top fifth of districts by kharif score held 33% of the districts that were hit (a random fifth would hold 20%); AUC 0.68 (0.50 is chance). Base rate of hit district-years 0.36; capture 95% CI [0.312, 0.355]; AUC 95% CI [0.655, 0.696].
- **rabi**: In past bad years (district harvest down 10% or more against trend), the top fifth of districts by rabi score held 26% of the districts that were hit (a random fifth would hold 20%); AUC 0.61 (0.50 is chance). Base rate of hit district-years 0.29; capture 95% CI [0.221, 0.285]; AUC 95% CI [0.578, 0.635].

Caveat carried with the note: The shipped hindcast is an upper bound of skill, not a forecasting backtest.  Treat the numbers as 'does the ranking point the right way when the weather is known', not as predictive accuracy.

## Counts by confidence level (districts with a band)

| scenario | scored | high | medium | low | Act now | Watch | Low risk |
|---|---|---|---|---|---|---|---|
| kharif_2027:lanina | 753 | 471 | 126 | 156 | 5 | 125 | 623 |
| kharif_2027:neutral | 753 | 395 | 208 | 150 | 30 | 205 | 518 |
| kharif_2027:elnino | 753 | 403 | 195 | 155 | 244 | 243 | 266 |
| kharif_2027:elnino_strong | 753 | 433 | 177 | 143 | 310 | 223 | 220 |
| kharif_2027:current | 753 | 377 | 214 | 162 | 131 | 241 | 381 |
| rabi_2026_27:lanina | 735 | 284 | 169 | 282 | 47 | 198 | 490 |
| rabi_2026_27:neutral | 735 | 255 | 174 | 306 | 44 | 242 | 449 |
| rabi_2026_27:elnino | 735 | 304 | 148 | 283 | 206 | 230 | 299 |
| rabi_2026_27:elnino_strong | 735 | 319 | 146 | 270 | 480 | 133 | 122 |
| rabi_2026_27:current | 735 | 304 | 148 | 283 | 206 | 230 | 299 |

## Level by band

| scenario | band | high | medium | low |
|---|---|---|---|---|
| kharif_2027:lanina | Act now | 3 | 0 | 2 |
| kharif_2027:lanina | Watch | 12 | 44 | 69 |
| kharif_2027:lanina | Low risk | 456 | 82 | 85 |
| kharif_2027:neutral | Act now | 11 | 10 | 9 |
| kharif_2027:neutral | Watch | 38 | 96 | 71 |
| kharif_2027:neutral | Low risk | 346 | 102 | 70 |
| kharif_2027:elnino | Act now | 169 | 41 | 34 |
| kharif_2027:elnino | Watch | 82 | 96 | 65 |
| kharif_2027:elnino | Low risk | 152 | 58 | 56 |
| kharif_2027:elnino_strong | Act now | 225 | 48 | 37 |
| kharif_2027:elnino_strong | Watch | 64 | 98 | 61 |
| kharif_2027:elnino_strong | Low risk | 144 | 31 | 45 |
| kharif_2027:current | Act now | 82 | 22 | 27 |
| kharif_2027:current | Watch | 74 | 104 | 63 |
| kharif_2027:current | Low risk | 221 | 88 | 72 |
| rabi_2026_27:lanina | Act now | 17 | 13 | 17 |
| rabi_2026_27:lanina | Watch | 14 | 85 | 99 |
| rabi_2026_27:lanina | Low risk | 253 | 71 | 166 |
| rabi_2026_27:neutral | Act now | 9 | 11 | 24 |
| rabi_2026_27:neutral | Watch | 21 | 93 | 128 |
| rabi_2026_27:neutral | Low risk | 225 | 70 | 154 |
| rabi_2026_27:elnino | Act now | 96 | 36 | 74 |
| rabi_2026_27:elnino | Watch | 38 | 79 | 113 |
| rabi_2026_27:elnino | Low risk | 170 | 33 | 96 |
| rabi_2026_27:elnino_strong | Act now | 260 | 76 | 144 |
| rabi_2026_27:elnino_strong | Watch | 16 | 48 | 69 |
| rabi_2026_27:elnino_strong | Low risk | 43 | 22 | 57 |
| rabi_2026_27:current | Act now | 96 | 36 | 74 |
| rabi_2026_27:current | Watch | 38 | 79 | 113 |
| rabi_2026_27:current | Low risk | 170 | 33 | 96 |

## Action keys with reasons

| action | entries | formula source |
|---|---|---|
| anganwadi_children | 7440 | read from 04_risk.py section 7; quantity reproduced exactly |
| fodder_flag | 303 | read from 04_risk.py section 7; quantity reproduced exactly |
| grain_preposition_t | 1892 | read from 04_risk.py section 7; quantity reproduced exactly |
| groundwater_budget_flag | 522 | read from 04_risk.py section 7; quantity reproduced exactly |
| mgnrega_persondays | 1688 | read from 04_risk.py section 7; quantity reproduced exactly |
| nrega_extra_pd | 1538 | read from 04_risk.py section 7; quantity reproduced exactly |
| pmfby_gap_farmers | 5215 | read from 04_risk.py section 7; quantity reproduced exactly |
| protective_irrigation_ha | 1900 | read from 04_risk.py section 7; quantity reproduced exactly |
| pulses_preposition_t | 3310 | read from 04_risk.py section 7; quantity reproduced exactly |
| seed_bank_ha | 3638 | read from 04_risk.py section 7; quantity reproduced exactly |
| women_anaemia_target | 7440 | read from 04_risk.py section 7; quantity reproduced exactly |

## Examples

**Anantnag, Jammu & Kashmir (lgd 1), kharif_2027:current**: band low, score 37.8, level high, stability 0.972, margin 7.0

```json
{
 "level": "high",
 "band_stability": 0.972,
 "margin": 7.0,
 "nearest_line": "watch",
 "side": "below",
 "model_agreement": "differ",
 "data_flags": {
  "imputed_terms": [
   "groundwater_stress",
   "price_spike_risk"
  ]
 },
 "reasons": [
  "Stays in Low risk in 97% of 500 re-weightings.",
  "The model expects −4.0% but the analog from this district's ENSO history is +0.0%."
 ]
}
```

`pulses_preposition_t`: Pulses output is expected to change by −4.0% on 138 t grown a year, so part of that supply is at risk.

**Kargil, Ladakh (lgd 6), kharif_2027:current**: band low, score 41.7, level medium, stability 0.864, margin 3.1

```json
{
 "level": "medium",
 "band_stability": 0.864,
 "margin": 3.1,
 "nearest_line": "watch",
 "side": "below",
 "model_agreement": "differ",
 "data_flags": {
  "imputed_terms": [
   "groundwater_stress",
   "pds_dependency",
   "price_spike_risk"
  ],
  "missing_terms": [
   "ndvi_stress"
  ]
 },
 "reasons": [
  "Stays in Low risk in 86% of 500 re-weightings.",
  "The model expects +9.4% but the analog from this district's ENSO history is +0.2%."
 ]
}
```

`grain_preposition_t`: Foodgrain output is expected to change by +9.4% against +10.0% in a neutral year, and the district grows 43% of the grain its 156,492 people need.

**Srinagar, Jammu & Kashmir (lgd 13), kharif_2027:current**: band low, score 28.1, level low, stability 1.0, margin 16.7

```json
{
 "level": "low",
 "band_stability": 1.0,
 "margin": 16.7,
 "nearest_line": "watch",
 "side": "below",
 "model_agreement": "differ",
 "data_flags": {
  "imputed_from": "urban_consumption_side",
  "imputed_share": 0.75,
  "imputed_terms": [
   "groundwater_stress",
   "consumption_side_donors"
  ],
  "exposure_imputed": true,
  "shock_source": "neighbours"
 },
 "reasons": [
  "Stays in Low risk in 100% of 500 re-weightings.",
  "This is an urban district: its exposure is taken from the districts that grow its food.",
  "The model expects −1.1% but the analog from this district's ENSO history is +0.2%."
 ]
}
```

`anganwadi_children`: An estimated 84,828 children aged under five live here and 8.8% are stunted (NFHS-6), so they are the group to reach.

**Doda, Jammu & Kashmir (lgd 4), rabi_2026_27:current**: band low, score 38.1, level high, stability 0.922, margin 6.7

```json
{
 "level": "high",
 "band_stability": 0.922,
 "margin": 6.7,
 "nearest_line": "watch",
 "side": "below",
 "model_agreement": "differ",
 "data_flags": {
  "imputed_terms": [
   "groundwater_stress",
   "price_spike_risk"
  ]
 },
 "reasons": [
  "Stays in Low risk in 92% of 500 re-weightings.",
  "The model expects +2.1% but the analog from this district's ENSO history is −6.4%."
 ]
}
```

`anganwadi_children`: An estimated 32,178 children aged under five live here and 21.3% are stunted (NFHS-6), so they are the group to reach.

**Kargil, Ladakh (lgd 6), rabi_2026_27:current**: band low, score 42.3, level medium, stability 0.782, margin 2.5

```json
{
 "level": "medium",
 "band_stability": 0.782,
 "margin": 2.5,
 "nearest_line": "watch",
 "side": "below",
 "model_agreement": "differ",
 "data_flags": {
  "imputed_terms": [
   "groundwater_stress",
   "pds_dependency",
   "price_spike_risk"
  ],
  "missing_terms": [
   "weak_kharif_carryover",
   "ndvi_stress"
  ]
 },
 "reasons": [
  "Stays in Low risk in 78% of 500 re-weightings.",
  "Score is 2.5 points below the Watch line.",
  "The model expects +4.0% but the analog from this district's ENSO history is −2.3%."
 ]
}
```

`anganwadi_children`: An estimated 11,893 children aged under five live here and 27.1% are stunted (NFHS-6), so they are the group to reach.

**Badgam, Jammu & Kashmir (lgd 2), rabi_2026_27:current**: band medium, score 47.7, level low, stability 0.868, margin 2.9

```json
{
 "level": "low",
 "band_stability": 0.868,
 "margin": 2.9,
 "nearest_line": "watch",
 "side": "above",
 "model_agreement": "differ",
 "data_flags": {
  "imputed_from": "neighbours_exposure",
  "imputed_share": 0.25,
  "imputed_terms": [
   "groundwater_stress",
   "rabi_shock_from_neighbours",
   "price_spike_risk"
  ],
  "exposure_imputed": true,
  "shock_source": "neighbours"
 },
 "reasons": [
  "Stays in Watch in 87% of 500 re-weightings.",
  "The yield outlook for this district is estimated from its neighbours.",
  "Score is 2.9 points above the Watch line."
 ]
}
```

`grain_preposition_t`: Rabi foodgrain output is expected to change by −0.1% against +0.0% in a neutral winter on 2,339 t of rabi grain, and the district grows 44% of the grain its 760,831 people need.


## Checks run

- Reproduction of the shipped score (all 10 keys, shipped weights): max abs error vs in-memory 04_risk score 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0; vs districts.json (1-decimal rounding) <= 0.05; bands identical.
- 34061 action quantities recomputed from the stated formula and inputs: all equal the shipped integers.
- 48711 reason / why sentences: every numeric token equals a value in that district's confidence block, record or inputs (0 failures); 43791 input-vs-record comparisons (0 mismatches).
- No NaN / Infinity in the JSON (`allow_nan=False`).

## Limitations

- Weight perturbation measures how sensitive the band is to the *weighting* of the score terms. It is not forecast uncertainty: a district can be 100% stable and still be wrong about the harvest, because every draw uses the same shock, rainfall and structure inputs.
- Stability is bounded below by the geometry of the thresholds: districts near a line are less stable by construction; `margin` shows the same thing in score points.
- Percentile references and thresholds are held fixed in the perturbation (as in 14); only the weights move.
- The consumption-side sensitivity formula (0.5/0.5) is not perturbed, as in 14.
- The hindcast behind the season note is an upper bound of skill (weather known, in-sample sensitivity); it says the ranking points the right way, not that the forecast is right.
- `model_agreement` compares two shock estimates that share inputs; agreement is not independent confirmation. The LightGBM-driven ensemble has an analog weight of 0.
- `women_anaemia_target` uses a fixed 0.26 factor (women 15-49 share) from the code and SCHEMA.md, not a district value.
- `no_data` district-keys have no entry.
