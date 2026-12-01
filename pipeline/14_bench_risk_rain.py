"""14_bench_risk_rain.py - EVAL_PLAN sections 5 (risk score and bands) and 6 (rain outlook).

Outputs: artifacts/benchmarks/risk_score.json, artifacts/benchmarks/rain_outlook.json, artifacts/reports/14_bench_risk_rain.md

Read-only with respect to the production pipeline: 04_risk.py is NOT edited and NOT imported as a module (importing would run everything and
overwrite artifacts).  Instead its source up to the end of the hindcast block (everything before the NREGA/outlook/export code that writes files) is
exec'd in memory with HIND_YEARS extended by 2018, which gives the same arrays the production run holds (score components, hindcast arrays,
thresholds).  The exec'd prefix performs no file writes (checked by grep) and reproduces the shipped hindcast numbers (checked in `self_checks`).

Run: python3 pipeline/14_bench_risk_rain.py        (~2-4 min)
"""
from __future__ import annotations
import json, math, re, sys, time, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
from scipy.special import ndtr

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
sys.path.insert(0, str(ROOT / "pipeline"))
T0 = time.time()
SEED = 11
NBOOT = 1000
NPERT = 500
BAD = -10.0
CAPTURE_Q = 0.20


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def rnd(x, nd=3):
    if x is None:
        return None
    try:
        x = float(x)
    except Exception:
        return None
    return None if (math.isnan(x) or math.isinf(x)) else round(x, nd)


# ───────────────────────── 0. run the 04_risk prefix in memory ─────────────────────────
SRC = (ROOT / "pipeline" / "04_risk.py").read_text().split("\n")
cut = next(i for i, l in enumerate(SRC) if l.startswith("elig, rabi_elig = _elig_x, _rabi_elig_x"))
code = "\n".join(SRC[: cut + 1])
assert code.count("HIND_YEARS = [2009, 2014, 2015, 2023]") == 1
assert not re.search(r"to_parquet|save_json\(|write_text|open\([^)]*[\"']w", code), "prefix writes files - refusing to exec"
code = code.replace("HIND_YEARS = [2009, 2014, 2015, 2023]", "HIND_YEARS = [2009, 2014, 2015, 2018, 2023]")
NS = {"__file__": str(ROOT / "pipeline" / "04_risk.py"), "__name__": "risk_prefix"}
import io, contextlib
_buf = io.StringIO()
with contextlib.redirect_stdout(_buf):
    exec(compile(code, "04_risk_prefix", "exec"), NS)
log("04_risk prefix executed; hindcast kharif keys", list(NS["HC"]), "rabi", list(NS["HCR"]))
N = NS["N"]; LGD = NS["df"].lgd.values.astype(int)
K_YEARS = [2009, 2014, 2015, 2018, 2023]
R_YEARS = [2009, 2015, 2021, 2022]
DISTR = json.load(open(ART / "districts.json"))
DI = {int(d["lgd"]): d for d in DISTR}
KPI = json.load(open(ART / "kpis.json"))

# ───────────────────────── 1. metrics ─────────────────────────
def auc_(score, y):
    """Mann-Whitney AUC of score for y==1 (ties 0.5). NaN if one class is empty."""
    y = np.asarray(y, bool); n1 = int(y.sum()); n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    r = stats.rankdata(score)
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def capture_(score, y, q=CAPTURE_Q):
    y = np.asarray(y, bool)
    if y.sum() == 0:
        return np.nan
    k = int(math.ceil(q * len(y)))
    top = np.argsort(-score, kind="stable")[:k]
    return float(y[top].sum() / y.sum())


def lift_tertile(score, y):
    """P(bad | top third by score) / P(bad | bottom third)."""
    y = np.asarray(y, bool); n = len(y); k = n // 3
    o = np.argsort(-score, kind="stable")
    hi, lo = y[o[:k]].mean(), y[o[-k:]].mean()
    return float(hi / lo) if lo > 0 else np.nan


def lift_fixed(score, y, t_lo, t_hi):
    y = np.asarray(y, bool)
    hi = score >= t_hi; lo = score < t_lo
    if hi.sum() < 5 or lo.sum() < 5:
        return np.nan
    plo = y[lo].mean()
    return float(y[hi].mean() / plo) if plo > 0 else np.nan


def ci(v, lo=2.5, hi=97.5):
    v = np.asarray(v, float); v = v[np.isfinite(v)]
    if len(v) < 20:
        return [None, None, int(len(v))]
    return [rnd(np.percentile(v, lo)), rnd(np.percentile(v, hi)), int(len(v))]


def one_year_metrics(score, dev, t_lo=None, t_hi=None):
    ok = np.isfinite(score) & np.isfinite(dev)
    s, d = score[ok], dev[ok]
    y = d <= BAD
    out = dict(n=int(ok.sum()), n_bad=int(y.sum()), base_rate=float(y.mean()) if len(y) else np.nan,
               auc=auc_(s, y), capture=capture_(s, y), lift_tertile=lift_tertile(s, y) if len(s) >= 30 else np.nan)
    if t_hi is not None:
        out["lift_fixed"] = lift_fixed(s, y, t_lo, t_hi)
    return out


def evaluate(name_to_mat, dev_mat, years, t_lo=None, t_hi=None, rng_seed=SEED, ref="risk_score_shipped_hindcast", paired_with=None):
    """name_to_mat: {predictor: D x Y matrix}; dev_mat: D x Y.  Bootstrap over districts (1000, seed 11), the same resample for every predictor and year (paired).
    Returns per-year point estimates + CIs and the stacked-pooled / mean-of-years versions."""
    D, Yn = dev_mat.shape
    names = list(name_to_mat)
    rng = np.random.default_rng(rng_seed)
    point = {n: [] for n in names}
    for j in range(Yn):
        for n in names:
            point[n].append(one_year_metrics(name_to_mat[n][:, j], dev_mat[:, j], t_lo if n == ref else None, t_hi if n == ref else None))
    # pooled point estimates
    def pooled(idx, n):
        ss, dd, per = [], [], []
        for j in range(Yn):
            s = name_to_mat[n][idx, j]; d = dev_mat[idx, j]
            ok = np.isfinite(s) & np.isfinite(d)
            ss.append(s[ok]); dd.append(d[ok])
            m = one_year_metrics(s, d)
            per.append((m["auc"], m["capture"], m["lift_tertile"]))
        S = np.concatenate(ss); Dv = np.concatenate(dd); y = Dv <= BAD
        per = np.array(per, float)
        return dict(auc_stacked=auc_(S, y), capture_stacked=capture_(S, y), lift_stacked=lift_tertile(S, y),
                    auc_mean_years=float(np.nanmean(per[:, 0])), capture_mean_years=float(np.nanmean(per[:, 1])), lift_mean_years=float(np.nanmean(per[:, 2])),
                    n_rows=int(len(S)), n_bad=int(y.sum()), base_rate=float(y.mean()))
    allidx = np.arange(D)
    pool_pt = {n: pooled(allidx, n) for n in names}
    # bootstrap
    boot_year = {n: [[] for _ in range(Yn)] for n in names}
    boot_pool = {n: [] for n in names}
    for b in range(NBOOT):
        idx = rng.integers(0, D, D)
        for j in range(Yn):
            dv = dev_mat[idx, j]
            for n in names:
                m = one_year_metrics(name_to_mat[n][idx, j], dv)
                boot_year[n][j].append((m["auc"], m["capture"], m["lift_tertile"]))
        for n in names:
            boot_pool[n].append(pooled(idx, n))
    res = {"years": {}, "pooled": {}}
    for j, Y in enumerate(years):
        res["years"][str(Y)] = {}
        for n in names:
            p = point[n][j]; bt = np.array(boot_year[n][j], float)
            e = dict(n=p["n"], n_bad=p["n_bad"], base_rate=rnd(p["base_rate"]), capture_max_possible=rnd(min(1.0, CAPTURE_Q / p["base_rate"])) if p["base_rate"] else None,
                     auc=rnd(p["auc"]), auc_ci95=ci(bt[:, 0]), capture=rnd(p["capture"]), capture_ci95=ci(bt[:, 1]),
                     lift_top_vs_bottom_third=rnd(p["lift_tertile"], 2), lift_ci95=ci(bt[:, 2]),
                     lift_undefined_share_boot=rnd(float(np.mean(~np.isfinite(bt[:, 2]))), 3))
            if "lift_fixed" in p:
                e["lift_shipped_thresholds"] = rnd(p["lift_fixed"], 2)
            res["years"][str(Y)][n] = e
    for n in names:
        bp = boot_pool[n]
        g = lambda k: [x[k] for x in bp]
        pt = pool_pt[n]
        res["pooled"][n] = dict(
            n_rows=pt["n_rows"], n_bad=pt["n_bad"], base_rate=rnd(pt["base_rate"]),
            auc_mean_of_years=rnd(pt["auc_mean_years"]), auc_mean_of_years_ci95=ci(g("auc_mean_years")),
            auc_stacked=rnd(pt["auc_stacked"]), auc_stacked_ci95=ci(g("auc_stacked")),
            capture_mean_of_years=rnd(pt["capture_mean_years"]), capture_mean_of_years_ci95=ci(g("capture_mean_years")),
            capture_stacked=rnd(pt["capture_stacked"]), capture_stacked_ci95=ci(g("capture_stacked")),
            lift_mean_of_years=rnd(pt["lift_mean_years"], 2), lift_mean_of_years_ci95=ci(g("lift_mean_years")),
            lift_stacked=rnd(pt["lift_stacked"], 2), lift_stacked_ci95=ci(g("lift_stacked")))
    # paired difference of mean-of-years AUC: ref vs each baseline
    if ref in names:
        res["paired_auc_diff_vs_ref"] = {}
        ref_b = np.array([x["auc_mean_years"] for x in boot_pool[ref]], float)
        for n in names:
            if n == ref:
                continue
            nb = np.array([x["auc_mean_years"] for x in boot_pool[n]], float)
            dlt = ref_b - nb
            res["paired_auc_diff_vs_ref"][n] = dict(diff=rnd(pool_pt[ref]["auc_mean_years"] - pool_pt[n]["auc_mean_years"]),
                                                    ci90=[rnd(np.nanpercentile(dlt, 5)), rnd(np.nanpercentile(dlt, 95))],
                                                    ref_beats=bool(np.nanpercentile(dlt, 5) > 0), ref_loses=bool(np.nanpercentile(dlt, 95) < 0))
    return res


