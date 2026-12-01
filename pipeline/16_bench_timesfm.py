"""16_bench_timesfm.py - pre-registered rolling-origin evaluation of the TimesFM products (docs/EVAL_PLAN.md section 11a).

Stage 1 (needs BigQuery; skipped when artifacts/timesfm_hindcast.parquet exists, force with --refresh):
    hindcast JJAS years 2006-2025 (cutoff Dec Y-1, horizon 12) with AI.FORECAST, three variants
      timesfm2.5_univariate | timesfm3.0_oni_persist (headline) | timesfm3.0_oni_perfect (upper bound, uses ONI dated after the cutoff)
    plus a Poshan underweight rolling origin (6-month horizon).
    Every origin is one series per (lgd, origin) with id = '<lgd>_<origin>' so that all origins run in ONE AI.FORECAST job
    (same model, same per-series inputs as bq/01, bq/02, bq/03; validated against the production backtest_rain_timesfm for 2009/15/23/25).
    Writes ONLY new tables bench_*; production tables are never touched. Job stats are persisted after every job.
Stage 2 (local): baselines, metrics, bootstrap, rule verdicts -> artifacts/benchmarks/timesfm.json + reports/16_bench_timesfm.md.

Auth: GOOGLE_APPLICATION_CREDENTIALS -> the git-ignored service-account key (contents never read or printed).
Run : python pipeline/16_bench_timesfm.py [--refresh] [--analysis-only]
"""
from __future__ import annotations
import json, os, sys, time, warnings
from pathlib import Path
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import oni as load_oni, ART, ROOT

PROJECT, DATASET, LOCATION = "aibuildercup-511905", "annadrishti", "asia-south1"
DS = f"{PROJECT}.{DATASET}"
KEY = ROOT / "aibuildercup-511905-0689c9d7ac44.json"
HC = ART / "timesfm_hindcast.parquet"
JOBS = ART / "timesfm_hindcast_jobs.json"
YEARS = list(range(2006, 2026))
CTX = 320
MAX_JOBS = 45
SEAS_CENTRE = {"DJF": 1, "JFM": 2, "FMA": 3, "MAM": 4, "AMJ": 5, "MJJ": 6, "JJA": 7, "JAS": 8, "ASO": 9, "SON": 10, "OND": 11, "NDJ": 12}
V_UNI, V_PERS, V_PERF = "timesfm2.5_univariate", "timesfm3.0_oni_persist", "timesfm3.0_oni_perfect"
PO_ORIGINS = [pd.Timestamp(f"2025-{m:02d}-01") for m in range(3, 9)]     # cutoffs Mar..Aug 2025, horizon 6 -> truth through Feb 2026
PO_H = 6
REFRESH = "--refresh" in sys.argv
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


# ══ Stage 1: BigQuery ══════════════════════════════════════════════════════════
def jobs_load():
    return json.load(open(JOBS)) if JOBS.exists() else []


def ai_count(jobs):
    return sum(1 for j in jobs if j.get("ai_forecast"))


def run_job(bq, name, sql, dest=None, ai=False, append=False):
    from google.cloud import bigquery
    jobs = jobs_load()
    if any(j["name"] == name and "bytes_processed" in j for j in jobs):      # resume: step already completed in an earlier run
        log(f"skip {name} (already done)")
        return None
    if ai and ai_count(jobs) >= MAX_JOBS:
        raise RuntimeError("AI.FORECAST job budget exhausted")
    cfg = bigquery.QueryJobConfig()
    if dest:
        cfg.destination = f"{DS}.{dest}"
        cfg.write_disposition = "WRITE_APPEND" if append else "WRITE_TRUNCATE"
    job = bq.query(sql, job_config=cfg, location=LOCATION)
    rec = dict(name=name, dest=dest, ai_forecast=ai, job_id=job.job_id, submitted=pd.Timestamp.utcnow().isoformat())
    log(f"submitted {name} job_id={job.job_id}")
    try:
        job.result()
    except Exception as e:                                   # record and stop; never retry in a loop
        rec.update(error=f"{type(e).__name__}: {str(e)[:400]}")
        jobs.append(rec); json.dump(jobs, open(JOBS, "w"), indent=1)
        raise
    rec.update(bytes_processed=job.total_bytes_processed, bytes_billed=job.total_bytes_billed, slot_ms=job.slot_millis,
               secs=round((job.ended - job.started).total_seconds(), 1), rows=job.num_dml_affected_rows)
    jobs.append(rec); json.dump(jobs, open(JOBS, "w"), indent=1)
    log(f"job {name}: bytes_processed={rec['bytes_processed']:,} billed={rec['bytes_billed']:,} slot_ms={rec['slot_ms']:,} secs={rec['secs']}")
    return job


def observed_oni() -> pd.DataFrame:
    o = load_oni()
    o = o[o.seas.isin(SEAS_CENTRE)].copy()
    o["month"] = [pd.Timestamp(int(y), SEAS_CENTRE[s], 1) for s, y in zip(o.seas, o.yr)]
    o = o[(o.month >= "2000-01-01") & (o.month <= "2025-12-01")][["month", "anom"]].rename(columns={"anom": "oni"})
    return o.drop_duplicates("month").sort_values("month").reset_index(drop=True)


def persist_table(o: pd.DataFrame) -> pd.DataFrame:
    """For target year Y (cutoff Dec Y-1): observed ONI up to centre month Nov Y-1 (OND season: the last ONI knowable on 1 Dec Y-1,
    NDJ centred on Dec needs January); from Dec Y-1 on, the Nov Y-1 value is carried forward (persistence)."""
    s = o.set_index("month").oni
    rows = []
    for y in YEARS:
        last = pd.Timestamp(y - 1, 11, 1)
        for m in pd.date_range("2000-01-01", f"{y}-12-01", freq="MS"):
            rows.append((y, m, float(s[m] if m <= last else s[last])))
    return pd.DataFrame(rows, columns=["cy", "month", "oni"])


