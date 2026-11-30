"""rain_v7.py - v7 "regime shift" rainfall layer for AnnaDrishti (SCHEMA Addendum L, docs/RISK_MODEL.md section 11).

Library + script.  `python3 pipeline/rain_v7.py` builds artifacts/_rain_v7.pkl (+ reports/02b_rain_v7.md); 04b / 04_risk / 06_export call `load()`.
Run it again whenever artifacts/timeseries_climate or _district_month_rain.parquet change (it is the first step of the v7 chain, ~1 min).

1. Extended panel  : district JJAS and OND totals 1990..latest.  1990-1999 = ICRISAT (IMD-based district rainfall); 2000..latest = IMD 0.25 deg grid aggregated to
   districts (timeseries_climate/*.json, _district_month_rain.parquet).  Homogenised: per district ratio = median(IMD / ICRISAT) over the 2000-2020 overlap, the 1990s
   values are multiplied by it.  A district is extended only if its overlap has >= 8 paired years, correlation >= 0.5 and ratio in [0.5, 2] (else 2000+ only).
   JJAS of the latest year counts as a full season (the 2026 monsoon); OND is used only up to the last COMPLETE year (partial OND 2026 is ignored).
2. Moving baseline : normal(Y) = value at Y of the Theil-Sen line fitted on the 15 years BEFORE Y (>= 10 finite), only if its Mann-Kendall p < 0.1;
   otherwise the mean of all earlier years of the panel (leak-free "fixed mean").  For the forward-looking target (JJAS 2027, OND 2026) the fallback is the old
   fixed 2000-2024 mean (what Addendum L calls normal_fixed_mm).  Result clipped to +-40 % of the fixed mean (a line must not extrapolate to ~0 mm).
   anomaly(Y) = 100 (x_Y - normal(Y)) / normal(Y).  Only past years are used, so these anomalies are valid as hindcast / LOYO features.
   Rows without 10 past years (districts with no ICRISAT extension, 2002-2009): the old fixed-mean anomaly (flag FB).  Years < 2000: anomaly vs the 1990-99 mean
   (used only to describe the 1990s El Nino / La Nina events).
3. Pooled ENSO response (empirical Bayes), see `pooled_response`.
"""
from __future__ import annotations
import json, math, pickle, sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import districts, ART, RAW, enso_phase_by_monsoon_year

PKL = ART / "_rain_v7.pkl"
TS = ART / "timeseries_climate"
ICRISAT = RAW / "11_icrisat_district_level_db" / "unapportioned__biophysical__monthly-rainfall.csv"
Y0, ICR_END, OV0, OV1 = 1990, 1999, 2000, 2020
WIN, MIN_PAST, P_SIG = 15, 10, 0.10
EL_YEARS = [1991, 1994, 1997, 2002, 2004, 2006, 2009, 2015, 2018, 2023, 2026]   # 2026 = El Nino rainfall year (JJAS complete); never a yield target, only enters responses with cutoff > 2026
STRONG = [2002, 2009, 2015]
HALF_LIFE = 15.0
OND_STATES = {"Tamil Nadu", "Puducherry"}
OND_EXTRA_LGD = {515, 503, 517}


def mk_p(y: np.ndarray) -> float:
    """Mann-Kendall two-sided p (no tie correction; rainfall totals are continuous)."""
    n = len(y)
    if n < 8:
        return math.nan
    s = sum(np.sign(y[i + 1:] - y[i]).sum() for i in range(n - 1))
    var = n * (n - 1) * (2 * n + 5) / 18
    z = (s - np.sign(s)) / math.sqrt(var) if s != 0 else 0.0
    return float(2 * (1 - stats.norm.cdf(abs(z))))


def sen(y: np.ndarray, x: np.ndarray):
    sl, ic, _, _ = stats.theilslopes(y, x)
    return float(sl), float(ic)


