"""17_bench_weathernext.py - benchmark of WeatherNext 2 10-day district rain / tmax (EVAL_PLAN section 11b).

Two modes (auto-selected):
  hindcast : needs Earth Engine access to the WeatherNext 2 asset. Pulls inits on the 1st and 16th of every month
             (Jun 2024 - Oct 2025, 00 UTC, fewer if the archive starts later), caches each under
             artifacts/_gee_cache/wn_hindcast/, scores against IMD district daily series, block-bootstraps over inits.
             NOTE: this path was written but could NOT be executed on the machine where this file was authored
             (no Earth Engine credentials), apart from a synthetic-data test of the metric code.
  snapshot : no Earth Engine. Verifies the cached production snapshots artifacts/_gee_cache/weathernext_*.json whose
             10-day window has fully passed and is observed in the IMD district caches. One or two forecasts only.

Truth: IMD district daily series built by 02_climate.py (artifacts/_climate_cache/{rain,tmax}_*.npz, 753 x days).
Alignment: forecast leads 6-240 h from 00 UTC on day D cover 00 UTC D .. 00 UTC D+10. IMD rain day d is the 24 h to
08:30 IST (03:00 UTC) of d, so IMD days D+1..D+10 cover 03 UTC D .. 03 UTC D+10 (3 h offset). Primary alignment =
D+1..D+10; offset 0 (D..D+9, 21 h offset) is reported as a sensitivity.
Never prints credentials. Usage: python pipeline/17_bench_weathernext.py [--mode auto|hindcast|snapshot] [--members 16]
"""
from __future__ import annotations
import argparse, datetime as dt, glob, importlib, json, os, sys, time, warnings
from pathlib import Path
warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np, pandas as pd
from scipy.stats import spearmanr
from common import ART, districts

CACHE_DIR = ART / "_climate_cache"
WN_CACHE = ART / "_gee_cache" / "wn_hindcast"
SNAP_GLOB = str(ART / "_gee_cache" / "weathernext_*.json")
OUT_JSON = ART / "benchmarks" / "weathernext.json"
OUT_MD = ART / "reports" / "17_bench_weathernext.md"
WN2 = "projects/gcp-public-data-weathernext/assets/weathernext_2_0_0"
EE_PROJECTS = ["ee-chvi", "aibuildercup-511905"]
WET_MM, DRY_MM = 50.0, 5.0
CLIM_YEARS = range(2000, 2024)
SEED, NBOOT = 11, 1000
MONSOON = (6, 7, 8, 9)
master = districts()
LGDS = master.lgd.values
STATE = master.state_lgd.values

REFERENCES = [
    {"claim": "FGN (WeatherNext 2 model): CRPS better than GenCast on 99.9% of targets, avg 6.5%, max 18% (2023 test year, HRES-fc0 truth); ensemble-mean RMSE better on 100%, avg 5.8%",
     "url": "https://arxiv.org/abs/2506.10772 (numbers read in https://arxiv.org/html/2506.10772v1)", "status": "verified (opened)"},
    {"claim": "FGN vs ECMWF ENS (00z/12z inits, 2023): CRPS better on 99.3% of targets, avg 10.8%, max 27.7%; GenCast vs ENS 96.5%, avg 4.7%",
     "url": "https://arxiv.org/html/2506.10772v1", "status": "verified (opened)"},
    {"claim": "0.25 deg, 6-hourly, 15-day horizon, 64 members, inits 00/06/12/18 UTC, archive from 2022; total_precipitation is 6 h accumulated in metres, 2m_temperature in K; page now recommends WeatherNext 3 for new projects",
     "url": "https://developers.google.com/weathernext/guides/models-wn2", "status": "verified (opened)"},
    {"claim": "Google announcement: beats WeatherNext Gen on 99.9% of variables and lead times (0-15 d), 8x faster; no rainfall, tropics or India verification stated",
     "url": "https://blog.google/technology/google-deepmind/weathernext-2", "status": "verified (opened)"},
    {"claim": "Precipitation is excluded from the paper's main figures because ground-truth precipitation quality is doubted; precip RMSE/CRPS/SEEPS are in Appendix A.5.2 but those numbers were NOT read",
     "url": "https://arxiv.org/html/2506.10772v1", "status": "partly verified (exclusion stated; precip numbers unverified)"},
    {"claim": "Tropical-cyclone track skill: ensemble-mean track about 24 h better than GenCast at 3-5.5 d leads (p<0.05, IBTrACS)",
     "url": "https://arxiv.org/html/2506.10772v1", "status": "verified (opened)"},
    {"claim": "Any India-specific or tropical-rainfall verification of WeatherNext 2", "url": None, "status": "unverified: none found in the pages opened"},
]