def load_df(bq, name, df, schema_types):
    from google.cloud import bigquery
    df = df.copy()
    schema = []
    for c, t in schema_types.items():
        if t == "DATE":
            df[c] = pd.to_datetime(df[c]).dt.date
        schema.append(bigquery.SchemaField(c, t))
    cfg = bigquery.LoadJobConfig(schema=schema, write_disposition="WRITE_TRUNCATE")
    bq.load_table_from_dataframe(df, f"{DS}.{name}", job_config=cfg, location=LOCATION).result()
    log(f"loaded {name}: {len(df):,} rows")


SQL_UNI_INPUT = """
SELECT CONCAT(CAST(r.lgd AS STRING), '_', CAST(cy AS STRING)) AS id, r.lgd, cy, r.month, r.rain_mm
FROM `${DS}.district_month_rain` r, UNNEST(GENERATE_ARRAY(2006, 2025)) AS cy
WHERE r.month <= DATE(cy - 1, 12, 1)
"""
SQL_COV_INPUT = """
WITH ids AS (SELECT DISTINCT lgd FROM `${DS}.district_month_rain`),
spine AS (SELECT lgd, cy, m AS month FROM ids, UNNEST(GENERATE_ARRAY(2006, 2025)) AS cy,
          UNNEST(GENERATE_DATE_ARRAY(DATE '2000-01-01', DATE(cy, 12, 1), INTERVAL 1 MONTH)) AS m)
SELECT CONCAT(CAST(s.lgd AS STRING), '_', CAST(s.cy AS STRING)) AS id, s.lgd, s.cy, s.month,
       IF(s.month <= DATE(s.cy - 1, 12, 1), r.rain_mm, NULL) AS rain_mm, ${ONI} AS oni
FROM spine s
LEFT JOIN `${DS}.district_month_rain` r ON r.lgd = s.lgd AND r.month = s.month
JOIN ${ONI_TABLE} o ON ${ONI_JOIN}
"""
SQL_UNI = """
SELECT SAFE_CAST(SPLIT(id, '_')[OFFSET(0)] AS INT64) AS lgd, SAFE_CAST(SPLIT(id, '_')[OFFSET(1)] AS INT64) AS origin,
  'rain_mm' AS series, '${VARIANT}' AS variant, DATE(forecast_timestamp) AS horizon_month, forecast_value AS forecast,
  prediction_interval_lower_bound AS p10, prediction_interval_upper_bound AS p90, ai_forecast_status AS status
FROM AI.FORECAST((SELECT id, month, rain_mm FROM `${DS}.${INPUT}`), data_col => 'rain_mm', timestamp_col => 'month', id_cols => ['id'],
  horizon => 12, confidence_level => 0.8, model => 'TimesFM 2.5')
"""
SQL_COV = """
SELECT SAFE_CAST(SPLIT(id, '_')[OFFSET(0)] AS INT64) AS lgd, SAFE_CAST(SPLIT(id, '_')[OFFSET(1)] AS INT64) AS origin,
  'rain_mm' AS series, '${VARIANT}' AS variant, DATE(month) AS horizon_month, rain_mm.value AS forecast,
  rain_mm.prediction_interval_lower_bound AS p10, rain_mm.prediction_interval_upper_bound AS p90, ai_forecast_status AS status
FROM AI.FORECAST(TABLE `${DS}.${INPUT}`, target_cols => ['rain_mm'], timestamp_col => 'month', id_cols => ['id'], horizon => 12,
  confidence_level => 0.8, context_window => ${CTX}, future_covariate_cols => ['oni'], model => 'TimesFM 3.0')
WHERE time_series_type = 'forecast'
"""
SQL_PO = """
SELECT SAFE_CAST(SPLIT(id, '_')[OFFSET(0)] AS INT64) AS lgd, SAFE_CAST(SPLIT(id, '_')[OFFSET(1)] AS INT64) AS origin,
  'poshan_underweight_pct' AS series, '${VARIANT}' AS variant, DATE(forecast_timestamp) AS horizon_month, forecast_value AS forecast,
  prediction_interval_lower_bound AS p10, prediction_interval_upper_bound AS p90, ai_forecast_status AS status
FROM AI.FORECAST((SELECT id, month, v FROM `${DS}.bench_poshan_input`), data_col => 'v', timestamp_col => 'month', id_cols => ['id'],
  horizon => ${H}, confidence_level => 0.8, model => 'TimesFM 2.5')
"""


def fill(sql, **kw):
    for k, v in {"DS": DS, **kw}.items():
        sql = sql.replace("${" + k + "}", str(v))
    return sql


def poshan_input() -> pd.DataFrame:
    """Per (lgd, origin): OBSERVED values <= cutoff only, internal gaps interpolated within that window (no look-ahead), districts with an
    observation at the cutoff month. origin = YYYYMM of the cutoff."""
    e = pd.read_parquet(ART / "extra_district.parquet")
    rows = []
    for lgd, j in zip(e.lgd, e.poshan_series_json):
        if not isinstance(j, str):
            continue
        s = pd.Series(json.loads(j)); s.index = pd.to_datetime(s.index + "-01"); s = s.sort_index().astype(float)
        for cut in PO_ORIGINS:
            w = s[s.index <= cut]
            if cut not in w.index:
                continue
            full = w.reindex(pd.date_range(w.index.min(), cut, freq="MS")).interpolate(limit_area="inside")
            for m, v in full.items():
                rows.append((f"{int(lgd)}_{cut:%Y%m}", int(lgd), int(f"{cut:%Y%m}"), m, float(v)))
    return pd.DataFrame(rows, columns=["id", "lgd", "origin", "month", "v"])


