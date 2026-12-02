"""19_confidence.py - per-district CONFIDENCE in the season band, and the REASON behind every recommended action.

Outputs: artifacts/band_confidence.json, artifacts/reports/19_confidence.md.  Nothing else is written; 04_risk.py is not edited and not imported as a
module: its source up to the end of the hindcast block is exec'd in memory exactly as 14_bench_risk_rain.py does (same cut line, no file writes,
refuses to run otherwise), which gives the score terms, weights, thresholds and action inputs the production run holds.

Run (from pipeline/):  ..\\.venv\\Scripts\\python.exe 19_confidence.py        (~2-4 min)

======================================================================================================================================================
PRE-REGISTRATION (written before any distribution of results was looked at; thresholds are NOT tuned afterwards)
======================================================================================================================================================
Perturbation (same scheme as 14_bench_risk_rain.py `robustness`): N_PERT = 500 draws, seed 11, relative SD of each weight 0.25.  In each draw the
top-level weights (E, S, C), the exposure term weights (one draw per season kind, shared by the 5 scenarios of that season), the sensitivity term
weights and the capacity term weights are drawn from Dirichlet distributions centred on the shipped weights (concentration calibrated to the relative
SD, `cal_k`).  The consumption-side sensitivity keeps its shipped 0.5/0.5 formula.  Every scenario key is re-scored with the SAME draws and the
band is re-derived with the SHIPPED fixed thresholds (t_lo, t_hi of 04_risk.py).  This measures sensitivity of the band to the weighting only.

confidence.band_stability  share of the 500 draws in which the district keeps its shipped band (3 decimals, exact multiple of 1/500).
confidence.margin          min(|score - t_lo|, |score - t_hi|) in score points (1 decimal), on the unrounded shipped score; `nearest_line`
                           = "watch" (t_lo: Low risk / Watch) or "act_now" (t_hi: Watch / Act now); `side` = above | below that line.
confidence.model_agreement "agree" iff (the model shock and the analog shock have the same sign OR both are within +-1.0 pp of zero) AND they
                           differ by at most 5.0 pp; otherwise "differ".  null if either is missing, and null for the `neutral` phase (the
                           analog of a neutral year is 0 by construction, so the comparison is empty).  Model shock = risk[key].
                           expected_yield_shock_pct (the LightGBM-driven ensemble), analog = expected_yield_shock_analog_pct (what past ENSO
                           years of the same kind did in this district).  Not part of `level`; it only adds a reason.
confidence.data_flags      imputed / missing inputs of THIS score (from the 04_risk masks that also set risk[key].imputed): imputed_from,
                           imputed_share (share of score weight on imputed inputs, as exported), imputed_terms, missing_terms (dropped and the
                           rest reweighted), exposure_imputed, shock_source.
  key input imputed   := risk[key].imputed is true (exported flag: exposure imputed, or imputed inputs carry >= 25 % of the score weight).
  exposure imputed    := consumption-side district, or rainfall history imputed from satellite (I_clim), or (rabi) shock taken from neighbours.
confidence.level           "high"   if band_stability >= 0.90 and not key-input-imputed;
                           "low"    if band_stability <  0.70 or exposure imputed;
                           "medium" otherwise.   (rule as given; it is well defined on this data, no adaptation.)
confidence.reasons         <= 3 sentences, priority order: stability (always), imputation note (if the key input is imputed), distance to the
                           line (if margin <= 3.0 points), model disagreement (if "differ").  Templates in code, numbers from the district.
actions_why                one entry per action with a non-zero quantity (flags: only when true): {"why", "inputs"} (+ "formula" when the file
                           stays under ~8 MB, else the per-action formula lives once in meta.action_formulas).
======================================================================================================================================================
"""
from __future__ import annotations
import io, contextlib, json, math, re, sys, time, warnings
from pathlib import Path
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
sys.path.insert(0, str(ROOT / "pipeline"))
T0 = time.time()
SEED, N_PERT, REL_SD = 11, 500, 0.25
STAB_HIGH, STAB_LOW = 0.90, 0.70
MARGIN_SHOW = 3.0
AGREE_DIST, AGREE_ZERO = 5.0, 1.0
SIZE_BUDGET_MB = 8.0


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


# ───────────────────────── 0. run the 04_risk prefix in memory (same recipe as 14_bench_risk_rain.py) ─────────────────────────
SRC = (ROOT / "pipeline" / "04_risk.py").read_text(encoding="utf-8").split("\n")
cut = next(i for i, l in enumerate(SRC) if l.startswith("elig, rabi_elig = _elig_x, _rabi_elig_x"))
code = "\n".join(SRC[: cut + 1])
assert not re.search(r"to_parquet|save_json\(|write_text|open\([^)]*[\"']w", code), "prefix writes files - refusing to exec"
NS = {"__file__": str(ROOT / "pipeline" / "04_risk.py"), "__name__": "risk_prefix"}
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile(code, "04_risk_prefix", "exec"), NS)
log("04_risk prefix executed")

N = NS["N"]; LGD = NS["df"].lgd.values.astype(int); KEYS = list(NS["KEYS"])
assert len(KEYS) == 10
KINDS = {k: NS["kind_of"](k) for k in KEYS}
PHASE = {k: NS["phase_of"](k) for k in KEYS}
RES, CONS, W_TOP = NS["RES"], np.asarray(NS["CONS"], bool), NS["W_TOP"]
t_lo, t_hi = float(NS["t_lo"]), float(NS["t_hi"])
DISTR = json.load(open(ART / "districts.json", encoding="utf-8"))
DI = {int(d["lgd"]): d for d in DISTR}
KPI = json.load(open(ART / "kpis.json", encoding="utf-8"))
assert abs(KPI["band_thresholds"]["low_below"] - round(t_lo, 2)) < 1e-9 and abs(KPI["band_thresholds"]["high_from"] - round(t_hi, 2)) < 1e-9, "thresholds differ from kpis.json"