# ───────────────────────── 2. build predictor matrices ─────────────────────────
def mat_from(dct, key, years):
    return np.column_stack([np.asarray(dct[Y][key], float) for Y in years])


HC, HCR = NS["HC"], NS["HCR"]
rain_imp = NS["rain_imp"]; stunt = np.asarray(NS["stunt"], float); S_val = NS["S_val"]; C_val = NS["C_val"]
rng_rand = np.random.default_rng(SEED)


def baseline_cols(nyears, fill_ref):
    """Static baselines (rainfed share, stunting, S, C) broadcast over years.  NaNs filled with the median (count reported)."""
    out = {}
    fills = {}
    for nm, v in (("rainfed_share", rain_imp), ("stunting", stunt), ("sensitivity_S_only", S_val), ("capacity_C_only", C_val)):
        v = np.asarray(v, float).copy(); nf = int((~np.isfinite(v) & fill_ref).sum())
        v = np.where(np.isfinite(v), v, np.nanmedian(v[fill_ref]))
        out[nm] = np.column_stack([v] * nyears); fills[nm] = nf
    out["random_seed11"] = rng_rand.random((N, nyears))
    return out, fills


def kharif_block():
    years = K_YEARS
    dev = mat_from(HC, "dev", years); score = mat_from(HC, "pred", years)
    anom = mat_from(HC, "anom", years)
    P = {"risk_score_shipped_hindcast": score}
    bl, fills = baseline_cols(len(years), np.isfinite(score).any(1))
    P.update(bl)
    P["dry_year_only(-rain_anomaly)"] = np.where(np.isfinite(score), -anom, np.nan)
    # out-of-sample (leave-one-year-out) ML shocks as predictors of the loss (more negative shock = worse)
    P["lgbm_oos_shock(-shock)"] = np.column_stack([-np.asarray(HC[Y]["lgbm_oos"], float) for Y in years])
    P["analog_oos_shock(-shock)"] = np.column_stack([-np.asarray(HC[Y]["analog_oos"], float) for Y in years])
    # variant: the same score recomputed with the leave-one-year-out ensemble shock instead of the in-sample beta x anomaly shock
    w = NS["ML_META"]["weights"]; wa, wl = float(w["analog"]), float(w["lgbm"])
    var = []
    for Y in years:
        la, lg_ = np.asarray(HC[Y]["analog_oos"], float), np.asarray(HC[Y]["lgbm_oos"], float)
        sh = np.where(NS["elig"], np.clip(wa * la + wl * lg_, *NS["SHOCK_CLIP"]), np.nan)
        ls = np.where(np.isfinite(sh), np.maximum(0, -sh), np.nan)
        ph = NS["phase"].get(Y); dfY = {"El Niño": NS["P_el"], "Neutral": NS["P_neu"]}.get(ph, NS["P_neu"])
        ant = NS["zrank"](-NS["A"][:, NS["yidx"][Y - 1]])
        t = NS["exposure_terms"](ls, np.where(NS["elig"], dfY, np.nan), ant, with_live=False)
        E_Y, _, _ = NS["combine"](t)
        tl, _ = NS["top_level"](E_Y, S_val, C_val)
        var.append(np.where(NS["elig"] & np.isfinite(sh), 100 * tl, np.nan))
    P["risk_score_with_LOYO_ensemble_shock"] = np.column_stack(var)
    return years, dev, P, fills


def rabi_block():
    years = R_YEARS
    dev = mat_from(HCR, "dev", years); score = mat_from(HCR, "pred", years)
    P = {"risk_score_shipped_hindcast": score}
    bl, fills = baseline_cols(len(years), np.isfinite(score).any(1))
    P.update(bl)
    P["heat_only(Feb-Mar tmax anomaly)"] = np.column_stack([np.where(np.isfinite(score[:, j]), np.asarray(HCR[Y]["tf"], float), np.nan) for j, Y in enumerate(years)])
    P["lgbm_loyo_shock(-shock)"] = np.column_stack([-np.asarray(HCR[Y]["lgbm"], float) for Y in years])
    P["ensemble_loyo_shock(-shock)"] = np.column_stack([-np.asarray(HCR[Y]["shock"], float) for Y in years])
    return years, dev, P, fills


def mask_common(P, dev, ref="risk_score_shipped_hindcast"):
    """Restrict every predictor to the rows where the reference score and the outcome exist, so all rows are identical for every predictor."""
    base = np.isfinite(P[ref]) & np.isfinite(dev)
    Pm = {}; nan_pred = {}
    for n, m in P.items():
        mm = np.where(base, m, np.nan)
        nan_pred[n] = int((base & ~np.isfinite(m)).sum())
        # predictors with gaps on the common rows (OOS ML shocks): fill the gap with the year's median (neutral) and count it
        for j in range(m.shape[1]):
            g = base[:, j] & ~np.isfinite(m[:, j])
            if g.any():
                mm[g, j] = np.nanmedian(m[base[:, j], j])
        Pm[n] = mm
    return Pm, {n: v for n, v in nan_pred.items() if v}, np.where(base, dev, np.nan)


