"""12_cropwx_features.py - CropWX: crop-specific water-stress and heat-stress features (EVAL_PLAN section 3, steps 1-6).

Writes : artifacts/cropwx_crop_year.parquet      lgd x crop x season x crop year: area, yield, ydev_crop, irr_share, wsi, wsi_rainfed, heat_dd, cold_days, excess_months, sm_anom ...
         artifacts/cropwx_district_year.parquet  lgd x season x crop year: area-weighted aggregates over the season's crops (weights from years <= Y-1)
Reads  : APY + UPAG crop panel (harmonised with the functions of 01_crops.py), ICRISAT PET / irrigated area / crop area,
         IMD district daily rain, tmax (artifacts/_climate_cache, built by 02_climate.py), tmin (IMD grid read here, same 1-deg grid map).

Crop year Y: kharif = sown in year Y; rabi = sown Oct-Dec Y, harvested Feb-Apr Y+1 (same convention as 04b).
Leakage rule: every feature of (district, crop, Y) uses daily weather up to the end of that crop's cycle only, monthly PET of the cycle (ICRISAT; 2024-25 = 2000-23
district-month mean), irrigated shares / area weights / rain-temperature baselines from years <= Y-1.  `--selfcheck` (run by default) re-computes sampled features
with all data after the end of the cycle masked and with all years >= Y blanked from the static inputs and asserts identical results.

Run: python3 pipeline/12_cropwx_features.py
"""
from __future__ import annotations
import sys, time, warnings, importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import theilslopes

warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import districts, ART, RAW