def log(*a):
    print(f"[{time.strftime('%H:%M:%S')}]", *a, flush=True)


# ---------------- observed district series ----------------
def load_daily(var: str) -> pd.DataFrame:
    parts = []
    for f in sorted(CACHE_DIR.glob(f"{var}_*.npz")):
        z = np.load(f, allow_pickle=True)
        parts.append(pd.DataFrame(z["daily"].T, index=pd.to_datetime(z["time"]), columns=LGDS))
    df = pd.concat(parts).sort_index()
    return df[~df.index.duplicated(keep="last")]


def window(df, start, n, agg):
    """agg over n days from start; NaN if any day missing."""
    idx = pd.date_range(start, periods=n)
    if not idx.isin(df.index).all():
        return None
    x = df.loc[idx].values
    out = agg(x, axis=0)
    out[np.isnan(x).any(0)] = np.nan
    return out


def clim_window(df, init, off, agg):
    """matrix years x districts of the same calendar window, CLIM_YEARS."""
    rows = []
    for y in CLIM_YEARS:
        try:
            s = pd.Timestamp(year=y, month=init.month, day=init.day) + pd.Timedelta(days=off)
        except ValueError:
            continue
        w = window(df, s, 10, agg)
        if w is not None:
            rows.append(w)
    return np.array(rows)


# ---------------- metrics ----------------
def mae(a, b):
    return float(np.nanmean(np.abs(a - b)))


def spearman(a, b):
    m = np.isfinite(a) & np.isfinite(b)
    return float(spearmanr(a[m], b[m])[0]) if m.sum() > 10 else float("nan")


def spell(f, o, thr, above=True):
    f_, o_ = (f >= thr, o >= thr) if above else (f < thr, o < thr)
    m = np.isfinite(f) & np.isfinite(o)
    f_, o_ = f_[m], o_[m]
    hit = float((f_ & o_).sum() / o_.sum()) if o_.sum() else None          # POD: P(fcst | obs event)
    far = float((f_ & ~o_).sum() / f_.sum()) if f_.sum() else None         # false-alarm ratio: P(no obs event | fcst event)
    pofd = float((f_ & ~o_).sum() / (~o_).sum()) if (~o_).sum() else None  # false-alarm rate: P(fcst | no obs event)
    return {"n_obs_events": int(o_.sum()), "n_fcst_events": int(f_.sum()), "hit_rate": hit, "false_alarm_ratio": far, "false_alarm_rate": pofd}


def state_bootstrap_skill(f, o, c, nboot=NBOOT):
    """Cluster bootstrap over states (a single init is spatially correlated; this is NOT the pre-registered block
    bootstrap over inits, which needs many inits). 90 % percentile CI of MAE skill vs climatology."""
    rng = np.random.default_rng(SEED)
    states = np.unique(STATE)
    idx = {s: np.where(STATE == s)[0] for s in states}
    out = []
    for _ in range(nboot):
        pick = rng.choice(states, len(states))
        ii = np.concatenate([idx[s] for s in pick])
        out.append(1 - np.nanmean(np.abs(f[ii] - o[ii])) / np.nanmean(np.abs(c[ii] - o[ii])))
    return [float(np.percentile(out, 5)), float(np.percentile(out, 95))]


def ens_crps(members, y):
    """members: (..., M), y: (...). Standard (non-fair) ensemble CRPS."""
    t1 = np.nanmean(np.abs(members - y[..., None]), -1)
    t2 = 0.5 * np.nanmean(np.abs(members[..., :, None] - members[..., None, :]), (-1, -2))
    return t1 - t2