# ── 1. extended panel ──────────────────────────────────────────────────────────
def build_panel():
    m = districts()
    lg = m.lgd.values
    li = {int(l): i for i, l in enumerate(lg)}
    # IMD JJAS (all years present in the district time series files; the latest JJAS counts as a full season)
    jj = {}
    for f in TS.glob("*.json"):
        d = json.load(open(f)); l = int(f.stem)
        if l not in li:
            continue
        for y, v in (d.get("rain_jjas_mm") or {}).items():
            if v is not None:
                jj[(l, int(y))] = float(v)
    ys_jj = sorted({y for (_, y) in jj})
    ymax_jj = max(y for y in ys_jj if sum(1 for (l, yy) in jj if yy == y) >= 300)
    # IMD OND (Oct-Dec) from the monthly district table; only years with all three months (complete)
    mo = pd.read_parquet(ART / "_district_month_rain.parquet"); mo["month"] = pd.to_datetime(mo.month)
    q = mo[mo.month.dt.month >= 10].groupby(["lgd", mo.month.dt.year]).rain_mm.agg(["sum", "count"])
    q = q[q["count"] == 3]["sum"].unstack()
    ymax_ond = int(q.columns.max())
    years = list(range(Y0, ymax_jj + 1)); yi = {y: k for k, y in enumerate(years)}
    X = {"jjas": np.full((len(lg), len(years)), np.nan), "ond": np.full((len(lg), len(years)), np.nan)}
    for (l, y), v in jj.items():
        if y <= ymax_jj:
            X["jjas"][li[l], yi[y]] = v
    for l, row in q.iterrows():
        if int(l) in li:
            for y, v in row.items():
                if np.isfinite(v) and int(y) in yi and int(y) <= ymax_ond:
                    X["ond"][li[int(l)], yi[int(y)]] = float(v)
    imd = {k: v.copy() for k, v in X.items()}
    # ICRISAT 1990-1999 (unapportioned district file, keyed by census-2011 district code)
    ic = pd.read_csv(ICRISAT).replace(-1, np.nan)
    mc = [c for c in ic.columns if "RAINFALL" in c]
    jc = [c for c in mc if any(k in c for k in ("JUNE", "JULY", "AUGUST", "SEPTEMBER"))]
    oc = [c for c in mc if any(k in c for k in ("OCTOBER", "NOVEMBER", "DECEMBER"))]
    ic["jjas"] = ic[jc].sum(axis=1, min_count=4); ic["ond"] = ic[oc].sum(axis=1, min_count=3)
    ic = ic[ic["Indian census District Code 2011"].notna()].copy()
    ic["c11"] = ic["Indian census District Code 2011"].astype(int).astype(str).str.zfill(3)
    cen = m.census11.astype(str).str.zfill(3).values
    diag = {}
    raw90 = np.full(len(lg), np.nan)          # raw (unscaled) ICRISAT 1990-99 JJAS mean: the INDEPENDENT dry/wet ranking used by the "dry got wetter" test
    for s in ("jjas", "ond"):
        pv = ic.pivot_table(index="c11", columns="Year", values=s, aggfunc="mean")
        if s == "jjas":
            for i in range(len(lg)):
                if cen[i] in pv.index:
                    v = pv.loc[cen[i], [y for y in range(Y0, ICR_END + 1) if y in pv.columns]].astype(float)
                    raw90[i] = v.mean() if v.notna().any() else np.nan
        ratio = np.full(len(lg), np.nan); rr = np.full(len(lg), np.nan); ext = np.zeros(len(lg), bool); nov = np.zeros(len(lg), int)
        pooled_x, pooled_y = [], []
        for i in range(len(lg)):
            if cen[i] not in pv.index:
                continue
            r = pv.loc[cen[i]]
            ov = [y for y in range(OV0, OV1 + 1) if y in r.index and np.isfinite(r[y]) and r[y] > (10 if s == "ond" else 50) and np.isfinite(imd[s][i, yi[y]])]
            nov[i] = len(ov)
            if len(ov) < 8:
                continue
            a = np.array([imd[s][i, yi[y]] for y in ov]); b = np.array([r[y] for y in ov])
            rho = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else np.nan
            rt = float(np.median(a / b)); rr[i] = rho; ratio[i] = rt
            if np.isfinite(rho) and rho >= 0.5 and 0.5 <= rt <= 2.0:
                ext[i] = True
                for y in range(Y0, ICR_END + 1):
                    if y in r.index and np.isfinite(r[y]):
                        X[s][i, yi[y]] = r[y] * rt
                pooled_x += list((a - a.mean()) / a.std()); pooled_y += list((b - b.mean()) / b.std())
        diag[s] = dict(matched=int(np.isfinite(ratio).sum()), extended=int(ext.sum()), ratio_median=float(np.nanmedian(ratio)),
                       ratio_p10_p90=[float(np.nanpercentile(ratio, 10)), float(np.nanpercentile(ratio, 90))],
                       overlap_r_median=float(np.nanmedian(rr)), overlap_r_p10=float(np.nanpercentile(rr, 10)),
                       overlap_r_share_ge_08=float(np.nanmean(rr >= 0.8)), overlap_r_pooled_standardised=float(np.corrcoef(pooled_x, pooled_y)[0, 1]),
                       rejected_low_corr_or_ratio=int(np.isfinite(rr).sum() - ext.sum()))
    diag["_raw90"] = raw90
    return m, years, X, imd, diag, ymax_jj, ymax_ond