# ───────────────────────── 1. weight perturbation (reuse of 14's machinery, vectorised over the 10 keys) ─────────────────────────
def cal_k(w, rel_sd):
    p = np.asarray(w, float) / np.sum(w)
    return float((np.mean(np.sqrt((1 - p) / p)) / rel_sd) ** 2 - 1)


def dirichlet_around(w, rel_sd, rng):
    w = np.asarray(w, float); tot = w.sum(); k = cal_k(w, rel_sd)
    return rng.dirichlet(k * w / tot) * tot


def comb(Z, W):
    fin = np.isfinite(Z); Wm = fin * W[None, :]; tot = Wm.sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(tot > 0, (Wm * np.nan_to_num(Z)).sum(1) / tot, np.nan)


CTX = {}
for s in KEYS:
    kd = KINDS[s]; ant_ = NS["z_carry"] if kd == "rabi" else NS["z_ant"]
    tms = NS["exposure_terms"](NS["loss"][s], NS["pd_scn"][s], ant_, kind=kd, hz_name=NS["hz_name_for"](s))
    ok = np.asarray(RES[s]["ok"], bool)
    CTX[s] = dict(names=[t[0] for t in tms], WE=np.array([t[2] for t in tms], float), ZE=np.column_stack([t[1] for t in tms]), ok=ok,
                  donors=NS["DON_R"] if kd == "rabi" else NS["DON_K"], cons_ok=np.where(CONS & ok)[0])
for kd in ("kharif", "rabi"):                                   # one exposure-weight draw per season kind requires identical shipped weights inside the kind
    ws = [CTX[s]["WE"] for s in KEYS if KINDS[s] == kd]
    assert all(np.allclose(ws[0], w) for w in ws) and all(CTX[s]["names"] and len(CTX[s]["names"]) == len(ws[0]) for s in KEYS if KINDS[s] == kd)
WE0 = {kd: next(CTX[s]["WE"] for s in KEYS if KINDS[s] == kd) for kd in ("kharif", "rabi")}
WS0 = np.array([t[2] for t in NS["Z_S"]], float); ZS = np.column_stack([t[1] for t in NS["Z_S"]])
WC0 = np.array([t[2] for t in NS["Z_C"]], float); ZC = np.column_stack([t[1] for t in NS["Z_C"]])
W0 = np.array([W_TOP["E"], W_TOP["S"], W_TOP["C"]], float)
S_ship = np.asarray(NS["S_val"], float)


def score_all(wtop, wEk, wEr, wS, wC):
    S = np.where(CONS, S_ship, comb(ZS, wS)); C = comb(ZC, wC)
    out = {}
    for s in KEYS:
        c = CTX[s]
        E = comb(c["ZE"], wEk if KINDS[s] == "kharif" else wEr)
        E = np.where(c["ok"] & ~CONS, E, np.nan)
        for i in c["cons_ok"]:
            v = E[c["donors"][i]]; v = v[np.isfinite(v)]
            E[i] = float(v.mean()) if len(v) else np.nan
        B = np.column_stack([E, S, C]); fin = np.isfinite(B); Wm = fin * wtop[None, :]; tot = Wm.sum(1)
        with np.errstate(invalid="ignore", divide="ignore"):
            tl = np.where(tot > 0, (Wm * np.nan_to_num(B)).sum(1) / tot, np.nan)
        out[s] = np.where(c["ok"], 100 * tl, np.nan)
    return out


def band_idx(x):                                              # 0 low, 1 medium, 2 high, -1 no score
    return np.where(~np.isfinite(x), -1, np.where(x >= t_hi, 2, np.where(x >= t_lo, 1, 0)))


# self-check 1: reproduction of the shipped score for every scenario key (shipped weights) vs the in-memory score and vs districts.json
rep = score_all(W0, WE0["kharif"], WE0["rabi"], WS0, WC0)
SELF = {"reproduction": {}}
for s in KEYS:
    ok = CTX[s]["ok"]; ship = np.asarray(RES[s]["score"], float)
    err_mem = float(np.nanmax(np.abs(rep[s] - ship)[ok]))
    js = np.array([(DI[int(l)]["risk"][s].get("score") if DI[int(l)]["risk"][s].get("band") != "no_data" else np.nan) or np.nan for l in LGD], float)
    m = ok & np.isfinite(js)
    err_json = float(np.max(np.abs(rep[s] - js)[m]))
    jb = np.array([DI[int(l)]["risk"][s].get("band") for l in LGD])
    nb_mismatch = int(((band_idx(rep[s]) == 2) != (jb == "high")).sum() + ((band_idx(rep[s]) == 0) != (jb == "low")).sum())
    SELF["reproduction"][s] = dict(max_abs_err_vs_pipeline=round(err_mem, 9), max_abs_err_vs_districts_json=round(err_json, 4), band_mismatch_vs_districts_json=nb_mismatch, n_scored=int(ok.sum()))
    assert err_mem < 1e-9, f"{s}: reproduction of the shipped score fails ({err_mem})"
    assert err_json <= 0.0501, f"{s}: score differs from districts.json ({err_json})"
    assert nb_mismatch == 0, f"{s}: bands differ from districts.json"
log("score reproduction OK for all 10 keys", {k: v["max_abs_err_vs_pipeline"] for k, v in SELF["reproduction"].items()})

rng = np.random.default_rng(SEED)
SAME = {s: np.zeros(N, int) for s in KEYS}
SHIP_BAND = {s: band_idx(np.asarray(RES[s]["score"], float)) for s in KEYS}
for d in range(N_PERT):
    sc = score_all(dirichlet_around(W0, REL_SD, rng), dirichlet_around(WE0["kharif"], REL_SD, rng), dirichlet_around(WE0["rabi"], REL_SD, rng),
                   dirichlet_around(WS0, REL_SD, rng), dirichlet_around(WC0, REL_SD, rng))
    for s in KEYS:
        SAME[s] += (band_idx(sc[s]) == SHIP_BAND[s]) & (SHIP_BAND[s] >= 0)
log("perturbation done")