def stage1():
    os.environ.setdefault("GOOGLE_APPLICATION_CREDENTIALS", str(KEY))
    from google.cloud import bigquery
    bq = bigquery.Client(project=PROJECT, location=LOCATION)
    o = observed_oni()
    load_df(bq, "bench_oni_perfect", o, dict(month="DATE", oni="FLOAT64"))
    load_df(bq, "bench_oni_persist", persist_table(o), dict(cy="INT64", month="DATE", oni="FLOAT64"))
    run_job(bq, "input_uni", fill(SQL_UNI_INPUT), "bench_rain_uni_input")
    run_job(bq, "input_cov_persist", fill(SQL_COV_INPUT, ONI="o.oni", ONI_TABLE="`" + DS + ".bench_oni_persist`",
                                          ONI_JOIN="o.cy = s.cy AND o.month = s.month"), "bench_rain_cov_persist_input")
    run_job(bq, "input_cov_perfect", fill(SQL_COV_INPUT, ONI="o.oni", ONI_TABLE="`" + DS + ".bench_oni_perfect`",
                                          ONI_JOIN="o.month = s.month"), "bench_rain_cov_perfect_input")
    po = poshan_input()
    load_df(bq, "bench_poshan_input", po, dict(id="STRING", lgd="INT64", origin="INT64", month="DATE", v="FLOAT64"))
    first = True
    for name, sql, dest_append in (
            ("fc_uni", fill(SQL_UNI, VARIANT=V_UNI, INPUT="bench_rain_uni_input"), "bench_rain_timesfm"),
            ("fc_cov_persist", fill(SQL_COV, VARIANT=V_PERS, INPUT="bench_rain_cov_persist_input", CTX=CTX), "bench_rain_timesfm"),
            ("fc_cov_perfect", fill(SQL_COV, VARIANT=V_PERF, INPUT="bench_rain_cov_perfect_input", CTX=CTX), "bench_rain_timesfm"),
            ("fc_poshan", fill(SQL_PO, VARIANT=V_UNI, H=PO_H), "bench_poshan_timesfm")):
        run_job(bq, name, sql, dest_append, ai=True, append=(dest_append == "bench_rain_timesfm" and name != "fc_uni"))
    parts = []
    for t in ("bench_rain_timesfm", "bench_poshan_timesfm"):
        parts.append(bq.query(f"SELECT * FROM `{DS}.{t}`", location=LOCATION).to_dataframe(create_bqstorage_client=False))
    hc = pd.concat(parts, ignore_index=True)
    hc["horizon_month"] = pd.to_datetime(hc.horizon_month)
    hc = hc.drop_duplicates(["series", "variant", "lgd", "origin", "horizon_month"]).reset_index(drop=True)   # duplicate job appends (if any) are identical runs
    hc.to_parquet(HC, index=False)
    log(f"saved {HC.name}: {len(hc):,} rows")




def selfcheck_vs_production():
    """One-off read-only comparison of the batched hindcast with the production backtest_rain_timesfm (cached in a small json)."""
    p = ART / "timesfm_hindcast_selfcheck.json"
    if p.exists():
        return json.load(open(p))
    os.environ.setdefault("GOOGLE_APPLICATION_CREDENTIALS", str(KEY))
    from google.cloud import bigquery
    bq = bigquery.Client(project=PROJECT, location=LOCATION)
    pr = bq.query(f"SELECT lgd, variant, cutoff, horizon_month, forecast FROM `{DS}.backtest_rain_timesfm`", location=LOCATION).to_dataframe(create_bqstorage_client=False)
    pr["horizon_month"] = pd.to_datetime(pr.horizon_month); pr["origin"] = pd.to_datetime(pr.cutoff).dt.year + 1
    hc = pd.read_parquet(HC); hc = hc[hc.series == "rain_mm"]
    out = {}
    for pv, mv in (("timesfm2.5_univariate", V_UNI), ("timesfm3.0_oni_covariate", V_PERF)):
        a = pr[pr.variant == pv].merge(hc[hc.variant == mv], on=["lgd", "origin", "horizon_month"], suffixes=("_prod", "_bench"))
        d = (a.forecast_bench - a.forecast_prod).abs()
        out[mv] = dict(n=int(len(a)), max_abs_diff_mm=float(d.max()), median_abs_diff_mm=float(d.median()), share_within_0p01mm=float((d < 0.01).mean()),
                       corr=float(np.corrcoef(a.forecast_bench, a.forecast_prod)[0, 1]))
    json.dump(out, open(p, "w"), indent=1)
    return out


# ===== Stage 2: analysis ======================================================
Z80 = 1.2815516
JJAS = [6, 7, 8, 9]


def boot_years(per_year: pd.DataFrame, f, n=1000, seed=11):
    """Block bootstrap over test years (a block = one year, all districts). Returns (point, p5, p95)."""
    rng = np.random.default_rng(seed)
    ys = per_year.index.values
    pt = f(per_year)
    bs = [f(per_year.loc[rng.choice(ys, len(ys), replace=True)]) for _ in range(n)]
    return float(pt), float(np.percentile(bs, 5)), float(np.percentile(bs, 95))


def pinball(y, q, tau):
    d = y - q
    return np.where(d >= 0, tau * d, (tau - 1) * d)