# ── 2. moving baseline ─────────────────────────────────────────────────────────
def moving_baseline(x: np.ndarray, years: list, fixed: np.ndarray, tcol: int | None = None):
    """x: D x Y totals.  Returns normal, slope_pct_decade, p, sig (D x (Y+1)); column k = year years[0]+k, last column = year after the last (the forward target)."""
    D, Yn = x.shape
    ny = Yn + 1
    normal = np.full((D, ny), np.nan); slope = np.full((D, ny), np.nan); pv = np.full((D, ny), np.nan); sig = np.zeros((D, ny), bool); npast = np.zeros((D, ny), int)
    yrs = np.array(years + [years[-1] + 1], float)
    for i in range(D):
        row = x[i]
        for k in range(ny):
            past = np.arange(max(0, k - WIN), k)
            ok = np.array([j for j in past if j < Yn and np.isfinite(row[j])], int)
            npast[i, k] = len(ok)
            if len(ok) < MIN_PAST:
                continue
            allpast = row[:k][np.isfinite(row[:k])]
            wmean = float(row[ok].mean())
            p = mk_p(row[ok]); sl, ic_ = sen(row[ok], yrs[ok])
            pv[i, k] = p; slope[i, k] = 100 * 10 * sl / wmean if wmean > 0 else np.nan
            if np.isfinite(p) and p < P_SIG:
                sig[i, k] = True; v = ic_ + sl * yrs[k]
            else:
                v = float(allpast.mean())
                if k == tcol and np.isfinite(fixed[i]):
                    v = float(fixed[i])          # forward target: the old fixed 2000-2024 mean (Addendum L normal_fixed_mm)
            ref = fixed[i] if np.isfinite(fixed[i]) else wmean
            normal[i, k] = float(np.clip(v, 0.6 * ref, 1.4 * ref))
    return normal, slope, pv, sig, npast


# ── 3. pooled response ─────────────────────────────────────────────────────────
def label_from_share(sh):
    return np.where(~np.isfinite(sh), "", np.where(sh >= 0.75, "consistent", np.where(sh >= 0.5, "mixed", "inconsistent")))