# ───────────────────────── 2. data flags (imputed / missing inputs) ─────────────────────────
I_clim = np.asarray(NS["I_clim"], bool); rabi_nb = np.asarray(NS["rabi_nb"], bool); I_price = np.asarray(NS["I_price"], bool)
S_IMP, C_IMP = np.asarray(NS["S_IMP"], bool), np.asarray(NS["C_IMP"], bool)
S_NAMES = [t[0] for t in NS["Z_S"]]; C_NAMES = [t[0] for t in NS["Z_C"]]
S_FIN, C_FIN = np.isfinite(ZS), np.isfinite(ZC)
TERM_TXT = dict(rainfed_share="rainfed share", top_crop_share="main-crop share", yield_cv="yield variability", small_marginal_share="small-farm share",
                low_self_sufficiency="self-sufficiency", groundwater_stress="groundwater", child_stunting="child stunting", child_wasting="child wasting",
                child_anaemia="child anaemia", women_bmi_low="women's low BMI", pds_dependency="PDS dependence", climate_vulnerability="climate vulnerability",
                poshan_underweight_live="Poshan underweight", price_spike_risk="prices", rainfall_history="rainfall history",
                rabi_shock_from_neighbours="rabi yield outlook", expected_yield_loss="yield loss", rain_deficit_risk="rain deficit", rain_excess_risk="rain excess",
                rain_hazard_risk="rain hazard", dry_antecedent_season="last season's rain", terminal_heat_risk="terminal heat", weak_kharif_carryover="last kharif",
                ndvi_stress="vegetation")


def data_flags(s, i, rec):
    kd = KINDS[s]; c = CTX[s]
    imp = [S_NAMES[k] for k in range(len(S_NAMES)) if S_IMP[i, k] and S_FIN[i, k]] + [C_NAMES[k] for k in range(len(C_NAMES)) if C_IMP[i, k] and C_FIN[i, k]]
    if CONS[i]:
        imp += ["consumption_side_donors"]
    else:
        if I_clim[i]:
            imp += ["rainfall_history"]
        if kd == "rabi" and rabi_nb[i]:
            imp += ["rabi_shock_from_neighbours"]
        if I_price[i] and np.isfinite(c["ZE"][i, c["names"].index("price_spike_risk")]):
            imp += ["price_spike_risk"]
    miss = [S_NAMES[k] for k in range(len(S_NAMES)) if not S_FIN[i, k]] + [C_NAMES[k] for k in range(len(C_NAMES)) if not C_FIN[i, k]]
    if not CONS[i]:
        miss += [c["names"][k] for k in range(len(c["names"])) if not np.isfinite(c["ZE"][i, k])]
    exp_imp = bool(CONS[i] or I_clim[i] or (kd == "rabi" and rabi_nb[i]))
    d = {}
    if rec.get("imputed_from"):
        d["imputed_from"] = rec["imputed_from"]
    if rec.get("imputed_share") is not None:
        d["imputed_share"] = rec["imputed_share"]
    if imp:
        d["imputed_terms"] = imp
    if miss:
        d["missing_terms"] = miss
    if exp_imp:
        d["exposure_imputed"] = True
    if rec.get("expected_shock_source") not in (None, "ensemble"):
        d["shock_source"] = rec["expected_shock_source"]
    return d, exp_imp


# ───────────────────────── 3. text templates ─────────────────────────
BAND_TXT = {"high": "Act now", "medium": "Watch", "low": "Low risk"}
MINUS = "−"


def sg(x, nd=1):                                               # signed percent as the product prints shocks, U+2212 minus
    return (f"{x:+.{nd}f}").replace("-", MINUS) + "%"


def i0(x):
    return f"{int(round(x)):,}"


ANALOG_TXT = {"lanina": "past La Niña years", "elnino": "past El Niño years", "elnino_strong": "past strong El Niño years", "current": "this district's ENSO history"}
IMP_TXT = {"urban_consumption_side": "This is an urban district: its exposure is taken from the districts that grow its food.",
           "ee_chirps": "Rainfall for this district is estimated from satellite data.",
           "neighbours_exposure": "The yield outlook for this district is estimated from its neighbours.",
           "parent_split_area_share": "Crop output for this district is estimated from its parent district."}


def agree_of(a, b, ph):
    if ph == "neutral" or a is None or b is None:
        return None
    same = (a > 0 and b > 0) or (a < 0 and b < 0) or (abs(a) <= AGREE_ZERO and abs(b) <= AGREE_ZERO)
    return "agree" if (same and abs(a - b) <= AGREE_DIST) else "differ"


def conf_block(s, i, rec):
    ph = PHASE[s]; band = rec["band"]
    stab = round(int(SAME[s][i]) / N_PERT, 3)
    sc = float(RES[s]["score"][i]); d_lo, d_hi = sc - t_lo, sc - t_hi
    if abs(d_lo) <= abs(d_hi):
        line, dist = "watch", d_lo
    else:
        line, dist = "act_now", d_hi
    margin = round(abs(dist), 1); side = "above" if dist >= 0 else "below"
    a, b = rec.get("expected_yield_shock_pct"), rec.get("expected_yield_shock_analog_pct")
    ag = agree_of(a, b, ph)
    flags, exp_imp = data_flags(s, i, rec)
    key_imp = bool(rec.get("imputed"))
    level = "low" if (stab < STAB_LOW or exp_imp) else ("high" if (stab >= STAB_HIGH and not key_imp) else "medium")
    R = [f"Stays in {BAND_TXT[band]} in {int(round(stab * 100))}% of {N_PERT} re-weightings."]
    if key_imp:
        frm = rec.get("imputed_from")
        R.append(IMP_TXT.get(frm) or f"About {int(round(100 * (rec.get('imputed_share') or 0)))}% of the score rests on estimated inputs.")
    if margin <= MARGIN_SHOW:
        R.append(f"Score is {margin} points {side} the {'Watch' if line == 'watch' else 'Act now'} line.")
    if ag == "differ":
        R.append(f"The model expects {sg(a)} but the analog from {ANALOG_TXT[ph]} is {sg(b)}.")
    conf = dict(level=level, band_stability=stab, margin=margin, nearest_line=line, side=side, model_agreement=ag, data_flags=flags, reasons=R[:3])
    return conf