def analysis():
    import rain_v7
    from scipy.stats import spearmanr
    hc = pd.read_parquet(HC)
    hr = hc[hc.series == "rain_mm"].copy()
    bad_status = int(hr.status.fillna("").str.len().gt(0).sum())
    rain = pd.read_parquet(ART / "_district_month_rain.parquet")
    rain["y"], rain["m"] = rain.month.dt.year, rain.month.dt.month
    R = rain.pivot_table(index=["lgd", "y"], columns="m", values="rain_mm")
    lg = sorted(rain.lgd.unique())
    mon = {(int(l), int(y)): R.loc[(l, y)].values for l, y in R.index}
    R7 = rain_v7.load(); yidx = {y: k for k, y in enumerate(R7["years"])}; l7 = {int(l): i for i, l in enumerate(R7["lgd"])}
    fixed = pd.read_parquet(ART / "climate_district.parquet").set_index("lgd").jjas_normal_mm.astype(float)

    base = {}
    for l in lg:
        for Y in YEARS:
            past = np.array([mon[(l, y)] for y in range(2000, Y)])           # years < Y only
            a = mon[(l, Y)]
            base[(l, Y)] = dict(actual_m=a, clim_m=past.mean(0), pers_m=mon[(l, Y - 1)], q_m=np.percentile(past, [10, 50, 90], axis=0),
                                clim=past[:, 5:9].sum(1).mean(), pers=mon[(l, Y - 1)][5:9].sum(), act=a[5:9].sum(),
                                v7=R7["jjas"]["normal"][l7[l], yidx[Y]] if l in l7 else np.nan)
    fc = {}
    for (v, l, Y), g in hr.groupby(["variant", "lgd", "origin"]):
        g = g.sort_values("horizon_month")
        if len(g) != 12 or g.horizon_month.iloc[0] != pd.Timestamp(int(Y), 1, 1):
            continue
        p50, p10, p90 = g.forecast.values, g.p10.values, g.p90.values
        sd = (p90[5:9] - p10[5:9]) / (2 * Z80)
        tot = p50[5:9].sum(); s = np.sqrt((sd ** 2).sum())
        fc[(v, int(l), int(Y))] = dict(p50=p50, p10=p10, p90=p90, tot=tot, lo=max(tot - Z80 * s, 0), hi=tot + Z80 * s,
                                       lo_c=p10[5:9].sum(), hi_c=p90[5:9].sum())
    variants = [V_UNI, V_PERS, V_PERF]
    L = []
    for (l, Y), b in base.items():
        r = dict(lgd=l, Y=Y, act=b["act"], clim=b["clim"], pers=b["pers"], v7=b["v7"])
        for v in variants:
            f = fc.get((v, l, Y))
            if f:
                r[v] = f["tot"]; r[v + "_lo"] = f["lo"]; r[v + "_hi"] = f["hi"]; r[v + "_loc"] = f["lo_c"]; r[v + "_hic"] = f["hi_c"]
        L.append(r)
    J = pd.DataFrame(L)
    J = J[J.act > 0]
    methods = {"B-clim": "clim", "B-pers": "pers", "B-v7-moving-normal": "v7", **{v: v for v in variants}}
    Jc = J.dropna(subset=list(methods.values())).copy()                      # same rows for every method
    n_common = int(len(Jc))
    PY = pd.DataFrame({k: (Jc[c] - Jc.act).abs().groupby(Jc.Y).mean() for k, c in methods.items()})
    PYsq = pd.DataFrame({k: ((Jc[c] - Jc.act) ** 2).groupby(Jc.Y).mean() for k, c in methods.items()})
    out = dict(jjas={}, n_common_district_years=n_common, years=YEARS, n_districts=len(lg))
    for k, c in methods.items():
        mae_ci = boot_years(PY[list(dict.fromkeys([k, "B-clim"]))], lambda d: d[k].mean())
        skill = boot_years(PY[list(dict.fromkeys([k, "B-clim"]))], lambda d: 1 - d[k].mean() / d["B-clim"].mean())
        diff = boot_years(PY[list(dict.fromkeys([k, "B-clim"]))], lambda d: d[k].mean() - d["B-clim"].mean())
        skill7 = boot_years(PY[list(dict.fromkeys([k, "B-v7-moving-normal"]))], lambda d: 1 - d[k].mean() / d["B-v7-moving-normal"].mean())
        anc = (Jc[c] - Jc.clim) / Jc.clim * 100; ana = (Jc.act - Jc.clim) / Jc.clim * 100
        rho_y = []
        for Y, g in Jc.groupby("Y"):
            x, a = anc[g.index], ana[g.index]
            rho_y.append(spearmanr(x, a)[0] if x.std() > 0 else np.nan)
        dc = []
        for l, g in Jc.groupby("lgd"):
            x, a = anc[g.index], ana[g.index]
            dc.append(np.corrcoef(x, a)[0, 1] if x.std() > 0 and a.std() > 0 else np.nan)
        rb = dict(mae_mm=mae_ci[0], mae_ci90=mae_ci[1:], rmse_mm=float(np.sqrt(PYsq[k].mean())), mae_skill_vs_clim=skill[0], mae_skill_vs_clim_ci90=skill[1:],
                  mae_diff_vs_clim_mm=diff[0], mae_diff_vs_clim_ci90=diff[1:], mae_skill_vs_v7=skill7[0], mae_skill_vs_v7_ci90=skill7[1:],
                  mean_year_spearman=float(np.nanmean(rho_y)), n_years_spearman=int(np.isfinite(rho_y).sum()),
                  median_district_anom_corr=float(np.nanmedian(dc)), n_districts_corr=int(np.isfinite(dc).sum()),
                  bias_mm=float((Jc[c] - Jc.act).mean()), mean_anom_bias_pp=float((anc - ana).mean()), n=n_common)
        if k in variants:
            ins = (Jc.act >= Jc[c + "_lo"]) & (Jc.act <= Jc[c + "_hi"])
            insc = (Jc.act >= Jc[c + "_loc"]) & (Jc.act <= Jc[c + "_hic"])
            cov = boot_years(pd.DataFrame({"c": ins.groupby(Jc.Y).mean()}), lambda d: d.c.mean())
            rb.update(coverage_p10_p90_jjas=cov[0], coverage_ci90=cov[1:], coverage_comonotonic_sum=float(insc.mean()),
                      median_interval_width_pct_of_clim=float(((Jc[c + "_hi"] - Jc[c + "_lo"]) / Jc.clim * 100).median()))
        out["jjas"][k] = rb
    out["rule"] = {}
    for v in variants:
        s = out["jjas"][v]
        ok_skill = s["mae_skill_vs_clim"] > 0 and s["mae_skill_vs_clim_ci90"][0] > 0
        ok_cov = 0.65 <= s["coverage_p10_p90_jjas"] <= 0.90
        out["rule"][v] = dict(skill_gt0_ci_excludes0=bool(ok_skill), coverage_within_65_90=bool(ok_cov), label="forecast" if ok_skill and ok_cov else "pattern signal")
    out["per_year_mae_mm"] = {k: {int(y): float(PY.loc[y, k]) for y in PY.index} for k in PY.columns}
    out["per_year_actual_allindia_anom_pct"] = {int(Y): float(((g.act - g.clim) / g.clim * 100).mean()) for Y, g in Jc.groupby("Y")}
    out["per_year_forecast_allindia_anom_pct"] = {v: {int(Y): float(((g[v] - g.clim) / g.clim * 100).mean()) for Y, g in Jc.groupby("Y")} for v in variants}
    yy = sorted(out["per_year_actual_allindia_anom_pct"])
    out["allindia_anom_corr_over_years"] = {v: float(np.corrcoef([out["per_year_forecast_allindia_anom_pct"][v][y] for y in yy],
                                                                  [out["per_year_actual_allindia_anom_pct"][y] for y in yy])[0, 1]) for v in variants}
    M = []
    for (l, Y), b in base.items():
        for v in variants:
            f = fc.get((v, l, Y))
            if not f:
                continue
            for h in range(12):
                M.append((v, l, Y, h + 1, b["actual_m"][h], b["clim_m"][h], b["pers_m"][h], f["p50"][h], f["p10"][h], f["p90"][h],
                          b["q_m"][0][h], b["q_m"][1][h], b["q_m"][2][h]))
    M = pd.DataFrame(M, columns=["v", "lgd", "Y", "h", "act", "clim", "pers", "p50", "p10", "p90", "c10", "c50", "c90"])
    out["monthly"] = {}
    for v in variants:
        g = M[M.v == v]
        res = {}
        for h in [1, 2, 3, 4, 6, 9, 12, "all", "jjas_months"]:
            gg = g if h == "all" else (g[g.h.between(6, 9)] if h == "jjas_months" else g[g.h == h])
            py = pd.DataFrame({"m": (gg.p50 - gg.act).abs().groupby(gg.Y).mean(), "c": (gg.clim - gg.act).abs().groupby(gg.Y).mean(),
                               "p": (gg.pers - gg.act).abs().groupby(gg.Y).mean()})
            sk = boot_years(py, lambda d: 1 - d.m.mean() / d.c.mean())
            res[str(h)] = dict(mae_mm=float(py.m.mean()), mae_clim_mm=float(py.c.mean()), mae_pers_mm=float(py.p.mean()),
                               skill_vs_clim=sk[0], skill_ci90=sk[1:], skill_vs_pers=float(1 - py.m.mean() / py.p.mean()),
                               coverage_p10_p90=float(((gg.act >= gg.p10) & (gg.act <= gg.p90)).mean()),
                               pinball_timesfm=float(np.mean([pinball(gg.act, gg.p10, .1).mean(), pinball(gg.act, gg.p50, .5).mean(), pinball(gg.act, gg.p90, .9).mean()])),
                               pinball_clim=float(np.mean([pinball(gg.act, gg.c10, .1).mean(), pinball(gg.act, gg.c50, .5).mean(), pinball(gg.act, gg.c90, .9).mean()])),
                               bias_mm=float((gg.p50 - gg.act).mean()), n=int(len(gg)))
        out["monthly"][v] = res
    out["n_status_nonempty"] = bad_status
    # self-checks
    sc = {}
    ref07 = {2009: dict(uni_corr=.23, uni_rmse=29.5, cov_corr=.17, cov_rmse=27.6, clim_rmse=29.5),
             2015: dict(uni_corr=-.04, uni_rmse=30.3, cov_corr=.04, cov_rmse=27.1, clim_rmse=26.7),
             2023: dict(uni_corr=.07, uni_rmse=28.3, cov_corr=-.06, cov_rmse=26.9, clim_rmse=23.6),
             2025: dict(uni_corr=.19, uni_rmse=41.0, cov_corr=.26, cov_rmse=39.1, clim_rmse=35.6)}
    sc["vs_07_report"] = {}
    for Y in (2009, 2015, 2023, 2025):
        g = J[J.Y == Y].dropna(subset=[V_UNI, V_PERF]).set_index("lgd")
        nm = fixed.reindex(g.index); ok = nm.notna(); g, nm = g[ok], nm[ok]
        an = (g.act - nm) / nm * 100
        row = {}
        for tag, v in (("uni", V_UNI), ("cov", V_PERF)):
            fa = (g[v] - nm) / nm * 100
            row[tag + "_corr"] = float(np.corrcoef(fa, an)[0, 1]); row[tag + "_rmse"] = float(np.sqrt(((fa - an) ** 2).mean()))
        row["clim_rmse"] = float(np.sqrt((an ** 2).mean())); row["report_07"] = ref07[Y]
        sc["vs_07_report"][Y] = row
    sc["vs_production_backtest_table"] = selfcheck_vs_production()
    l, Y = lg[len(lg) // 2], 2015
    mm = {m: [mon[(l, y)][m - 1] for y in range(2000, Y)] for m in JJAS}
    hand_clim = sum(sum(v) / len(v) for v in mm.values())
    hand_act = sum(mon[(l, Y)][m - 1] for m in JJAS)
    hs = hr[(hr.variant == V_PERS) & (hr.lgd == l) & (hr.origin == Y) & (hr.horizon_month.dt.month.between(6, 9))].forecast.sum()
    r0 = J[(J.lgd == l) & (J.Y == Y)].iloc[0]
    sc["hand_check"] = dict(lgd=int(l), year=Y, hand_clim_mm=hand_clim, code_clim_mm=float(r0.clim), hand_actual_mm=hand_act, code_actual_mm=float(r0.act),
                            hand_fc_persist_mm=float(hs), code_fc_persist_mm=float(r0[V_PERS]),
                            match=bool(abs(hand_clim - r0.clim) < 1e-6 and abs(hand_act - r0.act) < 1e-6 and abs(hs - r0[V_PERS]) < 1e-6))
    out["self_checks"] = sc
    return out


def poshan_analysis():
    hc = pd.read_parquet(HC); hp = hc[hc.series == "poshan_underweight_pct"].copy()
    if hp.empty:
        return dict(status="no forecasts")
    e = pd.read_parquet(ART / "extra_district.parquet")
    obs = {}
    for lgd, j in zip(e.lgd, e.poshan_series_json):
        if isinstance(j, str):
            s = pd.Series(json.loads(j)); s.index = pd.to_datetime(s.index + "-01"); obs[int(lgd)] = s.sort_index().astype(float)
    rows = []
    for (l, o), g in hp.groupby(["lgd", "origin"]):
        s = obs[int(l)]; cut = pd.Timestamp(year=int(o) // 100, month=int(o) % 100, day=1)
        w = s[s.index <= cut]; ctx = w.reindex(pd.date_range(w.index.min(), cut, freq="MS")).interpolate(limit_area="inside")
        last = float(ctx.iloc[-1]); k = min(12, len(ctx) - 1); drift = (ctx.iloc[-1] - ctx.iloc[-1 - k]) / k if k > 0 else 0.0
        for _, r in g.iterrows():
            h = (r.horizon_month.year - cut.year) * 12 + r.horizon_month.month - cut.month
            if r.horizon_month in s.index and 1 <= h <= PO_H:                     # truth = OBSERVED values only
                rows.append((int(l), int(o), h, float(s[r.horizon_month]), r.forecast, r.p10, r.p90, last, last + drift * h))
    P = pd.DataFrame(rows, columns=["lgd", "origin", "h", "act", "fc", "p10", "p90", "pers", "drift"])
    out = dict(n_rows=int(len(P)), n_districts=int(P.lgd.nunique()), origins=sorted(int(x) for x in P.origin.unique()), horizon=PO_H,
               n_status_nonempty=int(hp.status.fillna("").str.len().gt(0).sum()))
    py = pd.DataFrame({"m": (P.fc - P.act).abs().groupby(P.origin).mean(), "p": (P.pers - P.act).abs().groupby(P.origin).mean(),
                       "d": (P.drift - P.act).abs().groupby(P.origin).mean()})
    out["mae_pp"] = dict(timesfm=float(py.m.mean()), persistence=float(py.p.mean()), drift=float(py.d.mean()))
    out["skill_vs_persistence_origin_boot"] = boot_years(py, lambda d: 1 - d.m.mean() / d.p.mean())
    out["skill_vs_drift_origin_boot"] = boot_years(py, lambda d: 1 - d.m.mean() / d.d.mean())
    rng = np.random.default_rng(11); dl = P.lgd.unique()
    am = P.assign(e=(P.fc - P.act).abs(), ep=(P.pers - P.act).abs()).groupby("lgd")[["e", "ep"]].mean()
    bs = []
    for _ in range(1000):
        s = am.loc[rng.choice(dl, len(dl))]; bs.append(1 - s.e.mean() / s.ep.mean())
    out["skill_vs_persistence_district_boot_ci90"] = [float(np.percentile(bs, 5)), float(np.percentile(bs, 95))]
    out["bias_pp"] = dict(timesfm=float((P.fc - P.act).mean()), persistence=float((P.pers - P.act).mean()))
    out["coverage_p10_p90"] = float(((P.act >= P.p10) & (P.act <= P.p90)).mean())
    out["by_horizon"] = {int(h): dict(mae_timesfm=float((g.fc - g.act).abs().mean()), mae_pers=float((g.pers - g.act).abs().mean()),
                                      skill_vs_pers=float(1 - (g.fc - g.act).abs().mean() / (g.pers - g.act).abs().mean()), n=int(len(g)))
                         for h, g in P.groupby("h")}
    out["pinball_timesfm"] = float(np.mean([pinball(P.act, P.p10, .1).mean(), pinball(P.act, P.fc, .5).mean(), pinball(P.act, P.p90, .9).mean()]))
    out["note"] = "6 overlapping origins (Mar-Aug 2025 cutoffs); series are ~24 integer-rounded monthly points; the origin-block CI is wide and the origins are not independent"
    return out


REFS = [
    dict(claim="TimesFM paper abstract: zero-shot performance of the pretrained patched-decoder model comes close to supervised per-dataset models; works across history lengths, horizons and granularities.",
         url="https://arxiv.org/abs/2310.10688", status="verified (abstract page opened; result tables not opened, no numbers quoted)"),
    dict(claim="TimesFM 2.5 model card (Hugging Face) lists GiftEvalPretrain as a pre-training source and reports no evaluation numbers.",
         url="https://huggingface.co/google/timesfm-2.5-200m-pytorch", status="verified (page opened)"),
    dict(claim="Google Research blog on TimesFM 3: states rank 1 among pre-trained foundation models on GIFT-Eval, FEV-Bench and Time (point and probabilistic), best average rank in multivariate mode; charts only, no numbers in the text, covariate gains not quantified; not a rainfall or monsoon test.",
         url="https://research.google/blog/timesfm-3-a-zero-shot-foundation-model-for-multivariate-forecasting/", status="verified as a vendor claim (page opened); numbers not confirmed"),
    dict(claim="BigQuery docs: TimesFM 3.0 in AI.FORECAST supports past and future covariates and multivariate targets; 2.0/2.5 do not.",
         url="https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-forecast", status="partly verified (seen through search-result summary of the docs pages; reference page not read line by line)"),
    dict(claim="GIFT-Eval leaderboard entry for TimesFM 2.5 (MASE/CRPS/rank).",
         url="https://huggingface.co/spaces/Salesforce/GIFT-Eval", status="UNVERIFIED: page opened but the leaderboard table did not render; no number quoted"),
]


def ci(a, d=3):
    return f"[{a[0]:.{d}f}, {a[1]:.{d}f}]"


def write_outputs(R, P):
    jobs = jobs_load()
    import importlib.metadata as im
    versions = {k: im.version(k) for k in ("numpy", "pandas", "scipy", "pyarrow", "google-cloud-bigquery")}
    versions.update(python=sys.version.split()[0], bigquery_models="TimesFM 2.5 (AI.FORECAST default), TimesFM 3.0 (Preview, multivariate)", location=LOCATION)
    aij = [j for j in jobs if j.get("ai_forecast")]
    jobstats = dict(ai_forecast_jobs=len(aij), other_jobs=len(jobs) - len(aij), max_allowed=MAX_JOBS,
                    ai_bytes_processed=sum(j.get("bytes_processed") or 0 for j in aij), ai_bytes_billed=sum(j.get("bytes_billed") or 0 for j in aij),
                    ai_slot_ms=sum(j.get("slot_ms") or 0 for j in aij), errors=[j for j in jobs if j.get("error")], jobs=jobs)
    needs = ["Billing: the project is a BigQuery sandbox; all annadrishti tables (including bench_*) auto-expire 2026-12-16 unless billing is enabled. The hindcast is cached in artifacts/timesfm_hindcast.parquet so the analysis re-runs without BigQuery.",
             "TimesFM 3.0 multivariate is Preview and token billing starts 2026-12-01: confirm cost and terms before wider use of the covariate variant.",
             "An archived real ENSO forecast (IRI/CPC plume as issued each December) is not stored, so the covariate was tested with perfect-ONI and persistence-ONI only; an operational forecast would sit between them.",
             "Pre-2000 monthly district rainfall would give longer context for the early origins."]
    js = dict(meta=dict(script="pipeline/16_bench_timesfm.py", protocol="docs/EVAL_PLAN.md section 11a", generated=pd.Timestamp.utcnow().isoformat(), versions=versions,
                        rule="forecast only if JJAS MAE skill vs B-clim > 0 with 90% block-bootstrap CI (years, 1000, seed 11) excluding 0 AND p10-p90 JJAS coverage in 65-90%; else pattern signal",
                        leakage="B-clim/B-pers use years < Y; v7 moving normal uses the 15 years before Y (its +-40% clip references the 2000-2024 mean: mild look-ahead in the clip only); persistence ONI = last ONI knowable on 1 Dec Y-1 (OND, centre Nov) carried forward; perfect-ONI variant uses ONI dated after the cutoff by construction",
                        interval="JJAS p10/p90 from monthly 80% bounds assuming independent monthly errors (as 07_bigquery.py); co-monotonic sum reported separately",
                        years=YEARS, batched="all origins of a variant run in one AI.FORECAST job with id=<lgd>_<year>; all 20 years run for all three variants (no subsampling)"),
              job_stats=jobstats, n_per_metric=dict(jjas_common_district_years=R["n_common_district_years"], districts=R["n_districts"], years=len(YEARS), poshan_rows=P.get("n_rows")),
              jjas=R["jjas"], rule_verdicts=R["rule"], monthly=R["monthly"], per_year_mae_mm=R["per_year_mae_mm"],
              per_year_actual_allindia_anom_pct=R["per_year_actual_allindia_anom_pct"], per_year_forecast_allindia_anom_pct=R["per_year_forecast_allindia_anom_pct"],
              allindia_anom_corr_over_years=R["allindia_anom_corr_over_years"], poshan=P, self_checks=R["self_checks"],
              published_references=REFS, needs_from_saket=needs, n_status_nonempty_rain=R["n_status_nonempty"])
    (ART / "benchmarks").mkdir(exist_ok=True)
    json.dump(js, open(ART / "benchmarks" / "timesfm.json", "w"), indent=1, default=float)
    return js


def write_report(js):
    J, mo, rl = js["jjas"], js["monthly"], js["rule_verdicts"]
    V = [V_UNI, V_PERS, V_PERF]
    nm = {V_UNI: "TimesFM 2.5 univariate", V_PERS: "TimesFM 3.0 + persisted ONI (headline)", V_PERF: "TimesFM 3.0 + observed ONI (upper bound, uses future ONI)"}
    L = ["# 16 - TimesFM rainfall and Poshan hindcast (pre-registered, EVAL_PLAN 11a)", "", "## Plain-language summary", ""]
    for v in V:
        s = J[v]
        L.append(f"- **{nm[v]}**: JJAS MAE {s['mae_mm']:.0f} mm vs {J['B-clim']['mae_mm']:.0f} mm for climatology (skill {s['mae_skill_vs_clim']:+.3f}, 90% CI {ci(s['mae_skill_vs_clim_ci90'])}); "
                 f"the p10-p90 interval covered {s['coverage_p10_p90_jjas']:.0%} of outcomes (nominal 80%). Pre-registered label: **{rl[v]['label']}**.")
    L += ["", f"Test: every JJAS year 2006-2025 (cutoff December of the previous year, 12-month horizon), {js['n_per_metric']['jjas_common_district_years']:,} district-years common to every method. "
          "Skill = MAE relative to a climatology built only from earlier years. 'Pattern signal' means the product must not call it a forecast.", "",
          "## JJAS total, district level", "", "| method | MAE mm | MAE skill vs B-clim (90% CI) | skill vs v7 normal (90% CI) | RMSE mm | mean-of-years Spearman | median district anomaly corr | bias mm | p10-p90 coverage (indep. months) | coverage co-monotonic |", "|---|---|---|---|---|---|---|---|---|---|"]
    for k, s in J.items():
        cv = f"{s['coverage_p10_p90_jjas']:.1%}" if "coverage_p10_p90_jjas" in s else "-"
        cm = f"{s['coverage_comonotonic_sum']:.1%}" if "coverage_comonotonic_sum" in s else "-"
        L.append(f"| {k} | {s['mae_mm']:.1f} | {s['mae_skill_vs_clim']:+.3f} {ci(s['mae_skill_vs_clim_ci90'])} | {s['mae_skill_vs_v7']:+.3f} {ci(s['mae_skill_vs_v7_ci90'])} | {s['rmse_mm']:.1f} | {'-' if s['mean_year_spearman'] != s['mean_year_spearman'] else format(s['mean_year_spearman'], '+.3f')} | {'-' if s['median_district_anom_corr'] != s['median_district_anom_corr'] else format(s['median_district_anom_corr'], '+.3f')} | {s['bias_mm']:+.1f} | {cv} | {cm} |")
    L += ["", "Rule verdicts:", "", "| variant | skill > 0 and CI excludes 0 | coverage within 65-90% | label |", "|---|---|---|---|"]
    for v in V:
        L.append(f"| {v} | {rl[v]['skill_gt0_ci_excludes0']} | {rl[v]['coverage_within_65_90']} | **{rl[v]['label']}** |")
    L += ["", "All-India mean JJAS anomaly vs B-clim per year, actual and forecast:", "", "| year | actual % | uni % | persist-ONI % | observed-ONI % |", "|---|---|---|---|---|"]
    for y, a in js["per_year_actual_allindia_anom_pct"].items():
        L.append(f"| {y} | {a:+.1f} | " + " | ".join(f"{js['per_year_forecast_allindia_anom_pct'][v][y]:+.1f}" for v in V) + " |")
    L += ["", "Correlation over years of the all-India mean anomaly: " + ", ".join(f"{v} {c:+.2f}" for v, c in js["allindia_anom_corr_over_years"].items()), "",
          "## Monthly values by horizon (mm; skill vs B-clim, 90% CI over years)", "", "| variant | horizon | MAE | MAE B-clim | skill vs clim (CI) | skill vs pers | coverage p10-p90 | pinball TimesFM | pinball clim | bias |", "|---|---|---|---|---|---|---|---|---|---|"]
    for v in V:
        for h, s in mo[v].items():
            L.append(f"| {v} | {h} | {s['mae_mm']:.1f} | {s['mae_clim_mm']:.1f} | {s['skill_vs_clim']:+.3f} {ci(s['skill_ci90'])} | {s['skill_vs_pers']:+.3f} | {s['coverage_p10_p90']:.1%} | {s['pinball_timesfm']:.1f} | {s['pinball_clim']:.1f} | {s['bias_mm']:+.1f} |")
    P = js["poshan"]
    L += ["", "## Poshan underweight % (6-month horizon, rolling origin)", ""]
    if "mae_pp" in P:
        L += [f"{len(P['origins'])} origins (cutoffs {P['origins'][0]}-{P['origins'][-1]}), {P['n_districts']} districts, {P['n_rows']:,} district-horizon rows; truth = observed (non-interpolated) values only.", "",
              f"- MAE (pp): TimesFM {P['mae_pp']['timesfm']:.3f}, persistence {P['mae_pp']['persistence']:.3f}, drift {P['mae_pp']['drift']:.3f}",
              f"- skill vs persistence {P['skill_vs_persistence_origin_boot'][0]:+.3f} (origin-block 90% CI {ci(P['skill_vs_persistence_origin_boot'][1:])}; district-bootstrap CI {ci(P['skill_vs_persistence_district_boot_ci90'])}); skill vs drift {P['skill_vs_drift_origin_boot'][0]:+.3f} {ci(P['skill_vs_drift_origin_boot'][1:])}",
              f"- bias (pp): TimesFM {P['bias_pp']['timesfm']:+.3f}, persistence {P['bias_pp']['persistence']:+.3f}; p10-p90 coverage {P['coverage_p10_p90']:.1%}; pinball {P['pinball_timesfm']:.3f}", "",
              "| horizon | MAE TimesFM | MAE persistence | skill | n |", "|---|---|---|---|---|"]
        for h, s in P["by_horizon"].items():
            L.append(f"| {h} | {s['mae_timesfm']:.3f} | {s['mae_pers']:.3f} | {s['skill_vs_pers']:+.3f} | {s['n']} |")
        L += ["", P["note"] + ". No pre-registered label rule exists for Poshan; descriptive only."]
    else:
        L.append(str(P))
    sc = js["self_checks"]; hcx = sc["hand_check"]
    L += ["", "## Self-checks", "", "1. Four 07-report years with the fixed 2000-24 normal (07 definition); ours / 07 report:", "",
          "| year | uni corr | uni RMSE | cov corr (observed ONI) | cov RMSE | climatology RMSE |", "|---|---|---|---|---|---|"]
    for y, r in sc["vs_07_report"].items():
        o = r["report_07"]
        L.append(f"| {y} | {r['uni_corr']:+.2f} / {o['uni_corr']:+.2f} | {r['uni_rmse']:.1f} / {o['uni_rmse']:.1f} | {r['cov_corr']:+.2f} / {o['cov_corr']:+.2f} | {r['cov_rmse']:.1f} / {o['cov_rmse']:.1f} | {r['clim_rmse']:.1f} / {o['clim_rmse']:.1f} |")
    L += ["", "Batched forecasts vs the production `backtest_rain_timesfm` rows (read-only): "
          + "; ".join(f"{k}: n={v['n']:,}, median |diff| {v['median_abs_diff_mm']:.3f} mm, max {v['max_abs_diff_mm']:.2f} mm, corr {v['corr']:.5f}" for k, v in sc["vs_production_backtest_table"].items()), "",
          f"2. Hand recomputation with plain loops (district {hcx['lgd']}, JJAS {hcx['year']}): climatology {hcx['hand_clim_mm']:.2f} mm (code {hcx['code_clim_mm']:.2f}), actual {hcx['hand_actual_mm']:.2f} (code {hcx['code_actual_mm']:.2f}), persist-ONI forecast {hcx['hand_fc_persist_mm']:.2f} (code {hcx['code_fc_persist_mm']:.2f}); match = {hcx['match']}.", ""]
    jb = js["job_stats"]
    L += ["## Cost and jobs", "", f"{jb['ai_forecast_jobs']} AI.FORECAST jobs (limit {jb['max_allowed']}) plus {jb['other_jobs']} input-table jobs; AI.FORECAST bytes processed {jb['ai_bytes_processed']:,}, billed {jb['ai_bytes_billed']:,}, slot-ms {jb['ai_slot_ms']:,}; errors: {len(jb['errors'])}.", "",
          "| job | bytes processed | bytes billed | slot ms | secs |", "|---|---|---|---|---|"]
    for j in jb["jobs"]:
        L.append(f"| {j['name']} | {j.get('bytes_processed') or 0:,} | {j.get('bytes_billed') or 0:,} | {j.get('slot_ms') or 0:,} | {j.get('secs', '')} |")
    L += ["", "## Published references", "", "| claim | source | status |", "|---|---|---|"] + [f"| {r['claim']} | {r['url']} | {r['status']} |" for r in js["published_references"]]
    L += ["", "## Limitations", "",
          "- 20 test years, one monsoon drives all districts, so the effective sample is nearer 20 than the district-year count; the bootstrap blocks by year for this reason.",
          "- JJAS interval is built from monthly 80% bounds assuming independent months (production convention); the co-monotonic column is the opposite extreme.",
          "- TimesFM output is the 50% quantile; right-skewed monthly rain makes the sum of medians low against means (see bias).",
          "- ONI scenarios: persistence = last knowable ONI; observed = perfect foresight. No archived real ENSO forecast was available.",
          "- All origins of a variant are one AI.FORECAST job with a composite series id; compared with production backtest rows above.",
          "- TimesFM 3.0 covariate path is Preview.", "", "## Needs from Saket", ""] + [f"- {n}" for n in js["needs_from_saket"]]
    (ART / "reports").mkdir(exist_ok=True)
    (ART / "reports" / "16_bench_timesfm.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    if "--analysis-only" not in sys.argv and (REFRESH or not HC.exists()):
        stage1()
    if "--pull-only" in sys.argv:
        sys.exit(0)
    Rr = analysis(); Pp = poshan_analysis()
    write_report(write_outputs(Rr, Pp))
    log("done")
