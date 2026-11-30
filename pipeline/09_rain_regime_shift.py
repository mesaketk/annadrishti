"""Analysis: has district rainfall shifted (dry places wetter, wet places drier), and does it hurt our forecasts?

Read-only analysis — it does not change any model output. Writes artifacts/reports/09_rain_regime_shift.md and
artifacts/rain_regime_shift.parquet.

Questions
1. Trend: per-district Sen slope of JJAS (June-September) and OND rain 2000-2025, % of normal per decade,
   with a Mann-Kendall test; how many districts have a significant trend, and where.
2. "Dry got wetter, wet got drier": does the trend depend on how rainy a district used to be?  The baseline
   comes from an INDEPENDENT period (ICRISAT/IMD 1990-1999) to avoid regression-to-the-mean artefacts that
   appear when the same years define both "dry" and "change".
3. Stability of the El Niño response: district mean JJAS anomaly in early El Niño years (2002, 2004, 2006, 2009)
   vs late ones (2015, 2018, 2023); correlation across districts.
4. Does a shift-aware baseline predict harvest losses better?  For every district-year, rain anomaly against
   (a) the fixed 2000-2024 mean (what the model uses today), (b) a trailing 10-year mean (only past years),
   (c) a trailing linear trend fitted on the previous 15 years.  Each is correlated (Spearman) with the
   detrended foodgrain yield deviation (same target as the model), per year and pooled.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
TS = ART / "timeseries_climate"
ICRISAT = ROOT / "data/raw/datasets/11_icrisat_district_level_db/unapportioned__biophysical__monthly-rainfall.csv"

EL_NINO_EARLY = [2002, 2004, 2006, 2009]
EL_NINO_LATE = [2015, 2018, 2023]


def sen_slope(y: np.ndarray, x: np.ndarray) -> float:
    s = []
    for i in range(len(x)):
        for j in range(i + 1, len(x)):
            if x[j] != x[i]:
                s.append((y[j] - y[i]) / (x[j] - x[i]))
    return float(np.median(s)) if s else math.nan


def mann_kendall_p(y: np.ndarray) -> float:
    n = len(y)
    if n < 8:
        return math.nan
    s = 0
    for i in range(n - 1):
        s += np.sign(y[i + 1:] - y[i]).sum()
    var = n * (n - 1) * (2 * n + 5) / 18
    z = (s - np.sign(s)) / math.sqrt(var) if s != 0 else 0.0
    return float(2 * (1 - stats.norm.cdf(abs(z))))


def load_panel() -> pd.DataFrame:
    rows = []
    for f in TS.glob("*.json"):
        lgd = int(f.stem)
        d = json.load(open(f))
        jj = d.get("rain_jjas_mm") or {}
        ann = d.get("rain_annual_mm") or {}
        for y, v in jj.items():
            if v is None:
                continue
            a = ann.get(y)
            rows.append({"lgd": lgd, "year": int(y), "jjas": float(v),
                         "ond_proxy": (float(a) - float(v)) if a is not None else math.nan})
    return pd.DataFrame(rows)


def main() -> None:
    master = pd.read_parquet(ART / "_districts_master.parquet")[["lgd", "district", "state", "census11", "centroid_lat", "centroid_lon"]]
    p = load_panel()
    p = p[p.year.between(2000, 2025)]

    # ---------- 1. trends
    out = []
    for lgd, g in p.groupby("lgd"):
        g = g.sort_values("year")
        if len(g) < 20 or g.jjas.mean() <= 0:
            continue
        x, y = g.year.values.astype(float), g.jjas.values
        normal = y.mean()
        slope = sen_slope(y, x)
        out.append({"lgd": lgd, "jjas_normal_mm": normal,
                    "jjas_trend_pct_decade": 100 * 10 * slope / normal,
                    "jjas_trend_p": mann_kendall_p(y),
                    "early_mean": g[g.year <= 2012].jjas.mean(), "late_mean": g[g.year >= 2013].jjas.mean()})
    t = pd.DataFrame(out).merge(master, on="lgd", how="left")
    t["shift_pct"] = 100 * (t.late_mean - t.early_mean) / t.early_mean
    sig = t[t.jjas_trend_p < 0.05]

    # ---------- 2. dry-got-wetter test with an independent 1990s baseline (ICRISAT, IMD-based)
    ic = pd.read_csv(ICRISAT)
    mcols = [c for c in ic.columns if any(m in c for m in ("JUNE", "JULY", "AUGUST", "SEPTEMBER")) and "RAINFALL" in c]
    ic = ic.replace(-1, np.nan)
    ic["jjas"] = ic[mcols].sum(axis=1, min_count=4)
    ic90 = ic[ic.Year.between(1990, 1999)].groupby("Indian census District Code 2011").jjas.mean().rename("jjas_1990s")
    ic90.index = ic90.index.astype(int).astype(str).str.zfill(3)
    t["census11"] = t.census11.astype(str).str.zfill(3)
    t = t.merge(ic90, left_on="census11", right_index=True, how="left")
    both = t.dropna(subset=["jjas_1990s", "jjas_trend_pct_decade"])
    rho_dry_wet, p_dry_wet = stats.spearmanr(both.jjas_1990s, both.jjas_trend_pct_decade)
    both = both.assign(tercile=pd.qcut(both.jjas_1990s, 3, labels=["driest third (1990s)", "middle third", "wettest third (1990s)"]))
    terc = both.groupby("tercile", observed=True).agg(
        districts=("lgd", "size"), median_1990s_mm=("jjas_1990s", "median"),
        median_trend=("jjas_trend_pct_decade", "median"),
        share_wetter=("jjas_trend_pct_decade", lambda s: float((s > 0).mean())),
        share_sig_wetter=("jjas_trend_pct_decade", lambda s: float(((s > 0) & (both.loc[s.index, "jjas_trend_p"] < 0.05)).mean())),
        share_sig_drier=("jjas_trend_pct_decade", lambda s: float(((s < 0) & (both.loc[s.index, "jjas_trend_p"] < 0.05)).mean())))

    # ---------- 3. El Niño response stability
    p = p.merge(t[["lgd", "jjas_normal_mm"]], on="lgd")
    p["anom_fixed"] = 100 * (p.jjas - p.jjas_normal_mm) / p.jjas_normal_mm
    early = p[p.year.isin(EL_NINO_EARLY)].groupby("lgd").anom_fixed.mean().rename("en_early")
    late = p[p.year.isin(EL_NINO_LATE)].groupby("lgd").anom_fixed.mean().rename("en_late")
    en = pd.concat([early, late], axis=1).dropna()
    rho_en, p_en = stats.spearmanr(en.en_early, en.en_late)
    same_sign = float((np.sign(en.en_early) == np.sign(en.en_late)).mean())

    # ---------- 4. baselines vs harvest deviation
    p = p.sort_values(["lgd", "year"])
    def trailing(g: pd.DataFrame) -> pd.DataFrame:
        g = g.copy()
        g["norm_trail10"] = g.jjas.shift(1).rolling(10, min_periods=8).mean()
        tr = []
        for i in range(len(g)):
            past = g.iloc[max(0, i - 15):i]
            if len(past) >= 10:
                b = np.polyfit(past.year, past.jjas, 1)
                tr.append(b[0] * g.year.iloc[i] + b[1])
            else:
                tr.append(np.nan)
        g["norm_trend15"] = tr
        return g
    p = p.groupby("lgd", group_keys=False).apply(trailing)
    p["anom_trail10"] = 100 * (p.jjas - p.norm_trail10) / p.norm_trail10
    p["anom_trend15"] = 100 * (p.jjas - p.norm_trend15) / p.norm_trend15.clip(lower=1)

    y = pd.read_parquet(ART / "_ml_loyo_preds.parquet")[["lgd", "year", "actual"]]
    q = p.merge(y, on=["lgd", "year"]).dropna(subset=["actual", "anom_fixed", "anom_trail10", "anom_trend15"])
    # trailing baselines need ~10 past years -> compare all three on the same rows (2010+)
    q = q[q.year >= 2010]
    per_year = []
    for yr, g in q.groupby("year"):
        if len(g) < 100:
            continue
        r = {"year": yr, "n": len(g)}
        for col in ("anom_fixed", "anom_trail10", "anom_trend15"):
            r[col] = stats.spearmanr(g[col], g.actual)[0]
        per_year.append(r)
    py = pd.DataFrame(per_year)
    pooled = {col: stats.spearmanr(q[col], q.actual)[0] for col in ("anom_fixed", "anom_trail10", "anom_trend15")}
    wins_trail = int((py.anom_trail10 > py.anom_fixed).sum())
    wins_trend = int((py.anom_trend15 > py.anom_fixed).sum())

    # ---------- write outputs
    t.to_parquet(ART / "rain_regime_shift.parquet")
    st = t.groupby("state").agg(districts=("lgd", "size"), median_trend=("jjas_trend_pct_decade", "median"),
                                sig_wetter=("jjas_trend_p", lambda s: int(((t.loc[s.index, "jjas_trend_pct_decade"] > 0) & (s < 0.05)).sum())),
                                sig_drier=("jjas_trend_p", lambda s: int(((t.loc[s.index, "jjas_trend_pct_decade"] < 0) & (s < 0.05)).sum())))
    st = st[st.districts >= 8].sort_values("median_trend")
    L = []
    L.append("# 09 — Has district rainfall shifted, and does it hurt our forecasts?\n")
    L.append("Data: IMD 0.25° gridded rainfall aggregated to districts, 2000–2025 (June–September total). "
             "Independent 1990s baseline: ICRISAT district rainfall (IMD-based), 1990–1999.\n")
    L.append("## 1. Trends 2000–2025\n")
    L.append(f"- Districts analysed: {len(t)}. Significant trend (Mann–Kendall p<0.05): **{len(sig)}** "
             f"({len(sig[sig.jjas_trend_pct_decade>0])} wetter, {len(sig[sig.jjas_trend_pct_decade<0])} drier).")
    L.append(f"- Median trend: {t.jjas_trend_pct_decade.median():+.1f} % of normal per decade "
             f"(10th–90th percentile {t.jjas_trend_pct_decade.quantile(.1):+.1f} to {t.jjas_trend_pct_decade.quantile(.9):+.1f}).")
    L.append(f"- Late (2013–25) vs early (2000–12) mean shifted by more than 15 % in **{int((t.shift_pct.abs()>15).sum())}** districts.\n")
    L.append("States by median trend (% of normal per decade; districts with a significant wetter / drier trend):\n")
    L.append("| State | Districts | Median trend | Sig. wetter | Sig. drier |\n|---|---|---|---|---|")
    for s, r in pd.concat([st.head(8), st.tail(8)]).iterrows():
        L.append(f"| {s} | {r.districts} | {r.median_trend:+.1f} | {r.sig_wetter} | {r.sig_drier} |")
    L.append("\n## 2. Did dry places get wetter and wet places drier?\n")
    L.append(f"Spearman ρ between the 1990s rainfall level and the 2000–2025 trend: **{rho_dry_wet:+.2f}** (p={p_dry_wet:.3g}, n={len(both)}). "
             "Negative means drier districts trended wetter and wetter districts drier.\n")
    L.append("| 1990s rainfall group | Districts | Median 1990s JJAS (mm) | Median trend (%/decade) | Trending wetter | Sig. wetter | Sig. drier |\n|---|---|---|---|---|---|---|")
    for k, r in terc.iterrows():
        L.append(f"| {k} | {int(r.districts)} | {r.median_1990s_mm:.0f} | {r.median_trend:+.1f} | {100*r.share_wetter:.0f} % | {100*r.share_sig_wetter:.0f} % | {100*r.share_sig_drier:.0f} % |")
    L.append("\n## 3. Is the El Niño response stable?\n")
    L.append(f"District mean JJAS anomaly in early El Niño years ({', '.join(map(str, EL_NINO_EARLY))}) vs late ones ({', '.join(map(str, EL_NINO_LATE))}): "
             f"Spearman ρ **{rho_en:+.2f}** (p={p_en:.3g}, n={len(en)}); same sign in {100*same_sign:.0f} % of districts.\n")
    L.append("## 4. Does a shift-aware baseline predict harvest losses better?\n")
    L.append("Spearman ρ between the rain anomaly and the detrended foodgrain yield deviation (positive = more rain, better harvest). Same rows for all three, 2010–2024.\n")
    L.append(f"| Baseline | Pooled ρ | Years it beats the fixed baseline |\n|---|---|---|")
    L.append(f"| Fixed 2000–2024 mean (today) | {pooled['anom_fixed']:+.3f} | — |")
    L.append(f"| Trailing 10-year mean | {pooled['anom_trail10']:+.3f} | {wins_trail} of {len(py)} |")
    L.append(f"| Trailing 15-year linear trend | {pooled['anom_trend15']:+.3f} | {wins_trend} of {len(py)} |")
    L.append("\nPer year:\n")
    L.append("| Year | n | Fixed | Trailing 10 yr | Trend 15 yr |\n|---|---|---|---|---|")
    for _, r in py.iterrows():
        L.append(f"| {int(r.year)} | {int(r.n)} | {r.anom_fixed:+.2f} | {r.anom_trail10:+.2f} | {r.anom_trend15:+.2f} |")
    L.append("\n_Caveats: 26 years is short for trend detection; IMD gridded data changes station density over time; "
             "the 1990s baseline is a different product (ICRISAT district rainfall), used only to rank districts dry → wet._\n")
    (ART / "reports" / "09_rain_regime_shift.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