# ───────────────────────── 4. action reasons ─────────────────────────
EDIBLE = float(NS["EDIBLE"]); df = NS["df"]
u5, stunt, stunt_r, wan, pop26, gca = (np.asarray(NS[k], float) for k in ("u5", "stunt", "stunt_r", "wan", "pop26", "gca"))
rain_raw, rabi_area, rabi_prod, rabi_pulses = (np.asarray(NS[k], float) for k in ("rain", "rabi_area", "rabi_prod", "rabi_pulses"))
req, edible, ss = (np.asarray(NS[k], float) for k in ("req", "edible", "ss"))
pulses_prod, cult_est, pmfby, fodder_share = (np.asarray(NS[k], float) for k in ("pulses_prod", "cult_est", "pmfby", "fodder_share"))
NREGA_BASE, NREGA_ELAST = np.asarray(NS["NREGA_BASE"], float), float(NS["NREGA_ELAST"])
irr = df.irrigated_share.astype(float).values; gw_stress = np.asarray(NS["gw_stress"], float)
rabi_share_prod = np.asarray(NS["rabi_share_prod"], float)
SHOCK, SHOCK_G, DEFICIT, ACT, KP, RP = NS["shock"], NS["shock_g"], NS["deficit"], NS["ACT"], NS["KP"], NS["RP"]
ANN_NEUTRAL = {"kharif": KP["neutral"], "rabi": RP["neutral"]}

FORMULAS = {
    "grain_preposition_t": {"kharif": "max(0, deficit_scn - deficit_neutral); deficit = max(0, requirement_t - edible_prod_t x (1 + foodgrain shock %/100)); requirement_t = population x 0.18 t; edible = foodgrain output x 0.875",
                            "rabi": "max(0, deficit_scn - deficit_neutral); deficit = max(0, requirement_t - (edible_prod_t + rabi output x 0.875 x rabi shock %/100)); requirement_t = population x 0.18 t"},
    "pulses_preposition_t": {"kharif": "pulses output t x max(0, -pulses shock %)/100 x 0.875",
                             "rabi": "rabi pulses output t x max(0, -rabi foodgrain shock %)/100 x 0.875"},
    "anganwadi_children": "children under 5 x stunting % / 100 (NFHS-6, else NFHS-5)",
    "women_anaemia_target": "population x 0.26 (women 15-49 share, SCHEMA.md) x women's anaemia % / 100 (NFHS-6, else NFHS-5)",
    "seed_bank_ha": {"kharif": "0.2 x rainfed share x gross cropped area; zero in Low risk districts", "rabi": "0.2 x rabi foodgrain area; zero in Low risk districts"},
    "mgnrega_persondays": "NREGA normal-year person-days + extra (Act now districts only)",
    "nrega_extra_pd": "normal-year person-days x response (% more work per 1 % harvest loss) / 100 x annual harvest loss vs neutral (kharif: foodgrain shock; rabi: rabi shock x rabi share of foodgrain output); Act now only",
    "pmfby_gap_farmers": "max(0, cultivators - PMFBY farmer-seasons / 2); cultivators = population x worker participation x cultivator share of workers",
    "fodder_flag": "Act now and (millets + cash-crop area) / gross cropped area > 0.30",
    "protective_irrigation_ha": "rabi foodgrain area x irrigated share (band not Low risk)",
    "groundwater_budget_flag": "groundwater stress index >= 0.67 and band not Low risk",
}


def pos(x):
    return x is not None and np.isfinite(x) and x != 0


def nz(x):
    return None if x is None or not np.isfinite(x) else x


