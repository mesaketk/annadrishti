"""11_bench_yield.py - benchmark of the expected-yield-shock models (EVAL_PLAN sections 2 and 4), kharif + rabi.

Reads  : artifacts/_ml_loyo_preds_v7.parquet, _ml_loyo_preds_rabi_v7.parquet   (shipped leave-one-year-out predictions)
         artifacts/_ml_panel_v7.parquet, _ml_panel_rabi_v7.parquet             (feature panels, v7)
         artifacts/_rain_v7.pkl (via rain_v7.load), crops_latest.parquet (rainfed share for the kharif analog)
Writes : artifacts/benchmarks/yield_kharif.json, yield_rabi.json, artifacts/reports/11_bench_yield.md

What it does
  * Baselines B0 (predict 0) B1 persistence B2 district climatology B3 rain-only (district slope shrunk to state) B4 state mean.
  * Split (a) LOYO: shipped predictions as-is (baselines trained the same way: all years except Y and Y+1).
  * Split (b) forward-chaining (headline): test year Y in 2010..2024, everything trained on years < Y only. LightGBM = same
    hyper-parameters / features / 3 seeds / early-stopping scheme as 04b (copied, not changed). Analog member recomputed per fold with
    years < Y only (betas, neutral-year anomaly means; pooled El Nino response already uses events before Y). Ensemble = 1/MAE weights
    (as shipped) fitted on out-of-sample predictions of the training years only (inner leave-one-year-out inside years < Y, 1 seed).
  * Metrics, block bootstrap over test years (1000, seed 11), nested NNLS stacking + pre-registered gate (EVAL_PLAN s.4),
    leakage audit, forward-mode feature-group ablation (1 seed).

Run: cd pipeline && python3 11_bench_yield.py            (about 30-60 min; --quick = smoke test, writes nothing)
"""
from __future__ import annotations
import argparse, json, math, platform, sys, time, warnings
from pathlib import Path
import numpy as np
import pandas as pd
import scipy, sklearn
import lightgbm as lgb
from scipy.stats import spearmanr, rankdata

warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ART, enso_phase_by_monsoon_year
import rain_v7

ap = argparse.ArgumentParser()
ap.add_argument("--quick", action="store_true", help="smoke test: 3 test years, 40 bootstrap draws, nothing written")
ARGS = ap.parse_args()
T0 = time.time()
BENCH = ART / "benchmarks"
REPORT = ART / "reports" / "11_bench_yield.md"
FWD_YEARS = list(range(2010, 2025)) if not ARGS.quick else [2022, 2023, 2024]
N_BOOT = 1000 if not ARGS.quick else 40
BOOT_SEED = 11
SEEDS = (7, 11, 19)                       # same 3 seeds as 04b
ABL_SEED = 7
BAD = -10.0
SHOCK_CLIP, BETA_CLIP, G_FLOOR = (-45.0, 10.0), (-40.0, 15.0), 0.5
BETA_CLIP = (-40.0, 15.0)
SHOCK_CLIP = (-45.0, 10.0)
DEFICIT_YEARS = [2002, 2004, 2009, 2012, 2014, 2015, 2023]
STRONG_YEARS = [2002, 2009, 2015]
OND_STATES = {"Tamil Nadu", "Puducherry"}
YRS_ALL = np.arange(2000, 2025)
YI = {int(y): k for k, y in enumerate(YRS_ALL)}


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


# ── LightGBM: identical to 04b (hyper-parameters, validation-year early stopping, categorical state) ────────────────────────
LGB_PARAMS = dict(objective="huber", alpha=15.0, learning_rate=0.04, num_leaves=15, min_child_samples=60, subsample=0.8, subsample_freq=1,
                  colsample_bytree=0.8, reg_lambda=5.0, n_estimators=800, verbose=-1, n_jobs=-1, random_state=7)
V7_FEATS = ["rain_trend_pct_decade", "normal_now_mm", "normal_shift_pct", "elnino_consistency"]
K_FEATS = ["jjas_anomaly_pct", "ond_anomaly_pct", "main_anom_pct", "dry_spells", "onset_day", "tmax_jjas_anom", "tmax_febmar_anom",
           "oni_jja_son", "prev_year_ydev", "irrigated_share", "simpson_div", "top_crop_share", "small_marginal_share",
           "gw_stress_idx", "state", "main_season_ond", "lat", "lon"] + V7_FEATS
R_FEATS = ["ond_anomaly_pct", "tmax_febmar_anom", "jjas_anomaly_pct", "oni_ndj", "prev_kharif_dev", "prev_rabi_dev", "irrigated_share",
           "gw_stress_idx", "small_marginal_share", "top_crop_share", "rabi_share", "state", "lat", "lon"] + V7_FEATS

GROUPS = {
    "kharif": {
        "rain": ["jjas_anomaly_pct", "ond_anomaly_pct", "main_anom_pct", "dry_spells", "onset_day"],
        "temperature": ["tmax_jjas_anom", "tmax_febmar_anom"],
        "enso_oni": ["oni_jja_son"],
        "lagged_deviation": ["prev_year_ydev"],
        "static_structure": ["irrigated_share", "small_marginal_share", "gw_stress_idx", "top_crop_share", "simpson_div", "main_season_ond", "state", "lat", "lon"],
        "v7_rain_trend": V7_FEATS,
    },
    "rabi": {
        "rain": ["ond_anomaly_pct", "jjas_anomaly_pct"],
        "temperature": ["tmax_febmar_anom"],
        "enso_oni": ["oni_ndj"],
        "lagged_deviation": ["prev_kharif_dev", "prev_rabi_dev"],
        "static_structure": ["irrigated_share", "gw_stress_idx", "small_marginal_share", "top_crop_share", "rabi_share", "state", "lat", "lon"],
        "v7_rain_trend": V7_FEATS,
    },
}

R7 = rain_v7.load()
R_LI = {int(l): i for i, l in enumerate(R7["lgd"])}
_RC: dict = {}


def r7_resp(season, phase, cutoff):
    k = (season, phase, cutoff)
    if k not in _RC:
        _RC[k] = rain_v7.resp(R7, season, phase, cutoff)
    return _RC[k]


# ── seasons ───────────────────────────────────────────────────────────────────────────────────────────────────────────────
class Season:
    pass


def _eff(M, a, b, mina=3, minb=3):
    A, B = M[:, a], M[:, b]
    na, nb = np.isfinite(A).sum(1), np.isfinite(B).sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        e = np.nanmean(A, 1) - np.nanmean(B, 1)
    return np.where((na >= mina) & (nb >= minb), e, np.nan)


def _impute(b, state_of):
    b = b.copy(); sm = pd.Series(b).groupby(state_of).agg(["median", "count"]); nat = np.nanmedian(b)
    for i in np.where(~np.isfinite(b))[0]:
        s_ = state_of[i]
        b[i] = sm.loc[s_, "median"] if s_ in sm.index and sm.loc[s_, "count"] >= 3 else nat
    return b