T0 = time.time()
ICR = RAW / "11_icrisat_district_level_db"
IMD = RAW / "05_weather_drought_imd" / "imd_gridded"
YEARS = list(range(2000, 2026))            # IMD daily years available
CROP_YEARS = list(range(2000, 2025))       # crop years with a possible yield (APY / UPAG end 2024)
FG = ("cereals", "millets", "pulses")
MIN_AREA_CROP = 300.0                      # ha: a crop-season yield from < 300 ha is rounding noise (district foodgrain uses 500 ha, 04b / 01_crops)
SM_CAP_MM = 100.0                          # rabi pre-sowing stored soil moisture cap (assumption, see wsi())
GW_WEIGHT = 0.3                            # groundwater-stress weakening of the irrigated buffer (EVAL_PLAN 3.4, assumption, tested in the ablation)
COLD_TMIN = 4.0                            # cold-wave threshold (deg C), rabi pulses

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
# CROP CALENDAR + FAO-56 Kc + heat thresholds  (documented constant table)
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
# sow      : default sowing / transplanting date (month, day); typical date for the main producing belt (ICAR / IMD agromet crop calendars, DAC&FW
#            "Crop Season Calendar", FAO GIEWS India country calendar).  State overrides (SHIFT below) where the calendar differs by >= 3 weeks.
# L        : stage lengths in days (initial, development, mid, late) - FAO-56 (Allen et al. 1998) Table 11 for cereals / legumes, trimmed or lengthened to the
#            Indian duration of the variety group (e.g. short-duration urad / moong 110 d, tur 180 d).
# kc       : (Kc ini, Kc mid, Kc end) - FAO-56 Table 12 (rice 1.05/1.20/0.90, maize 0.30/1.20/0.60, sorghum 0.30/1.00-1.10/0.55, millet 0.30/1.00/0.30,
#            wheat 0.30/1.15/0.25-0.40, barley 0.30/1.15/0.25, chickpea / lentil / pulses 0.40/1.00-1.10/0.30-0.35).
# crit     : critical stage window (days after sowing): rice anthesis, maize tasselling, sorghum / millet flowering - grain fill, wheat grain fill (late Feb-Mar),
#            gram / lentil flowering - pod set, boro rice anthesis.  (Wheat: Asseng et al. 2015, Lobell 2012: terminal heat > 34 C during grain fill; chickpea / lentil
#            flowering damage > 32 C: Devasirvatham et al. 2012, Kaushal et al. 2013; rice spikelet sterility > 35 C at anthesis: Jagadish et al. 2007 / IRRI;
#            maize pollination > 35 C: Lobell 2011 (threshold 29-35 C); sorghum / pearl millet 38 C, finger millet 35 C: Prasad et al. 2008 / ICRISAT.)
# thr      : heat threshold (deg C) for degree-days of daily tmax above it inside `crit`.
# icr_irr / icr_area : ICRISAT cropwise irrigated-area / crop-area column names (1000 ha) for the irrigated share.
# apy      : crop names as harmonised by 01_crops (NAME_MAP applied).
CROPS = {
    # name_season       season   apy         sow       L                  kc                 crit      thr   icr_irr                          icr_area
    "Rice_kharif":   dict(season="kharif", apy="Rice",   sow=(7, 1),   L=(30, 30, 60, 30), kc=(1.05, 1.20, 0.75), crit=(80, 105),  thr=35.0, icr_irr="RICE IRRIGATED AREA (1000 ha)",          icr_area="RICE AREA (1000 ha)"),
    "Maize_kharif":  dict(season="kharif", apy="Maize",  sow=(6, 25),  L=(20, 35, 40, 30), kc=(0.30, 1.20, 0.50), crit=(50, 75),   thr=35.0, icr_irr="MAIZE IRRIGATED AREA (1000 ha)",         icr_area="MAIZE AREA (1000 ha)"),
    "Jowar_kharif":  dict(season="kharif", apy="Jowar",  sow=(7, 1),   L=(20, 35, 45, 30), kc=(0.30, 1.05, 0.55), crit=(60, 95),   thr=38.0, icr_irr="KHARIF SORGHUM IRRIGATED AREA (1000 ha)", icr_area="KHARIF SORGHUM AREA (1000 ha)"),
    "Bajra_kharif":  dict(season="kharif", apy="Bajra",  sow=(7, 1),   L=(15, 25, 40, 25), kc=(0.30, 1.00, 0.30), crit=(40, 65),   thr=38.0, icr_irr="PEARL MILLET IRRIGATED AREA (1000 ha)",  icr_area="PEARL MILLET AREA (1000 ha)"),
    "Ragi_kharif":   dict(season="kharif", apy="Ragi",   sow=(7, 1),   L=(20, 30, 35, 25), kc=(0.30, 1.00, 0.30), crit=(55, 85),   thr=35.0, icr_irr="FINGER MILLET IRRIGATED AREA (1000 ha)", icr_area="FINGER MILLET AREA (1000 ha)"),
    "Tur_kharif":    dict(season="kharif", apy="Tur",    sow=(7, 1),   L=(30, 60, 60, 30), kc=(0.40, 1.15, 0.50), crit=(110, 150), thr=35.0, icr_irr="PIGEONPEA IRRIGATED AREA (1000 ha)",    icr_area="PIGEONPEA AREA (1000 ha)"),
    "Urad_kharif":   dict(season="kharif", apy="Urad",   sow=(7, 1),   L=(20, 30, 40, 20), kc=(0.40, 1.10, 0.30), crit=(40, 65),   thr=35.0, icr_irr="MINOR PULSES IRRIGATED AREA (1000 ha)",  icr_area="MINOR PULSES AREA (1000 ha)"),
    "Moong_kharif":  dict(season="kharif", apy="Moong",  sow=(6, 25),  L=(20, 30, 40, 20), kc=(0.40, 1.10, 0.30), crit=(40, 65),   thr=35.0, icr_irr="MINOR PULSES IRRIGATED AREA (1000 ha)",  icr_area="MINOR PULSES AREA (1000 ha)"),
    "Wheat_rabi":    dict(season="rabi",   apy="Wheat",  sow=(11, 15), L=(20, 30, 60, 30), kc=(0.30, 1.15, 0.25), crit=(95, 135),  thr=34.0, icr_irr="WHEAT IRRIGATED AREA (1000 ha)",         icr_area="WHEAT AREA (1000 ha)"),
    "Gram_rabi":     dict(season="rabi",   apy="Gram",   sow=(11, 1),  L=(20, 30, 45, 25), kc=(0.40, 1.00, 0.35), crit=(60, 100),  thr=32.0, icr_irr="CHICKPEA IRRIGATED AREA (1000 ha)",      icr_area="CHICKPEA AREA (1000 ha)"),
    "Lentil_rabi":   dict(season="rabi",   apy="Lentil", sow=(11, 1),  L=(25, 35, 45, 25), kc=(0.40, 1.10, 0.30), crit=(70, 105),  thr=32.0, icr_irr="MINOR PULSES IRRIGATED AREA (1000 ha)",  icr_area="MINOR PULSES AREA (1000 ha)"),
    "Barley_rabi":   dict(season="rabi",   apy="Barley", sow=(11, 10), L=(20, 25, 60, 30), kc=(0.30, 1.15, 0.25), crit=(90, 130),  thr=34.0, icr_irr="BARLEY IRRIGATED AREA (1000 ha)",        icr_area="BARLEY AREA (1000 ha)"),
    "Jowar_rabi":    dict(season="rabi",   apy="Jowar",  sow=(10, 5),  L=(20, 35, 45, 30), kc=(0.30, 1.05, 0.55), crit=(70, 105),  thr=35.0, icr_irr="RABI SORGHUM IRRIGATED AREA (1000 ha)",  icr_area="RABI SORGHUM AREA (1000 ha)"),
    "Maize_rabi":    dict(season="rabi",   apy="Maize",  sow=(11, 15), L=(25, 40, 45, 30), kc=(0.30, 1.20, 0.50), crit=(70, 100),  thr=35.0, icr_irr="MAIZE IRRIGATED AREA (1000 ha)",         icr_area="MAIZE AREA (1000 ha)"),
    "Rice_rabi":     dict(season="rabi",   apy="Rice",   sow=(12, 15), L=(30, 30, 60, 30), kc=(1.05, 1.20, 0.75), crit=(85, 110),  thr=35.0, icr_irr="RICE IRRIGATED AREA (1000 ha)",          icr_area="RICE AREA (1000 ha)"),
    "Urad_rabi":     dict(season="rabi",   apy="Urad",   sow=(12, 10), L=(20, 30, 40, 20), kc=(0.40, 1.10, 0.30), crit=(40, 65),   thr=35.0, icr_irr="MINOR PULSES IRRIGATED AREA (1000 ha)",  icr_area="MINOR PULSES AREA (1000 ha)"),
    "Moong_rabi":    dict(season="rabi",   apy="Moong",  sow=(12, 10), L=(20, 30, 40, 20), kc=(0.40, 1.10, 0.30), crit=(40, 65),   thr=35.0, icr_irr="MINOR PULSES IRRIGATED AREA (1000 ha)",  icr_area="MINOR PULSES AREA (1000 ha)"),
}
# state-level sowing shifts (days, added to `sow`) where the calendar differs by >= 3 weeks from the national default:
#  east-India late-sown wheat (Bihar / WB / Jharkhand / Odisha / Assam: sown early Dec, harvested early Apr) +25 d;
#  peninsular / central wheat (Karnataka, Maharashtra, Gujarat, MP, Chhattisgarh: sown late Oct-early Nov, harvested early-mid Mar) -20 d;
#  gram / lentil in the peninsula and Maharashtra / Karnataka / AP / Telangana (sown Oct 1-15) -25 d; Punjab / Haryana kharif rice (transplanting Jun 15-20) -10 d.
EAST = {"Bihar", "West Bengal", "Jharkhand", "Odisha", "Assam"}
CENTRAL = {"Karnataka", "Maharashtra", "Gujarat", "Madhya Pradesh", "Chhattisgarh"}
PENINSULA = {"Karnataka", "Maharashtra", "Andhra Pradesh", "Telangana", "Tamil Nadu"}
NW = {"Punjab", "Haryana"}