def pooled_response(AN: np.ndarray, years: list, events: list, cutoff: int, region: np.ndarray, adj: list, lg: np.ndarray | None = None, half_life: float = HALF_LIFE):
    """Empirical-Bayes shrinkage of each district's ENSO-phase rainfall response (mean anomaly % of the listed event years < cutoff) toward its region mean.
    district_mean m (recency weights w = 0.5 ** ((cutoff - year) / half_life));  sigma2 = weighted within-district variance of the event anomalies (effective n = (sum w)^2 / sum w^2,
    districts with < 3 events take the region median sigma2);  tau2 = between-district variance of m inside the region minus the mean sampling variance sigma2 / n_eff (floored at 1 pp^2);
    w = n_eff tau2 / (n_eff tau2 + sigma2);  pooled = w m + (1 - w) region_mean.  (Implementation detail: m, sigma2, tau2 are computed on the district's departure from the region mean of the
    SAME event year, see the comment below; the formula is otherwise exactly this.)  Region = state; states with < 5 districts with data use the mean of the touching districts (adjacency)
    and the median tau2 of the other regions.  consistency = share of the events whose anomaly has the SAME SIGN as the district mean: >= 0.75 consistent, 0.5-0.75 mixed, < 0.5 inconsistent
    (needs >= 3 events).  Returns dict of arrays (length D)."""
    ev = [y for y in events if y < cutoff and y in years]
    D = AN.shape[0]
    cols = [years.index(y) for y in ev]
    A = AN[:, cols] if cols else np.full((D, 0), np.nan)
    ys = np.array(ev, float)
    w = 0.5 ** ((cutoff - ys) / half_life) if len(ev) else np.zeros(0)
    fin = np.isfinite(A)
    W = np.where(fin, w[None, :], 0.0)
    sw = W.sum(1); n = fin.sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        m = np.where(sw > 0, (W * np.nan_to_num(A)).sum(1) / sw, np.nan)
        neff = np.where(sw > 0, sw ** 2 / (W ** 2).sum(1), np.nan)
        var = (W * (np.nan_to_num(A) - np.nan_to_num(m)[:, None]) ** 2).sum(1) / sw * neff / (neff - 1)
        raw = np.where(n > 0, np.nansum(np.where(fin, A, 0.0), 1) / np.maximum(n, 1), np.nan)
    var = np.where(n >= 3, var, np.nan)
    sgn = np.sign(np.where(fin, A, np.nan)); same = np.where(fin, (sgn == np.sign(m)[:, None]), False).sum(1)
    share = np.where(n >= 3, same / np.maximum(n, 1), np.nan)
    # Shrinkage is done on the district's DEPARTURE FROM ITS REGION IN THE SAME EVENT YEAR.  Reason: all districts of a region share the year's weather, so the plain
    # between-district variance of the means (tau2) is dwarfed by sigma2 / n and the method of moments collapses to w ~ 0 (pooled = region mean for 83 % of districts in a first
    # trial).  Working on departures cancels the common-year noise: sigma2 = within-district variance of the departures over the event years, tau2 = between-district variance of the mean
    # departures inside the region minus mean(sigma2 / n_eff) (floor 1 pp^2), w = n_eff tau2 / (n_eff tau2 + sigma2), pooled = region_mean + w x (district_mean - region_mean).
    pooled = np.full(D, np.nan); wgt = np.full(D, np.nan); rmean = np.full(D, np.nan)
    E = A.shape[1]
    REF = np.full((D, E), np.nan)
    small = np.zeros(D, bool)
    for r in np.unique(region):
        idx = np.where(region == r)[0]; ok = idx[np.isfinite(m[idx])]
        if len(ok) >= 5:
            with np.errstate(all="ignore"):
                REF[idx] = np.nanmean(A[ok], 0)
        else:
            small[idx] = True
    for i in np.where(small)[0]:
        nb = [j for j in adj[i] if np.isfinite(m[j])]
        if nb:
            with np.errstate(all="ignore"):
                REF[i] = np.nanmean(A[nb], 0)
    Dp = np.where(fin & np.isfinite(REF), A - REF, np.nan)
    finD = np.isfinite(Dp); WD = np.where(finD, w[None, :], 0.0); swd = WD.sum(1); nD = finD.sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        dm = np.where(swd > 0, (WD * np.nan_to_num(Dp)).sum(1) / swd, np.nan)
        neD = np.where(swd > 0, swd ** 2 / (WD ** 2).sum(1), np.nan)
        vD = (WD * (np.nan_to_num(Dp) - np.nan_to_num(dm)[:, None]) ** 2).sum(1) / swd * neD / (neD - 1)
        rm_i = np.where(swd > 0, (WD * np.nan_to_num(REF)).sum(1) / swd, np.nan)
    vD = np.where(nD >= 3, vD, np.nan)
    tau_by = {}
    for r in np.unique(region):
        idx = np.where(region == r)[0]; ok = idx[np.isfinite(dm[idx]) & ~small[idx]]
        if len(ok) >= 5:
            samp = np.nanmean(vD[ok] / neD[ok]) if np.isfinite(vD[ok]).any() else 0.0
            tau_by[r] = max(float(np.var(dm[ok], ddof=1) - samp), 1.0)
    tau_glob = float(np.median(list(tau_by.values()))) if tau_by else 25.0
    s2glob = float(np.nanmedian(vD)) if np.isfinite(vD).any() else 100.0
    for i in range(D):
        if not np.isfinite(dm[i]):
            continue
        t2 = tau_glob if small[i] else tau_by.get(region[i], tau_glob)
        s2 = vD[i] if np.isfinite(vD[i]) else s2glob
        wi = neD[i] * t2 / (neD[i] * t2 + max(float(s2), 1.0))
        pooled[i] = rm_i[i] + wi * dm[i]; wgt[i] = wi; rmean[i] = rm_i[i]
    return dict(pooled=pooled, district_mean=m, raw=raw, n=n, n_eff=neff, w=wgt, region_mean=rmean, share=share, label=label_from_share(share), cons_ord=np.where(np.isfinite(share), np.where(share >= 0.75, 2.0, np.where(share >= 0.5, 1.0, 0.0)), np.nan), events=ev)


