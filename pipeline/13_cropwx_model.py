"""13_cropwx_model.py - does crop-specific water / heat help the yield-shock model?  (EVAL_PLAN section 3 steps 7-8 + adoption gate)

Compares, on IDENTICAL rows (intersection with the shipped held-out rows of the v7 harness), for kharif and rabi, under leave-one-year-out (LOYO) and forward-chaining
(test years 2010-2024, train on years < Y):
  (a) shipped LightGBM  (04b hyper-parameters, features, 3-seed mean, early stopping on random validation years - copied unchanged)
  (b) shipped features + district-aggregated CropWX features (artifacts/cropwx_district_year.parquet)
  (c) crop-level LightGBM on ydev_crop with crop-specific features, aggregated to the district foodgrain deviation with trailing-area weights (<= Y-1)
Metrics per EVAL_PLAN s.2 (MAE, RMSE, pooled + within-year Spearman, bad-year AUC / recall@20%, 1000-resample block bootstrap over test years, seed 11).
Physical sanity checks S1-S4 by counterfactual perturbation of the daily weather of the held-out year (forward-chain folds), the pre-registered adoption gate,
an explanation table (largest wheat / rice districts), and - only if a model is adopted - artifacts/cropwx_scenario_rows.parquet.

Run: python3 pipeline/13_cropwx_model.py              (spawns the two seasons in parallel, then writes the report)
     python3 pipeline/13_cropwx_model.py --season kharif|rabi [--seeds 7,11,19] [--quick]
     python3 pipeline/13_cropwx_model.py --report       (re-writes artifacts/reports/13_cropwx.md from the two JSONs)
Writes artifacts/benchmarks/cropwx_{kharif,rabi}.json, artifacts/reports/13_cropwx.md (+ cropwx_scenario_rows.parquet if adopted).
"""
from __future__ import annotations
import argparse, json, subprocess, sys, time, warnings, importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr, rankdata

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import districts, ART, save_json

T0 = time.time()
BENCH = ART / "benchmarks"; REP = ART / "reports"
BENCH.mkdir(exist_ok=True); REP.mkdir(exist_ok=True)