def shift_days(cname: str, state: str) -> int:
    if cname == "Wheat_rabi":
        return 25 if state in EAST else (-20 if state in CENTRAL else 0)
    if cname in ("Gram_rabi", "Lentil_rabi"):
        return -25 if state in PENINSULA else 0
    if cname == "Rice_kharif":
        return -10 if state in NW else 0
    return 0


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
# helpers
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def trailing_dev(row: dict, Y: int) -> float:
    """identical to 04b.trailing_dev: Theil-Sen on the 10 prior crop years (>= 6 obs), deviation of Y from the extrapolated trend (%), clipped +-100."""
    yv = row.get(Y, np.nan)
    ys = [y for y in range(Y - 10, Y) if np.isfinite(row.get(y, np.nan))]
    if len(ys) < 6 or not np.isfinite(yv):
        return np.nan
    sl, ic, _, _ = theilslopes([row[y] for y in ys], ys)
    pred = ic + sl * Y
    if pred <= 0.05:
        return np.nan
    return float(np.clip((yv - pred) / pred * 100, -100, 100))


def scs_peff(p):
    """USDA-SCS monthly effective rainfall (FAO Irrigation & Drainage Paper 25): P(125-0.2P)/125 for P<=250 mm, 125+0.1P above."""
    p = np.asarray(p, float)
    return np.where(p <= 250, p * (125 - 0.2 * p) / 125, 125 + 0.1 * p)


def kc_curve(cfg) -> np.ndarray:
    ini, dev, mid, late = cfg["L"]; k0, k1, k2 = cfg["kc"]
    t = np.arange(ini + dev + mid + late)
    kc = np.full(len(t), k0, float)
    kc[(t >= ini) & (t < ini + dev)] = k0 + (k1 - k0) * (t[(t >= ini) & (t < ini + dev)] - ini) / dev
    kc[(t >= ini + dev) & (t < ini + dev + mid)] = k1
    m = t >= ini + dev + mid
    kc[m] = k1 + (k2 - k1) * (t[m] - ini - dev - mid) / late
    return kc


KC = {n: kc_curve(c) for n, c in CROPS.items()}


# ── master + ICRISAT mapping ─────────────────────────────────────────────────────────────────────────────────────────
def build_icrisat():
    """map every master LGD district to one ICRISAT district (census-2011 code, else nearest ICRISAT district, same state preferred) and build
    PET[district, year, month], irrigated share ingredients.  Returns dict."""
    m = districts().copy()
    k = "Indian census District Code 2011"
    pet = pd.read_csv(ICR / "unapportioned__environment__evapotranspiration-potential.csv")
    mon = [c for c in pet.columns if "POTENTIAL" in c]
    codes = pet.drop_duplicates("Dist Code")[["Dist Code", k, "State Name", "LATITUDE", "LONGITUDE", "Dist Name"]].reset_index(drop=True)
    c11 = pd.to_numeric(m.census11, errors="coerce").fillna(0).astype(int)
    cen = {int(r[k]): int(r["Dist Code"]) for _, r in codes.iterrows() if r[k] > 0}
    code_of, how, km = [], [], []
    st_norm = lambda s: str(s).lower().replace("orissa", "odisha").replace("uttaranchal", "uttarakhand").replace("&", "and").strip()
    codes["st"] = codes["State Name"].map(st_norm)
    for r, c in zip(m.itertuples(), c11):
        if c in cen:
            code_of.append(cen[c]); how.append("census"); km.append(0.0); continue
        d = np.hypot((codes.LATITUDE.values - r.centroid_lat), (codes.LONGITUDE.values - r.centroid_lon) * np.cos(np.radians(r.centroid_lat)))
        same = (codes.st.values == st_norm(r.state))
        dd = np.where(same, d, d + 3.0)               # prefer a same-state district unless another is > 3 deg nearer
        j = int(np.argmin(dd)); code_of.append(int(codes["Dist Code"].iloc[j])); how.append("nearest_same_state" if same[j] else "nearest"); km.append(float(d[j] * 111))
    m["icr_code"], m["icr_match"], m["icr_km"] = code_of, how, km
    # PET array
    pet = pet.copy()
    ci = {c: i for i, c in enumerate(codes["Dist Code"])}
    P = np.full((len(codes), 66, 12), np.nan)
    for r in pet[["Dist Code", "Year"] + mon].itertuples(index=False):
        v = np.array(r[2:], float); v[v < 0] = np.nan
        P[ci[r[0]], int(r[1]) - 1958] = v
    yrs = np.arange(1958, 2024)
    clim = np.nanmean(P[:, (yrs >= 2000)], axis=1)      # 2000-2023 district-month mean (fills 2024-25 and holes)
    clim = np.where(np.isfinite(clim), clim, np.nanmean(P, axis=(0, 1))[None, :])
    for y in (2024, 2025):
        P = np.concatenate([P, clim[:, None, :]], axis=1)
    P = np.where(np.isfinite(P), P, clim[:, None, :])
    # irrigated share ingredients: irr / area by ICRISAT district code, year
    irr = pd.read_csv(ICR / "unapportioned__irrigation__cropwise-irrigated-area.csv")
    ar = pd.read_csv(ICR / "unapportioned__crops__area-production-yield.csv")
    return dict(master=m, codes=codes, pet=P, pet_years0=1958, cidx=ci, irr=irr, area=ar)