t_lo, t_hi = float(NS["t_lo"]), float(NS["t_hi"])
RISK = {"meta": dict(generated=pd.Timestamp.now().isoformat(timespec="seconds"), seed=SEED, n_boot=NBOOT, n_perturb=NPERT, bad_year_threshold_pct=BAD,
                     capture_top_share=CAPTURE_Q, band_thresholds_shipped=dict(low_below=rnd(t_lo, 2), high_from=rnd(t_hi, 2)),
                     versions=dict(numpy=np.__version__, pandas=pd.__version__, scipy=__import__("scipy").__version__, python=sys.version.split()[0]),
                     inputs=["artifacts/districts.json", "artifacts/kpis.json", "pipeline/04_risk.py (prefix exec'd in memory, unchanged)", "artifacts/_ml_loyo_preds*.parquet", "artifacts/_rain_v7.pkl"])}

log("kharif hindcast evaluation")
ky, kdev, kP, kfills = kharif_block()
kPm, kgap, kdevm = mask_common(kP, kdev)
RK = evaluate(kPm, kdevm, ky, t_lo, t_hi)
RK["baseline_nan_filled_with_median"] = kfills; RK["predictor_gaps_filled_with_year_median"] = kgap
log("rabi hindcast evaluation")
ry, rdev, rP, rfills = rabi_block()
rPm, rgap, rdevm = mask_common(rP, rdev)
RR = evaluate(rPm, rdevm, ry, t_lo, t_hi)
RR["baseline_nan_filled_with_median"] = rfills; RR["predictor_gaps_filled_with_year_median"] = rgap

# in/out-of-sample audit, written from the code (04_risk.py section 8 / 8b)
RISK["oos_audit"] = dict(
    kharif=["beta (El Nino / deficit-year yield response) is fitted on ALL years 2000-2025 including the outcome year: IN-SAMPLE (leaky)",
            "the 'forecast' is the ACTUAL JJAS anomaly of the outcome year (perfect-weather upper bound), against the moving normal built from earlier years only",
            "sensitivity S and capacity C are contemporary snapshots (NFHS-5/6, Poshan 2026, latest crop structure, groundwater): not out-of-sample for 2009-2023",
            "hazard term uses El Nino / neutral deficit-year shares over all years, and percentile references come from the current kharif El Nino distribution",
            "variant 'risk_score_with_LOYO_ensemble_shock' replaces only the shock by the leave-one-year-out analog+LightGBM ensemble (trained on other years incl. future ones); S, C and hazard stay as above"],
    rabi=["shock = leave-one-year-out ensemble (level de-biased by the pooled LOYO mean): trained on other years, incl. future ones, so not a forecasting backtest",
          "heat term is the OBSERVED Feb-Mar tmax indicator of the outcome winter (perfect-weather upper bound); 96-97 % of districts were heat winters in 2009 and 2015",
          "carry-over term uses the same crop year's observed kharif deviation (known before rabi sowing: legitimate)",
          "S and C are contemporary snapshots as in kharif"],
    verdict="The shipped hindcast is an upper bound of skill, not a forecasting backtest.  Treat the numbers as 'does the ranking point the right way when the weather is known', not as predictive accuracy.")

# ───────────────────────── 3. robustness (Dirichlet) ─────────────────────────
def cal_k(w, rel_sd):
    p = np.asarray(w, float) / np.sum(w)
    return float((np.mean(np.sqrt((1 - p) / p)) / rel_sd) ** 2 - 1)


def dirichlet_around(w, rel_sd, rng):
    w = np.asarray(w, float); tot = w.sum(); k = cal_k(w, rel_sd)
    return rng.dirichlet(k * w / tot) * tot, k


def robustness(skey, rel_sd, rng):
    kd = NS["kind_of"](skey); ok = np.asarray(NS["RES"][skey]["ok"], bool); CONS = NS["CONS"]
    ant_ = NS["z_carry"] if kd == "rabi" else NS["z_ant"]
    tms = NS["exposure_terms"](NS["loss"][skey], NS["pd_scn"][skey], ant_, kind=kd, hz_name=NS["hz_name_for"](skey))
    names_E = [t[0] for t in tms]; WE = np.array([t[2] for t in tms], float); ZE = np.column_stack([t[1] for t in tms])
    WS = np.array([t[2] for t in NS["Z_S"]], float); ZS = np.column_stack([t[1] for t in NS["Z_S"]])
    WC = np.array([t[2] for t in NS["Z_C"]], float); ZC = np.column_stack([t[1] for t in NS["Z_C"]])
    W0 = np.array([NS["W_TOP"]["E"], NS["W_TOP"]["S"], NS["W_TOP"]["C"]], float)
    shipped = np.asarray(NS["RES"][skey]["score"], float)
    S_ship, E_ship = np.asarray(NS["S_val"], float), np.asarray(NS["RES"][skey]["E"], float)
    donors = NS["DON_R"] if kd == "rabi" else NS["DON_K"]
    cons_ok = np.where(CONS & ok)[0]

    def comb(Z, W):
        fin = np.isfinite(Z); Wm = fin * W[None, :]; tot = Wm.sum(1)
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(tot > 0, (Wm * np.nan_to_num(Z)).sum(1) / tot, np.nan)

    def score_for(wtop, wE, wS, wC):
        E = comb(ZE, wE); E = np.where(ok & ~CONS, E, np.nan)
        for i in cons_ok:                                     # consumption-side districts: exposure of their donor districts (as in 04_risk)
            v = E[donors[i]]; v = v[np.isfinite(v)]; E[i] = float(v.mean()) if len(v) else np.nan
        S = comb(ZS, wS); S = np.where(CONS, S_ship, S)       # consumption-side S uses its own 0.5/0.5 formula: kept as shipped (not perturbed)
        C = comb(ZC, wC)
        B = np.column_stack([E, S, C]); fin = np.isfinite(B); Wm = fin * wtop[None, :]; tot = Wm.sum(1)
        with np.errstate(invalid="ignore", divide="ignore"):
            tl = np.where(tot > 0, (Wm * np.nan_to_num(B)).sum(1) / tot, np.nan)
        return np.where(ok, 100 * tl, np.nan)

    rep = score_for(W0, WE, WS, WC)
    err = float(np.nanmax(np.abs(rep - shipped)[ok])) if ok.any() else np.nan
    shipped_high = ok & (shipped >= t_hi); k_high = int(shipped_high.sum())
    taus, jac_k, jac_t, n_hi_t = [], [], [], []
    top_shipped = set(np.where(shipped_high)[0])
    ks = []
    for _ in range(NPERT):
        wt, k1 = dirichlet_around(W0, rel_sd, rng)
        wE, kE = dirichlet_around(WE, rel_sd, rng); wS, kS = dirichlet_around(WS, rel_sd, rng); wC, kC = dirichlet_around(WC, rel_sd, rng)
        sc = score_for(wt, wE, wS, wC)
        m = ok & np.isfinite(sc) & np.isfinite(shipped)
        taus.append(stats.kendalltau(sc[m], shipped[m])[0])
        order = np.argsort(-np.where(ok & np.isfinite(sc), sc, -np.inf), kind="stable")[:k_high]
        a = set(order.tolist()); jac_k.append(len(a & top_shipped) / len(a | top_shipped))
        hi_t = set(np.where(ok & (sc >= t_hi))[0].tolist()); n_hi_t.append(len(hi_t))
        jac_t.append(len(hi_t & top_shipped) / max(1, len(hi_t | top_shipped)))
    ks = dict(top=cal_k(W0, rel_sd), E=cal_k(WE, rel_sd), S=cal_k(WS, rel_sd), C=cal_k(WC, rel_sd))
    q = lambda v, p: rnd(np.percentile(v, p), 4)
    return dict(scenario=skey, rel_sd_of_each_weight=rel_sd, n_scored=int(ok.sum()), shipped_high_n=k_high,
                reproduction_max_abs_score_error=rnd(err, 6),
                term_weights=dict(top=dict(zip("ESC", [float(x) for x in W0])), E=dict(zip(names_E, [rnd(x, 4) for x in WE])),
                                  S=dict(zip([t[0] for t in NS["Z_S"]], [rnd(x, 4) for x in WS])), C=dict(zip([t[0] for t in NS["Z_C"]], [rnd(x, 4) for x in WC]))),
                dirichlet_concentration=ks,
                kendall_tau=dict(median=q(taus, 50), p5=q(taus, 5), min=q(taus, 0)),
                act_now_jaccard_same_size_topk=dict(median=q(jac_k, 50), p5=q(jac_k, 5), min=q(jac_k, 0)),
                act_now_jaccard_fixed_threshold=dict(median=q(jac_t, 50), p5=q(jac_t, 5), min=q(jac_t, 0),
                                                     high_count_median=int(np.median(n_hi_t)), high_count_p5=int(np.percentile(n_hi_t, 5)), high_count_p95=int(np.percentile(n_hi_t, 95))))