def actions_for(s, i, rec):
    a = rec.get("actions") or {}
    kd = KINDS[s]; out = {}; chk = []
    nk = ANN_NEUTRAL[kd]
    shk = float(SHOCK[s][i]); nsh = float(SHOCK[nk][i])
    pop = int(round(pop26[i])); ssv = ss[i]
    q = a.get("grain_preposition_t")
    if q:
        inp = {"shock_pct": round(shk, 1), "neutral_shock_pct": round(nsh, 1), "self_suff_pct": int(round(100 * ssv)), "population": pop}
        if kd == "kharif":
            why = (f"Foodgrain output is expected to change by {sg(inp['shock_pct'])} against {sg(inp['neutral_shock_pct'])} in a neutral year, "
                   f"and the district grows {inp['self_suff_pct']}% of the grain its {i0(pop)} people need.")
            rec_q = max(0.0, max(0.0, req[i] - edible[i] * (1 + shk / 100)) - max(0.0, req[i] - edible[i] * (1 + nsh / 100)))
        else:
            inp["rabi_output_t"] = int(round(rabi_prod[i]))
            why = (f"Rabi foodgrain output is expected to change by {sg(inp['shock_pct'])} against {sg(inp['neutral_shock_pct'])} in a neutral winter "
                   f"on {i0(inp['rabi_output_t'])} t of rabi grain, and the district grows {inp['self_suff_pct']}% of the grain its {i0(pop)} people need.")
            rec_q = max(0.0, max(0.0, req[i] - (edible[i] + rabi_prod[i] * EDIBLE * shk / 100)) - max(0.0, req[i] - (edible[i] + rabi_prod[i] * EDIBLE * nsh / 100)))
        out["grain_preposition_t"] = dict(why=why, inputs=inp); chk.append(("grain_preposition_t", rec_q, q))
    q = a.get("pulses_preposition_t")
    if q:
        if kd == "kharif":
            ps = float(SHOCK_G[s]["pulses"][i]); pp = float(pulses_prod[i])
            inp = {"pulses_shock_pct": round(ps, 1), "pulses_t": int(round(pp))}
            why = f"Pulses output is expected to change by {sg(inp['pulses_shock_pct'])} on {i0(pp)} t grown a year, so part of that supply is at risk."
            rec_q = pp * max(0.0, -ps) / 100 * EDIBLE
        else:
            rp = float(rabi_pulses[i])
            inp = {"shock_pct": round(shk, 1), "rabi_pulses_t": int(round(rp))}
            why = f"Rabi foodgrain output is expected to change by {sg(inp['shock_pct'])}, applied to {i0(rp)} t of rabi pulses grown a year."
            rec_q = rp * max(0.0, -shk) / 100 * EDIBLE
        out["pulses_preposition_t"] = dict(why=why, inputs=inp); chk.append(("pulses_preposition_t", rec_q, q))
    q = a.get("anganwadi_children")
    if q:
        inp = {"u5_children": int(round(u5[i])), "stunting_pct": round(float(stunt[i]), 1)}
        why = f"An estimated {i0(u5[i])} children aged under five live here and {inp['stunting_pct']}% are stunted (NFHS-{int(NS['stunt_r'][i])}), so they are the group to reach."
        out["anganwadi_children"] = dict(why=why, inputs=inp); chk.append(("anganwadi_children", u5[i] * stunt[i] / 100, q))
    q = a.get("women_anaemia_target")
    if q:
        inp = {"population": pop, "anaemia_pct": round(float(wan[i]), 1)}
        why = f"Of {i0(pop)} people, about 26% are women of reproductive age and {inp['anaemia_pct']}% of women here are anaemic."
        out["women_anaemia_target"] = dict(why=why, inputs=inp); chk.append(("women_anaemia_target", pop26[i] * 0.26 * wan[i] / 100, q))
    q = a.get("seed_bank_ha")
    if q:
        if kd == "kharif":
            inp = {"rainfed_pct": int(round(100 * rain_raw[i])), "cropped_area_ha": int(round(gca[i])), }
            why = f"{inp['rainfed_pct']}% of the {i0(gca[i])} ha of cropped land is rainfed, and seed is held for 20% of it."
            rec_q = 0.2 * rain_raw[i] * gca[i]
        else:
            inp = {"rabi_area_ha": int(round(rabi_area[i])), }
            why = f"Rabi foodgrain covers {i0(rabi_area[i])} ha, and heat-tolerant, early-sown seed is held for 20% of it."
            rec_q = 0.2 * rabi_area[i]
        out["seed_bank_ha"] = dict(why=why, inputs=inp); chk.append(("seed_bank_ha", rec_q, q))
    base = NREGA_BASE[i]
    hl = max(0.0, -((shk if kd == "kharif" else shk * np.nan_to_num(rabi_share_prod[i])) - (nsh if kd == "kharif" else nsh * np.nan_to_num(rabi_share_prod[i]))))
    extra = base * max(0.0, NREGA_ELAST) / 100 * hl
    q = a.get("nrega_extra_pd")
    if q:
        inp = {"normal_pd": int(round(base)), "response_pct": round(NREGA_ELAST, 3), "loss_pct": round(hl, 2)}
        why = (f"A harvest loss of {inp['loss_pct']}% against a neutral year, with the observed work response of {inp['response_pct']}% more work per percentage point of harvest lost, "
               f"adds to this district's normal {i0(base)} person-days.")
        out["nrega_extra_pd"] = dict(why=why, inputs=inp); chk.append(("nrega_extra_pd", extra, q))
    q = a.get("mgnrega_persondays")
    if q:
        inp = {"normal_pd": int(round(base)), "extra_pd": int(round(extra))}
        why = f"Plan for the district's normal year of {i0(base)} NREGA person-days plus {i0(extra)} for the expected harvest loss."
        out["mgnrega_persondays"] = dict(why=why, inputs=inp); chk.append(("mgnrega_persondays", base + extra, q))
    q = a.get("pmfby_gap_farmers")
    if q:
        insured = pmfby[i] / 2.0
        inp = {"cultivators_est": int(round(cult_est[i])), "insured_est": int(round(insured))}
        why = f"About {i0(cult_est[i])} people cultivate land here but crop insurance (PMFBY) covers roughly {i0(insured)} farmers."
        out["pmfby_gap_farmers"] = dict(why=why, inputs=inp); chk.append(("pmfby_gap_farmers", max(0.0, cult_est[i] - insured), q))
    if a.get("fodder_flag") is True:
        inp = {"share_pct": int(round(100 * fodder_share[i]))}
        why = f"Millets and cash crops cover {inp['share_pct']}% of cropped area, above 30%, in an Act now district, so fodder needs planning."
        out["fodder_flag"] = dict(why=why, inputs=inp)
    q = a.get("protective_irrigation_ha")
    if q:
        inp = {"rabi_area_ha": int(round(rabi_area[i])), "irrigated_pct": int(round(100 * irr[i]))}
        why = f"Rabi foodgrain covers {i0(rabi_area[i])} ha and {inp['irrigated_pct']}% of land is irrigated, so one or two protective irrigations can be planned there."
        out["protective_irrigation_ha"] = dict(why=why, inputs=inp); chk.append(("protective_irrigation_ha", rabi_area[i] * irr[i], q))
    if a.get("groundwater_budget_flag") is True:
        inp = {"gw_index": round(float(gw_stress[i]), 2)}
        why = f"The groundwater stress index is {inp['gw_index']}, at or above the 0.67 line, so irrigation water needs budgeting."
        out["groundwater_budget_flag"] = dict(why=why, inputs=inp)
    return out, chk


# ───────────────────────── 5. assemble ─────────────────────────
log("assembling")
DIST = {}; CHK_FAIL = []; chk_n = 0; ACTION_KEYS = {}; LEVELS = {s: {} for s in KEYS}; BANDS = {s: {} for s in KEYS}; LB = {s: {} for s in KEYS}
for i, l in enumerate(LGD):
    risk = DI[int(l)]["risk"]; rows = {}
    for s in KEYS:
        rec = risk[s]
        if rec["band"] == "no_data":
            continue
        assert rec["band"] == {0: "low", 1: "medium", 2: "high"}[int(SHIP_BAND[s][i])]
        conf = conf_block(s, i, rec)
        aw, chk = actions_for(s, i, rec)
        for k_, v_ in aw.items():
            ACTION_KEYS[k_] = ACTION_KEYS.get(k_, 0) + 1
        for nm, got, want in chk:
            chk_n += 1
            if int(round(got)) != int(want):
                CHK_FAIL.append((int(l), s, nm, got, want))
        rows[s] = {"confidence": conf, "actions_why": aw}
        LEVELS[s][conf["level"]] = LEVELS[s].get(conf["level"], 0) + 1
        LB[s][(rec["band"], conf["level"])] = LB[s].get((rec["band"], conf["level"]), 0) + 1
        BANDS[s][rec["band"]] = BANDS[s].get(rec["band"], 0) + 1
    if rows:
        DIST[str(int(l))] = rows