def make_kharif():
    S = Season(); S.name = "kharif"; S.feats = K_FEATS
    P = pd.read_parquet(ART / "_ml_panel_v7.parquet"); P["state"] = P.state.astype(str)
    S.states = sorted(P.state.unique())
    S.D = P.dropna(subset=["ydev_pct"]).reset_index(drop=True)
    S.loyo_path = ART / "_ml_loyo_preds_v7.parquet"; S.loyo_years = list(range(2003, 2025))
    S.prev, S.rainx = "prev_year_ydev", "main_anom_pct"
    phase = enso_phase_by_monsoon_year()
    LG = sorted(P.lgd.unique()); LI = {l: i for i, l in enumerate(LG)}
    one = P.drop_duplicates("lgd").set_index("lgd")
    STATE_OF = one.state.reindex(LG).values
    IS_OND = one.main_season_ond.reindex(LG).values.astype(bool)
    DEVM = np.full((len(LG), len(YI)), np.nan); AM = np.full((len(LG), len(YI)), np.nan)
    for r in P[["lgd", "year", "ydev_pct", "main_anom_pct"]].itertuples():
        DEVM[LI[r.lgd], YI[r.year]] = r.ydev_pct; AM[LI[r.lgd], YI[r.year]] = r.main_anom_pct
    cy_ = pd.read_parquet(ART / "crops_latest.parquet"); cy_["lgd"] = cy_.lgd.astype(int)
    rain = cy_.set_index("lgd").rainfed_share.reindex(LG).values.astype(float)
    sm_ = pd.Series(rain).groupby(STATE_OF).median()
    rain = np.where(np.isfinite(rain), rain, pd.Series(STATE_OF).map(sm_).values)
    rain = np.where(np.isfinite(rain), rain, np.nanmedian(rain))
    MULT = 0.4 + 0.6 * rain
    RIX = np.array([R_LI[l] for l in LG])
    EL = np.array([phase.get(int(y)) == "El Niño" for y in YRS_ALL]); NE = np.array([phase.get(int(y)) == "Neutral" for y in YRS_ALL])
    DE = np.isin(YRS_ALL, DEFICIT_YEARS)

    def pooled_main(ph, cutoff):
        return np.where(IS_OND, r7_resp("ond", ph, cutoff)["pooled"][RIX], r7_resp("jjas", ph, cutoff)["pooled"][RIX])

    def inc_main(ph, cutoff):
        return np.where(IS_OND, r7_resp("ond", ph, cutoff)["label"][RIX], r7_resp("jjas", ph, cutoff)["label"][RIX]) == "inconsistent"

    def analog(Y, keep_years):
        """analog shock (per D row of year Y) with betas / neutral means from the years in keep_years only (04b analog_fold + analog_shock)"""
        keep = np.isin(YRS_ALL, list(keep_years))
        el, ne, de = EL & keep, NE & keep, DE & keep; nde = ~DE & keep
        b_el = _eff(DEVM, np.where(el)[0], np.where(ne)[0]); b_de = _eff(DEVM, np.where(de)[0], np.where(nde)[0])
        b_el = np.where(np.isfinite(b_el), np.clip(b_el, *BETA_CLIP), np.nan); b_de = np.where(np.isfinite(b_de), np.clip(b_de, *BETA_CLIP), np.nan)
        beta = np.where(np.isfinite(b_el) & np.isfinite(b_de), (b_el + b_de) / 2, b_el)
        stm = pd.Series(beta).groupby(STATE_OF).agg(["median", "count"]); nat = np.nanmedian(beta)
        for i in np.where(~np.isfinite(beta))[0]:
            st = STATE_OF[i]; beta[i] = stm.loc[st, "median"] if st in stm.index and stm.loc[st, "count"] >= 3 else nat
        a_pl = pooled_main("elnino", Y)
        a_el = np.where(np.isfinite(a_pl), a_pl, np.nanmean(AM[:, np.where(el)[0]], 1)); a_ne = np.nanmean(AM[:, np.where(ne)[0]], 1)
        denom = np.minimum(a_el - a_ne, -5.0); w = 1.0 if phase.get(Y) == "El Niño" else 0.0
        f = np.maximum(np.clip((AM[:, YI[Y]] - a_ne) / denom, 0, 2), np.where(IS_OND, 0.0, G_FLOOR) * w)
        sh = np.clip(beta * f * MULT, *SHOCK_CLIP)
        li = S.D.loc[S.D.year == Y, "lgd"].map(LI).values
        return sh[li]

    def inc(Y):
        ph = phase.get(Y)
        n = int((S.D.year == Y).sum())
        if ph not in ("El Niño", "La Niña"):
            return np.zeros(n, bool)
        li = S.D.loc[S.D.year == Y, "lgd"].map(LI).values
        return inc_main("elnino" if ph == "El Niño" else "lanina", Y)[li]
    S.analog, S.inc = analog, inc
    return S


def make_rabi():
    S = Season(); S.name = "rabi"; S.feats = R_FEATS
    P = pd.read_parquet(ART / "_ml_panel_rabi_v7.parquet"); P["state"] = P.state.astype(str)
    S.states = sorted(P.state.unique())
    S.D = P.dropna(subset=["ydev_pct"]).reset_index(drop=True)
    S.loyo_path = ART / "_ml_loyo_preds_rabi_v7.parquet"; S.loyo_years = list(range(2003, 2025))
    S.prev, S.rainx = "prev_rabi_dev", "ond_anomaly_pct"
    ph = enso_phase_by_monsoon_year()
    LG = sorted(P.lgd.unique()); LI = {l: i for i, l in enumerate(LG)}
    ST_OF = P.drop_duplicates("lgd").set_index("lgd").state.reindex(LG).values
    DEVR = np.full((len(LG), len(YI)), np.nan)
    for r in P[["lgd", "year", "ydev_pct"]].itertuples():
        DEVR[LI[r.lgd], YI[r.year]] = r.ydev_pct
    EL = np.array([ph.get(int(y)) == "El Niño" for y in YRS_ALL]); NE = np.array([ph.get(int(y)) == "Neutral" for y in YRS_ALL]); LA = np.array([ph.get(int(y)) == "La Niña" for y in YRS_ALL])
    RIX = np.array([R_LI[l] for l in LG])

    def analog(Y, keep_years):
        keep = np.isin(YRS_ALL, list(keep_years))
        el, ne, la = EL & keep, NE & keep, LA & keep
        cl_ = lambda x: np.where(np.isfinite(x), np.clip(x, *BETA_CLIP), np.nan)
        b_el = _impute(cl_(_eff(DEVR, np.where(el)[0], np.where(ne)[0])), ST_OF)
        b_la = _impute(cl_(_eff(DEVR, np.where(la)[0], np.where(ne)[0])), ST_OF)
        pY = ph.get(Y)
        sh = b_el if pY == "El Niño" else (b_la if pY == "La Niña" else np.zeros(len(LG)))
        li = S.D.loc[S.D.year == Y, "lgd"].map(LI).values
        return np.clip(sh, *SHOCK_CLIP)[li]

    def inc(Y):
        n = int((S.D.year == Y).sum()); p_ = ph.get(Y)
        if p_ not in ("El Niño", "La Niña"):
            return np.zeros(n, bool)
        li = S.D.loc[S.D.year == Y, "lgd"].map(LI).values
        return (r7_resp("ond", "elnino" if p_ == "El Niño" else "lanina", Y)["label"] == "inconsistent")[RIX[li]]
    S.analog, S.inc = analog, inc
    return S


# ── model fitting ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def to_X(S, df, feats):
    X = df[feats].copy()
    if "state" in feats:
        X["state"] = pd.Categorical(X["state"], categories=S.states)
    return X