def block_boot(values_by_init: dict, fn, seed=SEED, nboot=NBOOT):
    """values_by_init: {init: payload}; fn(list of payloads)->float. Resample inits with replacement; 90% CI."""
    keys = list(values_by_init)
    rng = np.random.default_rng(seed)
    r = []
    for _ in range(nboot):
        pick = rng.integers(0, len(keys), len(keys))
        r.append(fn([values_by_init[keys[i]] for i in pick]))
    return [float(np.nanpercentile(r, 5)), float(np.nanpercentile(r, 95))]


# ---------------- snapshot mode ----------------
def verify_snapshot(path, rain, tmax, off=1):
    snap = json.load(open(path))
    init = pd.Timestamp(snap["meta"]["init"][:10])
    res = {"init": str(init.date()), "meta": snap["meta"], "alignment_offset_days": off}
    f_r = np.array([snap["values"].get(str(l), {}).get("rain_mm") or np.nan for l in LGDS], float)
    f_t = np.array([snap["values"].get(str(l), {}).get("tmax_c") or np.nan for l in LGDS], float)
    s = init + pd.Timedelta(days=off)
    o_r = window(rain, s, 10, np.sum)
    if o_r is None:
        res["status"] = f"not verifiable: observed rain missing for {s.date()}..{(s + pd.Timedelta(days=9)).date()}; observed data end {rain.index[-1].date()}"
        return res
    res["status"] = "verified against IMD"
    res["window_obs"] = [str(s.date()), str((s + pd.Timedelta(days=9)).date())]
    clim = clim_window(rain, init, off, np.sum)
    c_mean = np.nanmean(clim, 0)
    p_r = window(rain, init - pd.Timedelta(days=9), 10, np.sum)             # persistence: the 10 days ending on init day D
    m = np.isfinite(f_r) & np.isfinite(o_r)
    r = {"n_districts": int(m.sum()), "obs_mean_mm": float(np.nanmean(o_r)), "fcst_mean_mm": float(np.nanmean(f_r)),
         "clim_mean_mm": float(np.nanmean(c_mean)), "n_clim_years": int(len(clim))}
    for nm, ref in (("clim", c_mean), ("persistence", p_r)):
        r[f"mae_{nm}_mm"] = mae(ref, o_r)
    r["mae_fcst_mm"] = mae(f_r, o_r)
    # the mean-climatology baseline is weak for a skewed variable; also report the median-climatology and all-zero baselines
    r["mae_clim_median_mm"] = mae(np.nanmedian(clim, 0), o_r)
    r["mae_zero_mm"] = mae(np.zeros_like(o_r), o_r)
    r["mae_skill_vs_clim_median"] = 1 - mae(f_r, o_r) / r["mae_clim_median_mm"]
    r["mae_skill_vs_zero"] = 1 - mae(f_r, o_r) / r["mae_zero_mm"]
    top = np.argsort(-np.nan_to_num(o_r))[:6]
    r["top_observed_districts"] = [{"district": master.district.values[i], "state": master.state.values[i], "obs_mm": round(float(o_r[i])), "fcst_mm": round(float(f_r[i]))} for i in top]
    r["mean_fcst_where_obs_lt_5mm"] = float(np.nanmean(f_r[o_r < DRY_MM]))
    r["rmse_fcst_mm"] = float(np.sqrt(np.nanmean((f_r - o_r) ** 2)))
    r["mae_skill_vs_clim"] = 1 - r["mae_fcst_mm"] / r["mae_clim_mm"]
    r["mae_skill_vs_persistence"] = 1 - r["mae_fcst_mm"] / r["mae_persistence_mm"]
    r["mae_skill_vs_clim_ci90_state_bootstrap"] = state_bootstrap_skill(f_r, o_r, c_mean)
    r["spearman_across_districts"] = spearman(f_r, o_r)
    r["spearman_clim_vs_obs"] = spearman(c_mean, o_r)
    r["bias_mm"] = float(np.nanmean(f_r - o_r))
    r["wet_spell_ge50mm"] = spell(f_r, o_r, WET_MM, True)
    r["dry_spell_lt5mm"] = spell(f_r, o_r, DRY_MM, False)
    # alternative alignment
    o0 = window(rain, init, 10, np.sum)
    if o0 is not None:
        r["sensitivity_offset0_mae_mm"] = mae(f_r, o0)
        r["sensitivity_offset0_spearman"] = spearman(f_r, o0)
    # ensemble information is not in the snapshot
    r["ensemble_metrics"] = "not available: snapshots hold only the ensemble mean (spread, coverage, CRPS need member data)"
    res["rain"] = r
    # tmax: production stat = ensemble mean of per-member MAX over the 10 d of 6-hourly instantaneous values
    o_tmax = window(tmax, s, 10, np.max)
    o_tmean = window(tmax, s, 10, np.mean)
    if o_tmax is None:
        res["tmax"] = {"status": f"observed tmax missing for window (ends {tmax.index[-1].date()})"}
    else:
        cl = clim_window(tmax, init, off, np.max)
        cm = np.nanmean(cl, 0)
        p_t = window(tmax, init - pd.Timedelta(days=9), 10, np.max)
        t = {"n_districts": int((np.isfinite(f_t) & np.isfinite(o_tmax)).sum()),
             "stat_compared": "forecast wn_10d_tmax_c (mean over members of 10-day max of 6-hourly 2 m T) vs observed max over the 10 IMD daily tmax values",
             "mae_fcst_c": mae(f_t, o_tmax), "bias_fcst_minus_obs_c": float(np.nanmean(f_t - o_tmax)),
             "mae_clim_c": mae(cm, o_tmax), "mae_persistence_c": mae(p_t, o_tmax),
             "spearman": spearman(f_t, o_tmax), "spearman_clim": spearman(cm, o_tmax),
             "obs_max_mean_c": float(np.nanmean(o_tmax)), "fcst_mean_c": float(np.nanmean(f_t)),
             "bias_vs_obs_mean_of_daily_max_c": float(np.nanmean(f_t - o_tmean))}
        t["mae_skill_vs_clim"] = 1 - t["mae_fcst_c"] / t["mae_clim_c"]
        t["mae_skill_vs_clim_ci90_state_bootstrap"] = state_bootstrap_skill(f_t, o_tmax, cm)
        # implausible values in the production snapshot
        low = np.where(np.isfinite(f_t) & (f_t < 10))[0]
        t["fcst_lt_10c_n"] = int(len(low))
        t["fcst_lt_10c_examples"] = [{"lgd": int(LGDS[i]), "district": master.district.values[i], "state": master.state.values[i],
                                      "fcst_c": round(float(f_t[i]), 1), "obs_max_c": None if np.isnan(o_tmax[i]) else round(float(o_tmax[i]), 1)} for i in low[:8]]
        d = f_t - o_tmax
        t["abs_error_gt_5c_n"] = int((np.abs(d) > 5).sum())
        res["tmax"] = t
    # hand check: one district
    i = int(np.where(master.district.values == "Beed")[0][0]) if (master.district.values == "Beed").any() else 0
    days = pd.date_range(s, periods=10)
    res["hand_check"] = {"lgd": int(LGDS[i]), "district": master.district.values[i],
                         "daily_obs_rain_mm": [round(float(x), 2) for x in rain.loc[days].values[:, i]],
                         "sum_of_days_mm": round(float(np.sum(rain.loc[days].values[:, i])), 2), "script_value_mm": round(float(o_r[i]), 2),
                         "fcst_mm": round(float(f_r[i]), 2)}
    return res