log(f"action quantity reproduction: {chk_n} checks, {len(CHK_FAIL)} failures", CHK_FAIL[:5])
assert not CHK_FAIL, "action formulas do not reproduce the shipped quantities"

# ───────────────────────── 6. meta (incl. season-level note from the benchmark) ─────────────────────────
BM = json.load(open(ART / "benchmarks" / "risk_score.json", encoding="utf-8"))
SEASON_NOTE = {}
for sk, nm in (("kharif", "kharif"), ("rabi", "rabi")):
    p = BM[sk]["pooled"]["risk_score_shipped_hindcast"]
    cap, auc = p["capture_mean_of_years"], p["auc_mean_of_years"]
    SEASON_NOTE[nm] = dict(auc=auc, auc_ci95=p["auc_mean_of_years_ci95"][:2], top_fifth_capture=cap, top_fifth_capture_ci95=p["capture_mean_of_years_ci95"][:2],
                           base_rate_bad_district_years=p["base_rate"], n_district_years=p["n_rows"], n_bad=p["n_bad"],
                           years=BM[sk].get("outcome_years") if isinstance(BM[sk].get("outcome_years"), list) else None,
                           text=(f"In past bad years (district harvest down {abs(int(BM['meta']['bad_year_threshold_pct']))}% or more against trend), the top fifth of districts by {nm} score "
                                 f"held {int(round(100 * cap))}% of the districts that were hit (a random fifth would hold 20%); AUC {auc:.2f} (0.50 is chance)."),
                           caveat=BM["oos_audit"]["verdict"])
    if SEASON_NOTE[nm]["years"] is None:
        del SEASON_NOTE[nm]["years"]

META = dict(
    generated=pd.Timestamp.now().isoformat(timespec="seconds"), script="pipeline/19_confidence.py", n_perturb=N_PERT, seed=SEED, weight_relative_sd=REL_SD,
    versions=dict(numpy=np.__version__, pandas=pd.__version__, scipy=__import__("scipy").__version__, python=sys.version.split()[0]),
    band_thresholds=dict(low_below=round(t_lo, 2), high_from=round(t_hi, 2), watch_line="low_below", act_now_line="high_from"),
    level_rule=dict(high=f"band_stability >= {STAB_HIGH} and not key_input_imputed", low=f"band_stability < {STAB_LOW} or exposure_imputed", medium="otherwise"),
    definitions=dict(
        band_stability=f"share of {N_PERT} weight re-draws (Dirichlet, each weight's relative SD {REL_SD}, seed {SEED}; top-level E/S/C weights and the weights of every term inside E, S and C) in which the district keeps its band under the shipped fixed thresholds. Measures sensitivity to the weighting, not forecast uncertainty.",
        margin="score points to the nearest band threshold (Watch line = low_below, Act now line = high_from)",
        model_agreement=f"agree = same sign (or both within {AGREE_ZERO} pp of zero) and within {AGREE_DIST} pp, model shock (expected_yield_shock_pct) vs past-ENSO-years analog shock (expected_yield_shock_analog_pct); null for the neutral phase (analog is 0 by construction) or if either is missing",
        data_flags="(absent field = none / false / ensemble) imputed_terms / missing_terms of the score; exposure_imputed = consumption-side district, satellite-estimated rainfall history, or (rabi) neighbour-estimated yield shock; key input imputed = exported risk[key].imputed (exposure imputed or imputed inputs >= 25 % of the score weight)",
        level="see level_rule", reasons=f"<= 3 template sentences (stability always; imputation note if key input imputed; distance to line if margin <= {MARGIN_SHOW}; model disagreement)"),
    season_note=SEASON_NOTE, action_formulas=FORMULAS,
    scenario_keys=KEYS, n_districts=len(DIST),
    note="Entries exist only for district-keys with a band (no_data keys are omitted).",
)

OUT = {"meta": META, "districts": DIST}


def dump(o, with_formula):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


# per-entry formula only if it fits the size budget
sz_plain = len(dump(OUT, False).encode("utf-8")) / 1e6
log(f"size without per-entry formula {sz_plain:.2f} MB")
sz_with = None
if sz_plain < SIZE_BUDGET_MB:
    fam = {k: (v if isinstance(v, str) else None) for k, v in FORMULAS.items()}
    est_extra = sum(ACTION_KEYS.get(k, 0) * len(json.dumps(FORMULAS[k] if isinstance(FORMULAS[k], str) else FORMULAS[k]["kharif"])) for k in FORMULAS) / 1e6
    sz_with = sz_plain + est_extra
    if sz_with < SIZE_BUDGET_MB:
        for rows in DIST.values():
            for s, r in rows.items():
                for k_, e in r["actions_why"].items():
                    f = FORMULAS[k_]
                    e["formula"] = f if isinstance(f, str) else f[KINDS[s]]
        META["formula_placement"] = "per entry (and in action_formulas)"
    else:
        META["formula_placement"] = "meta.action_formulas only (per-entry formula would exceed the size budget)"
else:
    META["formula_placement"] = "meta.action_formulas only (file would exceed the size budget)"

# ───────────────────────── 7. automated assertions ─────────────────────────
NUM = re.compile(r"(?<![A-Za-z\-\d.,])([+−])?(\d[\d,]*(?:\.\d+)?)")


def tokens(txt):
    out = []
    for m in NUM.finditer(txt):
        v = float(m.group(2).replace(",", ""))
        out.append(-v if m.group(1) == "−" else v)
    return out


def near(v, allowed):
    return any(abs(v - a) < 1e-9 for a in allowed)