def irr_share_table(IC, cname, Y, trunc_year=None):
    """crop irrigated share of 753 master districts for crop-year Y: ratio of the last <= 3 ICRISAT years <= min(Y-1, 2019) of crop irrigated area / crop area.
    `trunc_year`: years >= trunc_year are masked (leakage self-check: must not change the result)."""
    cfg = CROPS[cname]
    ci = IC["cidx"]
    key = ("irrshare", cfg["icr_irr"], cfg["icr_area"])
    if key not in IC:
        a = IC["irr"].pivot_table(index="Dist Code", columns="Year", values=cfg["icr_irr"], aggfunc="first")
        b = IC["area"].pivot_table(index="Dist Code", columns="Year", values=cfg["icr_area"], aggfunc="first")
        a = a.where(a >= 0); b = b.where(b > 0)
        yrs = list(range(1990, 2020))
        A = a.reindex(index=list(ci), columns=yrs).values; B = b.reindex(index=list(ci), columns=yrs).values
        IC[key] = (A, B, yrs)
    A, B, yrs = IC[key]
    hi = min(Y - 1, 2019)
    if trunc_year is not None:
        hi = min(hi, trunc_year - 1)
    sel = [i for i, y in enumerate(yrs) if hi - 2 <= y <= hi]
    num = np.nansum(A[:, sel], 1); den = np.nansum(np.where(np.isfinite(A[:, sel]), B[:, sel], np.nan), 1)
    with np.errstate(invalid="ignore", divide="ignore"):
        s = np.where(den > 0, np.clip(num / den, 0, 1), np.nan)
    m = IC["master"]
    out = np.array([s[ci[c]] for c in m.icr_code])
    # fill: state median of matched districts, then national median
    ser = pd.Series(out, index=m.lgd.values)
    stm = ser.groupby(m.state.values).transform("median")
    out = ser.fillna(stm).fillna(ser.median()).values
    return out


# ── climate ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def load_climate():
    """daily district rain / tmax (cache of 02_climate) and tmin (IMD 1-deg grid read here, same grid map as tmax): dict var -> {year: (753 x days) float32}"""
    import imdlib as imd
    from scipy.sparse import csr_matrix
    master = districts(); LG = master.lgd.values; idx = {l: i for i, l in enumerate(LG)}
    C = {"rain": {}, "tmax": {}, "tmin": {}}
    for y in YEARS:
        for v in ("rain", "tmax"):
            z = np.load(ART / "_climate_cache" / f"{v}_{y}.npz", allow_pickle=True)
            C[v][y] = z["daily"].astype("float32")
    grid = pd.read_parquet(ART / "_imd_grid_lgd.parquet"); s = grid[grid.grid == "tmax"]
    s = s[~(s.fallback & (s.dist_deg > 1.5))]
    for y in YEARS:
        ds = imd.open_data("tmin", y, y, "yearwise", str(IMD)).get_xarray()
        a = ds["tmin"].values.astype("float32"); a[(a <= -900) | (a >= 99.0) | (a > 70)] = np.nan
        W = csr_matrix((np.ones(len(s), dtype="float32"), (s.lgd.map(idx).values, s.iy.values * a.shape[2] + s.ix.values)), shape=(len(LG), a.shape[1] * a.shape[2]))
        flat = a.reshape(a.shape[0], -1).T
        num = W @ np.nan_to_num(flat, nan=0.0); den = W @ np.isfinite(flat).astype("float32")
        with np.errstate(invalid="ignore", divide="ignore"):
            C["tmin"][y] = np.where(den > 0, num / den, np.nan).astype("float32")
    return C


def two_year(C, var, Y):
    """concatenate daily year Y and Y+1 (Y+1 empty NaN if beyond data) -> (753 x ndays), plus date index"""
    a = C[var][Y]
    b = C[var].get(Y + 1)
    nb = 366 if (Y + 1) % 4 == 0 else 365
    b = b if b is not None else np.full((a.shape[0], nb), np.nan, np.float32)
    return np.concatenate([a, b], 1)


MD = np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])


def mdays(y, m):
    return 29 if (m == 2 and y % 4 == 0) else MD[m - 1]


def month_totals(C):
    """rain monthly totals RM[year] (753 x 12) and baselines used by the expanding past-mean anomalies"""
    out = {}
    for y, d in C["rain"].items():
        t = pd.to_datetime(f"{y}-01-01") + pd.to_timedelta(np.arange(d.shape[1]), "D")
        out[y] = np.stack([np.nansum(d[:, t.month == m], 1) for m in range(1, 13)], 1)
    return out


def past_mean(arrs: dict, Y, minyears=3):
    """mean over years 2000..Y-1 of arrs[year] (NaN if fewer than `minyears` past years)"""
    ys = [y for y in range(2000, Y) if y in arrs]
    if len(ys) < minyears:
        return None
    return np.nanmean(np.stack([arrs[y] for y in ys]), 0)