# ---------------- hindcast mode (Earth Engine) ----------------
def ee_login():
    import ee
    route = None
    try:
        ee.Initialize(project=EE_PROJECTS[0]); route = "default credentials, project ee-chvi"
    except Exception as e:  # noqa
        log("route 1 failed:", str(e)[:100])
        kf = glob.glob(str(Path(__file__).resolve().parents[1] / "aibuildercup-*.json"))
        if kf:
            from google.oauth2 import service_account
            cred = service_account.Credentials.from_service_account_file(kf[0], scopes=["https://www.googleapis.com/auth/earthengine"])
            for p in EE_PROJECTS:
                try:
                    ee.Initialize(credentials=cred, project=p); route = f"service account, project {p}"; break
                except Exception as e2:  # noqa
                    log("route 2 failed for", p, str(e2)[:100])
    if route is None:
        return None, None
    try:
        n = ee.ImageCollection(WN2).filterDate("2025-06-01", "2025-06-02").size().getInfo()
        if n == 0:
            return None, None
    except Exception as e:  # noqa
        log("asset not readable:", str(e)[:120]); return None, None
    return ee, route


def pull_init(ee, g05, chunks, init, members_n):
    f = WN_CACHE / f"{init:%Y-%m-%d}.json"
    if f.exists():
        return json.load(open(f))
    stamp = init.strftime("%Y-%m-%dT%H:%M:%SZ")
    base = ee.ImageCollection(WN2).filter(ee.Filter.eq("start_time", stamp)).filter(
        ee.Filter.And(ee.Filter.gt("forecast_hour", 0), ee.Filter.lte("forecast_hour", 240)))
    allm = sorted(base.aggregate_array("ensemble_member").distinct().getInfo(), key=int)
    members = allm[:members_n]                      # documented subset: first N by integer id
    bands = []
    for m in members:
        bm = base.filter(ee.Filter.eq("ensemble_member", m))
        bands.append(bm.select("total_precipitation_6hr").sum().multiply(1000).rename(f"r{m}"))
        dmax = [bm.filter(ee.Filter.And(ee.Filter.gt("forecast_hour", 24 * k), ee.Filter.lte("forecast_hour", 24 * k + 24)))
                .select("2m_temperature").max() for k in range(10)]
        bands.append(ee.ImageCollection(dmax).mean().subtract(273.15).rename(f"d{m}"))      # mean of daily max
        bands.append(bm.select("2m_temperature").max().subtract(273.15).rename(f"x{m}"))     # window max (production stat)
    img = ee.Image.cat(bands)
    res = g05.reduce_all(img, chunks, 27830, workers=3)
    out = {"init": stamp, "members": members, "n_members_in_archive": len(allm),
           "values": {str(l): v for l, v in res.items()}}
    WN_CACHE.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(f, "w"))
    return out