log("weight-robustness")
RISK["robustness"] = {}
for lvl in (0.25, 0.50):
    rng = np.random.default_rng(SEED)
    RISK["robustness"][f"rel_sd_{int(lvl * 100)}"] = [robustness(s, lvl, rng) for s in ("rabi_2026_27:current", "kharif_2027:current")]

# ───────────────────────── 4. self-checks ─────────────────────────
log("self-checks (risk)")
chk = {}
# (i) exec'd hindcast == shipped districts.json hindcast
mx = 0.0; mxd = 0.0; cnt = 0
for Y in (2009, 2014, 2015, 2023):
    for i, l in enumerate(LGD):
        h = (DI[int(l)].get("hindcast") or {}).get(str(Y)) or (DI[int(l)].get("hindcast") or {}).get(Y)
        if not h:
            continue
        p, a = h.get("predicted_score"), h.get("actual_foodgrain_yield_dev_pct")
        if p is not None and np.isfinite(HC[Y]["pred"][i]):
            mx = max(mx, abs(p - HC[Y]["pred"][i])); cnt += 1
        if a is not None and np.isfinite(HC[Y]["dev"][i]):
            mxd = max(mxd, abs(a - HC[Y]["dev"][i]))
chk["hindcast_score_vs_districts_json_max_abs_diff"] = rnd(mx, 4); chk["hindcast_actual_dev_vs_districts_json_max_abs_diff"] = rnd(mxd, 4); chk["hindcast_rows_compared"] = cnt
mxr = 0.0
for Y in R_YEARS:
    for i, l in enumerate(LGD):
        h = (DI[int(l)].get("hindcast_rabi") or {}).get(str(Y)) or (DI[int(l)].get("hindcast_rabi") or {}).get(Y)
        if h and h.get("predicted_score") is not None and np.isfinite(HCR[Y]["pred"][i]):
            mxr = max(mxr, abs(h["predicted_score"] - HCR[Y]["pred"][i]))
chk["rabi_hindcast_score_vs_districts_json_max_abs_diff"] = rnd(mxr, 4)
# (ii) shipped current-scenario scores
for s in ("kharif_2027:current", "rabi_2026_27:current"):
    d_ = [abs((DI[int(l)]["risk"][s].get("score") or np.nan) - NS["RES"][s]["score"][i]) for i, l in enumerate(LGD) if (DI[int(l)]["risk"].get(s) or {}).get("score") is not None and np.isfinite(NS["RES"][s]["score"][i])]
    chk[f"score_vs_districts_json_max_abs_diff[{s}]"] = rnd(max(d_), 4)