N_SENT = 0; BAD_TOK = []
CONST = {float(N_PERT), 26.0, 20.0, 30.0, 0.67, 15.0, 49.0}
for lg, rows in DIST.items():
    rec_all = DI[int(lg)]
    for s, r in rows.items():
        rec = rec_all["risk"][s]; c = r["confidence"]
        allowed = {float(N_PERT), round(100 * c["band_stability"]), c["margin"], 100 * (rec.get("imputed_share") or 0)}
        allowed |= {round(100 * (rec.get("imputed_share") or 0))}
        for v in (rec.get("expected_yield_shock_pct"), rec.get("expected_yield_shock_analog_pct")):
            if v is not None:
                allowed |= {v, abs(v)}
        for t in c["reasons"]:
            N_SENT += 1
            for v in tokens(t):
                if not near(v, allowed):
                    BAD_TOK.append((lg, s, t, v))
        for k_, e in r["actions_why"].items():
            N_SENT += 1
            allowed_a = set(CONST)
            for v in e["inputs"].values():
                if isinstance(v, (int, float)):
                    allowed_a |= {float(v), abs(float(v))}
            allowed_a |= {abs(x) for x in allowed_a}
            # neutral-shock style inputs appear signed; shocks are printed signed
            for v in tokens(e["why"]):
                if not near(v, allowed_a):
                    BAD_TOK.append((lg, s, e["why"], v))
log(f"numeric-token audit: {N_SENT} sentences, {len(BAD_TOK)} tokens not in the district's inputs", BAD_TOK[:5])
assert not BAD_TOK

# input-vs-record cross-check (values shown in actions_why equal the exported district record where the record carries them)
XC = 0; XBAD = []
for lg, rows in DIST.items():
    d = DI[int(lg)]
    for s, r in rows.items():
        rec = d["risk"][s]; w = r["actions_why"]
        def eq(name, got, want, tol=0.0):
            global XC
            XC += 1
            if want is None or abs(float(got) - float(want)) > tol + 1e-9:
                XBAD.append((lg, s, name, got, want))
        if "grain_preposition_t" in w:
            eq("self_suff_pct", w["grain_preposition_t"]["inputs"]["self_suff_pct"], 100 * d["food_balance"]["self_sufficiency"], 0.51)
            eq("population", w["grain_preposition_t"]["inputs"]["population"], d["population_2026"])
            eq("shock", w["grain_preposition_t"]["inputs"]["shock_pct"], rec["expected_yield_shock_pct"], 0.0)
        if "pulses_preposition_t" in w and KINDS[s] == "kharif":
            eq("pulses_shock", w["pulses_preposition_t"]["inputs"]["pulses_shock_pct"], rec["shock_by_group"]["pulses"])
            eq("pulses_prod", w["pulses_preposition_t"]["inputs"]["pulses_t"], d["crops"]["groups"]["pulses"]["prod_t"])
        if "anganwadi_children" in w:
            eq("u5", w["anganwadi_children"]["inputs"]["u5_children"], d["children_u5_est"])
            n6, n5 = d["nutrition"]["nfhs6"]["stunting"], d["nutrition"]["nfhs5"]["stunting"]
            eq("stunting", w["anganwadi_children"]["inputs"]["stunting_pct"], n6 if n6 is not None else n5, 0.051)
        if "women_anaemia_target" in w:
            n6, n5 = d["nutrition"]["nfhs6"]["women_anaemia"], d["nutrition"]["nfhs5"]["women_anaemia"]
            eq("women_anaemia", w["women_anaemia_target"]["inputs"]["anaemia_pct"], n6 if n6 is not None else n5, 0.051)
        if "seed_bank_ha" in w and KINDS[s] == "kharif":
            eq("gca", w["seed_bank_ha"]["inputs"]["cropped_area_ha"], d["crops"]["gross_cropped_area_ha"], 0.51)
            eq("rainfed", w["seed_bank_ha"]["inputs"]["rainfed_pct"], 100 * d["crops"]["rainfed_share"], 0.51)
        if "protective_irrigation_ha" in w:
            eq("irrigated", w["protective_irrigation_ha"]["inputs"]["irrigated_pct"], 100 * d["crops"]["irrigated_share"], 0.51)
        if "groundwater_budget_flag" in w:
            eq("gw", w["groundwater_budget_flag"]["inputs"]["gw_index"], d["groundwater"]["stress_idx"], 0.0051)
        if "pmfby_gap_farmers" in w:
            eq("pmfby", w["pmfby_gap_farmers"]["inputs"]["insured_est"], d["crops"]["pmfby_farmers"] / 2, 0.51)
        if "grain_preposition_t" in w and KINDS[s] == "rabi":
            eq("rabi_output", w["grain_preposition_t"]["inputs"]["rabi_output_t"], d["season_context"]["rabi"]["foodgrain_prod_t"], 0.51)
log(f"input-vs-record cross-check: {XC} comparisons, {len(XBAD)} mismatches", XBAD[:5])
assert not XBAD

txt = dump(OUT, True)
assert "NaN" not in txt and "Infinity" not in txt
SIZE_MB = len(txt.encode("utf-8")) / 1e6
(ART / "band_confidence.json").write_text(txt, encoding="utf-8")
log(f"wrote artifacts/band_confidence.json {SIZE_MB:.2f} MB; districts {len(DIST)}; formula placement: {META['formula_placement']}")
if len(sys.argv) > 1:                                          # optional: dump run statistics to a scratch file
    json.dump(dict(self=SELF, levels=LEVELS, level_by_band={s: {f"{b}|{lv}": n for (b, lv), n in v.items()} for s, v in LB.items()}, action_keys=ACTION_KEYS, size_mb=SIZE_MB,
                   n_sent=N_SENT, xc=XC, chk_n=chk_n), open(sys.argv[1], "w"))

# ───────────────────────── 8. report ─────────────────────────
def pct(n, tot):
    return f"{100 * n / tot:.0f}%" if tot else "-"