def run_hindcast(ee, route, members_n):
    g05 = importlib.import_module("05_gee_live")
    chunks = g05.build_state_chunks()
    coll = ee.ImageCollection(WN2)
    # The min/max of system:time_start over the whole collection (tens of millions of images) does not return in reasonable time.
    # Archive start is taken from Google's WeatherNext 2 documentation (2022); each init is checked for data when it is pulled.
    archive = ["2022-01-01T00:00:00", "not queried (collection too large to aggregate); documented start 2022"]
    log("archive range", archive, "(documented, not queried)")
    rain, tmax = load_daily("rain"), load_daily("tmax")
    inits = [pd.Timestamp(y, m, d) for y in (2024, 2025) for m in range(1, 13) for d in (1, 16)
             if pd.Timestamp(2024, 6, 1) <= pd.Timestamp(y, m, d) <= pd.Timestamp(2025, 10, 16)]
    inits = [i for i in inits if i >= pd.Timestamp(archive[0][:10])]
    rows = {}
    log(f"{len(inits)} inits to pull ({members_n} members each); cached ones are skipped")
    for k_, init in enumerate(inits, 1):
        try:
            t_ = time.time()
            d = pull_init(ee, g05, chunks, init, members_n)
            log(f"init {k_}/{len(inits)} {init.date()} ok: {len(d['values'])} districts, {len(d['members'])} of {d['n_members_in_archive']} members, {time.time() - t_:.0f}s")
        except Exception as e:  # noqa
            log("init failed", init.date(), str(e)[:150]); continue
        if not d["members"] or not d["values"]:
            log("init has no data, skipped", init.date()); continue
        M = d["members"]
        v = d["values"]
        def arr(p):
            return np.array([[v.get(str(l), {}).get(f"{p}{m}", np.nan) if v.get(str(l), {}).get(f"{p}{m}") is not None else np.nan for m in M] for l in LGDS], float)
        rows[init] = {"r": arr("r"), "d": arr("d"), "x": arr("x")}
    return evaluate_hindcast(rows, rain, tmax, route, archive, members_n)