# (iii) hand computation for 3 districts: independent actual_dev (Theil-Sen on the previous 10 yields) and a manual score
from scipy.stats import theilslopes
panel = pd.read_parquet(ART / "crops_district_year.parquet"); panel["lgd"] = panel.lgd.astype(int)
hand = []
for l in (LGD[0], LGD[N // 2], LGD[-3]):
    l = int(l); i = int(np.where(LGD == l)[0][0])
    g = panel[panel.lgd == l].drop_duplicates("crop_year").set_index("crop_year").foodgrain_yield_t_ha
    Y = 2015
    ys = [y for y in range(Y - 10, Y) if y in g.index and np.isfinite(g[y])]
    rec = dict(lgd=l, district=DI[l]["district"])
    if len(ys) >= 6 and Y in g.index and np.isfinite(g[Y]):
        sl, ic, _, _ = theilslopes([g[y] for y in ys], ys); pr_ = ic + sl * Y
        rec["actual_dev_2015_hand"] = rnd(float(np.clip((g[Y] - pr_) / pr_ * 100, -100, 100)), 3)
        rec["actual_dev_2015_pipeline"] = rnd(HC[2015]["dev"][i], 3)
        rec["actual_dev_2015_districts_json"] = (DI[l].get("hindcast") or {}).get("2015", {}).get("actual_foodgrain_yield_dev_pct")
    s = "kharif_2027:current"
    if NS["RES"][s]["ok"][i]:
        Eeff, Ez = NS["RES"][s]["E_eff"][i], NS["RES"][s]["E_z"][i]
        E = float((Eeff * Ez).sum()); S = float((NS["S_eff"][i] * NS["S_z"][i]).sum()); C = float((NS["C_eff"][i] * NS["C_z"][i]).sum())
        sc = 100 * (0.45 * E + 0.30 * S + 0.25 * C)
        rec["score_current_hand"] = rnd(sc, 3); rec["score_current_districts_json"] = DI[l]["risk"][s].get("score")
        rec["E_S_C_hand"] = [rnd(E, 3), rnd(S, 3), rnd(C, 3)]
        rec["E_S_C_districts_json"] = [DI[l]["risk"][s].get("exposure"), DI[l]["risk"][s].get("sensitivity"), DI[l]["risk"][s].get("capacity")]
    hand.append(rec)
chk["hand_computed_districts"] = hand
# (iv) AUC by explicit pair counting for kharif 2015
s_, d_ = HC[2015]["pred"], HC[2015]["dev"]; okm = np.isfinite(s_) & np.isfinite(d_)
yb = d_[okm] <= BAD; sb = s_[okm]
pos, neg = sb[yb], sb[~yb]
cmp = (pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()
chk["auc_2015_pair_count"] = rnd(cmp / (len(pos) * len(neg)), 6); chk["auc_2015_rank_formula"] = rnd(auc_(sb, yb), 6)
RISK["self_checks"] = chk

RISK["kharif"] = dict(outcome_years=ky, predictors=list(kPm), **RK)
RISK["rabi"] = dict(outcome_years=ry, predictors=list(rPm), **RR)
RISK["limitations"] = ["Yield outcomes cannot validate the nutrition / capacity part of the score (25 % weight) nor the food-balance meaning of 'Act now'.",
                       "Kharif outcome year 2018 is not in the shipped hindcast (04_risk HIND_YEARS = 2009, 2014, 2015, 2023): it was recomputed here with the identical 04_risk code path (only HIND_YEARS extended, nothing written).",
                       "Hindcast scores use contemporary S and C snapshots and an actual-weather 'forecast': upper bound (see oos_audit).",
                       "Bootstrap resamples districts only (not years); districts in one year share weather, so CIs are for district sampling noise, not for year-to-year variability.",
                       "Per-year bad-year base rates are very different (see base_rate); AUC is base-rate free, capture and lift are not."]

# ───────────────────────── 5. rain outlook ─────────────────────────
log("rain outlook hindcast")
import rain_v7
from common import enso_phase_by_monsoon_year
R7 = rain_v7.load()
ph_map = enso_phase_by_monsoon_year()
YRS = list(range(2000, 2026))
yi7 = {y: k for k, y in enumerate(R7["years"])}
D7 = len(R7["lgd"])
assert list(R7["lgd"]) == list(LGD)


def forecast_matrix(season, mode):
    """f[d, Y]: the season anomaly (%) the v7 method would issue for year Y given the (perfect) ENSO phase of Y.  mode 'loyo': pooled response from all event years except Y;
    mode 'past': only event years < Y (strict forward-chaining; early years lack neutral / La Nina history -> NaN)."""
    AN = R7[season]["AN"]
    ymax = R7["ymax_jjas"] if season == "jjas" else R7["ymax_ond"]
    cutoff_ship = ymax + 1
    F = np.full((D7, len(YRS)), np.nan)
    for j, Y in enumerate(YRS):
        ph = ph_map.get(Y)
        cut = cutoff_ship if mode == "loyo" else Y
        if ph == "El Niño":
            ev = [y for y in rain_v7.EL_YEARS if y != Y and (mode == "loyo" or y < Y)]
        elif ph == "La Niña":
            ev = [y for y in R7["la_years"] if y != Y and (mode == "loyo" or y < Y)]
        else:
            ev = None
        if ev is not None:
            if len([y for y in ev if y < cut and y in R7["years"]]) < 2:
                continue
            r = rain_v7.pooled_response(AN, R7["years"], ev, cut, R7["region"], R7["adj"])
            F[:, j] = r["pooled"]
        else:                                                  # neutral: mean anomaly of the other neutral years (the product's neutral scenario)
            ne = [y for y in R7["ne_years"] if y != Y and (mode == "loyo" or y < Y) and y in yi7]
            if len(ne) < 3:
                continue
            F[:, j] = np.nanmean(AN[:, [yi7[y] for y in ne]], 1)
    return F


def observed(season):
    AN = R7[season]["AN"]
    return np.column_stack([AN[:, yi7[Y]] for Y in YRS])


def rps_terciles(F, OBS, floor_sd=1.0):
    """Tercile RPS of the Gaussian forecast N(f, s_d) (s_d = std of the other years' residuals obs - f) and of climatology (1/3 each).  Terciles of the district's other years (LOO)."""
    D, Yn = F.shape
    rps_f = np.full((D, Yn), np.nan); rps_c = np.full((D, Yn), np.nan)
    for j in range(Yn):
        oth = [k for k in range(Yn) if k != j]
        for d in range(D):
            o_all = OBS[d, oth]; f_all = F[d, oth]; ok = np.isfinite(o_all) & np.isfinite(f_all)
            if ok.sum() < 8 or not (np.isfinite(F[d, j]) and np.isfinite(OBS[d, j])):
                continue
            q1, q2 = np.percentile(o_all[np.isfinite(o_all)], [100 / 3, 200 / 3])
            s = max(float(np.std(o_all[ok] - f_all[ok], ddof=1)), floor_sd)
            c1 = ndtr((q1 - F[d, j]) / s); c2 = ndtr((q2 - F[d, j]) / s)
            o = OBS[d, j]
            oc1 = 1.0 if o <= q1 else 0.0; oc2 = 1.0 if o <= q2 else 0.0
            rps_f[d, j] = (c1 - oc1) ** 2 + (c2 - oc2) ** 2
            rps_c[d, j] = (1 / 3 - oc1) ** 2 + (2 / 3 - oc2) ** 2
    return rps_f, rps_c


def season_block(season, mode):
    F = forecast_matrix(season, mode); OBS = observed(season)
    D, Yn = F.shape
    rows = {}
    rho_l, sign_l, mae_sk, rmse_sk = [], [], [], []
    for j, Y in enumerate(YRS):
        ok = np.isfinite(F[:, j]) & np.isfinite(OBS[:, j])
        if ok.sum() < 30:
            rows[str(Y)] = dict(phase=ph_map.get(Y), n=int(ok.sum()), note="not available (insufficient past events)")
            continue
        f, o = F[ok, j], OBS[ok, j]
        rho = float(stats.spearmanr(f, o)[0]) if np.std(f) > 0 else np.nan
        nz = (f != 0) & (o != 0)
        hit = float(np.mean(np.sign(f[nz]) == np.sign(o[nz])))
        pos = float(np.mean(o[nz] > 0))
        mae_f, mae_0 = float(np.mean(np.abs(o - f))), float(np.mean(np.abs(o)))
        rm_f, rm_0 = float(np.sqrt(np.mean((o - f) ** 2))), float(np.sqrt(np.mean(o ** 2)))
        rows[str(Y)] = dict(phase=ph_map.get(Y), n=int(ok.sum()), spearman_rho=rnd(rho), sign_hit_rate=rnd(hit), share_observed_positive=rnd(pos),
                            hit_always_above=rnd(pos), hit_always_below=rnd(1 - pos),
                            mean_forecast_pct=rnd(f.mean(), 2), mean_observed_pct=rnd(o.mean(), 2), mae_forecast=rnd(mae_f, 2), mae_climatology0=rnd(mae_0, 2),
                            mae_skill=rnd(1 - mae_f / mae_0), rmse_forecast=rnd(rm_f, 2), rmse_climatology0=rnd(rm_0, 2), rmse_skill=rnd(1 - rm_f / rm_0))
    rps_f, rps_c = rps_terciles(F, OBS)
    for j, Y in enumerate(YRS):
        if str(Y) in rows and "note" not in rows[str(Y)]:
            a, b = np.nanmean(rps_f[:, j]), np.nanmean(rps_c[:, j])
            rows[str(Y)]["rpss_vs_climatology"] = rnd(1 - a / b) if np.isfinite(a) and np.isfinite(b) else None
    good = [Y for Y in YRS if "note" not in rows[str(Y)]]
    cols = [YRS.index(Y) for Y in good]
    def pool_stat(js):
        ok = np.isfinite(F[:, js]) & np.isfinite(OBS[:, js])
        f, o = F[:, js][ok], OBS[:, js][ok]
        mae_sk_ = 1 - np.mean(np.abs(o - f)) / np.mean(np.abs(o))
        rps = 1 - np.nanmean(rps_f[:, js]) / np.nanmean(rps_c[:, js])
        return mae_sk_, rps
    rho_y = np.array([rows[str(Y)]["spearman_rho"] if rows[str(Y)]["spearman_rho"] is not None else np.nan for Y in good], float)
    hit_y = np.array([rows[str(Y)]["sign_hit_rate"] for Y in good], float)
    pos_y = np.array([rows[str(Y)]["share_observed_positive"] for Y in good], float)
    mae_y = np.array([rows[str(Y)]["mae_skill"] for Y in good], float)
    rps_y = np.array([rows[str(Y)].get("rpss_vs_climatology") if rows[str(Y)].get("rpss_vs_climatology") is not None else np.nan for Y in good], float)
    # pooled: stacked rows
    okm = np.isfinite(F[:, cols]) & np.isfinite(OBS[:, cols])
    fs, os_ = F[:, cols][okm], OBS[:, cols][okm]
    nz = (fs != 0) & (os_ != 0)
    pooled = dict(n_years=len(good), n_rows=int(okm.sum()), spearman_stacked=rnd(float(stats.spearmanr(fs, os_)[0])),
                  spearman_mean_of_years=rnd(np.nanmean(rho_y)), spearman_median_of_years=rnd(np.nanmedian(rho_y)), years_with_positive_rho=int(np.sum(rho_y > 0)),
                  sign_hit_mean_of_years=rnd(np.nanmean(hit_y)), sign_hit_stacked=rnd(float(np.mean(np.sign(fs[nz]) == np.sign(os_[nz])))),
                  share_observed_positive_stacked=rnd(float(np.mean(os_[nz] > 0))),
                  mae_skill_mean_of_years=rnd(np.nanmean(mae_y)), mae_skill_stacked=rnd(pool_stat(cols)[0]),
                  rpss_mean_of_years=rnd(np.nanmean(rps_y)), rpss_stacked=rnd(pool_stat(cols)[1]),
                  years_with_positive_rpss=int(np.sum(rps_y > 0)))
    # bootstrap over years (1000, seed 11) of the mean-of-years statistics
    rng = np.random.default_rng(SEED)
    bs = {"rho": [], "hit": [], "rpss": [], "mae": []}
    for _ in range(NBOOT):
        ii = rng.integers(0, len(good), len(good))
        bs["rho"].append(np.nanmean(rho_y[ii])); bs["hit"].append(np.nanmean(hit_y[ii])); bs["rpss"].append(np.nanmean(rps_y[ii])); bs["mae"].append(np.nanmean(mae_y[ii]))
    pooled["year_bootstrap_ci95"] = {k: ci(v) for k, v in bs.items()}
    # by phase
    byph = {}
    for ph in ("El Niño", "La Niña", "Neutral"):
        yy = [Y for Y in good if ph_map.get(Y) == ph]
        if yy:
            byph[ph] = dict(years=yy, spearman_mean=rnd(np.nanmean([rows[str(Y)]["spearman_rho"] for Y in yy])), sign_hit_mean=rnd(np.nanmean([rows[str(Y)]["sign_hit_rate"] for Y in yy])),
                            rpss_mean=rnd(np.nanmean([rows[str(Y)].get("rpss_vs_climatology") or np.nan for Y in yy])), mae_skill_mean=rnd(np.nanmean([rows[str(Y)]["mae_skill"] for Y in yy])))
    # national mean: forecast vs observed across years
    nf = np.nanmean(F[:, cols], 0); no = np.nanmean(OBS[:, cols], 0)
    nat = dict(pearson_forecast_vs_observed_national_mean=rnd(float(np.corrcoef(nf, no)[0, 1])), spearman=rnd(float(stats.spearmanr(nf, no)[0])),
               national_mean_forecast_sd=rnd(float(np.std(nf)), 2), national_mean_observed_sd=rnd(float(np.std(no)), 2))
    return dict(per_year=rows, pooled=pooled, by_phase=byph, national_mean=nat)


RAIN = {"meta": dict(generated=pd.Timestamp.now().isoformat(timespec="seconds"), seed=SEED, n_boot_years=NBOOT, years="2000-2025",
                     versions=dict(numpy=np.__version__, scipy=__import__("scipy").__version__, pandas=pd.__version__),
                     method=["Forecast for year Y = pooled ENSO response (rain_v7.pooled_response: recency-weighted, region-shrunk empirical Bayes) of the phase of Y, with year Y removed from the event list (LOYO); "
                             "El Nino events rain_v7.EL_YEARS, La Nina events rain_v7.la_years, neutral = mean anomaly of the other neutral years (the product's neutral scenario).",
                             "Phase of Y = the observed ONI phase (JJA..OND mean >= +0.5 / <= -0.5), i.e. perfect-phase upper bound: the real forecast also has to predict the phase.",
                             "Anomalies are % vs the v7 moving normal (past years only), identical for forecast and observation; climatology forecast = 0.",
                             "Tercile RPSS: forecast distribution N(f, s_d), s_d = sd of the other years' residuals (floor 1 pp); terciles from the district's other-year observed anomalies; RPS of climatology = equal odds. "
                             "The product issues point anomalies, not probabilities, so this Gaussian conversion is an assumption of this benchmark.",
                             "'strict past' variant uses only event years < Y (forward-chaining): no future information; early years lack neutral / La Nina history and are skipped.",
                             "Historical IRI tercile probabilities are not stored, so the probability mix used for the live `current` scenario cannot be backtested."],
                     sign_hit_note="Climatology (0) issues no sign; use share_observed_positive (always-above) / its complement (always-below) as the naive sign baselines.")}
for season, lab in (("jjas", "JJAS"), ("ond", "OND")):
    RAIN[lab] = dict(loyo=season_block(season, "loyo"), strict_past=season_block(season, "past"))
    log(lab, "loyo pooled", RAIN[lab]["loyo"]["pooled"]["spearman_mean_of_years"], RAIN[lab]["loyo"]["pooled"]["rpss_mean_of_years"])

# in-product consistency check: the LOYO forecast for El Nino with all years equals the shipped district pooled response?
rr = rain_v7.resp(R7, "jjas", "elnino", R7["ymax_jjas"] + 1)["pooled"]
def _pp(l):
    c = DI[int(l)].get("climate") or {}; rs = c.get("rain_shift") or {}; e = rs.get("elnino_response_jjas") or {}
    return e.get("pooled_pct")
d_ = [abs(_pp(l) - rr[i]) for i, l in enumerate(LGD) if _pp(l) is not None and np.isfinite(rr[i])]
RAIN["self_checks"] = dict(pooled_elnino_jjas_vs_districts_json_max_abs_diff_pp=rnd(max(d_), 3), n_compared=len(d_))
# hand check of one forecast entry: El Nino year 2015, district index of 3 districts, recompute region-free simple mean of other El Nino years vs pooled forecast (should be same sign for most)
hc = []
AN = R7["jjas"]["AN"]
Fj = forecast_matrix("jjas", "loyo")
for l in (LGD[0], LGD[N // 2], LGD[-3]):
    i = int(np.where(LGD == l)[0][0]); j = YRS.index(2015)
    others = [y for y in rain_v7.EL_YEARS if y != 2015 and y in yi7 and y < R7["ymax_jjas"] + 1]
    hc.append(dict(lgd=int(l), district=DI[int(l)]["district"], forecast_2015_pooled=rnd(Fj[i, j], 2),
                   plain_mean_other_elnino_anomalies=rnd(float(np.nanmean(AN[i, [yi7[y] for y in others]])), 2), observed_2015=rnd(AN[i, yi7[2015]], 2)))
RAIN["self_checks"]["hand_check_2015_jjas"] = hc
# a district-level Spearman recomputed by hand for 2015
j = YRS.index(2015); okm = np.isfinite(Fj[:, j]) & np.isfinite(AN[:, yi7[2015]])
rf = stats.rankdata(Fj[okm, j]); ro = stats.rankdata(AN[okm, yi7[2015]])
RAIN["self_checks"]["spearman_2015_jjas_manual_ranks"] = rnd(float(np.corrcoef(rf, ro)[0, 1]), 6)
RAIN["self_checks"]["spearman_2015_jjas_reported"] = RAIN["JJAS"]["loyo"]["per_year"]["2015"]["spearman_rho"]

# TimesFM: no stored hindcast (BigQuery backtest tables only, expire 2026-12-16); parse the documented table
tf_rep = (ART / "reports" / "07_bigquery_report.md").read_text()
tf_rows = []
for m_ in re.finditer(r"^\| (20\d\d) \| ([+-]?[\d.]+) \| ([+-]?[\d.]+) \| ([+-]?[\d.]+) \| ([\d.]+) \| ([+-]?[\d.]+) \| ([+-]?[\d.]+) \| ([\d.]+) \| ([\d.]+) \|$", tf_rep, re.M):
    g = m_.groups()
    tf_rows.append(dict(jjas_year=int(g[0]), actual_all_india_mean_anom_pct=float(g[1]), uni_fc_mean_pct=float(g[2]), uni_corr=float(g[3]), uni_rmse=float(g[4]),
                        oni_cov_fc_mean_pct=float(g[5]), oni_cov_corr=float(g[6]), oni_cov_rmse=float(g[7]), climatology_rmse=float(g[8])))
RAIN["timesfm"] = dict(source="artifacts/reports/07_bigquery_report.md (hindcast table, parsed by this script); no district-year TimesFM hindcast parquet exists locally (artifacts/timesfm_*.parquet hold only the JJAS-2027 forecast)",
                       status="CITED, not re-run: the BigQuery backtest tables are not in artifacts and need GCP access",
                       hindcast_rows=tf_rows,
                       summary=dict(years=[r["jjas_year"] for r in tf_rows],
                                    uni_corr_mean=rnd(np.mean([r["uni_corr"] for r in tf_rows])) if tf_rows else None,
                                    oni_cov_corr_mean=rnd(np.mean([r["oni_cov_corr"] for r in tf_rows])) if tf_rows else None,
                                    uni_rmse_beats_climatology_in=int(sum(r["uni_rmse"] < r["climatology_rmse"] for r in tf_rows)),
                                    oni_cov_rmse_beats_climatology_in=int(sum(r["oni_cov_rmse"] < r["climatology_rmse"] for r in tf_rows)), n_years=len(tf_rows)),
                       note="Different baseline (fixed 2000-24 normal), 4 years only, correlation is across districts; not like-for-like with the v7 rows above. Documented in RISK_MODEL section 9: district correlation -0.06 to +0.26, RMSE no better than climatology.")

# ───────────────────────── 6. write ─────────────────────────
(ART / "benchmarks").mkdir(exist_ok=True)
(ART / "reports").mkdir(exist_ok=True)
json.dump(RISK, open(ART / "benchmarks" / "risk_score.json", "w"), indent=1, ensure_ascii=False)
json.dump(RAIN, open(ART / "benchmarks" / "rain_outlook.json", "w"), indent=1, ensure_ascii=False)
log("wrote json")


def f_(x, nd=2):
    return "n/a" if x is None else (f"{x:.{nd}f}" if isinstance(x, (int, float)) else str(x))


def cirng(c, nd=2):
    return "n/a" if not c or c[0] is None else f"[{c[0]:.{nd}f}, {c[1]:.{nd}f}]"


def risk_table(R, years, lab):
    L = [f"#### {lab}: shipped score vs baselines, per outcome year (95 % CI, 1000 district bootstraps, seed 11)", "",
         "| year | n | bad (<=-10 %) | base rate | predictor | AUC [CI] | capture@20 % [CI] | lift top/bottom third [CI] |", "|---|---|---|---|---|---|---|---|"]
    for Y in years:
        for n, e in R["years"][str(Y)].items():
            L.append(f"| {Y} | {e['n']} | {e['n_bad']} | {f_(e['base_rate'])} (max capture {f_(e['capture_max_possible'])}) | {n} | {f_(e['auc'])} {cirng(e['auc_ci95'])} | {f_(e['capture'])} {cirng(e['capture_ci95'])} | {f_(e['lift_top_vs_bottom_third'])} {cirng(e['lift_ci95'], 1)} |")
    L += ["", f"#### {lab}: pooled over the outcome years (district-cluster bootstrap)", "",
          "| predictor | AUC mean of years [CI] | AUC stacked [CI] | capture mean [CI] | lift mean [CI] |", "|---|---|---|---|---|"]
    for n, e in R["pooled"].items():
        L.append(f"| {n} | {f_(e['auc_mean_of_years'])} {cirng(e['auc_mean_of_years_ci95'])} | {f_(e['auc_stacked'])} {cirng(e['auc_stacked_ci95'])} | {f_(e['capture_mean_of_years'])} {cirng(e['capture_mean_of_years_ci95'])} | {f_(e['lift_mean_of_years'])} {cirng(e['lift_mean_of_years_ci95'], 1)} |")
    L += ["", "Paired difference in mean-of-years AUC, shipped score minus predictor (90 % CI excludes 0 => significant):", "", "| vs | diff | 90 % CI | verdict |", "|---|---|---|---|"]
    for n, e in R["paired_auc_diff_vs_ref"].items():
        v = "score better" if e["ref_beats"] else ("score WORSE" if e["ref_loses"] else "no significant difference")
        L.append(f"| {n} | {f_(e['diff'], 3)} | {cirng(e['ci90'], 3)} | {v} |")
    return L


def peryear(R_, yrs):
    return ", ".join(f"{y}: {R_['years'][str(y)][ref]['auc']:.2f}" for y in yrs)


def sample_line(RK_, key="auc_mean_of_years"):
    return RK_["pooled"]["risk_score_shipped_hindcast"][key]


pk, pr_ = RK["pooled"], RR["pooled"]
ref = "risk_score_shipped_hindcast"
def best_baseline(P):
    cand = {n: e["auc_mean_of_years"] for n, e in P.items() if n.startswith(("rainfed_share", "stunting", "sensitivity", "capacity"))}
    n = max(cand, key=cand.get); return n, cand[n]
bk, bkv = best_baseline(pk); br, brv = best_baseline(pr_)
rb25 = RISK["robustness"]["rel_sd_25"]
md = ["# 14 - Risk score and rain outlook benchmarks (EVAL_PLAN sections 5 and 6)", "", "Generated by `pipeline/14_bench_risk_rain.py`; numbers in `artifacts/benchmarks/risk_score.json` and `rain_outlook.json`.", "",
      "## Plain-language summary", "",
      f"- **Risk score vs realised bad years (hindcast upper bound).** Kharif: the shipped score has a mean AUC of {f_(sample_line(RK))} {cirng(pk[ref]['auc_mean_of_years_ci95'])} over 2009/2014/2015/2018/2023 (per year: {peryear(RK, ky)}), "
      f"and captures {f_(pk[ref]['capture_mean_of_years'])} of bad-year districts in its top 20 % (chance 0.20; base rate of a 'bad' district is 28-45 % so the ceiling is below 1). Best single static indicator is {bk} (AUC {f_(bkv)}); "
      f"the score beats every static baseline significantly, but a rainfall-only ranking (-rain anomaly) has AUC {f_(pk['dry_year_only(-rain_anomaly)']['auc_mean_of_years'])} and wins in {', '.join(str(y) for y in ky if RK['years'][str(y)]['dry_year_only(-rain_anomaly)']['auc'] > RK['years'][str(y)][ref]['auc']) or 'no year'}. "
      f"Rabi: mean AUC {f_(sample_line(RR))} {cirng(pr_[ref]['auc_mean_of_years_ci95'])} (per year: {peryear(RR, ry)}), capture {f_(pr_[ref]['capture_mean_of_years'])}; best static indicator {br} (AUC {f_(brv)}). "
      f"In rabi the leave-one-year-out LightGBM shock alone ranks as well or better (AUC {f_(pr_['lgbm_loyo_shock(-shock)']['auc_mean_of_years'])}) and the score is not significantly better than the heat indicator alone.",
      "- **These hindcasts are not out-of-sample.** In kharif the yield-response beta is fitted on all years including the outcome year, the 'forecast' is the observed rainfall of that year, and the sensitivity / capacity inputs are 2019-2026 snapshots. They test whether the ranking points the right way when the weather is known; they do not measure forecasting skill. Variant with a leave-one-year-out shock (still contemporary S and C) is reported alongside.",
      f"- **Weights.** Perturbing the top-level and sub-weights by about 25 % (1 sd) changes the ranking little: median Kendall tau {f_(rb25[1]['kendall_tau']['median'], 3)} (kharif current) and {f_(rb25[0]['kendall_tau']['median'], 3)} (rabi current), 5th percentile {f_(rb25[1]['kendall_tau']['p5'], 3)} / {f_(rb25[0]['kendall_tau']['p5'], 3)}; "
      f"Act-now set overlap (same-size top-k Jaccard) median {f_(rb25[1]['act_now_jaccard_same_size_topk']['median'], 3)} / {f_(rb25[0]['act_now_jaccard_same_size_topk']['median'], 3)}, 5th percentile {f_(rb25[1]['act_now_jaccard_same_size_topk']['p5'], 3)} / {f_(rb25[0]['act_now_jaccard_same_size_topk']['p5'], 3)}: about one district in five of the Act-now list is weight-sensitive.",
      f"- **Rain outlook (perfect ENSO phase, LOYO).** Weak to none. JJAS: mean per-year Spearman across districts {f_(RAIN['JJAS']['loyo']['pooled']['spearman_mean_of_years'])} (year-bootstrap 95 % CI {cirng(RAIN['JJAS']['loyo']['pooled']['year_bootstrap_ci95']['rho'])}), sign hit {f_(RAIN['JJAS']['loyo']['pooled']['sign_hit_mean_of_years'])}, tercile RPSS vs climatology {f_(RAIN['JJAS']['loyo']['pooled']['rpss_mean_of_years'], 3)} (CI {cirng(RAIN['JJAS']['loyo']['pooled']['year_bootstrap_ci95']['rpss'], 3)}), MAE skill {f_(RAIN['JJAS']['loyo']['pooled']['mae_skill_mean_of_years'], 3)} (worse than predicting 0). "
      f"OND: Spearman {f_(RAIN['OND']['loyo']['pooled']['spearman_mean_of_years'])}, sign hit {f_(RAIN['OND']['loyo']['pooled']['sign_hit_mean_of_years'])}, RPSS {f_(RAIN['OND']['loyo']['pooled']['rpss_mean_of_years'], 3)}: no skill. The forward-chaining (no future years) variant is no better. Only El Nino years show a small signal. TimesFM is cited: no better than climatology. Details in section 2.",
      "", "## 1. Risk score validation", "",
      "Bad year = actual foodgrain yield deviation from the 10-year trend <= -10 %. Population = districts with a score and an observed deviation in that year. Capture = share of bad districts inside the top 20 % by score. Lift = P(bad | top third)/P(bad | bottom third) by score within the year "
      f"(the shipped fixed band thresholds {rnd(t_lo, 1)} / {rnd(t_hi, 1)} are also evaluated in the JSON as `lift_shipped_thresholds`; in hindcast years the score distribution shifts, so fixed bands are very unbalanced). Random = one fixed random draw (seed 11); expected AUC 0.5, capture 0.2, lift 1.", ""]
md += ["**In-sample audit** (from the code):", ""] + [f"- kharif: {s}" for s in RISK["oos_audit"]["kharif"]] + [f"- rabi: {s}" for s in RISK["oos_audit"]["rabi"]] + ["", RISK["oos_audit"]["verdict"], ""]
md += risk_table(RK, ky, "Kharif") + [""] + risk_table(RR, ry, "Rabi") + [""]
md += ["### Weight robustness (current scenarios)", "",
       "500 Dirichlet draws per row. Each weight vector (top-level E/S/C; E-terms; S-terms; C-terms) is drawn from a Dirichlet whose concentration is calibrated so the mean relative sd of the weights is the stated value (25 % = the plan's '+-25 %' read as one sd; 50 % = stress test). "
       "Component values are the shipped rank-normalised terms; missing terms are re-weighted as in 04_risk; consumption-side districts keep their shipped S. Tau = Kendall rank correlation of the perturbed vs shipped score over all scored districts. "
       "Jaccard (top-k) compares the k highest perturbed scores with the shipped Act-now (high band) set, k = shipped count; Jaccard (fixed threshold) applies the shipped cut-off to the perturbed scores.", "",
       "| rel. sd | scenario | n scored | Act-now n | tau median | tau p5 | Jaccard top-k median | p5 | Jaccard fixed-threshold median | p5 | high count p5-p95 | reproduction error |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
for lvl, rows_ in RISK["robustness"].items():
    for r in rows_:
        md.append(f"| {lvl[-2:]} % | {r['scenario']} | {r['n_scored']} | {r['shipped_high_n']} | {f_(r['kendall_tau']['median'], 3)} | {f_(r['kendall_tau']['p5'], 3)} | {f_(r['act_now_jaccard_same_size_topk']['median'], 3)} | {f_(r['act_now_jaccard_same_size_topk']['p5'], 3)} | "
                  f"{f_(r['act_now_jaccard_fixed_threshold']['median'], 3)} | {f_(r['act_now_jaccard_fixed_threshold']['p5'], 3)} | {r['act_now_jaccard_fixed_threshold']['high_count_p5']}-{r['act_now_jaccard_fixed_threshold']['high_count_p95']} | {r['reproduction_max_abs_score_error']} |")
md += ["", "### Self-checks (risk)", "", "```", json.dumps(RISK["self_checks"], indent=1), "```", "", "### Limitations", ""] + [f"- {s}" for s in RISK["limitations"]] + [""]

def rain_table(lab, blk):
    L = [f"### {lab} (anomaly % vs moving normal)", "", "| year | phase | n | Spearman | sign hit | share obs>0 | MAE skill vs 0 | RMSE skill | RPSS |", "|---|---|---|---|---|---|---|---|---|"]
    for Y, r in blk["per_year"].items():
        if "note" in r:
            L.append(f"| {Y} | {r['phase']} | {r['n']} | n/a | n/a | n/a | n/a | n/a | n/a |"); continue
        L.append(f"| {Y} | {r['phase']} | {r['n']} | {f_(r['spearman_rho'])} | {f_(r['sign_hit_rate'])} | {f_(r['share_observed_positive'])} | {f_(r['mae_skill'], 3)} | {f_(r['rmse_skill'], 3)} | {f_(r.get('rpss_vs_climatology'), 3)} |")
    p = blk["pooled"]
    L += ["", f"Pooled ({p['n_years']} years, {p['n_rows']} district-years): Spearman mean of years {f_(p['spearman_mean_of_years'])} (median {f_(p['spearman_median_of_years'])}, {p['years_with_positive_rho']} of {p['n_years']} years positive; stacked {f_(p['spearman_stacked'])}); "
          f"sign hit mean {f_(p['sign_hit_mean_of_years'])} (stacked {f_(p['sign_hit_stacked'])}, naive always-above {f_(p['share_observed_positive_stacked'])}); MAE skill {f_(p['mae_skill_mean_of_years'], 3)} / stacked {f_(p['mae_skill_stacked'], 3)}; "
          f"RPSS mean {f_(p['rpss_mean_of_years'], 3)} / stacked {f_(p['rpss_stacked'], 3)} ({p['years_with_positive_rpss']} years > 0). Year-bootstrap 95 % CI: " +
          "; ".join(f"{k} {cirng(v, 3)}" for k, v in p["year_bootstrap_ci95"].items()) + ".", "",
          "By phase: " + "; ".join(f"{k}: years {v['years']}, rho {f_(v['spearman_mean'])}, hit {f_(v['sign_hit_mean'])}, RPSS {f_(v['rpss_mean'], 3)}" for k, v in blk["by_phase"].items()) + ".", "",
          f"National-mean forecast vs observed across years: Pearson {f_(blk['national_mean']['pearson_forecast_vs_observed_national_mean'])}, Spearman {f_(blk['national_mean']['spearman'])}.", ""]
    return L

md += ["## 2. Rain outlook hindcast", "", *RAIN["meta"]["method"], "", RAIN["meta"]["sign_hit_note"], ""]
for lab in ("JJAS", "OND"):
    md += rain_table(f"{lab}, leave-one-year-out pooled response", RAIN[lab]["loyo"]) + rain_table(f"{lab}, strict past (forward-chaining) variant", RAIN[lab]["strict_past"])
md += ["### TimesFM (cited, not re-run)", "", RAIN["timesfm"]["status"], "", "| JJAS year | actual all-India anom % | uni fc mean % | uni corr | uni RMSE | ONI-cov fc mean % | ONI-cov corr | ONI-cov RMSE | climatology RMSE |", "|---|---|---|---|---|---|---|---|---|"]
for r in RAIN["timesfm"]["hindcast_rows"]:
    md.append(f"| {r['jjas_year']} | {r['actual_all_india_mean_anom_pct']} | {r['uni_fc_mean_pct']} | {r['uni_corr']} | {r['uni_rmse']} | {r['oni_cov_fc_mean_pct']} | {r['oni_cov_corr']} | {r['oni_cov_rmse']} | {r['climatology_rmse']} |")
md += ["", RAIN["timesfm"]["note"], f"Summary: {json.dumps(RAIN['timesfm']['summary'])}", "", "### Self-checks (rain)", "", "```", json.dumps(RAIN["self_checks"], indent=1), "```", ""]
(ART / "reports" / "14_bench_risk_rain.md").write_text("\n".join(md))
log("wrote report; done")