def compute_window(IC, C, RM, cname, Y, shift, pet_clim=None, mask_after=None, hi_cap=None):
    """CropWX raw quantities for crop `cname`, crop year Y, districts with the given sowing shift (days) -> dict of (753,) arrays (NaN outside `sel`).
    mask_after: date after which all daily weather is blanked (leakage self-check)."""
    cfg = CROPS[cname]
    nd = len(KC[cname]); kc = KC[cname]
    start = pd.Timestamp(Y, cfg["sow"][0], cfg["sow"][1]) + pd.Timedelta(days=int(shift))
    days = start + pd.to_timedelta(np.arange(nd), "D")
    if cfg["season"] == "rabi":
        # LEAKAGE FIX (EVAL_PLAN s.2): the rabi season ends with the March harvest of Y+1; crops whose nominal cycle runs past 31 March (default-belt wheat / maize by 3 days, east-India
        # wheat by 28 d, boro rice by 43 d) are truncated there, so no day after 31 March of Y+1 enters any feature (demand, effective rain, heat window all use the truncated cycle).
        keep = np.asarray(days <= pd.Timestamp(Y + 1, 3, 31)); kc = kc[keep]; days = days[keep]; nd = len(kc)
    base = pd.Timestamp(Y, 1, 1)
    off = (days - base).days.values
    r2 = two_year(C, "rain", Y); tx2 = two_year(C, "tmax", Y); tn2 = two_year(C, "tmin", Y)
    if off.max() >= r2.shape[1]:
        return None
    if mask_after is not None:
        k = (pd.to_datetime(mask_after) - base).days
        r2 = r2.copy(); tx2 = tx2.copy(); tn2 = tn2.copy()
        r2[:, k + 1:] = np.nan; tx2[:, k + 1:] = np.nan; tn2[:, k + 1:] = np.nan
    R = r2[:, off]; TX = tx2[:, off]; TN = tn2[:, off]
    mons = days.month.values; yrs = days.year.values
    # --- demand: sum Kc x PET_month / days_in_month
    petarr = IC["pet"]; ic_row = np.array([IC["cidx"][c] for c in IC["master"].icr_code])
    etc = np.zeros(R.shape[0]); peff = np.zeros(R.shape[0]); excess = np.zeros(R.shape[0])
    ncount = np.isfinite(R).sum(1)
    for (yy, mm) in sorted(set(zip(yrs, mons))):
        sel = (yrs == yy) & (mons == mm); n_in = int(sel.sum()); ndm = mdays(yy, mm)
        pm = petarr[ic_row, min(yy - 1958, petarr.shape[1] - 1), mm - 1]
        etc += pm / ndm * kc[sel].sum()
        p_in = np.nansum(R[:, sel], 1)
        # effective rain of the in-cycle part of the month: SCS on the month-equivalent total of the in-cycle days, scaled back (no day after the cycle is used)
        peff += scs_peff(p_in * ndm / n_in) * n_in / ndm
        if n_in >= 15:
            pm_norm = past_mean({y_: RM[y_][:, mm - 1] for y_ in RM if y_ <= yy - 1}, yy, 3) if yy == Y else past_mean({y_: RM[y_][:, mm - 1] for y_ in RM if y_ <= yy - 1}, yy, 3)
            if pm_norm is not None:
                excess += ((p_in * ndm / n_in) > 1.5 * pm_norm) & ((p_in * ndm / n_in) > 50)
            else:
                excess += np.nan
    s0 = np.zeros(R.shape[0]); sm_anom = np.full(R.shape[0], np.nan)
    if cfg["season"] == "rabi":
        # pre-sowing stored soil moisture: 30 % of the effective Sep rain + Oct rain before sowing, capped (assumption)
        ps = []
        for mm in (9, 10):
            ndm = mdays(Y, mm)
            full = r2[:, (pd.Timestamp(Y, mm, 1) - base).days:(pd.Timestamp(Y, mm, 1) - base).days + ndm]
            if mm == 10:
                lim = max(0, min(ndm, (start - pd.Timestamp(Y, 10, 1)).days))     # Oct days before sowing
                full = full[:, :lim]
                tot = np.nansum(full, 1) * ndm / max(lim, 1) if lim > 0 else np.zeros(R.shape[0])
                ps.append(scs_peff(tot) * lim / ndm)
            else:
                ps.append(scs_peff(np.nansum(full, 1)))
        s0 = np.minimum(SM_CAP_MM, GW_SM * (ps[0] + ps[1]))
        so = {y_: RM[y_][:, 8] + RM[y_][:, 9] for y_ in RM if y_ <= Y - 1}
        pmso = past_mean(so, Y, 3)
        cur = np.nansum(r2[:, (pd.Timestamp(Y, 9, 1) - base).days:(pd.Timestamp(Y, 11, 1) - base).days], 1)     # Sep + Oct of Y (ends before the crop window of any rabi crop's late stages)
        if cfg["sow"][0] >= 11 or shift > 0:
            if pmso is not None:
                with np.errstate(invalid="ignore", divide="ignore"):
                    sm_anom = np.where(pmso > 1, (cur / pmso - 1) * 100, np.nan)
        else:                                  # Oct-sown rabi sorghum: only Sep + pre-sowing Oct is known before sowing - still inside the season, kept
            if pmso is not None:
                with np.errstate(invalid="ignore", divide="ignore"):
                    sm_anom = np.where(pmso > 1, (cur / pmso - 1) * 100, np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        wsi = np.where((etc > 0) & (ncount >= 0.8 * nd), np.maximum(0, etc - peff - s0) / etc, np.nan)
    c0, c1 = cfg["crit"]
    cw = slice(c0, min(c1, nd))
    txc = TX[:, cw]; tnc = TN[:, cw]
    okt = np.isfinite(txc).mean(1) >= 0.8
    heat_dd = np.where(okt, np.nansum(np.maximum(0, txc - cfg["thr"]), 1), np.nan)
    heat_days = np.where(okt, np.nansum(txc > cfg["thr"], 1), np.nan)
    okn = np.isfinite(tnc).mean(1) >= 0.8
    cold = np.where(okn, np.nansum(tnc < COLD_TMIN, 1), np.nan)
    wr = np.nansum(R, 1); wr[ncount < 0.8 * nd] = np.nan
    wt = np.nanmean(TX, 1); wt[np.isfinite(TX).mean(1) < 0.8] = np.nan
    return dict(wsi=wsi, heat_dd=heat_dd, heat_days=heat_days, cold_days=cold, excess_months=excess, sm_anom=sm_anom, win_rain=wr, win_tmax=wt,
                end=days[-1])


GW_SM = 0.3          # share of Sep + pre-sowing Oct effective rain stored as root-zone moisture at rabi sowing (assumption)


def crop_year_weather(IC, C, RM, GW, cname, Y, mask_after=None, irr_trunc=None):
    """all CropWX weather features of one crop for crop year Y, 753 districts (vectorised over the shift groups)."""
    m = IC["master"]
    sh = np.array([shift_days(cname, s) for s in m.state.values])
    out = {k: np.full(len(m), np.nan) for k in ("wsi", "heat_dd", "heat_days", "cold_days", "excess_months", "sm_anom", "win_rain", "win_tmax")}
    end = None
    for s in np.unique(sh):
        r = compute_window(IC, C, RM, cname, Y, int(s), mask_after=mask_after)
        if r is None:
            return None
        sel = sh == s
        for k in out:
            out[k][sel] = r[k][sel]
        end = r["end"] if end is None else max(end, r["end"])
    irr = irr_share_table(IC, cname, Y, irr_trunc)
    out["irr_share"] = irr
    out["wsi_rainfed_nogw"] = out["wsi"] * (1 - irr)
    out["wsi_rainfed"] = out["wsi"] * (1 - irr) + out["wsi"] * irr * GW * GW_WEIGHT
    out["end_date"] = end
    return out


def add_baseline_anoms(F, cname):
    """win_rain_anom (%), win_tmax_anom (C) vs the mean of the same crop window in the years < Y (>= 3)"""
    ys = sorted(F)
    for Y in ys:
        pr = [F[y]["win_rain"] for y in ys if y < Y and F[y] is not None]
        pt = [F[y]["win_tmax"] for y in ys if y < Y and F[y] is not None]
        if len(pr) >= 3:
            with np.errstate(invalid="ignore", divide="ignore"):
                mr = np.nanmean(np.stack(pr), 0); mt = np.nanmean(np.stack(pt), 0)
                F[Y]["win_rain_anom"] = np.where(mr > 5, (F[Y]["win_rain"] / mr - 1) * 100, np.nan); F[Y]["win_tmax_anom"] = F[Y]["win_tmax"] - mt
        else:
            F[Y]["win_rain_anom"] = np.full_like(F[Y]["win_rain"], np.nan); F[Y]["win_tmax_anom"] = np.full_like(F[Y]["win_rain"], np.nan)


# ── crop yields ──────────────────────────────────────────────────────────────────────────────────────────────────────
def load_crop_long():
    """(cy, lgd, crop, season_grp, area_ha, prod_t, area_wp) harmonised exactly like 01_crops (APY preferred; from 2020 UPAG where its foodgrain area is > 5 % larger)"""
    spec = importlib.util.spec_from_file_location("c01", Path(__file__).resolve().parent / "01_crops.py")
    c1 = importlib.util.module_from_spec(spec); spec.loader.exec_module(c1)
    st = {}
    apy = c1.load_apy(st); upag = c1.load_upag(st); upag = c1.check_upag_units(apy, upag, st)
    mg = set(districts().lgd)
    apy = apy[apy.lgd.isin(mg)].copy(); upag = upag[upag.lgd.isin(mg)].copy()
    for d in (apy, upag):
        d["lgd"] = d.lgd.astype(int)
    # source choice per (cy, lgd), as 01_crops.combine_sources
    fga = apy[apy.grp.isin(FG)].groupby(["cy", "lgd"]).area_ha.sum(); fgu = upag[upag.grp.isin(FG)].groupby(["cy", "lgd"]).area_ha.sum()
    idx = fga.index.union(fgu.index); a = fga.reindex(idx); u = fgu.reindex(idx)
    ha = set(zip(apy.cy, apy.lgd));
    has_a = pd.Series([(c, l) in ha for c, l in idx], index=idx)
    use_u = (~has_a) | ((idx.get_level_values("cy") >= 2020) & u.notna() & (u > 1.05 * a.fillna(0)))
    use_u = pd.Series(np.asarray(use_u), index=idx)
    out = []
    for nm, d, flag in (("APY", apy, False), ("UPAG", upag, True)):
        d = d[d.grp.isin(FG) & d.season_grp.isin(["kharif", "rabi"])].copy()
        k = pd.MultiIndex.from_arrays([d.cy, d.lgd])
        want = use_u.reindex(k).fillna(False).values
        d = d[want == flag]
        d["area_wp"] = d.area_ha.where(d.prod_t.notna())
        d["src"] = nm
        out.append(d)
    L = pd.concat(out, ignore_index=True)
    g = (L.groupby(["cy", "lgd", "crop", "season_grp"], as_index=False)
          .agg(area_ha=("area_ha", "sum"), prod_t=("prod_t", lambda s: s.sum(min_count=1)), area_wp=("area_wp", "sum"), src=("src", "first")))
    g["prod_t"] = g.prod_t.where(g.prod_t != 0)
    return g


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
AGG_FEATS = ["irr_share", "wsi", "wsi_rainfed", "wsi_rainfed_nogw", "heat_dd", "heat_days", "cold_days", "excess_months", "sm_anom", "win_rain_anom", "win_tmax_anom"]


def build_weather(C=None):
    """ICRISAT map, climate, and the CropWX weather features W[cname][Y] (dict of (753,) arrays) for all crops and crop years 2000-2024"""
    M = districts(); LG = M.lgd.values
    IC = build_icrisat(); mm = IC["master"]
    log("ICRISAT match:", mm.icr_match.value_counts().to_dict(), "median km (non-census)", round(float(mm.icr_km[mm.icr_match != "census"].median()), 1))
    C = C or load_climate(); RM = month_totals(C); log("climate loaded", {v: len(C[v]) for v in C})
    extra = pd.read_parquet(ART / "extra_district.parquet")[["lgd", "gw_stress_idx"]].astype({"lgd": int}).set_index("lgd")
    GW = extra.gw_stress_idx.reindex(LG).values
    GW = np.where(np.isfinite(GW), GW, np.nanmedian(GW))
    W = {}
    for cn in CROPS:
        F = {}
        for Y in CROP_YEARS:
            r = crop_year_weather(IC, C, RM, GW, cn, Y)
            if r is not None:
                F[Y] = r
        add_baseline_anoms(F, cn)
        W[cn] = F
        log(f"weather {cn}: {len(F)} years; mean wsi {np.nanmean([np.nanmean(f['wsi']) for f in F.values()]):.2f}, heat_dd {np.nanmean([np.nanmean(f['heat_dd']) for f in F.values()]):.1f}")
    return dict(IC=IC, C=C, RM=RM, GW=GW, W=W)


def trailing_weights(CYR, season):
    """area weights (lgd, cname) x year: mean area of the up-to-3 years before Y (years <= Y-1 only)"""
    S = CYR[CYR.season == season]
    A = S.pivot_table(index=["lgd", "cname"], columns="year", values="area", aggfunc="first").reindex(columns=CROP_YEARS)
    Wt = pd.DataFrame({Y: A[[y for y in range(Y - 3, Y) if y in A.columns]].mean(axis=1) if any(y in A.columns for y in range(Y - 3, Y)) else np.nan for Y in CROP_YEARS})
    return Wt.where(Wt > 0)


def aggregate_district(season, Y, Wy, Wt, fgw=None):
    """district aggregates for one season/year: Wy = {cname: feature dict of (753,) arrays}; Wt = trailing weights.  Returns DataFrame indexed by lgd."""
    LG = districts().lgd.values
    w = Wt[Y].dropna()
    if w.empty:
        return None
    wy = w.reset_index(); wy.columns = ["lgd", "cname", "w"]
    fdf = pd.concat([pd.DataFrame({"lgd": LG, **{k: F[k] for k in AGG_FEATS}}).assign(cname=cn) for cn, F in Wy.items()], ignore_index=True)
    j = wy.merge(fdf, on=["lgd", "cname"], how="left")
    res = {}
    for k in AGG_FEATS:
        ok = j[k].notna()
        res[f"cwx_{k}"] = (j.w * j[k]).where(ok).groupby(j.lgd).sum(min_count=1) / j.w.where(ok).groupby(j.lgd).sum(min_count=1)
    R = pd.DataFrame(res)
    R["cwx_area_w_total"] = j.groupby("lgd").w.sum()
    R["cwx_top_crop_share"] = j.groupby("lgd").w.max() / R["cwx_area_w_total"]
    for cn, tag in (("Wheat_rabi", "wheat"), ("Rice_kharif", "rice"), ("Gram_rabi", "gram")):
        if cn in Wy:
            jj = j[j.cname == cn].set_index("lgd")
            R[f"cwx_{tag}_share"] = (jj.w / R["cwx_area_w_total"]).reindex(R.index).fillna(0.0)
            for k in ("heat_dd", "irr_share", "wsi"):
                R[f"cwx_{tag}_{k}"] = jj[k].reindex(R.index)
    if fgw is not None:
        R["cwx_cover"] = (R["cwx_area_w_total"] / pd.Series(fgw).reindex(R.index)).clip(upper=1.0)
    R["season"] = season; R["year"] = Y
    return R.reset_index()


def main():
    M = districts(); LG = M.lgd.values
    BW = build_weather(); IC, C, RM, GW, W = BW["IC"], BW["C"], BW["RM"], BW["GW"], BW["W"]
    # ---- crop yields
    cl = load_crop_long(); log("crop long rows", len(cl))
    cl["lgd"] = cl.lgd.astype(int); cl["cy"] = cl.cy.astype(int)
    rows = []
    state = M.set_index("lgd").state
    for cn, cfg in CROPS.items():
        d = cl[(cl.crop == cfg["apy"]) & (cl.season_grp == cfg["season"])].copy()
        d["yield_t_ha"] = d.prod_t / d.area_wp.where(d.area_wp > 0)
        d = d[(d.area_ha >= MIN_AREA_CROP)]
        d.loc[d.yield_t_ha > 12, "yield_t_ha"] = np.nan
        piv = d.pivot_table(index="lgd", columns="cy", values="yield_t_ha", aggfunc="first").reindex(columns=range(1997, 2025))
        dev = pd.DataFrame({l: {Y: trailing_dev(piv.loc[l].to_dict(), Y) for Y in CROP_YEARS} for l in piv.index}).T      # lgd x year
        base = d[d.cy.isin(CROP_YEARS)][["lgd", "cy", "area_ha", "yield_t_ha", "src"]].rename(columns={"cy": "year", "area_ha": "area", "src": "source"})
        base["ydev_crop"] = [dev.at[l, y] if l in dev.index else np.nan for l, y in zip(base.lgd, base.year)]
        base["prev_ydev_crop"] = [dev.at[l, y - 1] if (l in dev.index and (y - 1) in dev.columns) else np.nan for l, y in zip(base.lgd, base.year)]
        fr = []
        for Y, f in W[cn].items():
            fr.append(pd.DataFrame({"lgd": LG, "year": Y, **{k: f[k] for k in ("irr_share", "wsi", "wsi_rainfed", "wsi_rainfed_nogw", "heat_dd", "heat_days", "cold_days", "excess_months", "sm_anom", "win_rain_anom", "win_tmax_anom")}}))
        base = base.merge(pd.concat(fr, ignore_index=True), on=["lgd", "year"], how="inner")
        base["crop"] = cfg["apy"]; base["season"] = cfg["season"]; base["cname"] = cn
        rows.append(base)
    CYR = pd.concat(rows, ignore_index=True)
    CYR["state"] = CYR.lgd.map(state)
    CYR.to_parquet(ART / "cropwx_crop_year.parquet", index=False)
    log("cropwx_crop_year", CYR.shape, "rows with ydev", int(CYR.ydev_crop.notna().sum()))

    # ---- district x season x year aggregates (area weights from years <= Y-1)
    out = []
    for season in ("kharif", "rabi"):
        Wt = trailing_weights(CYR, season)
        fg = cl[cl.season_grp == season].groupby(["lgd", "cy"]).area_ha.sum()
        cns = [c for c in CROPS if CROPS[c]["season"] == season]
        for Y in CROP_YEARS:
            Wy = {cn: W[cn][Y] for cn in cns if Y in W[cn]}
            fgw = None
            if Y - 1 in CROP_YEARS:
                fgw = {l: np.nanmean([fg.get((l, y), np.nan) for y in range(Y - 3, Y)]) for l in Wt[Y].dropna().index.get_level_values("lgd").unique()}
            R = aggregate_district(season, Y, Wy, Wt, fgw)
            if R is not None:
                out.append(R)
    DYR = pd.concat(out, ignore_index=True)
    DYR.to_parquet(ART / "cropwx_district_year.parquet", index=False)
    log("cropwx_district_year", DYR.shape)

    # ---- coverage self-check
    for season in ("kharif", "rabi"):
        fgs = cl[cl.season_grp == season]
        ch = [CROPS[c]["apy"] for c in CROPS if CROPS[c]["season"] == season]
        for yr in (2010, 2018, 2022):
            t = fgs[fgs.cy == yr]; log(f"coverage {season} {yr}: chosen crops {t[t.crop.isin(ch)].area_ha.sum() / t.area_ha.sum():.3f} of national season foodgrain area")
    # full-year coverage table (EVAL_PLAN s.3.1: chosen crops >= 85 % of national season foodgrain area), written for the report
    import json
    cov = {}
    for season in ("kharif", "rabi"):
        fgs = cl[cl.season_grp == season]; ch = [CROPS[c]["apy"] for c in CROPS if CROPS[c]["season"] == season]
        tot = fgs.groupby("cy").area_ha.sum(); sel = fgs[fgs.crop.isin(ch)].groupby("cy").area_ha.sum()
        by = (sel / tot).dropna()
        cov[season] = dict(crops=ch, by_year={int(k): round(float(v), 4) for k, v in by.items() if 2000 <= k <= 2024},
                           min=float(by[(by.index >= 2000) & (by.index <= 2024)].min()), mean=float(by[(by.index >= 2000) & (by.index <= 2024)].mean()),
                           min_year_from_2003=float(by[(by.index >= 2003) & (by.index <= 2024)].min()),
                           uncovered_top_crops_2018=fgs[(fgs.cy == 2018) & ~fgs.crop.isin(ch)].groupby("crop").area_ha.sum().sort_values(ascending=False).head(6).round(0).to_dict())
    (ART / "benchmarks").mkdir(exist_ok=True)
    (ART / "benchmarks" / "cropwx_coverage.json").write_text(json.dumps(cov, indent=1))
    selfcheck(IC, C, RM, GW, W)
    log("done")


def selfcheck(IC, C, RM, GW, W, n=14):
    """leakage self-check: recompute sampled (crop, Y) with (i) all weather after the end of the crop cycle masked, (ii) irrigated-share years >= Y blanked -> identical features"""
    rng = np.random.default_rng(5); names = list(CROPS); bad = 0; tested = 0
    for _ in range(n):
        cn = names[rng.integers(len(names))]; Y = int(rng.integers(2005, 2025))
        ref = W[cn].get(Y)
        if ref is None:
            continue
        r = crop_year_weather(IC, C, RM, GW, cn, Y, mask_after=ref["end_date"], irr_trunc=Y)
        for k in ("wsi", "wsi_rainfed", "heat_dd", "cold_days", "excess_months", "sm_anom", "irr_share", "win_rain", "win_tmax"):
            a, b = ref[k], r[k]; tested += 1
            if not np.allclose(a, b, equal_nan=True, atol=1e-6):
                bad += 1; log(f"  LEAK? {cn} {Y} {k}: max diff {np.nanmax(np.abs(a - b)):.4f}")
    log(f"selfcheck (cycle-end masking + static inputs truncated at Y-1): {tested} comparisons, {bad} differences")
    if bad:
        raise SystemExit("leakage self-check FAILED")


if __name__ == "__main__":
    main()