L = ["# 19 - Confidence in the band and reasons for the actions", "",
     f"Generated {META['generated']} by `pipeline/19_confidence.py`; output `artifacts/band_confidence.json` ({SIZE_MB:.1f} MB, {len(DIST)} districts, {len(KEYS)} scenario keys).", "",
     "## Definitions (pre-registered in the script header)", "",
     f"- **band_stability**: share of {N_PERT} weight re-draws (Dirichlet, relative SD {REL_SD} on every weight, seed {SEED}, the scheme of `14_bench_risk_rain.py`) in which the district keeps its band under the shipped fixed thresholds (Watch line {t_lo:.2f}, Act now line {t_hi:.2f}).",
     "- **margin**: score points to the nearest of the two lines.",
     f"- **model_agreement**: `agree` if the model shock and the past-ENSO-years analog shock have the same sign (or both within {AGREE_ZERO} pp of zero) and differ by at most {AGREE_DIST} pp; null for the neutral phase (analog is 0 by construction) or when either is missing. Not part of `level`.",
     "- **data_flags**: imputed and missing terms of the score. Key input imputed = exported `risk[key].imputed`; exposure imputed = consumption-side district, satellite-estimated rainfall history, or neighbour-estimated rabi shock.",
     f"- **level**: high if stability >= {STAB_HIGH} and no key input imputed; low if stability < {STAB_LOW} or exposure imputed; otherwise medium.",
     f"- **reasons**: at most 3 template sentences (stability; imputation note; distance to the line when margin <= {MARGIN_SHOW}; model disagreement).",
     "- **actions_why**: one template sentence per action with a non-zero quantity, with the numbers and (in meta) the formula taken from `04_risk.py`; each quantity is recomputed from these inputs and matches the shipped value.", "",
     "## Season note from the benchmark (read from `artifacts/benchmarks/risk_score.json`)", ""]
for nm, v in SEASON_NOTE.items():
    L.append(f"- **{nm}**: {v['text']} Base rate of hit district-years {v['base_rate_bad_district_years']:.2f}; capture 95% CI {v['top_fifth_capture_ci95']}; AUC 95% CI {v['auc_ci95']}.")
L += ["", f"Caveat carried with the note: {BM['oos_audit']['verdict']}", "", "## Counts by confidence level (districts with a band)", "",
      "| scenario | scored | high | medium | low | Act now | Watch | Low risk |", "|---|---|---|---|---|---|---|---|"]
for s in KEYS:
    tl = sum(LEVELS[s].values())
    L.append(f"| {s} | {tl} | {LEVELS[s].get('high', 0)} | {LEVELS[s].get('medium', 0)} | {LEVELS[s].get('low', 0)} | {BANDS[s].get('high', 0)} | {BANDS[s].get('medium', 0)} | {BANDS[s].get('low', 0)} |")
L += ["", "## Level by band", "", "| scenario | band | high | medium | low |", "|---|---|---|---|---|"]
for s in KEYS:
    for b in ("high", "medium", "low"):
        L.append(f"| {s} | {BAND_TXT[b]} | " + " | ".join(str(LB[s].get((b, lv), 0)) for lv in ("high", "medium", "low")) + " |")
L += ["", "## Action keys with reasons", "", "| action | entries | formula source |", "|---|---|---|"]
for k_, n_ in sorted(ACTION_KEYS.items()):
    L.append(f"| {k_} | {n_} | read from 04_risk.py section 7; quantity reproduced exactly |")
# examples
pick = []
for s in ("kharif_2027:current", "rabi_2026_27:current"):
    for lv in ("high", "medium", "low"):
        for lg, rows in DIST.items():
            if s in rows and rows[s]["confidence"]["level"] == lv:
                pick.append((lg, s)); break
L += ["", "## Examples", ""]
for lg, s in pick:
    d = DI[int(lg)]; r = DIST[lg][s]
    L += [f"**{d['district']}, {d['state']} (lgd {lg}), {s}**: band {d['risk'][s]['band']}, score {d['risk'][s]['score']}, level {r['confidence']['level']}, stability {r['confidence']['band_stability']}, margin {r['confidence']['margin']}",
          "", "```json", json.dumps(r["confidence"], ensure_ascii=False, indent=1), "```"]
    k0 = next(iter(r["actions_why"]), None)
    if k0:
        L += ["", f"`{k0}`: {r['actions_why'][k0]['why']}", ""]
L += ["", "## Checks run", "",
      "- Reproduction of the shipped score (all 10 keys, shipped weights): max abs error vs in-memory 04_risk score " + ", ".join(f"{v['max_abs_err_vs_pipeline']}" for v in SELF['reproduction'].values()) + "; vs districts.json (1-decimal rounding) <= 0.05; bands identical.",
      f"- {chk_n} action quantities recomputed from the stated formula and inputs: all equal the shipped integers.",
      f"- {N_SENT} reason / why sentences: every numeric token equals a value in that district's confidence block, record or inputs (0 failures); {XC} input-vs-record comparisons (0 mismatches).",
      "- No NaN / Infinity in the JSON (`allow_nan=False`).", "",
      "## Limitations", "",
      "- Weight perturbation measures how sensitive the band is to the *weighting* of the score terms. It is not forecast uncertainty: a district can be 100% stable and still be wrong about the harvest, because every draw uses the same shock, rainfall and structure inputs.",
      "- Stability is bounded below by the geometry of the thresholds: districts near a line are less stable by construction; `margin` shows the same thing in score points.",
      "- Percentile references and thresholds are held fixed in the perturbation (as in 14); only the weights move.",
      "- The consumption-side sensitivity formula (0.5/0.5) is not perturbed, as in 14.",
      "- The hindcast behind the season note is an upper bound of skill (weather known, in-sample sensitivity); it says the ranking points the right way, not that the forecast is right.",
      "- `model_agreement` compares two shock estimates that share inputs; agreement is not independent confirmation. The LightGBM-driven ensemble has an analog weight of 0.",
      "- `women_anaemia_target` uses a fixed 0.26 factor (women 15-49 share) from the code and SCHEMA.md, not a district value.",
      "- `no_data` district-keys have no entry."]
(ART / "reports").mkdir(exist_ok=True)
(ART / "reports" / "19_confidence.md").write_text("\n".join(L) + "\n", encoding="utf-8")
log("report written")