def evaluate_hindcast(rows, rain, tmax, route, archive, members_n):
    """rows: {init: {'r','d','x': districts x members}}. Truth/clim/persistence aligned as documented."""
    off = 1
    per = {}
    for init, a in rows.items():
        s = init + pd.Timedelta(days=off)
        o_r = window(rain, s, 10, np.sum); o_t = window(tmax, s, 10, np.mean)
        if o_r is None:
            continue
        cl = clim_window(rain, init, off, np.sum)
        ct = clim_window(tmax, init, off, np.mean)
        per[init] = dict(o=o_r, f=np.nanmean(a["r"], 1), M=a["r"], clim=cl, c=np.nanmean(cl, 0),
                         p=window(rain, init - pd.Timedelta(days=9), 10, np.sum),
                         ot=o_t, ft=np.nanmean(a["d"], 1), ct=None if len(ct) == 0 else np.nanmean(ct, 0))
    out = {}
    for season, months in (("monsoon_JJAS", MONSOON), ("non_monsoon", tuple(m for m in range(1, 13) if m not in MONSOON))):
        P = {k: v for k, v in per.items() if k.month in months}
        if not P:
            out[season] = {"n_inits": 0}; continue
        def pooled(lst, fn):
            return fn(lst)
        def skill(lst):
            return 1 - np.nanmean([mae(p["f"], p["o"]) for p in lst]) / np.nanmean([mae(p["c"], p["o"]) for p in lst])
        def crps_skill(lst):
            cf = np.nanmean([np.nanmean(ens_crps(p["M"], p["o"])) for p in lst])
            cc = np.nanmean([np.nanmean(ens_crps(np.transpose(p["clim"]), p["o"])) for p in lst])
            return 1 - cf / cc
        L = list(P.values())
        f = np.concatenate([p["f"] for p in L]); o = np.concatenate([p["o"] for p in L]); M = np.concatenate([p["M"] for p in L])
        p10, p90 = np.nanpercentile(M, 10, 1), np.nanpercentile(M, 90, 1)
        ok = np.isfinite(o) & np.isfinite(f)
        r = {"n_inits": len(L), "n_district_inits": int(ok.sum()),
             "mae_mm": mae(f, o), "mae_clim_mm": mae(np.concatenate([p["c"] for p in L]), o),
             "mae_persistence_mm": mae(np.concatenate([p["p"] for p in L]), o),
             "mae_skill_vs_clim": skill(L), "mae_skill_vs_clim_ci90": block_boot(P, skill),
             "spearman_mean_over_inits": float(np.nanmean([spearman(p["f"], p["o"]) for p in L])),
             "bias_mm": float(np.nanmean(f - o)),
             "wet_spell_ge50mm": spell(f, o, WET_MM, True), "dry_spell_lt5mm": spell(f, o, DRY_MM, False),
             "spread_skill_ratio": float(np.nanmean(np.nanstd(M, 1, ddof=1)) / np.sqrt(np.nanmean((f - o) ** 2))),
             "coverage_p10_p90": float(np.nanmean((o[ok] >= p10[ok]) & (o[ok] <= p90[ok]))), "nominal_coverage": 0.8,
             "crps_skill_vs_clim": crps_skill(L), "crps_skill_ci90": block_boot(P, crps_skill)}
        tl = [p for p in L if p["ct"] is not None]
        if tl:
            r["tmax_mean_daily_max"] = {"mae_c": float(np.nanmean([mae(p["ft"], p["ot"]) for p in tl])),
                                        "bias_c": float(np.nanmean([np.nanmean(p["ft"] - p["ot"]) for p in tl])),
                                        "mae_skill_vs_clim": 1 - np.nanmean([mae(p["ft"], p["ot"]) for p in tl]) / np.nanmean([mae(p["ct"], p["ot"]) for p in tl])}
        out[season] = r
    mon = out.get("monsoon_JJAS", {})
    ci = mon.get("mae_skill_vs_clim_ci90")
    verdict = "forecast" if ci and ci[0] > 0 else "indicative"
    return {"mode": "hindcast", "route": route, "archive_range": archive, "members_used": members_n, "inits": [str(i.date()) for i in per],
            "results": out, "rule_verdict": verdict}