# ── driver ─────────────────────────────────────────────────────────────────────
def compute():
    m, years, X, imd, diag, ymax_jj, ymax_ond = build_panel()
    raw90 = diag.pop("_raw90")
    lg = m.lgd.values; D = len(lg)
    li = {int(l): i for i, l in enumerate(lg)}
    yi = {y: k for k, y in enumerate(years)}
    fixed = {s: np.nanmean(X[s][:, [yi[y] for y in range(2000, 2025)]], 1) for s in X}      # 2000-2024 mean (the old baseline); includes only IMD years
    out = dict(years=years, lgd=lg, X=X, diag=diag, ymax_jjas=ymax_jj, ymax_ond=ymax_ond, fixed=fixed, raw90=raw90)
    for s in ("jjas", "ond"):
        x = X[s].copy()
        ylast = ymax_jj if s == "jjas" else ymax_ond
        for y in years:
            if y > ylast:
                x[:, yi[y]] = np.nan
        tcol = years.index(ylast) + 1          # forward target column: JJAS -> latest + 1 (2027), OND -> last complete OND + 1 (2026)
        normal, slope, pv, sig, npast = moving_baseline(x, years, fixed[s], tcol)
        ny = len(years)
        AN = np.full((D, ny + 1), np.nan)               # anomalies, columns = years + one forward column (always NaN)
        FB = np.zeros((D, ny + 1), bool)
        early = np.nanmean(x[:, [yi[y] for y in range(Y0, ICR_END + 1)]], 1)
        nearly = np.isfinite(x[:, [yi[y] for y in range(Y0, ICR_END + 1)]]).sum(1)
        for k, y in enumerate(years):
            for i in range(D):
                if not np.isfinite(x[i, k]):
                    continue
                if y < 2000:
                    if nearly[i] >= 8 and early[i] > 0:
                        AN[i, k] = 100 * (x[i, k] - early[i]) / early[i]
                elif npast[i, k] >= MIN_PAST and np.isfinite(normal[i, k]):
                    AN[i, k] = 100 * (x[i, k] - normal[i, k]) / normal[i, k]
                elif np.isfinite(fixed[s][i]) and fixed[s][i] > 0:
                    AN[i, k] = 100 * (x[i, k] - fixed[s][i]) / fixed[s][i]; FB[i, k] = True
        if s == "ond":
            AN = np.clip(AN, -100, 100)
        out[s] = dict(tcol=tcol, x=x, normal=normal, slope=slope, p=pv, sig=sig, npast=npast, AN=AN[:, :ny], FB=FB[:, :ny], ylast=ylast)
    # IMD-only 2000..latest trend for the display block (Sen slope in % of the long-run mean per decade, MK p)
    for s in ("jjas", "ond"):
        ylast = out[s]["ylast"]; ys = [y for y in range(2000, ylast + 1)]
        tr = np.full(D, np.nan); tp = np.full(D, np.nan)
        for i in range(D):
            v = np.array([imd[s][i, yi[y]] for y in ys]); ok = np.isfinite(v)
            if ok.sum() >= 20 and v[ok].mean() > 0:
                sl, _ = sen(v[ok], np.array(ys, float)[ok]); tr[i] = 100 * 10 * sl / v[ok].mean(); tp[i] = mk_p(v[ok])
        out[s]["trend_pct_decade"] = tr; out[s]["trend_p"] = tp
        tc = out[s]["tcol"]
        out[s]["normal_now"] = out[s]["normal"][:, tc]     # forward target: JJAS (latest+1) / OND (last complete OND + 1)
        out[s]["normal_now_sig"] = out[s]["sig"][:, tc]; out[s]["slope_now"] = out[s]["slope"][:, tc]
    # region ids and adjacency (district index lists)
    st = m.state.values.astype(str)
    adjr = json.load(open(ART / "_adjacency.json"))["adj"]
    adj = [[li[int(k)] for k in adjr.get(str(int(l)), {}) if int(k) in li] for l in lg]
    out["region"] = st; out["adj"] = adj
    ph = enso_phase_by_monsoon_year()
    out["la_years"] = [y for y in range(Y0, 2026) if ph.get(y) == "La Niña"]
    out["ne_years"] = [y for y in range(2000, 2026) if ph.get(y) == "Neutral"]
    out["el_years_1990"] = [y for y in range(Y0, 2026) if ph.get(y) == "El Niño"]
    out["ond_main"] = np.array([(s in OND_STATES) or (int(l) in OND_EXTRA_LGD) for s, l in zip(st, lg)])
    return out