def fit_lgbm(S, Dtr, feats, seed=7):
    yrs = np.array(sorted(Dtr.year.unique())); rng = np.random.default_rng(seed)
    val_y = set(rng.choice(yrs, size=max(2, len(yrs) // 6), replace=False))
    is_val = Dtr.year.isin(val_y).values
    mdl = lgb.LGBMRegressor(**{**LGB_PARAMS, "random_state": seed})
    cat = ["state"] if "state" in feats else "auto"
    mdl.fit(to_X(S, Dtr[~is_val], feats), Dtr.ydev_pct[~is_val], eval_set=[(to_X(S, Dtr[is_val], feats), Dtr.ydev_pct[is_val])], eval_metric="l1",
            categorical_feature=cat, callbacks=[lgb.early_stopping(60, verbose=False)])
    return mdl


# ── baselines ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
B3_K = 8.0        # shrinkage: weight of the district slope = n / (n + K)


def baselines(S, Dtr, Dte):
    """B0..B4 predictions for rows Dte, trained on rows Dtr only"""
    out = {"B0": np.zeros(len(Dte))}
    y = Dtr.ydev_pct.values
    # B1 persistence: coefficient through the origin on the previous year's deviation (train rows only); missing previous deviation -> 0
    pv = Dtr[S.prev].values; ok = np.isfinite(pv)
    coef = float((pv[ok] * y[ok]).sum() / (pv[ok] ** 2).sum())
    pt = Dte[S.prev].values
    out["B1"] = np.where(np.isfinite(pt), coef * pt, 0.0); out["_b1_coef"] = coef; out["_b1_missing"] = int((~np.isfinite(pt)).sum())
    # B2 district climatology (mean train deviation; district unseen -> state mean -> 0)
    dm = Dtr.groupby("lgd").ydev_pct.mean(); sm = Dtr.groupby("state").ydev_pct.mean()
    p2 = Dte.lgd.map(dm); p2 = p2.fillna(Dte.state.map(sm)).fillna(0.0)
    out["B2"] = p2.values
    # B3 rain-only: y = a_d + b_d * rain_anom, b_d shrunk to the state slope (within-district demeaned pooled OLS per state)
    xc = S.rainx
    tr = Dtr[["lgd", "state", xc, "ydev_pct"]].dropna(subset=[xc]).copy()
    tr["mx"] = tr.groupby("lgd")[xc].transform("mean"); tr["my"] = tr.groupby("lgd").ydev_pct.transform("mean")
    tr["xd"] = tr[xc] - tr.mx; tr["yd"] = tr.ydev_pct - tr.my
    tr["xy"] = tr.xd * tr.yd; tr["xx"] = tr.xd ** 2
    g_nat = tr.xy.sum() / max(tr.xx.sum(), 1e-9)
    sg = tr.groupby("state")[["xy", "xx"]].sum(); b_state = (sg.xy / sg.xx.clip(lower=1e-9));
    dg = tr.groupby("lgd").agg(xy=("xy", "sum"), xx=("xx", "sum"), n=("xy", "size"), mx=("mx", "first"), my=("my", "first"), state=("state", "first"))
    bs = dg.state.map(b_state).fillna(g_nat)
    bd = np.where(dg.xx > 1e-9, dg.xy / dg.xx.clip(lower=1e-9), np.nan)
    w = dg.n / (dg.n + B3_K)
    b = np.where(np.isfinite(bd), w * bd + (1 - w) * bs, bs)
    dg["b"] = b; dg["a"] = dg.my - dg.b * dg.mx
    xt = Dte[xc].values
    bb = Dte.lgd.map(dg.b).values; aa = Dte.lgd.map(dg.a).values
    bstate = Dte.state.map(b_state).fillna(g_nat).values
    # unseen district: state mean level with state slope applied to the anomaly (centred at 0)
    aa = np.where(np.isfinite(aa), aa, Dte.state.map(sm).fillna(0.0).values); bb = np.where(np.isfinite(bb), bb, bstate)
    out["B3"] = np.where(np.isfinite(xt), aa + bb * xt, aa)
    # B4 state mean of train years
    out["B4"] = Dte.state.map(sm).fillna(0.0).values
    return out


# ── metrics ───────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _auc_from_rank(score, bad):
    n1 = int(bad.sum()); n0 = len(bad) - n1
    if n1 == 0 or n0 == 0 or np.ptp(score) == 0:
        return 0.5
    r = rankdata(score)
    return float((r[bad].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def _recall(pred, bad, frac=0.2):
    if bad.sum() == 0:
        return float("nan")
    if np.ptp(pred) == 0:
        return frac
    k = int(math.ceil(frac * len(pred)))
    idx = np.argsort(pred, kind="stable")[:k]
    return float(bad[idx].sum() / bad.sum())


def rho_safe(p, y):
    if len(y) < 10 or np.ptp(p) == 0 or np.ptp(y) == 0:
        return 0.0
    return float(spearmanr(p, y)[0])


def metrics(y, p, yrs):
    """all metrics on identical rows (callers pass only the finite intersection)"""
    bad = y <= BAD
    per = {}
    for Y in np.unique(yrs):
        m = yrs == Y
        per[int(Y)] = dict(n=int(m.sum()), mae=float(np.mean(np.abs(y[m] - p[m]))), rho=rho_safe(p[m], y[m]) if m.sum() >= 30 else None)
    rh = [v["rho"] for v in per.values() if v["rho"] is not None]
    return dict(n=int(len(y)), mae=float(np.mean(np.abs(y - p))), rmse=float(np.sqrt(np.mean((y - p) ** 2))), rho=rho_safe(p, y),
                mean_within_year_rho=float(np.mean(rh)) if rh else None, auc_bad=_auc_from_rank(-p, bad), recall_top20=_recall(p, bad),
                bad_rate=float(bad.mean())), per


def add_skill(mm, mae0):
    for k, v in mm.items():
        v["skill_vs_B0"] = float(1 - v["mae"] / mae0)


# ── block bootstrap over test years ───────────────────────────────────────────────────────────────────────────────────────
def bootstrap(F, models, comps, B=N_BOOT, seed=BOOT_SEED):
    """F: DataFrame with year, actual and a column per model. comps: list of (name, a, b) -> diff = metric(a) - metric(b).
    Resamples test years with replacement; metrics on the concatenated rows of the drawn years."""
    yrs = np.array(sorted(F.year.unique())); rng = np.random.default_rng(seed)
    y_by = {Y: F.actual.values[F.year.values == Y] for Y in yrs}
    p_by = {m: {Y: F[m].values[F.year.values == Y] for Y in yrs} for m in models}
    rho_y = {m: {Y: (rho_safe(p_by[m][Y], y_by[Y]) if len(y_by[Y]) >= 30 else np.nan) for Y in yrs} for m in models}
    keys = ["mae", "rho", "rho_year", "auc", "skill"]
    draws = {m: {k: np.empty(B) for k in keys} for m in models}
    for b in range(B):
        pick = yrs[rng.integers(0, len(yrs), len(yrs))]
        y = np.concatenate([y_by[Y] for Y in pick]); bad = y <= BAD
        mae0 = np.mean(np.abs(y))
        for m in models:
            p = np.concatenate([p_by[m][Y] for Y in pick])
            mae = np.mean(np.abs(y - p))
            draws[m]["mae"][b] = mae; draws[m]["skill"][b] = 1 - mae / mae0
            draws[m]["rho"][b] = rho_safe(p, y)
            draws[m]["auc"][b] = _auc_from_rank(-p, bad)
            ry = np.array([rho_y[m][Y] for Y in pick]); ry = ry[np.isfinite(ry)]
            draws[m]["rho_year"][b] = float(ry.mean()) if len(ry) else 0.0
    ci = lambda a: [float(np.percentile(a, 5)), float(np.percentile(a, 95))]
    single = {m: {k: ci(draws[m][k]) for k in keys} for m in models}
    out = []
    for name, a, b_ in comps:
        row = {"comparison": name, "a": a, "b": b_}
        for k in keys:
            d = draws[a][k] - draws[b_][k]
            lo, hi = ci(d)
            row[k] = dict(diff=float(np.nan), ci90=[lo, hi], significant=bool(lo > 0 or hi < 0))
        out.append(row)
    return single, out


# ── per-season run ────────────────────────────────────────────────────────────────────────────────────────────────────────
def nnls_w(y, a, l):
    """weights (w_analog, 1 - w_analog), NNLS with sum 1 for two members: closed form clip(sum((y-l)(a-l)) / sum((a-l)^2), 0, 1)"""
    ok = np.isfinite(y) & np.isfinite(a) & np.isfinite(l)
    y, a, l = y[ok], a[ok], l[ok]
    den = float(((a - l) ** 2).sum())
    wa = 0.0 if den <= 0 else float(np.clip(((y - l) * (a - l)).sum() / den, 0.0, 1.0))
    return wa, 1.0 - wa


def inv_mae_w(y, a, l):
    ok = np.isfinite(y) & np.isfinite(a) & np.isfinite(l)
    ma, ml = np.mean(np.abs(y[ok] - a[ok])), np.mean(np.abs(y[ok] - l[ok]))
    wa = (1 / ma) / (1 / ma + 1 / ml)
    return float(wa), float(1 - wa)


def ens_halve(a, l, wa, wl, inc):
    w = np.where(inc, 0.5 * wa, wa)
    num = np.where(np.isfinite(a), a * w, 0.0) + np.where(np.isfinite(l), l * wl, 0.0)
    den = np.where(np.isfinite(a), w, 0.0) + np.where(np.isfinite(l), wl, 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(den > 0, num / den, np.nan)


def inner_history(S, Y):
    """out-of-sample (analog, lgbm 1 seed) predictions for every year y < Y, produced with years < Y only: model for y trained on years < Y except y, y+1;
    analog betas from years < Y except y. Used to fit the ensemble / stacking weights for test year Y without touching Y or later."""
    D = S.D; ys, as_, ls = [], [], []
    for y in sorted(D.year[D.year < Y].unique()):
        tr = D[(D.year < Y) & (D.year != y) & (D.year != y + 1)]
        if tr.year.nunique() < 3:
            continue
        te = D[D.year == y]
        a = S.analog(int(y), [k for k in range(2000, Y) if k != y])
        l = fit_lgbm(S, tr, S.feats, ABL_SEED).predict(to_X(S, te, S.feats))
        ys.append(te.ydev_pct.values); as_.append(a); ls.append(l)
    return np.concatenate(ys), np.concatenate(as_), np.concatenate(ls)


def run_season(S):
    D = S.D
    log(f"=== {S.name}: panel rows with target {len(D)}, years {D.year.min()}-{D.year.max()}")
    sh = pd.read_parquet(S.loyo_path)
    assert len(sh) == len(D) and (sh.lgd.values == D.lgd.values).all() and (sh.year.values == D.year.values).all() and np.allclose(sh.actual.values, D.ydev_pct.values), "shipped LOYO rows != panel rows"
    # ---- reproduction of the shipped 04b numbers (all rows, as in the report) ------------------------------------------------
    repro = {}
    for k in ("pred_lgbm", "pred_analog", "pred_ensemble"):
        ok = np.isfinite(sh[k].values)
        repro[k] = dict(n=int(ok.sum()), mae=float(np.mean(np.abs(sh.actual.values[ok] - sh[k].values[ok]))), rho=float(spearmanr(sh[k].values[ok], sh.actual.values[ok])[0]))
    repro["zero_mae"] = float(np.mean(np.abs(sh.actual.values)))
    # ---- LOYO baselines ---------------------------------------------------------------------------------------------------------
    cols = ["B0", "B1", "B2", "B3", "B4"]
    L = sh[["lgd", "year", "actual", "pred_analog", "pred_lgbm", "pred_ensemble"]].rename(columns={"pred_analog": "analog", "pred_lgbm": "lgbm", "pred_ensemble": "ens_shipped"}).copy()
    L["state"] = D.state.values
    for c in cols:
        L[c] = np.nan
    b1c = {}
    for Y in S.loyo_years:
        te = D.index[D.year == Y]
        if len(te) == 0:
            continue
        Dtr = D[(D.year != Y) & (D.year != Y + 1)]
        bl = baselines(S, Dtr, D.loc[te])
        for c in cols:
            L.loc[te, c] = bl[c]
        b1c[Y] = bl["_b1_coef"]
    # nested stacking in LOYO: weights for Y from other years' shipped OOS predictions (Y itself excluded)
    L["stack"] = np.nan; stack_w_loyo = {}
    for Y in S.loyo_years:
        m = (L.year != Y).values; te = (L.year == Y).values
        wa, wl = nnls_w(L.actual.values[m], L.analog.values[m], L.lgbm.values[m]); stack_w_loyo[Y] = wa
        L.loc[te, "stack"] = np.where(np.isfinite(L.analog.values[te]), wa * L.analog.values[te] + wl * L.lgbm.values[te], L.lgbm.values[te])
    # ---- forward chaining ----------------------------------------------------------------------------------------------------------
    parts = []; w_fwd = {}; iters = {}
    for Y in FWD_YEARS:
        te = D.index[D.year == Y]
        Dtr = D[D.year < Y]
        Dte = D.loc[te]
        bl = baselines(S, Dtr, Dte)
        a = S.analog(Y, [k for k in range(2000, Y)])
        ms = [fit_lgbm(S, Dtr, S.feats, sd) for sd in SEEDS]
        l = np.mean([m_.predict(to_X(S, Dte, S.feats)) for m_ in ms], 0)
        hy, ha, hl = inner_history(S, Y)
        w_inv = inv_mae_w(hy, ha, hl); w_st = nnls_w(hy, ha, hl)
        e = ens_halve(a, l, w_inv[0], w_inv[1], S.inc(Y))
        st = np.where(np.isfinite(a), w_st[0] * a + w_st[1] * l, l)
        f = pd.DataFrame({"lgd": Dte.lgd.values, "year": Y, "actual": Dte.ydev_pct.values, "state": Dte.state.values, "analog": a, "lgbm": l, "ens_shipped": e, "stack": st, **{c: bl[c] for c in cols}}, index=te)
        parts.append(f)
        w_fwd[Y] = dict(inv_mae_analog=w_inv[0], inv_mae_lgbm=w_inv[1], nnls_analog=w_st[0], nnls_lgbm=w_st[1], n_history=int(len(hy)),
                        history_mae_analog=float(np.nanmean(np.abs(hy - ha))), history_mae_lgbm=float(np.nanmean(np.abs(hy - hl))), b1_coef=bl["_b1_coef"])
        iters[Y] = [int(m_.best_iteration_) for m_ in ms]
        log(f"[{S.name}] forward {Y}: n={len(te)} lgbm iters={iters[Y]} w_inv_analog={w_inv[0]:.2f} w_nnls_analog={w_st[0]:.2f}")
    Fw = pd.concat(parts)
    # ---- evaluation sets (same rows for every model) -------------------------------------------------------------------------
    models = ["B0", "B1", "B2", "B3", "B4", "analog", "lgbm", "ens_shipped", "stack"]
    fin = lambda df: np.isfinite(df[models].values).all(1) & np.isfinite(df.actual.values)
    L_ok = L[fin(L)]; F_ok = Fw[fin(Fw)]
    kf = set(zip(F_ok.lgd, F_ok.year)); L1024 = L_ok[[(l, y) in kf for l, y in zip(L_ok.lgd, L_ok.year)] & (L_ok.year >= FWD_YEARS[0]).values]
    kl = set(zip(L1024.lgd, L1024.year)); F_ok = F_ok[[(l, y) in kl for l, y in zip(F_ok.lgd, F_ok.year)]]
    sets = {"loyo_all": L_ok, "loyo_2010_2024": L1024, "forward": F_ok}
    if ARGS.quick:
        sets = {"loyo_all": L_ok[L_ok.year.isin(FWD_YEARS)], "loyo_2010_2024": L1024, "forward": F_ok}
    res = {"sets": {}}
    comps = [("lgbm vs B0", "lgbm", "B0"), ("lgbm vs B1 persistence", "lgbm", "B1"), ("lgbm vs B2 district climatology", "lgbm", "B2"), ("lgbm vs B3 rain-only", "lgbm", "B3"),
             ("lgbm vs B4 state mean", "lgbm", "B4"), ("lgbm vs analog", "lgbm", "analog"), ("shipped ensemble vs lgbm", "ens_shipped", "lgbm"),
             ("stacked vs shipped ensemble", "stack", "ens_shipped"), ("stacked vs lgbm", "stack", "lgbm")]
    for sname, df in sets.items():
        y = df.actual.values; yrs = df.year.values
        mm, per = {}, {}
        for m in models:
            mm[m], per[m] = metrics(y, df[m].values, yrs)
        add_skill(mm, mm["B0"]["mae"])
        single, boot = bootstrap(df, models, comps)
        # fill point estimates of the diffs
        for row in boot:
            for k, key in (("mae", "mae"), ("rho", "rho"), ("rho_year", "mean_within_year_rho"), ("auc", "auc_bad"), ("skill", "skill_vs_B0")):
                row[k]["diff"] = float(mm[row["a"]][key] - mm[row["b"]][key]) if mm[row["a"]][key] is not None and mm[row["b"]][key] is not None else None
        res["sets"][sname] = dict(n_rows=int(len(df)), years=[int(v) for v in sorted(df.year.unique())], metrics=mm, per_year=per, bootstrap_single_ci90=single, bootstrap_diffs=boot)
        log(f"[{S.name}] {sname}: n={len(df)} " + " | ".join(f"{m} mae {mm[m]['mae']:.2f} rho {mm[m]['rho']:.3f}" for m in ("B0", "B1", "B3", "analog", "lgbm", "ens_shipped", "stack")))
    # ---- stacking gate (EVAL_PLAN section 4, literal) ------------------------------------------------------------------------
    g = {}
    for sname in ("loyo_all", "forward"):
        mm = res["sets"][sname]["metrics"]
        ens, st = mm["ens_shipped"], mm["stack"]
        best_single_mae = min(mm["analog"]["mae"], mm["lgbm"]["mae"])
        c_mae = bool(st["mae"] <= ens["mae"] - 0.05); c_rho = bool(st["rho"] >= ens["rho"] + 0.01); c_cap = bool(st["mae"] <= best_single_mae + 0.05)
        g[sname] = dict(shipped_mae=ens["mae"], stacked_mae=st["mae"], shipped_rho=ens["rho"], stacked_rho=st["rho"], lgbm_mae=mm["lgbm"]["mae"], analog_mae=mm["analog"]["mae"],
                        best_single_mae=best_single_mae, delta_mae=st["mae"] - ens["mae"], delta_rho=st["rho"] - ens["rho"], cond_mae_improves_0p05=c_mae, cond_rho_improves_0p01=c_rho,
                        cond_not_worse_than_best_single_by_0p05=c_cap, split_pass=bool((c_mae or c_rho) and c_cap))
    verdict = bool(all(v["split_pass"] for v in g.values()))
    wa_f = np.array([w_fwd[Y]["nnls_analog"] for Y in FWD_YEARS]); wa_l = np.array([stack_w_loyo[Y] for Y in S.loyo_years])
    stacking = dict(rule="adopt if (pooled MAE <= shipped - 0.05 pp OR rho >= shipped + 0.01) in BOTH splits AND stacked MAE <= best single member MAE + 0.05 pp in both splits (EVAL_PLAN s.4)",
                    gate=g, adopt=verdict,
                    nnls_weight_analog=dict(forward_mean=float(wa_f.mean()), forward_by_year={str(Y): w_fwd[Y]["nnls_analog"] for Y in FWD_YEARS},
                                            loyo_mean=float(wa_l.mean()), loyo_by_year={str(Y): stack_w_loyo[Y] for Y in S.loyo_years}),
                    inv_mae_weight_analog=dict(forward_mean=float(np.mean([w_fwd[Y]["inv_mae_analog"] for Y in FWD_YEARS])), forward_by_year={str(Y): w_fwd[Y]["inv_mae_analog"] for Y in FWD_YEARS}),
                    note="stacked = w*analog + (1-w)*lgbm (no analog-halving, rows with a missing analog use lgbm); shipped ensemble = 1/MAE weights with the analog weight halved where the ENSO response is inconsistent",
                    analog_weight_goes_to_zero=bool(wa_f.mean() < 0.02))
    res["stacking"] = stacking
    res["forward_weights"] = {str(Y): v for Y, v in w_fwd.items()}
    res["forward_lgbm_best_iterations"] = {str(Y): v for Y, v in iters.items()}
    res["loyo_b1_coef"] = {str(Y): v for Y, v in b1c.items()}
    # ---- leakage gap -----------------------------------------------------------------------------------------------------------
    gap = {}
    for m in ("lgbm", "ens_shipped", "analog", "stack", "B1", "B3"):
        a = res["sets"]["loyo_2010_2024"]["metrics"][m]; b = res["sets"]["forward"]["metrics"][m]
        gap[m] = dict(loyo_rho=a["rho"], forward_rho=b["rho"], gap_rho=a["rho"] - b["rho"], loyo_within_year_rho=a["mean_within_year_rho"], forward_within_year_rho=b["mean_within_year_rho"],
                      gap_within_year_rho=(a["mean_within_year_rho"] or 0) - (b["mean_within_year_rho"] or 0), loyo_mae=a["mae"], forward_mae=b["mae"],
                      flag_gt_0p10=bool((a["rho"] - b["rho"]) > 0.10))
    res["loyo_vs_forward_gap"] = gap
    # ---- ablation (forward, 1 seed, LightGBM only) -------------------------------------------------------------------------------
    keys = set(zip(F_ok.lgd, F_ok.year)); grp = {k: [f for f in v if f in S.feats] for k, v in GROUPS[S.name].items()}
    variants = {"full (1 seed)": []}
    for k, v in grp.items():
        variants[f"drop {k}"] = v
    variants["drop all climate (rain+temperature+ENSO+v7)"] = grp["rain"] + grp["temperature"] + grp["enso_oni"] + grp["v7_rain_trend"]
    variants["climate only (drop lagged+static)"] = grp["lagged_deviation"] + grp["static_structure"]
    abl = {}
    for name, drop in variants.items():
        parts = []
        feats = [f for f in S.feats if f not in drop]
        for Y in FWD_YEARS:
            Dtr = D[D.year < Y]; te = D[D.year == Y]
            p = fit_lgbm(S, Dtr, feats, ABL_SEED).predict(to_X(S, te, feats))
            parts.append(pd.DataFrame({"lgd": te.lgd.values, "year": Y, "actual": te.ydev_pct.values, "p": p}))
        A = pd.concat(parts); A = A[[(l, y) in keys for l, y in zip(A.lgd, A.year)]]
        mm, _ = metrics(A.actual.values, A.p.values, A.year.values)
        mm["skill_vs_B0"] = float(1 - mm["mae"] / res["sets"]["forward"]["metrics"]["B0"]["mae"])
        mm["dropped"] = drop; mm["n_features_left"] = len(feats)
        abl[name] = mm
        log(f"[{S.name}] ablation {name}: mae {mm['mae']:.2f} rho {mm['rho']:.3f} wy_rho {mm['mean_within_year_rho']:.3f}")
    base = abl["full (1 seed)"]
    for v in abl.values():
        v["delta_rho_vs_full"] = v["rho"] - base["rho"]; v["delta_mae_vs_full"] = v["mae"] - base["mae"]
    res["ablation_forward"] = abl
    res["reproduction_of_04b_loyo"] = repro
    res["n_baseline_b1_missing_prev_fallback0_forward"] = int(sum(np.sum(~np.isfinite(D.loc[D.year == Y, S.prev].values)) for Y in FWD_YEARS))
    res["panel"] = dict(rows_with_target=int(len(D)), districts=int(D.lgd.nunique()), years=[int(D.year.min()), int(D.year.max())])
    return res


# ── leakage table (hand-audited against 04b build_panel / run_rabi / rain_v7) ─────────────────────────────────────────────────
K_AUDIT = [
    ("jjas_anomaly_pct", "Sep Y (v7 moving baseline: only years < Y)", "OK: realised in-season weather (<= season end)", False),
    ("ond_anomaly_pct", "Dec Y", "BORDERLINE: Oct-Dec Y rain; for JJAS-main districts it falls at / after kharif harvest (Oct-Dec). Realised, not forecast", True),
    ("main_anom_pct", "Sep Y (JJAS-main) / Dec Y (OND-main: Tamil Nadu, Puducherry + 3 districts)", "OK for JJAS-main; OND-main = season end", False),
    ("dry_spells", "Sep Y", "OK: realised in-season", False),
    ("onset_day", "Jun-Jul Y", "OK", False),
    ("tmax_jjas_anom", "Sep Y; anomaly vs a fixed 2000-2024 normal", "OK in time; normal built from the whole period (includes years > Y): mild", True),
    ("tmax_febmar_anom", "Mar Y (kharif panel: before sowing); anomaly vs fixed 2000-2024 normal", "OK in time; whole-period normal: mild", True),
    ("oni_jja_son", "Nov Y (mean ONI JJA..SON of year Y)", "OK: <= season end; realised, not the forecast issued at sowing", False),
    ("prev_year_ydev", "Y-1 (Theil-Sen deviation of year Y-1, trend from years < Y-1)", "OK", False),
    ("irrigated_share", "crops_latest.parquet: latest-year / whole-period value", "STATIC WHOLE-PERIOD: built with data after Y for most test years", True),
    ("small_marginal_share", "agri-census snapshot (static)", "STATIC WHOLE-PERIOD", True),
    ("gw_stress_idx", "groundwater snapshot (static, latest)", "STATIC WHOLE-PERIOD", True),
    ("simpson_div", "crop-year Y area mix (year-specific), gaps filled with the district median over ALL years then the latest value", "CONCURRENT + whole-period fill: sown-area mix of the predicted year itself", True),
    ("top_crop_share", "same as simpson_div", "CONCURRENT + whole-period fill", True),
    ("state, main_season_ond, lat, lon", "static geography", "OK (time-invariant)", False),
    ("rain_trend_pct_decade, normal_now_mm, normal_shift_pct", "years < Y only (Theil-Sen of the 15 previous years; mean of earlier years); homogenisation ratio of the 1990s data uses the 2000-2020 overlap", "OK (past-only); the 1990s rescaling ratio uses the whole 2000-2020 overlap: negligible", False),
    ("elnino_consistency", "pooled El Nino response from event years < Y", "OK (past-only)", False),
    ("target (trend)", "Theil-Sen trend of the 10 previous crop years", "OK (past-only)", False),
    ("analog: DEFICIT_YEARS list", "hard-coded deficit years 2002,04,09,12,14,15,23 chosen with hindsight; betas use only years < Y in forward mode", "HINDSIGHT in the choice of which years count as deficit years (the list includes years > Y); static rainfed_share multiplier (latest)", True),
]
R_AUDIT = [
    ("ond_anomaly_pct", "Dec Y (v7 moving baseline: only years < Y)", "OK: realised in-season (sowing Oct Y)", False),
    ("jjas_anomaly_pct", "Sep Y", "OK: previous monsoon, before sowing", False),
    ("tmax_febmar_anom", "Mar Y+1 (= harvest month), anomaly vs fixed 2000-2024 normal", "OK <= season end, but it is REALISED terminal heat, unknowable at sowing; whole-period normal: mild", True),
    ("oni_ndj", "Jan Y+1 (NDJ)", "OK <= season end; realised ENSO state", False),
    ("prev_kharif_dev", "kharif deviation of year Y (harvest Oct-Dec Y)", "OK <= season end but only known after rabi sowing (Dec Y)", False),
    ("prev_rabi_dev", "rabi deviation of year Y-1 (harvest Mar Y)", "OK", False),
    ("irrigated_share, small_marginal_share, top_crop_share", "crops_latest / census snapshot, latest value", "STATIC WHOLE-PERIOD", True),
    ("gw_stress_idx", "groundwater snapshot (latest)", "STATIC WHOLE-PERIOD", True),
    ("rabi_share", "median of crop years 2018-2024 (rabi / total foodgrain area)", "STATIC WHOLE-PERIOD: uses years > Y for test years before 2024", True),
    ("state, lat, lon", "static geography", "OK", False),
    ("rain_trend_pct_decade, normal_now_mm, normal_shift_pct, elnino_consistency", "years < Y only (as kharif, OND series)", "OK (past-only)", False),
    ("target (trend)", "Theil-Sen trend of the 10 previous rabi crop years", "OK (past-only)", False),
    ("analog (phase betas)", "El Nino / La Nina minus neutral deviations, years < Y in forward mode", "OK in forward mode (shipped LOYO uses all other years incl. future)", False),
]


def write_json(path, obj):
    def conv(o):
        if isinstance(o, (np.floating,)):
            return None if not np.isfinite(o) else float(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        raise TypeError(type(o))
    def clean(x):
        if isinstance(x, dict):
            return {str(k): clean(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)):
            return [clean(v) for v in x]
        if isinstance(x, float) and not math.isfinite(x):
            return None
        if isinstance(x, (np.floating, np.integer, np.bool_)):
            return clean(conv(x))
        return x
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(clean(obj), indent=1))


# ── report ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
f2 = lambda x, nd=2: "-" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{nd}f}"
NAMES = {"B0": "B0 predict 0 (trend)", "B1": "B1 persistence", "B2": "B2 district climatology", "B3": "B3 rain-only", "B4": "B4 state mean",
         "analog": "analog (ENSO beta)", "lgbm": "LightGBM", "ens_shipped": "shipped ensemble (1/MAE)", "stack": "stacked (NNLS)"}


def metric_table(res, sname):
    mm = res["sets"][sname]["metrics"]
    L = ["| model | MAE | RMSE | skill vs B0 | pooled rho | within-year rho | AUC (bad yr) | recall@top20% |", "|---|---|---|---|---|---|---|---|"]
    for m in NAMES:
        v = mm[m]
        L.append(f"| {NAMES[m]} | {f2(v['mae'])} | {f2(v['rmse'])} | {f2(100 * v['skill_vs_B0'], 1)} % | {f2(v['rho'], 3)} | {f2(v['mean_within_year_rho'], 3)} | {f2(v['auc_bad'], 3)} | {f2(v['recall_top20'], 3)} |")
    return L


def boot_table(res, sname):
    L = ["| comparison (a minus b) | MAE diff [90% CI] | pooled rho diff [90% CI] | within-year rho diff [90% CI] | AUC diff [90% CI] | verdict (MAE / rho) |", "|---|---|---|---|---|---|"]
    for r in res["sets"][sname]["bootstrap_diffs"]:
        cell = lambda k: f"{f2(r[k]['diff'], 3)} [{f2(r[k]['ci90'][0], 3)}, {f2(r[k]['ci90'][1], 3)}]"
        def v(k, good_neg):
            if not r[k]["significant"]:
                return "n.s."
            return "a better" if ((r[k]["diff"] < 0) == good_neg) else "b better"
        L.append(f"| {r['comparison']} | {cell('mae')} | {cell('rho')} | {cell('rho_year')} | {cell('auc')} | {v('mae', True)} / {v('rho', False)} |")
    return L


def write_report(R, meta):
    L = ["# 11 Yield benchmark (EVAL_PLAN sections 2 and 4)", "", f"Generated {meta['generated']} by `pipeline/11_bench_yield.py`. Numbers: `artifacts/benchmarks/yield_kharif.json`, `yield_rabi.json`.", ""]
    L += ["## Plain-language summary", ""]
    for s in ("kharif", "rabi"):
        r = R[s]; F = r["sets"]["forward"]["metrics"]; Lo = r["sets"]["loyo_all"]["metrics"]
        best_b = min(("B0", "B1", "B2", "B3", "B4"), key=lambda k: F[k]["mae"])
        bt = {x["comparison"]: x for x in r["sets"]["forward"]["bootstrap_diffs"]}
        sig_b0 = bt["lgbm vs B0"]["mae"]["significant"]
        L.append(f"**{s.capitalize()}.** Honest (forward-chaining, train on earlier years only, test 2010-2024, {r['sets']['forward']['n_rows']:,} district-years): LightGBM MAE {f2(F['lgbm']['mae'])} pp "
                 f"vs predict-nothing {f2(F['B0']['mae'])} pp (skill {f2(100 * F['lgbm']['skill_vs_B0'], 1)} %), rank correlation rho {f2(F['lgbm']['rho'], 3)} "
                 f"(within-year {f2(F['lgbm']['mean_within_year_rho'], 3)}), bad-year AUC {f2(F['lgbm']['auc_bad'], 3)}. The shipped ensemble is MAE {f2(F['ens_shipped']['mae'])}, rho {f2(F['ens_shipped']['rho'], 3)}. "
                 f"Best naive baseline by MAE is {NAMES[best_b]} at {f2(F[best_b]['mae'])} pp (persistence B1: MAE {f2(F['B1']['mae'])}, rho {f2(F['B1']['rho'], 3)}; rain-only B3: MAE {f2(F['B3']['mae'])}, rho {f2(F['B3']['rho'], 3)}). "
                 f"LOYO as shipped (all years, 2003-2024): LightGBM MAE {f2(Lo['lgbm']['mae'])}, rho {f2(Lo['lgbm']['rho'], 3)}; LOYO-minus-forward rho gap on the same 2010-2024 rows: {f2(r['loyo_vs_forward_gap']['lgbm']['gap_rho'], 3)}"
                 f"{' (FLAG > 0.10)' if r['loyo_vs_forward_gap']['lgbm']['flag_gt_0p10'] else ''}.")
        L.append("")
        st = r["stacking"]
        L.append(f"Stacking gate ({s}): **{'ADOPT' if st['adopt'] else 'DO NOT ADOPT'}**. Forward: stacked MAE {f2(st['gate']['forward']['stacked_mae'])} vs shipped {f2(st['gate']['forward']['shipped_mae'])}, rho {f2(st['gate']['forward']['stacked_rho'], 3)} vs {f2(st['gate']['forward']['shipped_rho'], 3)}; "
                 f"mean analog weight {f2(st['nnls_weight_analog']['forward_mean'], 3)} (forward), {f2(st['nnls_weight_analog']['loyo_mean'], 3)} (LOYO).")
        L.append("")
    L += ["Important reading notes (apply to every number below):", "",
          "- All weather features are the **realised** season weather (and realised ENSO), not forecasts issued before the season. The benchmark therefore measures how well observed weather plus last year's yield explain the yield deviation; a true pre-season forecast would be weaker. See the leakage audit.",
          "- Static structure features (irrigated share, groundwater stress, small/marginal share, top-crop share, rabi share) were built from the whole period and are not rebuilt per fold (flagged, not fixed). The ablation shows how much the model leans on them.",
          "- Forward-chaining trains on fewer years early on (2003-2009 for the 2010 test year), so it is harder than LOYO by construction; the LOYO-vs-forward gap mixes leakage and smaller training sets.",
          "- Ensemble weights in forward mode come from inner leave-one-year-out predictions on the training years only (1 seed), the final members use 3 seeds, as shipped. The analog member is re-fitted per fold with years < Y only.", ""]
    for s in ("kharif", "rabi"):
        r = R[s]
        L += [f"## {s.capitalize()}", "", f"Panel: {r['panel']['rows_with_target']:,} district-years with target, {r['panel']['districts']} districts, years {r['panel']['years'][0]}-{r['panel']['years'][1]}.", ""]
        rp = r["reproduction_of_04b_loyo"]
        L += ["### Reproduction of the shipped LOYO numbers (all rows)", "", "| member | rows | MAE | rho |", "|---|---|---|---|"]
        for k in ("pred_lgbm", "pred_analog", "pred_ensemble"):
            L.append(f"| {k} | {rp[k]['n']:,} | {f2(rp[k]['mae'])} | {f2(rp[k]['rho'], 3)} |")
        L += [f"| predict 0 | - | {f2(rp['zero_mae'])} | - |", ""]
        for sname, title in (("forward", "Forward-chaining 2010-2024 (headline)"), ("loyo_2010_2024", "LOYO restricted to the same 2010-2024 rows"), ("loyo_all", "LOYO, all rows 2003-2024 (as shipped)")):
            L += [f"### {title} ({r['sets'][sname]['n_rows']:,} rows)", ""] + metric_table(r, sname) + ["", "Block bootstrap over test years (1000 draws, seed 11), 90 % CI of the difference:", ""] + boot_table(r, sname) + [""]
        L += ["### Per-year (forward): MAE / rho", "", "| year | n | B0 MAE | B1 MAE | B3 MAE | LightGBM MAE | ensemble MAE | LightGBM rho | ensemble rho | stacked rho | B1 rho | B3 rho |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        py = r["sets"]["forward"]["per_year"]
        for Y in sorted(py["lgbm"], key=int):
            g = lambda m, k: py[m][Y][k]
            L.append(f"| {Y} | {g('lgbm', 'n')} | {f2(g('B0', 'mae'))} | {f2(g('B1', 'mae'))} | {f2(g('B3', 'mae'))} | {f2(g('lgbm', 'mae'))} | {f2(g('ens_shipped', 'mae'))} | {f2(g('lgbm', 'rho'), 3)} | {f2(g('ens_shipped', 'rho'), 3)} | {f2(g('stack', 'rho'), 3)} | {f2(g('B1', 'rho'), 3)} | {f2(g('B3', 'rho'), 3)} |")
        st = r["stacking"]
        L += ["", "### Stacking gate (EVAL_PLAN section 4, applied literally)", "", f"Rule: {st['rule']}.", "",
              "| split | shipped MAE | stacked MAE | shipped rho | stacked rho | LightGBM MAE | analog MAE | MAE better by >= 0.05 | rho better by >= 0.01 | not worse than best member + 0.05 | split pass |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for sname, v in st["gate"].items():
            L.append(f"| {sname} | {f2(v['shipped_mae'], 3)} | {f2(v['stacked_mae'], 3)} | {f2(v['shipped_rho'], 3)} | {f2(v['stacked_rho'], 3)} | {f2(v['lgbm_mae'], 3)} | {f2(v['analog_mae'], 3)} | {v['cond_mae_improves_0p05']} | {v['cond_rho_improves_0p01']} | {v['cond_not_worse_than_best_single_by_0p05']} | {v['split_pass']} |")
        L += ["", f"**Verdict: {'ADOPT stacking' if st['adopt'] else 'DO NOT ADOPT stacking (shipped 1/MAE ensemble stays)'}.** Mean NNLS weight on the analog: forward {f2(st['nnls_weight_analog']['forward_mean'], 3)}, LOYO {f2(st['nnls_weight_analog']['loyo_mean'], 3)}; "
              f"shipped 1/MAE analog weight (forward mean) {f2(st['inv_mae_weight_analog']['forward_mean'], 3)}. {st['note']}.", "",
              "NNLS analog weight by forward test year: " + ", ".join(f"{y}: {f2(w, 2)}" for y, w in st["nnls_weight_analog"]["forward_by_year"].items()), ""]
        L += ["### Feature-group ablation (forward, LightGBM, 1 seed; drop the group and refit)", "", "| variant | features left | MAE | skill vs B0 | pooled rho | within-year rho | delta rho vs full | delta MAE vs full |", "|---|---|---|---|---|---|---|---|"]
        for k, v in r["ablation_forward"].items():
            L.append(f"| {k} | {v['n_features_left']} | {f2(v['mae'])} | {f2(100 * v['skill_vs_B0'], 1)} % | {f2(v['rho'], 3)} | {f2(v['mean_within_year_rho'], 3)} | {f2(v['delta_rho_vs_full'], 3)} | {f2(v['delta_mae_vs_full'], 2)} |")
        L += ["", "### Leakage audit", "", "| feature | latest data used for predicted season Y | verdict | flag |", "|---|---|---|---|"]
        for f_, d_, v_, fl in (K_AUDIT if s == "kharif" else R_AUDIT):
            L.append(f"| {f_} | {d_} | {v_} | {'FLAG' if fl else ''} |")
        L += ["", "Forward rows need no dropped training year in either season: a training row for sowing/crop year y <= Y-1 uses data up to Dec y (kharif) or Mar y+1 (rabi), all before test season Y starts, "
              "so the shipped LOYO rule 'drop Y+1' is unnecessary when only earlier years train.", "",
              "| member | LOYO rho (2010-24 rows) | forward rho | gap | LOYO within-year rho | forward within-year rho | LOYO MAE | forward MAE | flag > 0.10 |", "|---|---|---|---|---|---|---|---|---|"]
        for m, v in r["loyo_vs_forward_gap"].items():
            L.append(f"| {NAMES[m]} | {f2(v['loyo_rho'], 3)} | {f2(v['forward_rho'], 3)} | {f2(v['gap_rho'], 3)} | {f2(v['loyo_within_year_rho'], 3)} | {f2(v['forward_within_year_rho'], 3)} | {f2(v['loyo_mae'])} | {f2(v['forward_mae'])} | {'FLAG' if v['flag_gt_0p10'] else ''} |")
        L.append("")
    L += ["## Method notes and deviations", "",
          "- B1: through-origin OLS coefficient of the deviation on last year's deviation (train rows); rows with no previous deviation predict 0.",
          f"- B3: per district a_d + b_d * season rain anomaly (kharif `main_anom_pct`, rabi `ond_anomaly_pct`); b_d = w*b_district + (1-w)*b_state with w = n/(n+{B3_K:.0f}), b_state = within-district pooled OLS slope of the state; the intercept is the district mean (so B3 contains B2).",
          "- B2 / B4: unseen district falls back to the state mean, then 0. In LOYO every baseline is trained on all years except Y and Y+1 (as the shipped LightGBM).",
          "- Analog in forward mode: betas, neutral-year means and (kharif) the deficit-year contrast use only years < Y; the pooled El Nino response and the inconsistency label already use events before Y. Difference to shipped LOYO: shipped betas use all other years, including future ones.",
          "- Ensemble/stack weights in forward mode from inner leave-one-year-out predictions inside years < Y (1 seed, same hyper-parameters). In LOYO the stack weight for year Y is fitted on the other years' shipped out-of-sample predictions (these were produced by models that saw Y; mild optimism for the stack, none for the shipped ensemble weights which are global).",
          "- Bootstrap resamples whole test years; pooled rho/AUC are recomputed on the concatenated rows of the drawn years. B0 has constant predictions: rho 0, AUC 0.5, recall 0.2 by convention.",
          f"- Versions: python {meta['versions']['python']}, lightgbm {meta['versions']['lightgbm']}, scikit-learn {meta['versions']['sklearn']}, scipy {meta['versions']['scipy']}, numpy {meta['versions']['numpy']}, pandas {meta['versions']['pandas']}. Runtime {meta['runtime_min']:.1f} min."]
    return "\n".join(L) + "\n"


def main():
    R = {}
    for mk in (make_kharif, make_rabi):
        S = mk()
        R[S.name] = run_season(S)
    meta = dict(generated=pd.Timestamp.now().isoformat(timespec="seconds"), runtime_min=(time.time() - T0) / 60,
                versions=dict(python=platform.python_version(), lightgbm=lgb.__version__, sklearn=sklearn.__version__, scipy=scipy.__version__, numpy=np.__version__, pandas=pd.__version__),
                seeds=dict(lgbm_final=list(SEEDS), lgbm_inner_history_and_ablation=ABL_SEED, bootstrap=BOOT_SEED), n_bootstrap=N_BOOT, forward_test_years=FWD_YEARS,
                lgbm_params=LGB_PARAMS, bad_year_threshold=BAD, b3_shrinkage_K=B3_K, quick=bool(ARGS.quick),
                eval_plan="docs/EVAL_PLAN.md sections 2 and 4")
    for s in ("kharif", "rabi"):
        R[s]["meta"] = {**meta, "season": s, "features": K_FEATS if s == "kharif" else R_FEATS, "feature_groups": GROUPS[s],
                        "leakage_audit": [dict(feature=a, latest_data=b, verdict=c, flag=d) for a, b, c, d in (K_AUDIT if s == "kharif" else R_AUDIT)]}
    if ARGS.quick:
        for s in R:
            rp = R[s]["reproduction_of_04b_loyo"]; print(s, rp)
        print("quick run: nothing written"); return
    for s in ("kharif", "rabi"):
        write_json(BENCH / f"yield_{s}.json", R[s])
    REPORT.write_text(write_report(R, meta))
    # reproduction check against the 04b reports
    chk = {"kharif": dict(lgbm_rho=0.312, lgbm_mae=16.07), "rabi": dict(lgbm_rho=0.324, lgbm_mae=17.39)}
    for s, c in chk.items():
        rp = R[s]["reproduction_of_04b_loyo"]["pred_lgbm"]
        ok = abs(rp["rho"] - c["lgbm_rho"]) <= 0.01 and abs(rp["mae"] - c["lgbm_mae"]) <= 0.01
        log(f"reproduction {s}: rho {rp['rho']:.3f} (report {c['lgbm_rho']}), MAE {rp['mae']:.2f} (report {c['lgbm_mae']}) -> {'OK' if ok else 'MISMATCH'}")
    log("done")


if __name__ == "__main__":
    main()