# ---------------- self test of the metric code (synthetic) ----------------
def synthetic_selftest():
    rng = np.random.default_rng(0)
    truth = rng.gamma(1.0, 20, size=(len(LGDS)))
    M = truth[:, None] + rng.normal(0, 10, size=(len(LGDS), 16))
    crps_good = np.nanmean(ens_crps(M, truth)); crps_bad = np.nanmean(ens_crps(M + 30, truth))
    return {"ens_crps_calibrated": float(crps_good), "ens_crps_biased": float(crps_bad), "ok": bool(crps_good < crps_bad)}


# ---------------- main ----------------
def versions():
    import scipy
    v = {"python": sys.version.split()[0], "numpy": np.__version__, "pandas": pd.__version__, "scipy": scipy.__version__}
    try:
        import ee; v["earthengine-api"] = ee.__version__
    except Exception:  # noqa
        pass
    return v


def write_md(res):
    L = ["# 17 WeatherNext 2 benchmark", ""]
    L += res["_summary_lines"]
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text("\n".join(L), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="auto", choices=["auto", "hindcast", "snapshot"])
    ap.add_argument("--members", type=int, default=16)
    a = ap.parse_args()
    ee, route = (None, None)
    if a.mode in ("auto", "hindcast"):
        try:
            ee, route = ee_login()
        except Exception as e:  # noqa
            log("ee unavailable:", str(e)[:100])
    cached_inits = sorted(WN_CACHE.glob("*.json")) if WN_CACHE.exists() else []
    out = {"meta": {"versions": versions(), "generated": dt.datetime.now().isoformat(timespec="seconds"), "seed": SEED, "n_boot": NBOOT,
                    "thresholds": {"wet_mm": WET_MM, "dry_mm": DRY_MM}, "clim_years": "2000-2023",
                    "alignment": "forecast 00 UTC D+6h..D+240h vs IMD days D+1..D+10 (IMD rain day ends 03 UTC); offset 0 reported as sensitivity"},
           "references": REFERENCES, "self_test_synthetic_metrics": synthetic_selftest()}
    if ee is not None:
        h = run_hindcast(ee, route, a.members)
        out["meta"]["access_route"] = route
        out["hindcast"] = h
        out["rule_verdict"] = h["rule_verdict"]
    else:
        out["meta"]["access_route"] = ("none: default Earth Engine credentials absent; service-account key rejected (ee-chvi: no serviceusage permission "
                                       "for the caller; aibuildercup-511905: not registered for Earth Engine)")
        out["hindcast"] = {"status": "not run", "cached_hindcast_inits_present": len(cached_inits)}
        rain, tmax = load_daily("rain"), load_daily("tmax")
        snaps = {}
        for p in sorted(glob.glob(SNAP_GLOB)):
            snaps[Path(p).stem] = verify_snapshot(p, rain, tmax)
        out["snapshot_verification"] = snaps
        out["rule_verdict"] = {"label": "indicative", "reason": "rule needs monsoon (Jun-Sep) MAE skill vs climatology with 90% CI > 0 over many inits; not testable here (no hindcast access; the only verifiable snapshot is an October, non-monsoon init, n=1). A missed/untested rule means the 10-day rain stays labelled indicative."}
    out["needs_from_saket"] = [
        "Run `earthengine authenticate` once on this machine with the Google account that has WeatherNext (Earth Engine) access (ee-chvi owner), then re-run `python pipeline/17_bench_weathernext.py --mode hindcast`; or",
        "Grant the service account in aibuildercup-*.json both roles/serviceusage.serviceUsageConsumer on project ee-chvi AND Earth Engine/WeatherNext access, or register project aibuildercup-511905 for Earth Engine and have it approved for the WeatherNext asset",
        "Estimated hindcast cost: ~34 inits x 16 members x 3 bands reduceRegions over 753 districts (EE request quota; no billing known)",
    ]
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    def clean(x):
        if isinstance(x, dict): return {str(k): clean(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)): return [clean(v) for v in x]
        if isinstance(x, (np.floating, float)): return None if not np.isfinite(x) else float(x)
        if isinstance(x, np.integer): return int(x)
        if isinstance(x, np.bool_): return bool(x)
        return x
    json.dump(clean(out), open(OUT_JSON, "w"), indent=1, allow_nan=False)
    log("wrote", OUT_JSON)


if __name__ == "__main__":
    main()