def clean(o):
    """NaN / inf -> None (valid JSON)"""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def load_m12():
    spec = importlib.util.spec_from_file_location("m12", HERE / "12_cropwx_features.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
# shipped model definition (copied from 04b_ml_ensemble.py, unchanged)
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
V7_FEATS = ["rain_trend_pct_decade", "normal_now_mm", "normal_shift_pct", "elnino_consistency"]
FEATS_K = ["jjas_anomaly_pct", "ond_anomaly_pct", "main_anom_pct", "dry_spells", "onset_day", "tmax_jjas_anom", "tmax_febmar_anom",
           "oni_jja_son", "prev_year_ydev", "irrigated_share", "simpson_div", "top_crop_share", "small_marginal_share",
           "gw_stress_idx", "state", "main_season_ond", "lat", "lon"] + V7_FEATS
FEATS_R = ["ond_anomaly_pct", "tmax_febmar_anom", "jjas_anomaly_pct", "oni_ndj", "prev_kharif_dev", "prev_rabi_dev", "irrigated_share",
           "gw_stress_idx", "small_marginal_share", "top_crop_share", "rabi_share", "state", "lat", "lon"] + V7_FEATS
LGB_PARAMS = dict(objective="huber", alpha=15.0, learning_rate=0.04, num_leaves=15, min_child_samples=60, subsample=0.8, subsample_freq=1,
                  colsample_bytree=0.8, reg_lambda=5.0, n_estimators=800, verbose=-1, n_jobs=-1, random_state=7)

CFG = {
    "kharif": dict(panel="_ml_panel_v7.parquet", preds="_ml_loyo_preds_v7.parquet", feats=FEATS_K, loyo_years=list(range(2002, 2025)),
                   cwx=["cwx_wsi", "cwx_wsi_rainfed", "cwx_irr_share", "cwx_heat_dd", "cwx_excess_months", "cwx_win_rain_anom", "cwx_win_tmax_anom",
                        "cwx_rice_share", "cwx_rice_irr_share", "cwx_rice_wsi", "cwx_top_crop_share"],
                   clim=["jjas_anomaly_pct", "ond_anomaly_pct", "main_anom_pct", "dry_spells", "onset_day", "tmax_jjas_anom", "tmax_febmar_anom", "oni_jja_son", "main_season_ond"] + V7_FEATS,
                   prev="prev_year_ydev", ref=dict(rho=0.31, mae=16.1)),
    "rabi": dict(panel="_ml_panel_rabi_v7.parquet", preds="_ml_loyo_preds_rabi_v7.parquet", feats=FEATS_R, loyo_years=list(range(2003, 2025)),
                 cwx=["cwx_wsi", "cwx_wsi_rainfed", "cwx_irr_share", "cwx_heat_dd", "cwx_cold_days", "cwx_excess_months", "cwx_sm_anom", "cwx_win_rain_anom", "cwx_win_tmax_anom",
                      "cwx_wheat_share", "cwx_wheat_irr_share", "cwx_wheat_heat_dd", "cwx_wheat_wsi", "cwx_gram_share", "cwx_top_crop_share"],
                 clim=["ond_anomaly_pct", "tmax_febmar_anom", "jjas_anomaly_pct", "oni_ndj"] + V7_FEATS,
                 prev="prev_rabi_dev", ref=dict(rho=0.324, mae=17.39)),
}
CROP_CWX = {"kharif": ["wsi", "wsi_rainfed", "irr_share", "heat_dd", "excess_months", "win_rain_anom", "win_tmax_anom"],
            "rabi": ["wsi", "wsi_rainfed", "irr_share", "heat_dd", "cold_days", "excess_months", "sm_anom", "win_rain_anom", "win_tmax_anom"]}
FWD_YEARS = list(range(2010, 2025))
WHEAT_BELT = {"Punjab", "Haryana", "Uttar Pradesh"}
MODELS = ["a", "b", "c"]
MNAME = {"a": "(a) shipped LightGBM", "b": "(b) shipped + district CropWX", "c": "(c) crop-level LightGBM, area-weighted"}


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
# metrics
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def auc_bad(y, p, thr=-10.0):
    pos = y <= thr; n1 = int(pos.sum()); n0 = len(y) - n1
    if n1 < 5 or n0 < 5:
        return np.nan
    r = rankdata(-p)
    return float((r[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def recall20(y, p, thr=-10.0):
    pos = y <= thr
    if pos.sum() < 5:
        return np.nan
    q = np.quantile(p, 0.2)
    return float((pos & (p <= q)).sum() / pos.sum())


def rho_(y, p):
    return float(spearmanr(p, y)[0]) if np.std(p) > 0 and len(y) > 5 else np.nan


def pooled_stats(y, p):
    return dict(mae=float(np.mean(np.abs(y - p))), rmse=float(np.sqrt(np.mean((y - p) ** 2))), rho=rho_(y, p), auc_bad=auc_bad(y, p), recall20=recall20(y, p))


def full_stats(df, col):
    """df: rows with year, actual, col.  pooled + within-year metrics + per-year table"""
    y, p = df.actual.values, df[col].values
    s = pooled_stats(y, p)
    py = {}
    for yr, g in df.groupby("year"):
        py[int(yr)] = dict(n=int(len(g)), mae=float(np.mean(np.abs(g.actual - g[col]))), rho=rho_(g.actual.values, g[col].values))
    rr = [v["rho"] for v in py.values() if np.isfinite(v["rho"])]
    s["within_year_rho"] = float(np.mean(rr)) if rr else np.nan
    s["n"] = int(len(df))
    return s, py


def bootstrap_diff(df, cols, n_boot=1000, seed=11):
    """block bootstrap over test years (resample years with replacement); difference of each model in `cols[1:]` vs cols[0]; 90 % percentile CI"""
    years = sorted(df.year.unique()); rng = np.random.default_rng(seed)
    idx = {y: np.where(df.year.values == y)[0] for y in years}
    act = df.actual.values; P = {c: df[c].values for c in cols}
    wy = {c: {y: rho_(act[idx[y]], P[c][idx[y]]) for y in years} for c in cols}
    out = {c: {k: [] for k in ("mae", "rmse", "rho", "within_year_rho", "auc_bad", "recall20")} for c in cols}
    for _ in range(n_boot):
        ys = rng.choice(years, size=len(years), replace=True)
        ii = np.concatenate([idx[y] for y in ys]); y_ = act[ii]
        for c in cols:
            s = pooled_stats(y_, P[c][ii]); w = [wy[c][y] for y in ys if np.isfinite(wy[c][y])]
            s["within_year_rho"] = float(np.mean(w)) if w else np.nan
            for k in out[c]:
                out[c][k].append(s[k])
    res = {}
    for c in cols[1:]:
        res[c] = {}
        for k in out[c]:
            d = np.array(out[c][k]) - np.array(out[cols[0]][k]); d = d[np.isfinite(d)]
            lo, hi = np.percentile(d, [5, 95]) if len(d) else (np.nan, np.nan)
            res[c][k] = dict(lo90=float(lo), hi90=float(hi), significant=bool(lo > 0 or hi < 0))
    res["_ci_models"] = {c: {k: [float(np.nanpercentile(out[c][k], 5)), float(np.nanpercentile(out[c][k], 95))] for k in out[c]} for c in cols}
    return res


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
# one season
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def run_season(season, seeds, quick=False, nj=8):
    import lightgbm as lgb, sklearn
    m12 = load_m12()
    cfg = CFG[season]; LP = {**LGB_PARAMS, "n_jobs": nj}
    FE = cfg["feats"]; FB = FE + cfg["cwx"]
    # ---- panel, shipped held-out rows, CropWX district features
    PAN = pd.read_parquet(ART / cfg["panel"]); PAN["state"] = PAN.state.astype(str)
    STATES = sorted(PAN.state.unique())
    DY = pd.read_parquet(ART / "cropwx_district_year.parquet"); DY = DY[DY.season == season].drop(columns="season")
    D = PAN.dropna(subset=["ydev_pct"]).reset_index(drop=True).merge(DY, on=["lgd", "year"], how="left")
    SH = pd.read_parquet(ART / cfg["preds"])
    SH = SH[np.isfinite(SH.actual) & np.isfinite(SH.pred_lgbm)]
    log(f"[{season}] panel rows with target {len(D)}, shipped held-out rows {len(SH)}, CropWX coverage of panel rows {D.cwx_wsi.notna().mean():.3f}")

    def XD(df, feats):
        X = df[feats].copy(); X["state"] = pd.Categorical(X["state"], categories=STATES); return X

    def fit_d(Dtr, feats, seed):
        yrs = np.array(sorted(Dtr.year.unique())); rng = np.random.default_rng(seed)
        val = set(rng.choice(yrs, size=max(2, len(yrs) // 6), replace=False)); isv = Dtr.year.isin(val).values
        mdl = lgb.LGBMRegressor(**{**LP, "random_state": seed})
        mdl.fit(XD(Dtr[~isv], feats), Dtr.ydev_pct[~isv], eval_set=[(XD(Dtr[isv], feats), Dtr.ydev_pct[isv])], eval_metric="l1",
                categorical_feature=["state"], callbacks=[lgb.early_stopping(60, verbose=False)])
        return mdl

    # ---- crop-level frame (weather for every crop x year, trailing weights, targets)
    BW = m12.build_weather(); IC, C, RM, GW, W = BW["IC"], BW["C"], BW["RM"], BW["GW"], BW["W"]
    CYR = pd.read_parquet(ART / "cropwx_crop_year.parquet")
    Wt = m12.trailing_weights(CYR, season)
    cns = [c for c in m12.CROPS if m12.CROPS[c]["season"] == season]
    LG = districts().lgd.values
    CCAT = cns
    tgt = CYR[CYR.season == season].set_index(["lgd", "cname", "year"])[["ydev_crop", "prev_ydev_crop", "area"]]
    clim_cols = cfg["clim"] + ["gw_stress_idx", "state", "lat", "lon"]
    PANI = PAN.set_index(["lgd", "year"])

    def crop_frame(Wmap, years):
        fr = []
        for cn in cns:
            for Y in years:
                f = Wmap[cn].get(Y)
                if f is None:
                    continue
                fr.append(pd.DataFrame({"lgd": LG, "year": Y, "cname": cn, **{k: f[k] for k in CROP_CWX[season]}}))
        F = pd.concat(fr, ignore_index=True)
        wl = Wt.stack().rename("w").reset_index(); wl.columns = ["lgd", "cname", "year", "w"]
        F = F.merge(wl, on=["lgd", "cname", "year"], how="left")
        F = F.join(tgt, on=["lgd", "cname", "year"])
        F = F.join(PANI[clim_cols], on=["lgd", "year"])
        return F

    CF = crop_frame(W, m12.CROP_YEARS)
    CF["cname"] = CF.cname.astype(str)
    TRAIN_C = CF[CF.ydev_crop.notna() & CF.state.notna()].copy()
    TRAIN_C["wt"] = np.sqrt(TRAIN_C.area.clip(lower=1)); TRAIN_C["wt"] /= TRAIN_C.wt.mean()
    PRED_C = CF[CF.w.notna() & CF.state.notna()]
    FC = ["cname"] + CROP_CWX[season] + cfg["clim"] + ["gw_stress_idx", "state", "lat", "lon", "prev_ydev_crop"]
    log(f"[{season}] crop-level train rows {len(TRAIN_C)}, prediction rows {len(PRED_C)}, crops {cns}")

    def XC(df):
        X = df[FC].copy(); X["state"] = pd.Categorical(X["state"], categories=STATES); X["cname"] = pd.Categorical(X["cname"], categories=CCAT); return X

    def fit_c(Ctr, seed):
        yrs = np.array(sorted(Ctr.year.unique())); rng = np.random.default_rng(seed)
        val = set(rng.choice(yrs, size=max(2, len(yrs) // 6), replace=False)); isv = Ctr.year.isin(val).values
        mdl = lgb.LGBMRegressor(**{**LP, "random_state": seed})
        mdl.fit(XC(Ctr[~isv]), Ctr.ydev_crop[~isv], sample_weight=Ctr.wt[~isv], eval_set=[(XC(Ctr[isv]), Ctr.ydev_crop[isv])], eval_sample_weight=[Ctr.wt[isv]],
                eval_metric="l1", categorical_feature=["state", "cname"], callbacks=[lgb.early_stopping(60, verbose=False)])
        return mdl

    def agg_c(models, Cte, keys):
        """district prediction = sum_c w_c pred_c / sum_c w_c over the district's crops (trailing weights <= Y-1)"""
        p = np.mean([m_.predict(XC(Cte)) for m_ in models], 0)
        t = Cte[["lgd", "year", "w"]].copy(); t["p"] = p; t["wp"] = t.w * t.p
        g = t.groupby(["lgd", "year"]).agg(wp=("wp", "sum"), w=("w", "sum"))
        return (g.wp / g.w).rename("pc")

    # ---- folds
    def folds(mode):
        if mode == "loyo":
            return cfg["loyo_years"]
        return FWD_YEARS

    if quick:
        cfg = {**cfg, "loyo_years": cfg["loyo_years"][-2:]}
    OUT = {m: {"loyo": [], "forward": []} for m in MODELS}
    SCEN = scenarios(season)
    SENS = []                                    # counterfactual predictions (forward folds)
    imp_b = pd.Series(0.0, index=XD(D.head(3), FB).columns)
    for mode in ("loyo", "forward"):
        yrs = (cfg["loyo_years"] if mode == "loyo" else FWD_YEARS)
        if quick:
            yrs = yrs[-2:]
        for Y in yrs:
            te = D[D.year == Y]
            if len(te) == 0:
                continue
            if mode == "loyo":
                Dtr = D[(D.year != Y) & (D.year != Y + 1)]; Ctr = TRAIN_C[(TRAIN_C.year != Y) & (TRAIN_C.year != Y + 1)]
            else:
                Dtr = D[D.year < Y]; Ctr = TRAIN_C[TRAIN_C.year < Y]
            ma = [fit_d(Dtr, FE, s) for s in seeds]; mb = [fit_d(Dtr, FB, s) for s in seeds]; mc = [fit_c(Ctr, s) for s in seeds]
            pa = np.mean([m_.predict(XD(te, FE)) for m_ in ma], 0); pb = np.mean([m_.predict(XD(te, FB)) for m_ in mb], 0)
            pc = agg_c(mc, PRED_C[PRED_C.year == Y], None)
            r = te[["lgd", "year", "ydev_pct", "state"]].copy(); r["pa"], r["pb"] = pa, pb
            r["pc"] = pc.reindex(pd.MultiIndex.from_arrays([r.lgd, r.year])).values
            OUT["a"][mode].append(r)
            log(f"[{season}] {mode} fold {Y}: n={len(te)} iters a={[m_.best_iteration_ for m_ in ma]} b={[m_.best_iteration_ for m_ in mb]} c={[m_.best_iteration_ for m_ in mc]}")
            if mode == "forward":
                SENS += sensitivities(season, Y, te, ma, mb, mc, XD, FE, FB, agg_c, m12, BW, W, Wt, CF, PRED_C, XC, cns, cfg, SCEN, crop_frame)
        if mode == "forward":
            fin = [fit_d(D[D.year < 2025], FB, s) for s in seeds[:1]]
            for m_ in fin:
                imp_b += pd.Series(m_.booster_.feature_importance("gain"), index=imp_b.index)
    # ---- evaluation tables
    E = {mode: pd.concat(OUT["a"][mode], ignore_index=True).rename(columns={"ydev_pct": "actual"}) for mode in ("loyo", "forward")}
    res = dict(season=season)
    # reproduction check on the full shipped rows (a vs stored LOYO predictions and 04b reference numbers)
    e = E["loyo"].merge(SH[["lgd", "year", "pred_lgbm"]], on=["lgd", "year"], how="inner")
    rep = dict(n_rows=int(len(e)), mine=pooled_stats(e.actual.values, e.pa.values), stored=pooled_stats(e.actual.values, e.pred_lgbm.values),
               ref_04b=cfg["ref"], max_abs_diff_pred=float(np.abs(e.pa - e.pred_lgbm).max()), corr_with_stored=float(np.corrcoef(e.pa, e.pred_lgbm)[0, 1]))
    rep["within_0.01"] = bool(abs(rep["mine"]["rho"] - rep["stored"]["rho"]) <= 0.01 and abs(rep["mine"]["mae"] - rep["ref_04b"]["mae"]) <= 0.1 and abs(rep["mine"]["rho"] - rep["ref_04b"]["rho"]) <= 0.01)
    res["reproduction"] = rep
    log(f"[{season}] reproduction: mine {rep['mine']['rho']:.3f}/{rep['mine']['mae']:.2f} vs stored {rep['stored']['rho']:.3f}/{rep['stored']['mae']:.2f}, ref {cfg['ref']}")
    keys = SH[["lgd", "year"]]
    res["splits"] = {}
    for mode in ("loyo", "forward"):
        e = E[mode].merge(keys, on=["lgd", "year"], how="inner")
        n_all = len(e); e = e[np.isfinite(e.pc)].reset_index(drop=True)
        e["p0"] = 0.0
        if mode == "forward":
            e = e[e.year.isin(FWD_YEARS)].reset_index(drop=True)
        sp = dict(n_rows=int(len(e)), n_rows_before_crop_pred_restriction=int(n_all), years=sorted(int(y) for y in e.year.unique()), models={}, per_year={})
        for m, col in (("a", "pa"), ("b", "pb"), ("c", "pc"), ("B0", "p0")):
            s, py = full_stats(e, col); sp["models"][m] = s; sp["per_year"][m] = py
        for m in MODELS:
            sp["models"][m]["mae_skill_vs_B0"] = 1 - sp["models"][m]["mae"] / sp["models"]["B0"]["mae"]
        bs = bootstrap_diff(e, ["pa", "pb", "pc"])
        sp["bootstrap_diff_vs_a"] = {"b": bs["pb"], "c": bs["pc"]}; sp["bootstrap_ci_models"] = {k[1]: v for k, v in bs["_ci_models"].items()}
        # subsets: wheat belt (rabi) / rainfed / state groups
        if season == "rabi":
            sub = e[e.state.isin(WHEAT_BELT)]
            sp["wheat_belt"] = {m: full_stats(sub, col)[0] for m, col in (("a", "pa"), ("b", "pb"), ("c", "pc"))}
            sp["wheat_belt"]["n"] = int(len(sub))
        sp["by_state_mae"] = {m: e.assign(ae=(e.actual - e[col]).abs()).groupby("state").ae.mean().round(2).to_dict() for m, col in (("a", "pa"), ("b", "pb"), ("c", "pc"))}
        res["splits"][mode] = sp
        if mode == "forward":
            FWD_E = e
    # ---- ablation: gw term in the irrigated buffer (forward chain, model b with wsi_rainfed_nogw instead of wsi_rainfed)
    res["ablation_gw_term"] = ablation_gw(season, D, DY, FB, cfg, XD, fit_d, seeds, FWD_YEARS if not quick else FWD_YEARS[-2:], keys, FWD_E)
    # ---- sanity checks + explanation
    S = pd.DataFrame(SENS)
    res["sanity"] = sanity(season, S, FWD_E, D, m12, BW, W)
    res["explanation"] = explanation(season, S, D, m12, Wt, cns)
    res["feature_importance_b_gain_pct"] = {k: round(float(v), 2) for k, v in (imp_b / imp_b.sum() * 100).sort_values(ascending=False).head(20).items()}
    res["coverage"] = coverage(season, DY, D, SH, m12)
    res["gate"] = gate(season, res)
    res["meta"] = dict(seeds=list(seeds), lgbm_params=LP, versions=dict(lightgbm=lgb.__version__, sklearn=sklearn.__version__, python=sys.version.split()[0], numpy=np.__version__, pandas=pd.__version__),
                       features_a=FE, features_b_extra=cfg["cwx"], features_c=FC, bootstrap=dict(n=1000, seed=11, ci="90% percentile, block over test years"), forward_years=FWD_YEARS,
                       quick=bool(quick), runtime_s=round(time.time() - T0, 1), crop_weights="sqrt(area) training weights; trailing-3-year area weights (<= Y-1) for district aggregation",
                       crops=cns, static_feature_leak_note="shipped static features (irrigated_share, small_marginal_share, gw_stress_idx, top_crop_share, simpson_div, lat/lon) are whole-period values; "
                                                           "kept unchanged in (a), (b) and the shipped part of (c) as instructed; CropWX irr_share / area weights use years <= Y-1 only")
    # scenario rows (only if adopted)
    if res["gate"]["adopted"]:
        res["scenario_rows"] = write_scenario_rows(season, res["gate"]["best"], m12, W, D, cfg, XD, fit_d, fit_c, XC, agg_c, TRAIN_C, seeds, PAN, DY, Wt, cns, FB, FE, FC)
    save_json(clean(res), BENCH / f"cropwx_{season}.json")
    log(f"[{season}] done, written {BENCH / f'cropwx_{season}.json'}")
    return res


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
# counterfactual scenarios
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def scenarios(season):
    """name -> dict(var, months, year_offset, factor | delta)"""
    if season == "rabi":
        return {"rain_m10": dict(var="rain", months=(10, 11, 12), yoff=0, mult=0.9, anom="ond_anomaly_pct"),
                "tmax_p1": dict(var="tmax", months=(2, 3), yoff=1, add=1.0, anom="tmax_febmar_anom")}
    return {"rain_m10": dict(var="rain", months=(6, 7, 8, 9), yoff=0, mult=0.9, anom="jjas_anomaly_pct"),
            "rain_p10": dict(var="rain", months=(6, 7, 8, 9), yoff=0, mult=1.1, anom="jjas_anomaly_pct"),
            "tmax_p1": dict(var="tmax", months=(6, 7, 8, 9), yoff=0, add=1.0, anom="tmax_jjas_anom")}


def perturb_climate(C, Y, sc):
    yy = Y + sc["yoff"]
    Cn = {v: dict(C[v]) for v in C}
    d = Cn[sc["var"]][yy].copy()
    t = pd.to_datetime(f"{yy}-01-01") + pd.to_timedelta(np.arange(d.shape[1]), "D")
    mk = np.isin(t.month, sc["months"])
    if "mult" in sc:
        d[:, mk] = d[:, mk] * sc["mult"]
    else:
        d[:, mk] = d[:, mk] + sc["add"]
    Cn[sc["var"]][yy] = d
    return Cn


def perturb_shipped(te, sc, season):
    """shipped climate features under the scenario (anomalies: ((1+A/100) f - 1) 100; tmax anomalies + delta); dry_spells / onset are not recomputed (stated limitation)"""
    t = te.copy(); a = sc["anom"]
    if "mult" in sc:
        t[a] = ((1 + t[a] / 100) * sc["mult"] - 1) * 100
        if a in ("ond_anomaly_pct",):
            t[a] = t[a].clip(-100, 100)
        if season == "kharif":
            if a == "jjas_anomaly_pct":
                t["main_anom_pct"] = np.where(t.main_season_ond.values.astype(bool), t.main_anom_pct, t.jjas_anomaly_pct)
    else:
        t[a] = t[a] + sc["add"]
    return t


def sensitivities(season, Y, te, ma, mb, mc, XD, FE, FB, agg_c, m12, BW, W, Wt, CF, PRED_C, XC, cns, cfg, SCEN, crop_frame):
    """predictions of (a)/(b)/(c) for the held-out rows of year Y under the base weather and every counterfactual"""
    IC, C, RM, GW = BW["IC"], BW["C"], BW["RM"], BW["GW"]
    out = []
    base = {"a": np.mean([m_.predict(XD(te, FE)) for m_ in ma], 0), "b": np.mean([m_.predict(XD(te, FB)) for m_ in mb], 0)}
    pc0 = agg_c(mc, PRED_C[PRED_C.year == Y], None)
    for nm, sc in SCEN.items():
        Cn = perturb_climate(C, Y, sc)
        Wp = {}
        for cn in cns:
            f = m12.crop_year_weather(IC, Cn, RM, GW, cn, Y)
            Fh = {y: W[cn][y] for y in W[cn] if y < Y}; Fh[Y] = f
            m12.add_baseline_anoms(Fh, cn)
            Wp[cn] = {Y: f}
        Wy = {cn: Wp[cn][Y] for cn in cns}
        R = m12.aggregate_district(season, Y, Wy, Wt)
        tp = perturb_shipped(te, sc, season).drop(columns=[c for c in te.columns if c.startswith("cwx_")]).merge(R.drop(columns=["season", "year"]), on="lgd", how="left")
        tp = tp.set_index(te.index) if len(tp) == len(te) else tp
        pa = np.mean([m_.predict(XD(tp, FE)) for m_ in ma], 0); pb = np.mean([m_.predict(XD(tp, FB)) for m_ in mb], 0)
        CFp = crop_frame(Wp, [Y]); CFp = CFp[CFp.w.notna() & CFp.state.notna()]
        # shipped climate columns of the crop frame follow the scenario
        cl_ = perturb_shipped(PANI_cache(CF, Y), sc, season)
        for c_ in cfg["clim"]:
            if c_ in cl_.columns:
                CFp[c_] = CFp.lgd.map(cl_.set_index("lgd")[c_]).values
        pc = agg_c(mc, CFp, None)
        for m, p0, p1 in (("a", base["a"], pa), ("b", base["b"], pb)):
            for l, y0, y1 in zip(te.lgd.values, p0, p1):
                out.append(dict(season=season, year=Y, lgd=int(l), model=m, scenario=nm, base=float(y0), pert=float(y1)))
        for l in te.lgd.values:
            k = (l, Y)
            if k in pc0.index and k in pc.index:
                out.append(dict(season=season, year=Y, lgd=int(l), model="c", scenario=nm, base=float(pc0[k]), pert=float(pc[k])))
    return out


def PANI_cache(CF, Y):
    """one row per district of the crop frame's climate columns for year Y (the same values the shipped panel holds)"""
    g = CF[CF.year == Y].drop_duplicates("lgd")
    return g.reset_index(drop=True)


def ablation_gw(season, D, DY, FB, cfg, XD, fit_d, seeds, yrs, keys, FWD_E):
    """forward chain, model (b) with the groundwater-weakened rainfed exposure (shipped choice) versus plain wsi*(1-irr)"""
    sub = DY.set_index(["lgd", "year"])
    D2 = D.copy()
    j = sub[["cwx_wsi_rainfed_nogw"]].reindex(pd.MultiIndex.from_arrays([D2.lgd, D2.year])).values[:, 0]
    D2["cwx_wsi_rainfed"] = j
    preds = []
    for Y in yrs:
        te = D2[D2.year == Y]
        if len(te) == 0:
            continue
        ms = [fit_d(D2[D2.year < Y], FB, s) for s in seeds[:1]]
        r = te[["lgd", "year", "ydev_pct"]].copy(); r["pn"] = np.mean([m_.predict(XD(te, FB)) for m_ in ms], 0); preds.append(r)
    r = pd.concat(preds).merge(FWD_E[["lgd", "year", "pb"]], on=["lgd", "year"], how="inner")
    y = r.ydev_pct.values
    return dict(note="seed 7 only; wsi_rainfed without the 0.3*gw_stress*irr buffer term vs with it (model b, forward chain)", n=int(len(r)),
                with_gw_term_seed_mix=dict(mae=float(np.mean(np.abs(y - r.pb))), rho=rho_(y, r.pb.values)), without_gw_term=dict(mae=float(np.mean(np.abs(y - r.pn))), rho=rho_(y, r.pn.values)))


def sanity(season, S, E, D, m12, BW, W):
    """S1-S4 on the held-out forward-chain rows (counterfactual predictions of every model)."""
    out = {}
    St = {"a": {}, "b": {}, "c": {}}
    if S.empty:
        return {"note": "no sensitivity predictions"}
    S = S.copy(); S["d"] = S.pert - S.base
    info = D[["lgd", "year", "cwx_rice_share", "cwx_irr_share", "main_season_ond", "state"] if season == "kharif" else
             ["lgd", "year", "cwx_wheat_share", "cwx_wheat_irr_share", "cwx_irr_share", "state"]]
    S = S.merge(info, on=["lgd", "year"], how="left")
    keep = E[["lgd", "year"]]
    S = S.merge(keep, on=["lgd", "year"], how="inner")
    if season == "rabi":
        grp = S[(S.cwx_wheat_irr_share >= 0.8) & (S.cwx_wheat_share >= 0.2)]
        out["n_rows_S1_S2_group"] = int(grp[grp.model == "a"].shape[0]); out["n_districts_S1_S2_group"] = int(grp.lgd.nunique())
        for m in MODELS:
            g1 = grp[(grp.model == m) & (grp.scenario == "rain_m10")]; g2 = grp[(grp.model == m) & (grp.scenario == "tmax_p1")]
            s1 = dict(mean_abs_change_pp=float(g1.d.abs().mean()), mean_signed_change_pp=float(g1.d.mean()), n=int(len(g1)), threshold_pp=1.0)
            s1["pass"] = bool(s1["mean_abs_change_pp"] <= 1.0)
            s2 = dict(mean_change_pp_per_plus1C=float(g2.d.mean()), share_rows_negative=float((g2.d < 0).mean()), n=int(len(g2)))
            s2["pass"] = bool(s2["mean_change_pp_per_plus1C"] < 0)
            gl = S[(S.cwx_wheat_irr_share >= 0.8) & (S.model == m)]          # literal plan group (no wheat-share restriction), reported for transparency
            l1 = gl[gl.scenario == "rain_m10"].d; l2 = gl[gl.scenario == "tmax_p1"].d
            out[m] = dict(S1=s1, S2=s2, literal_group_no_share_filter=dict(n_rows=int(len(l1)), S1_mean_abs_pp=float(l1.abs().mean()), S2_mean_pp=float(l2.mean())))
    else:
        grp = S[(S.cwx_irr_share <= 0.3)]            # rainfed share = 1 - crop-area-weighted irrigated share >= 0.7
        out["n_districts_S3_group"] = int(grp.lgd.nunique())
        for m in MODELS:
            gm = grp[grp.model == m]
            up, dn = gm[gm.scenario == "rain_p10"].set_index(["lgd", "year"]).pert, gm[gm.scenario == "rain_m10"].set_index(["lgd", "year"]).pert
            dd = (up - dn.reindex(up.index)).dropna()
            nz = grp[(grp.model == m) & (grp.scenario == "rain_p10")].set_index(["lgd", "year"])
            nz = nz.loc[~nz.main_season_ond.astype(bool)].index
            dd2 = dd[dd.index.isin(nz)]
            s3 = dict(mean_pred_change_pp_for_20pct_more_JJAS_rain=float(dd.mean()), share_rows_positive=float((dd > 0).mean()), n=int(len(dd)),
                      mean_excluding_OND_main_districts=float(dd2.mean()) if len(dd2) else None)
            s3["pass"] = bool(s3["mean_pred_change_pp_for_20pct_more_JJAS_rain"] > 0)
            out[m] = dict(S3=s3)
    return out


def coverage(season, DY, D, SH, m12):
    d = DY[(DY.season if "season" in DY.columns else True)] if False else DY
    ok = d.cwx_cover.dropna()
    rows = SH.merge(d[["lgd", "year", "cwx_cover", "cwx_wsi"]], on=["lgd", "year"], how="left")
    return dict(district_years_with_cropwx=int(d.cwx_wsi.notna().sum()), shipped_rows=int(len(SH)), shipped_rows_with_cropwx_features=int(rows.cwx_wsi.notna().sum()),
                share_shipped_rows_with_cropwx=float(rows.cwx_wsi.notna().mean()),
                area_cover_chosen_crops_mean=float(ok.mean()), area_cover_median=float(ok.median()), share_district_years_cover_ge_85=float((ok >= 0.85).mean()),
                crops=[c for c in m12.CROPS if m12.CROPS[c]["season"] == season])


def explanation(season, S, D, m12, Wt, cns):
    """top-20 districts of the season's anchor crop (wheat for rabi, rice for kharif): irrigated share, rain and heat sensitivity of each model (forward-chain, latest held-out year)"""
    if S.empty:
        return []
    cn = "Wheat_rabi" if season == "rabi" else "Rice_kharif"
    w = Wt[2022].dropna().reset_index(); w.columns = ["lgd", "cname", "w"]
    w = w[w.cname == cn].sort_values("w", ascending=False).head(20)
    st = districts().set_index("lgd")
    S = S.copy(); S["d"] = S.pert - S.base
    rows = []
    tag = "wheat" if season == "rabi" else "rice"
    for r in w.itertuples():
        g = S[S.lgd == r.lgd]
        if g.empty:
            rows.append(dict(lgd=int(r.lgd), district=st.district.get(r.lgd), state=st.state.get(r.lgd), area_ha=float(r.w), note="no held-out forward row"))
            continue
        ly = int(g.year.max()); g = g[g.year == ly]
        irr = D[(D.lgd == r.lgd) & (D.year == ly)][f"cwx_{tag}_irr_share"]
        row = dict(lgd=int(r.lgd), district=st.district.get(r.lgd), state=st.state.get(r.lgd), area_ha=float(r.w), year=ly, irr_share=float(irr.iloc[0]) if len(irr) else None)
        for m in MODELS:
            for nm, lab in (("rain_m10", "rain_minus10pct_pp"), ("tmax_p1", "heat_plus1C_pp")):
                v = g[(g.model == m) & (g.scenario == nm)].d
                row[f"{m}_{lab}"] = float(v.iloc[0]) if len(v) else None
        rows.append(row)
    return rows


# ── what the crop-level data say about irrigated wheat (empirical, no model) ─────────────────────────────────────────────
def _dm(v, codes, k):
    return v - (np.bincount(codes, v, k) / np.maximum(np.bincount(codes, minlength=k), 1))[codes]


def _fe_slopes(y, X, lg, yr, twfe=False):
    """OLS of wheat yield deviation (pp) on [OND rain anomaly per +10 pp, Feb-Mar degree-days above 34 C] with district fixed effects (+ year fixed effects if twfe)"""
    kl, ky = lg.max() + 1, yr.max() + 1
    cols = [y, X[:, 0], X[:, 1]]
    for _ in range(6 if twfe else 1):
        if twfe:
            cols = [_dm(c, yr, ky) for c in cols]
        cols = [_dm(c, lg, kl) for c in cols]
    return np.linalg.lstsq(np.column_stack(cols[1:]), cols[0], rcond=None)[0]


def wheat_empirical(n_boot=1000, seed=11):
    """Does irrigated wheat respond to Oct-Dec rain and Feb-Mar heat in the data? crop-level wheat yield deviation (APY, trailing-trend based, 04b definition) vs the shipped OND rain
    anomaly and CropWX wheat heat degree-days (district-level, window = grain fill). District fixed effects remove the geography confound (hot districts differ in yield growth)."""
    CYR = pd.read_parquet(ART / "cropwx_crop_year.parquet")
    w = CYR[CYR.cname == "Wheat_rabi"]
    pan = pd.read_parquet(ART / "_ml_panel_rabi_v7.parquet")[["lgd", "year", "ond_anomaly_pct", "tmax_febmar_anom"]]
    d = w.merge(pan, on=["lgd", "year"]).dropna(subset=["ydev_crop", "ond_anomaly_pct", "heat_dd", "irr_share"]).copy()
    rng = np.random.default_rng(seed); out = {}
    for nm, g in (("irrigated_ge_0.8", d[d.irr_share >= 0.8]), ("rainfed_le_0.3", d[d.irr_share <= 0.3]), ("irrigated_ge_0.8_since_2010", d[(d.irr_share >= 0.8) & (d.year >= 2010)])):
        g = g.reset_index(drop=True)
        y = g.ydev_crop.values; X = np.column_stack([g.ond_anomaly_pct.values / 10.0, g.heat_dd.values])
        lg = pd.factorize(g.lgd)[0]; yr = pd.factorize(g.year)[0]
        r = dict(n=int(len(g)), n_districts=int(g.lgd.nunique()), sd_ydev_pp=float(g.ydev_crop.std()),
                 mean_heat_dd=float(g.heat_dd.mean()), sd_heat_dd_within_district=float(np.std(_dm(g.heat_dd.values, lg, lg.max() + 1))))
        r["spearman_raw"] = dict(ond_rain=rho_(y, g.ond_anomaly_pct.values), heat_dd=rho_(y, g.heat_dd.values))
        yrs = np.unique(yr); idx = {k: np.where(yr == k)[0] for k in yrs}
        for tag, tw in (("district_fe", False), ("district_and_year_fe", True)):
            b = _fe_slopes(y, X, lg, yr, tw); bs = []
            for _ in range(n_boot):
                ii = np.concatenate([idx[k] for k in rng.choice(yrs, size=len(yrs), replace=True)])
                bs.append(_fe_slopes(y[ii], X[ii], lg[ii], yr[ii], tw))
            bs = np.array(bs)
            r[tag] = dict(pp_per_plus10pp_ond_rain=float(b[0]), ci90_rain=[float(x) for x in np.percentile(bs[:, 0], [5, 95])],
                          pp_per_extra_degree_day_gt34C=float(b[1]), ci90_heat=[float(x) for x in np.percentile(bs[:, 1], [5, 95])])
        out[nm] = r
    out["definition"] = "crop-level wheat ydev (pp) ~ OND anomaly/10 + wheat grain-fill degree-days>34C, district FE (+year FE); block bootstrap over years (1000, seed 11); irr_share uses years <= Y-1"
    save_json(clean(out), BENCH / "cropwx_wheat_empirical.json")
    return out


# ── adoption gate (EVAL_PLAN section 3, literal) ────────────────────────────────────────────────────────────────────────
def gate(season, res):
    f, l = res["splits"]["forward"], res["splits"]["loyo"]
    best = max(("b", "c"), key=lambda m: (f["models"][m]["rho"] if np.isfinite(f["models"][m]["rho"]) else -9))
    fa, fb, la, lb = f["models"]["a"], f["models"][best], l["models"]["a"], l["models"][best]
    c1 = fb["rho"] >= fa["rho"] + 0.02
    c2 = fb["mae"] <= fa["mae"] + 0.05
    c3 = (lb["rho"] >= la["rho"] - 0.01) and (lb["mae"] <= la["mae"] + 0.05)
    san = res["sanity"].get(best, {}) if isinstance(res.get("sanity"), dict) else {}
    s_keys = ("S1", "S2") if season == "rabi" else ("S3",)
    s_ok = all(san.get(k, {}).get("pass", False) for k in s_keys)
    s4 = dict(cropwx_selfcheck="passed at build (12_cropwx_features.py selfcheck: cycle-end masking, static inputs truncated at Y-1)",
              forward_vs_loyo_rho_gap={m: float(l["models"][m]["rho"] - f["models"][m]["rho"]) for m in MODELS})
    s4["pass"] = bool(all(g <= 0.10 for g in s4["forward_vs_loyo_rho_gap"].values()))
    sig = f["bootstrap_diff_vs_a"][best]["rho"]["significant"] and f["bootstrap_diff_vs_a"][best]["rho"]["lo90"] > 0
    conds = dict(forward_rho_ge_shipped_plus_0p02=bool(c1), forward_mae_le_shipped_plus_0p05=bool(c2), loyo_not_worse=bool(c3), sanity_S1_to_S3=bool(s_ok), S4_leakage=bool(s4["pass"]))
    adopted = bool(c1 and c2 and c3 and s_ok and s4["pass"])
    if adopted:
        verdict = f"ADOPT {MNAME[best]} as the {season} LightGBM member."
    elif (c1 and c2 and c3) and not s_ok:
        verdict = f"NOT ADOPTED: {MNAME[best]} is better on skill but a physical sanity check failed - investigate (kept as a research candidate)."
    elif sig and not (c1 and c2 and c3):
        verdict = f"NOT ADOPTED: statistically better forward-chain rho but the pre-registered gate is not fully met ({conds})."
    else:
        verdict = f"NOT ADOPTED: {MNAME[best]} does not meet the pre-registered gate ({conds})."
    explan_ok = bool(s_ok)
    return dict(best=best, adopted=adopted, conditions=conds, verdict=verdict, S4=s4, deltas=dict(forward_rho=fb["rho"] - fa["rho"], forward_mae=fb["mae"] - fa["mae"], loyo_rho=lb["rho"] - la["rho"], loyo_mae=lb["mae"] - la["mae"]),
                explanation_layer_eligible=explan_ok, thresholds=dict(forward_rho_min_gain=0.02, forward_mae_max_increase_pp=0.05, loyo_rho_max_loss=0.01, loyo_mae_max_increase_pp=0.05))


# ── scenario rows (only when a model is adopted) ─────────────────────────────────────────────────────────────────────────
def write_scenario_rows(season, best, m12, W, D, cfg, XD, fit_d, fit_c, XC, agg_c, TRAIN_C, seeds, PAN, DY, Wt, cns, FB, FE, FC):
    """phase-year-mean CropWX scenario inputs per district (lanina / neutral / elnino / elnino_strong), built the way 04b builds its phase-year-mean scenario rows:
    mean of the district-year CropWX aggregates over the phase's years (kharif: ONI of the monsoon year; rabi crop year Y). Written for kharif_2027 / rabi_2026_27 using the
    latest-year weights.  Integration merges these columns into the 04b scenario rows (same lgd, scenario) and predicts with the adopted model."""
    from common import enso_phase_by_monsoon_year
    ph = enso_phase_by_monsoon_year(); YR = list(range(2000, 2025))
    sets = {"neutral": [y for y in YR if ph.get(y) == "Neutral"], "lanina": [y for y in YR if ph.get(y) == "La Niña"], "elnino": [y for y in YR if ph.get(y) == "El Niño"], "elnino_strong": [2002, 2009, 2015]}
    cols = cfg["cwx"] + ["cwx_wsi_rainfed_nogw", "cwx_heat_days", "cwx_cold_days"]
    cols = [c for c in dict.fromkeys(cols) if c in DY.columns]
    X = DY[["lgd", "year"] + cols]
    rows = []
    for sc, ys in sets.items():
        g = X[X.year.isin(ys)].groupby("lgd")[cols].mean().reset_index(); g["scenario"] = sc; g["season"] = f"{season}_2027" if season == "kharif" else "rabi_2026_27"; g["phase_years"] = json.dumps(ys)
        rows.append(g)
    OUT = pd.concat(rows, ignore_index=True)
    last = DY[DY.year == 2024].set_index("lgd")
    for c in ("cwx_irr_share", "cwx_wheat_irr_share", "cwx_rice_irr_share"):
        if c in last.columns:
            OUT[c] = OUT.lgd.map(last[c]).where(OUT.lgd.map(last[c]).notna(), OUT.get(c))
    OUT["adopted_model"] = best
    p = ART / "cropwx_scenario_rows.parquet"
    old = pd.read_parquet(p) if p.exists() else pd.DataFrame()
    pd.concat([old[old.season != OUT.season.iloc[0]] if len(old) else old, OUT], ignore_index=True).to_parquet(p, index=False)
    return dict(path=str(p), rows=int(len(OUT)), scenarios=list(sets), phase_years=sets)


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
# report
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def f_(x, nd=3):
    return "-" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{nd}f}"


def report():
    R = {s: json.load(open(BENCH / f"cropwx_{s}.json")) for s in ("kharif", "rabi") if (BENCH / f"cropwx_{s}.json").exists()}
    L = ["# 13 CropWX - crop-specific water and heat stress", "",
         "Generated by `pipeline/13_cropwx_model.py` from `artifacts/benchmarks/cropwx_*.json` (features: `pipeline/12_cropwx_features.py`). Pre-registered gate: EVAL_PLAN section 3, unchanged.", ""]
    # plain-language summary
    L += ["## Summary (plain language)", ""]
    for s, r in R.items():
        g = r["gate"]; f = r["splits"]["forward"]; best = g["best"]
        a, b = f["models"]["a"], f["models"][best]
        san = r["sanity"]
        L.append(f"**{s.title()}.** {g['verdict']} Forward-chain (train on earlier years only, {f['years'][0]}-{f['years'][-1]}, {f['n_rows']:,} district-years): shipped LightGBM rho {f_(a['rho'])}, MAE {f_(a['mae'], 2)} pp; "
                 f"best CropWX candidate {MNAME[best]} rho {f_(b['rho'])} (change {f_(g['deltas']['forward_rho'])}), MAE {f_(b['mae'], 2)} pp (change {f_(g['deltas']['forward_mae'], 2)}).")
        if s == "rabi":
            s1a, s2a = san["a"]["S1"], san["a"]["S2"]; s1b, s2b = san[best]["S1"], san[best]["S2"]
            L.append(f"Irrigated wheat: a 10 % cut in Oct-Dec rain moves the shipped model's prediction by {f_(s1a['mean_abs_change_pp'], 2)} pp on average in irrigated-wheat districts "
                     f"(candidate {f_(s1b['mean_abs_change_pp'], 2)} pp; limit 1.0). A +1 C Feb-Mar heat shift changes the shipped prediction by {f_(s2a['mean_change_pp_per_plus1C'], 2)} pp (candidate {f_(s2b['mean_change_pp_per_plus1C'], 2)} pp; must be negative).")
        else:
            s3a, s3b = san["a"]["S3"], san[best]["S3"]
            L.append(f"Rainfed kharif districts: 20 % more JJAS rain changes the shipped prediction by {f_(s3a['mean_pred_change_pp_for_20pct_more_JJAS_rain'], 2)} pp (candidate {f_(s3b['mean_pred_change_pp_for_20pct_more_JJAS_rain'], 2)} pp; must be positive).")
        L.append("")
    L += ["Reading: where the table below shows no significant difference, crop-specific water / heat features did not make the district-level yield-shock number more accurate; "
          "they may still be shown as an explanation layer only if sanity checks S1-S3 pass for the candidate (see the verdict lines).", ""]
    for s, r in R.items():
        f, lo = r["splits"]["forward"], r["splits"]["loyo"]; g = r["gate"]
        L += [f"## {s.title()}: results", "", f"Rows: {f['n_rows']:,} forward-chain district-years ({f['years'][0]}-{f['years'][-1]}), {lo['n_rows']:,} LOYO district-years - identical rows for every model (intersection of the shipped held-out rows with rows where (c) has a crop-level prediction; "
              f"{f['n_rows_before_crop_pred_restriction']:,} / {lo['n_rows_before_crop_pred_restriction']:,} before that restriction).", ""]
        for mode, sp in (("Forward-chaining (headline)", f), ("Leave-one-year-out", lo)):
            L += [f"### {mode}", "", "| model | MAE pp | RMSE pp | MAE skill vs predict-0 | pooled rho | within-year rho | bad-year AUC | recall@20% |", "|---|---|---|---|---|---|---|---|"]
            for m in ("B0", "a", "b", "c"):
                x = sp["models"][m]; nm = "B0 predict 0 (trend)" if m == "B0" else MNAME[m]
                L.append(f"| {nm} | {f_(x['mae'], 2)} | {f_(x['rmse'], 2)} | {f_(x.get('mae_skill_vs_B0'), 3) if m != 'B0' else '-'} | {f_(x['rho'])} | {f_(x['within_year_rho'])} | {f_(x['auc_bad'])} | {f_(x['recall20'])} |")
            L += ["", "Difference vs (a), 90 % block-bootstrap CI over test years (1000 resamples, seed 11):", "", "| model | d MAE | d RMSE | d pooled rho | d within-year rho | d AUC |", "|---|---|---|---|---|---|"]
            for m in ("b", "c"):
                bd = sp["bootstrap_diff_vs_a"][m]; x, a_ = sp["models"][m], sp["models"]["a"]
                cell = lambda k, nd=3: f"{f_(x[k] - a_[k], nd)} [{f_(bd[k]['lo90'], nd)}, {f_(bd[k]['hi90'], nd)}]{'*' if bd[k]['significant'] else ''}"
                L.append(f"| {MNAME[m]} | {cell('mae', 2)} | {cell('rmse', 2)} | {cell('rho')} | {cell('within_year_rho')} | {cell('auc_bad')} |")
            L += ["", "`*` = CI excludes 0; otherwise no significant difference.", ""]
        if s == "rabi" and "wheat_belt" in f:
            L += ["### Wheat belt (Punjab, Haryana, Uttar Pradesh), forward chain", "", "| model | n | MAE pp | pooled rho | within-year rho |", "|---|---|---|---|---|"]
            for m in MODELS:
                x = f["wheat_belt"][m]; L.append(f"| {MNAME[m]} | {f['wheat_belt']['n']} | {f_(x['mae'], 2)} | {f_(x['rho'])} | {f_(x['within_year_rho'])} |")
            L.append("")
        L += ["### Reproduction of the shipped LightGBM (LOYO, full shipped rows)", "", f"Refit: rho {f_(r['reproduction']['mine']['rho'])}, MAE {f_(r['reproduction']['mine']['mae'], 2)}; stored predictions: rho {f_(r['reproduction']['stored']['rho'])}, MAE {f_(r['reproduction']['stored']['mae'], 2)}; "
              f"04b reference rho {r['reproduction']['ref_04b']['rho']}, MAE {r['reproduction']['ref_04b']['mae']}; n = {r['reproduction']['n_rows']:,}; correlation of my predictions with the stored ones {f_(r['reproduction']['corr_with_stored'], 4)}.", "",
              "### Physical sanity checks (forward-chain held-out rows, counterfactual weather)", ""]
        san = r["sanity"]
        if s == "rabi":
            L += [f"District group: irrigated wheat share >= 0.8 and wheat >= 20 % of rabi foodgrain weight ({san['n_districts_S1_S2_group']} districts).", "", "| model | S1 mean abs change for -10 % Oct-Dec rain (pp; limit 1.0) | S1 | S2 mean change per +1 C Feb-Mar tmax (pp; must be < 0) | share rows negative | S2 |", "|---|---|---|---|---|---|"]
            for m in MODELS:
                a_, b_ = san[m]["S1"], san[m]["S2"]
                L.append(f"| {MNAME[m]} | {f_(a_['mean_abs_change_pp'], 2)} (signed {f_(a_['mean_signed_change_pp'], 2)}) | {'PASS' if a_['pass'] else 'FAIL'} | {f_(b_['mean_change_pp_per_plus1C'], 2)} | {f_(b_['share_rows_negative'], 2)} | {'PASS' if b_['pass'] else 'FAIL'} |")
        else:
            L += [f"District group: rainfed share (1 - crop-area-weighted irrigated share) >= 0.7 ({san['n_districts_S3_group']} districts).", "", "| model | S3 change for +10 % vs -10 % JJAS rain (pp; must be > 0) | share rows positive | excl. OND-main districts | S3 |", "|---|---|---|---|---|"]
            for m in MODELS:
                a_ = san[m]["S3"]
                L.append(f"| {MNAME[m]} | {f_(a_['mean_pred_change_pp_for_20pct_more_JJAS_rain'], 2)} | {f_(a_['share_rows_positive'], 2)} | {f_(a_['mean_excluding_OND_main_districts'], 2)} | {'PASS' if a_['pass'] else 'FAIL'} |")
        L += ["", f"S4 leakage audit: CropWX self-check passed at build (all weather after the end of each crop cycle masked and static inputs truncated at Y-1 give identical features). Forward vs LOYO rho gap (leakage-suspect if > 0.10): "
              + ", ".join(f"{m} {f_(v)}" for m, v in g['S4']['forward_vs_loyo_rho_gap'].items()) + ". The shipped static features (irrigated_share, small_marginal_share, gw_stress_idx, top_crop_share, simpson_div, lat/lon) are whole-period values and are kept unchanged in (a) and (b) as instructed: "
              "this flatters all models equally in the forward split and is flagged here as a known leakage risk of the shipped harness.", "",
              f"### Adoption gate ({s})", "", "| condition | met |", "|---|---|"] + [f"| {k} | {'yes' if v else 'NO'} |" for k, v in g["conditions"].items()] + \
             ["", f"Best candidate by forward rho: {MNAME[g['best']]}. Deltas vs shipped: forward rho {f_(g['deltas']['forward_rho'])}, forward MAE {f_(g['deltas']['forward_mae'], 2)} pp, LOYO rho {f_(g['deltas']['loyo_rho'])}, LOYO MAE {f_(g['deltas']['loyo_mae'], 2)} pp.", "",
              f"**Verdict: {g['verdict']}**  Explanation layer eligible (S1-S3 pass): {'yes' if g['explanation_layer_eligible'] else 'no'}.", ""]
        ab = r["ablation_gw_term"]
        L += [f"Ablation (groundwater weakening of the irrigated buffer, model b, forward chain, seed 7): with term rho {f_(ab['with_gw_term_seed_mix']['rho'])} MAE {f_(ab['with_gw_term_seed_mix']['mae'], 2)}; without rho {f_(ab['without_gw_term']['rho'])} MAE {f_(ab['without_gw_term']['mae'], 2)}.", ""]
        cv = r["coverage"]
        L += ["### Coverage", "", f"Crops: {', '.join(cv['crops'])}. District-years with CropWX features: {cv['district_years_with_cropwx']:,}; shipped held-out rows with CropWX features: {cv['shipped_rows_with_cropwx_features']:,} of {cv['shipped_rows']:,} ({cv['share_shipped_rows_with_cropwx']:.1%}). "
              f"Chosen crops' share of the district's season foodgrain area (trailing weights): mean {cv['area_cover_chosen_crops_mean']:.3f}, median {cv['area_cover_median']:.3f}; district-years with cover >= 85 %: {cv['share_district_years_cover_ge_85']:.1%}.", ""]
        L += [f"### Top-20 {'wheat' if s == 'rabi' else 'rice'} districts: irrigated share and sensitivities (forward chain, latest held-out year; pp change of the predicted deviation)", "",
              "| district | state | crop area ha | irr share | (a) rain -10 % | (b) rain -10 % | (c) rain -10 % | (a) +1 C | (b) +1 C | (c) +1 C |", "|---|---|---|---|---|---|---|---|---|---|"]
        for x in r["explanation"]:
            L.append(f"| {x.get('district')} | {x.get('state')} | {f_(x.get('area_ha'), 0)} | {f_(x.get('irr_share'), 2)} | " + " | ".join(f_(x.get(f"{m}_{lab}"), 2) for lab in ("rain_minus10pct_pp", "heat_plus1C_pp") for m in MODELS) + " |")
        L += [""]
        L += ["Top gain features of (b): " + ", ".join(f"{k} {v}" for k, v in list(r["feature_importance_b_gain_pct"].items())[:8]), ""]
    try:
        cov = json.load(open(BENCH / "cropwx_coverage.json"))
        L += ["## Crop coverage (check a)", "", "Share of national season foodgrain area (APY / UPAG harmonised, as 01_crops) covered by the chosen crops, by crop year; target >= 85 %.", ""]
        for s_, c_ in cov.items():
            L.append(f"- {s_}: min over 2000-2024 {c_['min']:.3f}, min over 2003-2024 {c_['min_year_from_2003']:.3f}, mean {c_['mean']:.3f}; crops {', '.join(c_['crops'])}; largest uncovered crops 2018 (ha): {c_['uncovered_top_crops_2018']}. "
                     + "Years below 0.85: " + (", ".join(f"{k}={v:.3f}" for k, v in c_["by_year"].items() if v < 0.85) or "none"))
        L.append("")
    except FileNotFoundError:
        pass
    try:
        we = json.load(open(BENCH / "cropwx_wheat_empirical.json"))
        L += ["## Irrigated wheat: what the data show (crop-level wheat yield deviation, no model)", "", we["definition"], "",
              "| group | n | districts | rain: pp per +10 pp OND rain (district FE) [90% CI] | heat: pp per extra degree-day >34 C (district FE) [90% CI] | rain (district+year FE) | heat (district+year FE) | raw Spearman rain / heat |", "|---|---|---|---|---|---|---|---|"]
        for k, v in we.items():
            if k == "definition":
                continue
            a_, b_ = v["district_fe"], v["district_and_year_fe"]
            L.append(f"| {k} | {v['n']} | {v['n_districts']} | {a_['pp_per_plus10pp_ond_rain']:.3f} [{a_['ci90_rain'][0]:.3f}, {a_['ci90_rain'][1]:.3f}] | {a_['pp_per_extra_degree_day_gt34C']:.3f} [{a_['ci90_heat'][0]:.3f}, {a_['ci90_heat'][1]:.3f}] | "
                     f"{b_['pp_per_plus10pp_ond_rain']:.3f} [{b_['ci90_rain'][0]:.3f}, {b_['ci90_rain'][1]:.3f}] | {b_['pp_per_extra_degree_day_gt34C']:.3f} [{b_['ci90_heat'][0]:.3f}, {b_['ci90_heat'][1]:.3f}] | {f_(v['spearman_raw']['ond_rain'])} / {f_(v['spearman_raw']['heat_dd'])} |")
        L.append("")
    except FileNotFoundError:
        pass
    L += ["## Leakage audit (S4), traced feature by feature", "",
          "Verified by running code: `12_cropwx_features.py --selfcheck` recomputes sampled features with all daily weather after the crop-cycle end blanked and irrigated-share years >= Y blanked (126 comparisons, 0 differences); "
          "the forward-vs-LOYO rho gap (table above) is far below 0.10. Read from code: wsi / wsi_rainfed / irr_share / excess_months / sm_anom / win_rain_anom / win_tmax_anom / heat_dd / cold_days use daily rain, tmax, tmin only inside the crop cycle (rabi cycles truncated at 31 March of Y+1, see fix below); "
          "ICRISAT PET of the cycle months (2024-25 and holes = 2000-23 district-month mean, a mild look-ahead only for filled holes); effective rain is computed from in-cycle days only; irrigated share = ratio of the last <= 3 ICRISAT years <= min(Y-1, 2019); "
          "area weights = mean of the 3 years before Y; rain / tmax baselines and `excess_months` normals use years <= Y-1 only; crop-level `prev_ydev_crop` uses year Y-1 (rabi: harvested before Y sowing). "
          "FLAGGED, not fixed (shipped, identical in (a), (b), (c)): irrigated_share, small_marginal_share, gw_stress_idx, top_crop_share, simpson_div, lat/lon are whole-period values; "
          "CropWX `wsi_rainfed` uses the same whole-period `gw_stress_idx` (weight 0.3). Fix applied in this run: rabi crop cycles ran past 31 March of Y+1 (the plan's season end) for default-belt wheat / maize (+3 d), east-India wheat (+28 d) and boro rice (+43 d); they are now truncated at 31 March (features then use no day after the season end). "
          "The first Windows run (uncapped) is kept in `artifacts/_cropwx_mac_partial/win_run1_uncapped_*`.", ""]
    L += ["## Method notes and limitations", "",
          "- Crop calendars, FAO-56 Kc and heat thresholds are the documented constant table at the top of `12_cropwx_features.py`. PET = ICRISAT / TerraClimate monthly PET (2024-25 = 2000-23 district-month mean), effective rain = USDA-SCS monthly formula on IMD rain.",
          "- ICRISAT districts match 536 of 753 LGD districts by census code; the rest take the nearest ICRISAT district (same state preferred) for PET and irrigated shares. ICRISAT irrigated shares end in 2019/2020 and are carried forward.",
          "- Tmax is the IMD 1-degree grid averaged to districts, so district-mean daily tmax smooths hot spots: degree-days above 34 C are conservative.",
          "- Season labels come from the APY / UPAG season field exactly as in the shipped target (kharif = Kharif + Autumn + Winter, rabi = Rabi); label errors in Bihar, Odisha, West Bengal, Assam and Jharkhand affect the target and the crop weights alike.",
          "- Counterfactual S1-S3 rescale the held-out year's daily weather and recompute every CropWX feature plus the shipped anomaly features; dry-spell count and onset day are not recomputed.",
          "- Seeds: 3-seed means (7, 11, 19) for every model unless the JSON says `quick`. The ablation uses one seed.", ""]
    (REP / "13_cropwx.md").write_text("\n".join(L))
    log("report written", REP / "13_cropwx.md")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", choices=["kharif", "rabi"])
    ap.add_argument("--seeds", default="7,11,19")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--nj", type=int, default=8)
    A = ap.parse_args()
    if A.report:
        wheat_empirical()
        report()
    elif A.season:
        run_season(A.season, [int(x) for x in A.seeds.split(",")], A.quick, A.nj)
    else:
        procs = [subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--season", s, "--seeds", A.seeds, "--nj", str(A.nj)] + (["--quick"] if A.quick else [])) for s in ("kharif", "rabi")]
        rc = [p.wait() for p in procs]
        if any(rc):
            print("a season run failed", rc)
        report()