def resp(R, season: str, phase: str, cutoff: int):
    """pooled response of `phase` (elnino | strong | lanina) in `season` (jjas | ond) using only event years < cutoff."""
    ev = {"elnino": EL_YEARS, "strong": STRONG, "lanina": R["la_years"]}[phase]
    return pooled_response(R[season]["AN"], R["years"], ev, cutoff, R["region"], R["adj"])


def kpi_rain_shift(R):
    """national summary of the 2000-latest JJAS trends (kpis.rain_shift): significant (MK p < 0.05) wetter / drier districts, districts whose late (2013-latest) mean differs from the early (2000-2012) mean by > 15 %,
    and Spearman rho between the independent 1990s level (raw ICRISAT) and the trend (negative: dry districts trended wetter)."""
    tr, tp = R["jjas"]["trend_pct_decade"], R["jjas"]["trend_p"]; yi = {y: k for k, y in enumerate(R["years"])}
    x = R["X"]["jjas"]
    with np.errstate(all="ignore"):
        e = np.nanmean(x[:, [yi[y] for y in range(2000, 2013)]], 1); l = np.nanmean(x[:, [yi[y] for y in range(2013, R["ymax_jjas"] + 1)]], 1)
    sh = 100 * (l - e) / e
    ok = np.isfinite(tr) & np.isfinite(R["raw90"])
    rho = float(stats.spearmanr(R["raw90"][ok], tr[ok])[0])
    return dict(districts=int(np.isfinite(tr).sum()), sig_wetter=int(((tp < 0.05) & (tr > 0)).sum()), sig_drier=int(((tp < 0.05) & (tr < 0)).sum()),
                shifted_15pct=int((np.abs(sh) > 15).sum()), dry_got_wetter_rho=round(rho, 2), period=f"2000-{R['ymax_jjas']}")


def past_mean(R, season: str):
    """D x (Y+1): mean of ALL earlier years of the panel for each column (the leak-free 'fixed' mean used for normal_shift_pct)."""
    x = R[season]["x"]; D, Yn = x.shape
    out = np.full((D, Yn + 1), np.nan)
    for k in range(1, Yn + 1):
        with np.errstate(all="ignore"):
            out[:, k] = np.nanmean(x[:, :k], 1)
    return out


def load(refresh=False):
    if PKL.exists() and not refresh:
        return pickle.load(open(PKL, "rb"))
    R = compute(); pickle.dump(R, open(PKL, "wb")); return R


if __name__ == "__main__":
    import time
    t0 = time.time()
    R = compute(); pickle.dump(R, open(PKL, "wb"))
    d = R["diag"]; ly = R["years"][-1]
    print("years", R["years"][0], R["years"][-1], "ymax jjas/ond", R["ymax_jjas"], R["ymax_ond"], f"{time.time() - t0:.0f}s")
    print(json.dumps(d, indent=1))
    for s in ("jjas", "ond"):
        print(s, "districts with data", int(np.isfinite(R[s]["trend_pct_decade"]).sum()), "sig p<0.05",
              int((R[s]["trend_p"] < 0.05).sum()), "normal_now sig(p<.1)", int(R[s]["normal_now_sig"].sum()))
    for ph in ("elnino", "lanina"):
        r = resp(R, "jjas", ph, ly + 1)
        print(ph, pd.Series(r["label"]).value_counts().to_dict(), "median pooled", float(np.nanmedian(r["pooled"])), "median raw", float(np.nanmedian(r["raw"])))
