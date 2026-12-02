"""18_bench_openmeteo.py - 7-day rain / tmax outlook from ECMWF (IFS, AIFS) via Open-Meteo, hindcast benchmark (EVAL_PLAN section 12).

Forecast reconstruction: Open-Meteo Previous Runs API, hourly `<var>_previous_day<k>` (k = 1..7) = value for a valid time as predicted
k days before. The 7-day forecast issued on start date D (D = 1st / 16th of a month) takes day D+k from `previous_day<k>`.
  rain  : IMD rain day d = 24 h to 08:30 IST = 03:00 UTC of d. Open-Meteo hourly precipitation is stamped at the END of the hour,
          so IMD day d = stamps (d-1) 04Z .. d 03Z (24 values). Primary alignment = IMD days D+1..D+7.
          Sensitivity: the same forecast block compared with IMD days shifted by -1 and +1 day.
  tmax  : IMD tmax day taken as the IST calendar day d (stamps (d-1) 19Z .. d 18Z, a 30-minute approximation of 18:30Z).
          Sensitivity: tmax over the rain-day window (04Z..03Z).
Truth 1: IMD district-mean daily series (artifacts/_climate_cache, built by 02_climate.py) vs a POINT forecast at the district centroid
(a point-vs-area mismatch: stated). Truth 2: ERA5 (Open-Meteo archive, hourly, same centroids, same aggregation), reported separately.
Baselines: climatology (same 7-day window, IMD 2000-2023; daily metrics use +-7 day window), persistence (IMD days D-6..D).

Everything fetched is cached (gzip json) under artifacts/_om_cache/. A ledger (_ledger.jsonl) tracks call-equivalents (X-RateLimit-Cost header).
Hard caps: rolling 60 s, rolling 1 h and rolling 24 h; a 429 other than the per-minute one stops the run (never worked around).
Districts are processed in a FIXED state-stratified random order (seed 11) in batches of BS; a later run with a larger --n-districts
(or 753) resumes from cache.

Usage:  python pipeline/18_bench_openmeteo.py --fetch --n-districts 120   (network; run in background)
        python pipeline/18_bench_openmeteo.py                              (evaluate from cache only)
"""
from __future__ import annotations
import argparse, datetime as dt, gzip, hashlib, json, math, os, sys, threading, time, warnings, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np, pandas as pd
from scipy.stats import spearmanr
from common import ART, districts

CACHE = ART / "_om_cache"
CLIM_CACHE = ART / "_climate_cache"
OUT_JSON = ART / "benchmarks" / "openmeteo_forecast.json"
OUT_MD = ART / "reports" / "18_bench_openmeteo.md"
LEDGER = CACHE / "_ledger.jsonl"
UA = "research-client"
SEED, NBOOT = 11, 1000
BS = 20                                   # districts per batch (cache granularity)
WET_MM, DRY_MM = 35.0, 3.5
QC_MIN_MM = 100.0
QC_RATIO = 3.0        # integrity screen (added after inspecting results: one AIFS run, init 2025-08-01, is stored cumulatively): drop a (model, start) whose district-median 7-day rain total is > 3x the ERA5 district-median total and > 100 mm
QC_ON = True
QC_STATS = {}
MONSOON = (6, 7, 8, 9)
CLIM_YEARS = range(2000, 2024)
MODELS = {"IFS": "ecmwf_ifs025", "AIFS": "ecmwf_aifs025_single"}
PREV_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
ERA_URL = "https://archive-api.open-meteo.com/v1/archive"
CUST_PREV_URL = "https://customer-previous-runs-api.open-meteo.com/v1/forecast"
CUST_ERA_URL = "https://customer-archive-api.open-meteo.com/v1/archive"
KEY_ENV = "open_met_key"          # variable NAME in .env; the value is never printed, logged, cached or written to any output
KEY = ""                          # filled in main() from the environment at run time
MIN_REMAINING = 300000.0          # with a key: stop if the plan's X-RateLimit-Remaining falls below this (leave headroom for the product)
VARS14 = [f"precipitation_previous_day{k}" for k in range(1, 8)] + [f"temperature_2m_previous_day{k}" for k in range(1, 8)]
ERA_START, ERA_END = dt.date(2024, 5, 24), dt.date(2025, 10, 24)
CAPS = {"minute": 400.0, "hour": 4000.0, "day": 7950.0}        # call-equivalents; free tier is 600 / 5000 / 10000
PRIOR_USED_TODAY = 80.0                                         # manual probes made before the ledger existed (generous)
ATTRIBUTION = ["Weather data by Open-Meteo.com (https://open-meteo.com)",
               "ECMWF IFS and AIFS open data, CC BY 4.0 (European Centre for Medium-Range Weather Forecasts)",
               "ERA5: Generated using Copernicus Climate Change Service information (ECMWF reanalysis), via Open-Meteo"]

master = districts().reset_index(drop=True)
LGDS = master.lgd.values


def redact(x) -> str:
    x = str(x)
    return x.replace(KEY, "***") if KEY else x


def log(*a):
    print(f"[{time.strftime('%H:%M:%S')}]", *[redact(i) for i in a], flush=True)


# ------------------------------------------------------------------ sample / plan
def fixed_order() -> np.ndarray:
    """All 753 district indices in a fixed state-stratified random order: any prefix is ~proportionally stratified by state."""
    rng = np.random.default_rng(SEED)
    keys = np.zeros(len(master))
    for st, idx in master.groupby("state").indices.items():
        idx = np.array(idx)
        perm = rng.permutation(len(idx))
        u = rng.uniform()
        keys[idx[perm]] = (np.arange(len(idx)) + u) / len(idx)
    return np.argsort(keys, kind="stable")


def start_dates(model: str) -> list[dt.date]:
    out = []
    first = dt.date(2024, 6, 1) if model == "IFS" else dt.date(2025, 3, 1)       # AIFS: day-7 archive complete from 24 Feb 2025
    for y in (2024, 2025):
        for m in range(1, 13):
            for d in (1, 16):
                s = dt.date(y, m, d)
                if first <= s <= dt.date(2025, 10, 16):
                    out.append(s)
    return out


def month_ranges(model: str):
    """One request per month covering both start dates (1st .. 16th+7 = 23rd): cheaper than two separate calls."""
    ms = sorted({(s.year, s.month) for s in start_dates(model)})
    return [(dt.date(y, m, 1), dt.date(y, m, 23)) for y, m in ms]


def est_cost(kind: str, n: int, days: int) -> float:
    if kind == "prev":
        return n * max(1.0, len(VARS14) / 10) * max(1.0, days / 14)
    return n * max(1.0, days / 70.0)          # ERA5 hourly 2 variables (measured: 509 d -> 7.3 per location; 214 d -> 3.06)


def plan_cost_per_district() -> float:
    c = 0.0
    for m in MODELS:
        for a, b in month_ranges(m):
            c += est_cost("prev", 1, (b - a).days + 1)
    c += est_cost("era", 1, (ERA_END - ERA_START).days + 1)
    return c


# ------------------------------------------------------------------ http + ledger + cache
def ledger_rows():
    if not LEDGER.exists():
        return []
    return [json.loads(l) for l in LEDGER.read_text().splitlines() if l.strip()]


def used_within(sec: float) -> float:
    now = time.time()
    return sum(r["cost"] for r in ledger_rows() if now - r["t"] <= sec)


def wait_for_budget(cost: float):
    """Block until the rolling-minute / rolling-hour caps allow `cost`; raise StopRun if the rolling-day cap would be exceeded."""
    while True:
        rows = ledger_rows()
        now = time.time()
        d = PRIOR_USED_TODAY + sum(r["cost"] for r in rows if now - r["t"] <= 86400) + _state["inflight"]
        if d + cost > CAPS["day"]:
            raise StopRun(f"daily cap {CAPS['day']} would be exceeded (used {d:.0f} in rolling 24 h, request ~{cost:.0f})")
        wait = 0.0
        for win, cap in ((60, CAPS["minute"]), (3600, CAPS["hour"])):
            inwin = sorted((r["t"], r["cost"]) for r in rows if now - r["t"] <= win)
            tot = sum(c for _, c in inwin) + _state["inflight"]
            if tot + cost > cap:
                # time until enough old entries age out
                acc, need = tot, tot + cost - cap
                for t, c in inwin:
                    acc -= c
                    wait = max(wait, t + win - now + 1)
                    if tot - acc >= need:
                        break
        if wait <= 0:
            return
        log(f"pacing: sleeping {wait:.0f}s (caps minute/hour)")
        time.sleep(min(wait, 120))


class StopRun(Exception):
    pass


def http_json(url: str):
    last = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url + (f"&apikey={KEY}" if KEY else ""), headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=180) as f:
                body = json.loads(f.read())
                hdr = {k: v for k, v in f.headers.items() if k.lower().startswith("x-ratelimit")}
                return body, float(f.headers.get("X-RateLimit-Cost", "nan")), hdr
        except urllib.error.HTTPError as e:
            msg = redact(e.read().decode("utf8", "ignore")[:300])
            if e.code == 429:
                if ("inute" in msg or KEY) and attempt < 3:
                    log("429 minutely limit, waiting 70 s:", msg[:120])
                    time.sleep(70)
                    continue
                raise StopRun(f"HTTP 429: {msg}")
            if e.code >= 500 and attempt < 3:
                time.sleep(10 * (attempt + 1)); last = e; continue
            raise RuntimeError(f"HTTP {e.code}: {msg}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(redact(f"network failure: {last}"))


_lock = threading.Lock()
_state = {"stop": None, "inflight": 0.0}


def cache_path(kind: str, model: str, a: dt.date, b: dt.date, bi: int) -> Path:
    return CACHE / kind / f"{model}_{a:%Y%m%d}_{b:%Y%m%d}_b{bi:03d}_n{BS}.json.gz"


def fetch_one(kind: str, model: str, a: dt.date, b: dt.date, bi: int, idx: np.ndarray):
    p = cache_path(kind, model, a, b, bi)
    if p.exists():
        return False
    lat = ",".join(f"{master.centroid_lat.values[i]:.4f}" for i in idx)
    lon = ",".join(f"{master.centroid_lon.values[i]:.4f}" for i in idx)
    days = (b - a).days + 1
    if kind == "prev":
        url = f"{CUST_PREV_URL if KEY else PREV_URL}?latitude={lat}&longitude={lon}&hourly={','.join(VARS14)}&models={MODELS[model]}&start_date={a}&end_date={b}&timezone=GMT"
        cost_est = est_cost("prev", len(idx), days)
    else:
        url = f"{CUST_ERA_URL if KEY else ERA_URL}?latitude={lat}&longitude={lon}&hourly=precipitation,temperature_2m&models=era5&start_date={a}&end_date={b}&timezone=GMT"
        cost_est = est_cost("era", len(idx), days)
    with _lock:
        wait_for_budget(cost_est)
        _state["inflight"] += cost_est
    try:
        body, cost, hdr = http_json(url)
    finally:
        with _lock:
            _state["inflight"] -= cost_est
    if KEY and "X-RateLimit-Remaining" in hdr and float(hdr["X-RateLimit-Remaining"]) < MIN_REMAINING:
        _state["stop"] = f"plan remaining {hdr['X-RateLimit-Remaining']} below reserve {MIN_REMAINING:.0f}"
    if not isinstance(body, list):
        body = [body]
    if len(body) != len(idx):
        raise RuntimeError(f"response has {len(body)} locations, expected {len(idx)}")
    if not math.isfinite(cost):
        cost = cost_est
    rec = {"meta": {"kind": kind, "model": model, "start": str(a), "end": str(b), "batch": bi, "lgd": [int(LGDS[i]) for i in idx],
                    "cost": cost, "est_cost": cost_est, "fetched_utc": dt.datetime.utcnow().isoformat(timespec="seconds")},
           "data": [{"hourly": x["hourly"]} for x in body]}
    p.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(p, "wt", encoding="utf8") as f:
        json.dump(rec, f)
    with _lock:
        with open(LEDGER, "a") as f:
            f.write(json.dumps({"t": time.time(), "cost": cost, "kind": kind, "model": model, "start": str(a), "n_loc": len(idx), "days": days,
                                "est_cost": cost_est, "key": bool(KEY), "remaining": hdr.get("X-RateLimit-Remaining")}) + "\n")
    return True


def run_fetch(n_districts: int, workers: int = 1):
    order = fixed_order()
    nb = math.ceil(n_districts / BS)
    log(f"fetch: {nb} batches x {BS} districts; planned cost/district {plan_cost_per_district():.1f}; ledger rolling-24h used {used_within(86400):.0f}; "
        f"hosts: {'customer (api key from env ' + KEY_ENV + ')' if KEY else 'free'}; workers {workers}")
    tasks = []
    for bi in range(nb):
        idx = order[bi * BS:(bi + 1) * BS]
        for model in MODELS:
            for a, b in month_ranges(model):
                tasks.append(("prev", model, a, b, bi, idx))
        tasks.append(("era5", "ERA5", ERA_START, ERA_END, bi, idx))
    tasks = [t for t in tasks if not cache_path(t[0], t[1], t[2], t[3], t[4]).exists()]
    log(f"{len(tasks)} uncached requests")
    err = {"msg": None}

    def work(t):
        if _state["stop"] or err["msg"]:
            return
        try:
            if fetch_one(*t):
                log(f"batch {t[4]} {t[1]} {t[2]}..{t[3]} ok")
        except StopRun as e:
            _state["stop"] = str(e)
        except Exception as e:  # noqa  (no retry loops: record and stop; the cache lets a re-run resume)
            err["msg"] = redact(e)
            log("ERROR (stopping):", redact(e))

    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(work, tasks))
    log(f"done; rolling-24h used {used_within(86400):.0f}; stop={_state['stop']} err={err['msg']}")
    return _state["stop"] or err["msg"]


# ------------------------------------------------------------------ load cached hourly -> daily forecast arrays
def load_file(kind, model, a, b, bi):
    p = cache_path(kind, model, a, b, bi)
    if not p.exists():
        return None
    with gzip.open(p, "rt", encoding="utf8") as f:
        return json.load(f)


def hourly_matrix(rec, var):
    return np.array([[np.nan if v is None else v for v in loc["hourly"][var]] for loc in rec["data"]], float)


def complete_batches(max_batches):
    """Batches (in fixed order) for which every IFS, AIFS and ERA5 file is cached."""
    out = []
    for bi in range(max_batches):
        ok = all(cache_path("prev", m, a, b, bi).exists() for m in MODELS for a, b in month_ranges(m)) and cache_path("era5", "ERA5", ERA_START, ERA_END, bi).exists()
        if not ok:
            break
        out.append(bi)
    return out


def day_windows(base):
    """Return index arrays (7,24) for rain-day windows and IST-day windows for leads 1..7, given base = hour index of D 00Z."""
    rain = np.array([np.arange(base + (k - 1) * 24 + 4, base + k * 24 + 4) for k in range(1, 8)])
    ist = np.array([np.arange(base + (k - 1) * 24 + 19, base + k * 24 + 19) for k in range(1, 8)])
    return rain, ist


def build_forecasts(batches, order):
    """fc[model][start] = dict(rain (n,7), tmax (n,7) IST-day max, tmax03 (n,7) rain-window max). Rows follow `batches` x BS order."""
    fc = {m: {s: {"rain": [], "tmax": [], "tmax03": []} for s in start_dates(m)} for m in MODELS}
    raw_keep = {}
    for m in MODELS:
        for a, b in month_ranges(m):
            starts = [s for s in start_dates(m) if (s.year, s.month) == (a.year, a.month)]
            per_batch = []
            for bi in batches:
                rec = load_file("prev", m, a, b, bi)
                R = {k: hourly_matrix(rec, f"precipitation_previous_day{k}") for k in range(1, 8)}
                T = {k: hourly_matrix(rec, f"temperature_2m_previous_day{k}") for k in range(1, 8)}
                per_batch.append((R, T))
                if bi == batches[0] and a == month_ranges(m)[-1][0]:
                    raw_keep[m] = (rec, a)
            for s in starts:
                base = (s - a).days * 24
                rw, iw = day_windows(base)
                for R, T in per_batch:
                    n = R[1].shape[0]
                    rain = np.full((n, 7), np.nan); tmx = np.full((n, 7), np.nan); tmx3 = np.full((n, 7), np.nan)
                    for k in range(1, 8):
                        x = R[k][:, rw[k - 1]]
                        rain[:, k - 1] = np.where(np.isnan(x).any(1), np.nan, x.sum(1))
                        y = T[k][:, iw[k - 1]]
                        tmx[:, k - 1] = np.where(np.isnan(y).any(1), np.nan, y.max(1))
                        y3 = T[k][:, rw[k - 1]]
                        tmx3[:, k - 1] = np.where(np.isnan(y3).any(1), np.nan, y3.max(1))
                    fc[m][s]["rain"].append(rain); fc[m][s]["tmax"].append(tmx); fc[m][s]["tmax03"].append(tmx3)
    for m in fc:
        for s in fc[m]:
            for k in fc[m][s]:
                fc[m][s][k] = np.concatenate(fc[m][s][k]) if fc[m][s][k] else np.zeros((0, 7))
    return fc, raw_keep


def build_era5(batches):
    """era[start] = dict(rain (n,7), tmax (n,7), tmax03, p_rain (n,) persistence 7d total, p_tmax (n,))."""
    R, T = [], []
    for bi in batches:
        rec = load_file("era5", "ERA5", ERA_START, ERA_END, bi)
        R.append(hourly_matrix(rec, "precipitation")); T.append(hourly_matrix(rec, "temperature_2m"))
    R = np.concatenate(R); T = np.concatenate(T)
    out = {}
    for m in MODELS:
        for s in start_dates(m):
            if s in out:
                continue
            base = (s - ERA_START).days * 24
            rw, iw = day_windows(base)
            rain = np.stack([R[:, rw[k]].sum(1) for k in range(7)], 1)
            tmx = np.stack([T[:, iw[k]].max(1) for k in range(7)], 1)
            tmx3 = np.stack([T[:, rw[k]].max(1) for k in range(7)], 1)
            pr = R[:, base + 3 - 167:base + 3 + 1].sum(1)            # IMD-style days D-6..D (04Z D-7 .. 03Z D)
            pt = np.stack([T[:, base - j * 24 - 5: base - j * 24 + 19].max(1) for j in range(7)], 1).mean(1)   # IST days D-6..D
            out[s] = {"rain": rain, "tmax": tmx, "tmax03": tmx3, "p_rain": pr, "p_tmax": pt}
    return out


# ------------------------------------------------------------------ observed (IMD) truth
class Obs:
    def __init__(self, var):
        parts = []
        for f in sorted(CLIM_CACHE.glob(f"{var}_*.npz")):
            z = np.load(f, allow_pickle=True)
            parts.append(pd.DataFrame(z["daily"].T, index=pd.to_datetime(z["time"]), columns=LGDS))
        df = pd.concat(parts).sort_index()
        df = df[~df.index.duplicated(keep="last")]
        self.dates = df.index
        self.M = df.values.astype(float)
        self.pos = {d.date(): i for i, d in enumerate(df.index)}
        self.last = df.index[-1].date()

    def row(self, d: dt.date):
        i = self.pos.get(d)
        return None if i is None else self.M[i]

    def days(self, d0: dt.date, n: int, cols):
        rows = [self.row(d0 + dt.timedelta(days=j)) for j in range(n)]
        if any(r is None for r in rows):
            return None
        return np.stack([r[cols] for r in rows], 1)          # (n, nd)

    def clim_weekly(self, s: dt.date, cols, agg):
        """(years, n) of agg over the 7-day window D+1..D+7 in the same calendar position, CLIM_YEARS."""
        out = []
        for y in CLIM_YEARS:
            try:
                a = dt.date(y, s.month, s.day) + dt.timedelta(days=1)
            except ValueError:
                continue
            w = self.days(a, 7, cols)
            if w is not None:
                out.append(agg(w, axis=1))
        return np.array(out)

    def clim_daily(self, d: dt.date, cols, half=7):
        """mean over CLIM_YEARS and +-half days of the same calendar day."""
        acc = []
        for y in CLIM_YEARS:
            try:
                c = dt.date(y, d.month, d.day)
            except ValueError:
                continue
            w = self.days(c - dt.timedelta(days=half), 2 * half + 1, cols)
            if w is not None:
                acc.append(np.nanmean(w, 1))
        return np.nanmean(np.array(acc), 0)


# ------------------------------------------------------------------ metrics
def sp(a, b):
    m = np.isfinite(a) & np.isfinite(b)
    return float(spearmanr(a[m], b[m])[0]) if m.sum() > 10 else float("nan")


def nm(x):
    return float(np.nanmean(x))


def spell_counts(f, o, thr, above):
    m = np.isfinite(f) & np.isfinite(o)
    fe, oe = (f[m] >= thr, o[m] >= thr) if above else (f[m] < thr, o[m] < thr)
    return np.array([(fe & oe).sum(), (fe & ~oe).sum(), (~fe & oe).sum(), (~fe & ~oe).sum()], float)     # TP FP FN TN


def per_start_record(s, f_rain, f_tmax, f_tmax03, truth, clim_rain, clim_med, clim_daily_r, clim_tmax, clim_daily_t, pers_r, pers_t, shifts=None):
    """truth = dict(rain (n,7), tmax (n,7), tmax03 optional). All arrays over the same districts."""
    fw = f_rain.sum(1); ow = truth["rain"].sum(1)
    rec = {"start": s, "n": int(np.isfinite(fw + ow).sum())}
    rec["rain"] = {"mf": nm(np.abs(fw - ow)), "mc": nm(np.abs(clim_rain - ow)), "mcm": nm(np.abs(clim_med - ow)), "mp": nm(np.abs(pers_r - ow)),
                   "rho": sp(fw, ow), "rho_clim": sp(clim_rain, ow), "bias": nm(fw - ow), "obs_mean": nm(ow), "fc_mean": nm(fw),
                   "wet": spell_counts(fw, ow, WET_MM, True), "dry": spell_counts(fw, ow, DRY_MM, False)}
    rec["rain_lead"] = {"mf": np.array([nm(np.abs(f_rain[:, k] - truth["rain"][:, k])) for k in range(7)]),
                        "mc": np.array([nm(np.abs(clim_daily_r[:, k] - truth["rain"][:, k])) for k in range(7)]),
                        "bias": np.array([nm(f_rain[:, k] - truth["rain"][:, k]) for k in range(7)])}
    tf = f_tmax.mean(1); to = truth["tmax"].mean(1)
    rec["tmax"] = {"mf": nm(np.abs(tf - to)), "mc": nm(np.abs(clim_tmax - to)), "mp": nm(np.abs(pers_t - to)), "rho": sp(tf, to), "bias": nm(tf - to),
                   "obs_mean": nm(to), "fc_mean": nm(tf)}
    rec["tmax_lead"] = {"mf": np.array([nm(np.abs(f_tmax[:, k] - truth["tmax"][:, k])) for k in range(7)]),
                        "mc": np.array([nm(np.abs(clim_daily_t[:, k] - truth["tmax"][:, k])) for k in range(7)]),
                        "bias": np.array([nm(f_tmax[:, k] - truth["tmax"][:, k]) for k in range(7)])}
    if "tmax03" in truth or f_tmax03 is not None:
        t3 = f_tmax03.mean(1)
        rec["tmax_alt03"] = {"mf": nm(np.abs(t3 - to)), "bias": nm(t3 - to)}
    if shifts:
        rec["shift"] = {str(k): {"mf": nm(np.abs(fw - v)), "mc": nm(np.abs(clim_rain - v)), "rho": sp(fw, v)} for k, v in shifts.items()}
    return rec


# ------------------------------------------------------------------ bootstrap helpers
class Boot:
    def __init__(self, n):
        rng = np.random.default_rng(SEED)
        self.picks = rng.integers(0, n, (NBOOT, n)) if n else None
        self.n = n

    def ci(self, fn):
        """fn maps index array -> float; returns [p5, p95]."""
        if not self.n:
            return [None, None]
        r = np.array([fn(p) for p in self.picks])
        return [float(np.nanpercentile(r, 5)), float(np.nanpercentile(r, 95))]


def agg_skill(recs, key="rain", f="mf", c="mc"):
    mf = np.array([r[key][f] for r in recs]); mc = np.array([r[key][c] for r in recs])
    pt = 1 - np.nanmean(mf) / np.nanmean(mc)
    b = Boot(len(recs))
    ci = b.ci(lambda p: 1 - np.nanmean(mf[p]) / np.nanmean(mc[p]))
    return float(pt), ci


def rates(counts_list):
    c = np.sum(counts_list, 0)
    tp, fp, fn, tn = c
    return {"n_obs_events": int(tp + fn), "n_fcst_events": int(tp + fp), "hit_rate": float(tp / (tp + fn)) if tp + fn else None,
            "false_alarm_ratio": float(fp / (tp + fp)) if tp + fp else None, "false_alarm_rate": float(fp / (fp + tn)) if fp + tn else None}


def rate_ci(recs, key, which):
    arr = np.array([r["rain"][key] for r in recs])
    b = Boot(len(recs))
    def fn(p):
        tp, fp, fn_, tn = arr[p].sum(0)
        if which == "hit":
            return tp / (tp + fn_) if tp + fn_ else np.nan
        if which == "far":
            return fp / (fp + tn) if fp + tn else np.nan
    return b.ci(fn)


def mean_ci(vals):
    v = np.array(vals, float)
    b = Boot(len(v))
    return float(np.nanmean(v)), b.ci(lambda p: np.nanmean(v[p]))


def summarize(recs):
    """recs: list of per-start records for one season/model/truth."""
    if not recs:
        return {"n_starts": 0}
    out = {"n_starts": len(recs), "starts": [str(r["start"]) for r in recs], "n_district_starts": int(sum(r["n"] for r in recs))}
    R = {}
    R["mae_mm"] = nm([r["rain"]["mf"] for r in recs]); R["mae_clim_mm"] = nm([r["rain"]["mc"] for r in recs])
    R["mae_clim_median_mm"] = nm([r["rain"]["mcm"] for r in recs]); R["mae_persistence_mm"] = nm([r["rain"]["mp"] for r in recs])
    R["mae_skill_vs_clim"], R["mae_skill_vs_clim_ci90"] = agg_skill(recs, "rain", "mf", "mc")
    R["mae_skill_vs_clim_median"], R["mae_skill_vs_clim_median_ci90"] = agg_skill(recs, "rain", "mf", "mcm")
    R["mae_skill_vs_persistence"], R["mae_skill_vs_persistence_ci90"] = agg_skill(recs, "rain", "mf", "mp")
    R["spearman_mean_over_starts"], R["spearman_ci90"] = mean_ci([r["rain"]["rho"] for r in recs])
    R["spearman_clim_mean_over_starts"] = nm([r["rain"]["rho_clim"] for r in recs])
    R["bias_mm"], R["bias_ci90"] = mean_ci([r["rain"]["bias"] for r in recs])
    R["obs_mean_mm"] = nm([r["rain"]["obs_mean"] for r in recs]); R["fcst_mean_mm"] = nm([r["rain"]["fc_mean"] for r in recs])
    R["wet_spell_ge35mm"] = rates([r["rain"]["wet"] for r in recs])
    R["wet_spell_ge35mm"]["hit_rate_ci90"] = rate_ci(recs, "wet", "hit"); R["wet_spell_ge35mm"]["false_alarm_rate_ci90"] = rate_ci(recs, "wet", "far")
    R["dry_spell_lt3p5mm"] = rates([r["rain"]["dry"] for r in recs])
    R["dry_spell_lt3p5mm"]["hit_rate_ci90"] = rate_ci(recs, "dry", "hit"); R["dry_spell_lt3p5mm"]["false_alarm_rate_ci90"] = rate_ci(recs, "dry", "far")
    lead = []
    for k in range(7):
        mf = np.array([r["rain_lead"]["mf"][k] for r in recs]); mc = np.array([r["rain_lead"]["mc"][k] for r in recs])
        b = Boot(len(recs))
        lead.append({"lead_day": k + 1, "mae_mm": float(np.nanmean(mf)), "mae_clim_mm": float(np.nanmean(mc)),
                     "mae_skill_vs_clim": float(1 - np.nanmean(mf) / np.nanmean(mc)),
                     "mae_skill_vs_clim_ci90": b.ci(lambda p: 1 - np.nanmean(mf[p]) / np.nanmean(mc[p])),
                     "bias_mm": float(np.nanmean([r["rain_lead"]["bias"][k] for r in recs]))})
    R["by_lead_day"] = lead
    if "shift" in recs[0]:
        sh = {}
        for k in recs[0]["shift"]:
            mf = np.array([r["shift"][k]["mf"] for r in recs]); mc = np.array([r["shift"][k]["mc"] for r in recs])
            sh[k] = {"mae_mm": float(np.nanmean(mf)), "mae_skill_vs_clim": float(1 - np.nanmean(mf) / np.nanmean(mc)),
                     "spearman": float(np.nanmean([r["shift"][k]["rho"] for r in recs]))}
        R["one_day_shift_sensitivity"] = sh
    out["rain_7d"] = R
    T = {}
    T["mae_c"] = nm([r["tmax"]["mf"] for r in recs]); T["mae_clim_c"] = nm([r["tmax"]["mc"] for r in recs]); T["mae_persistence_c"] = nm([r["tmax"]["mp"] for r in recs])
    T["mae_skill_vs_clim"], T["mae_skill_vs_clim_ci90"] = agg_skill(recs, "tmax", "mf", "mc")
    T["mae_skill_vs_persistence"], T["mae_skill_vs_persistence_ci90"] = agg_skill(recs, "tmax", "mf", "mp")
    T["bias_c"], T["bias_ci90"] = mean_ci([r["tmax"]["bias"] for r in recs])
    T["spearman_mean_over_starts"], T["spearman_ci90"] = mean_ci([r["tmax"]["rho"] for r in recs])
    T["obs_mean_c"] = nm([r["tmax"]["obs_mean"] for r in recs]); T["fcst_mean_c"] = nm([r["tmax"]["fc_mean"] for r in recs])
    if "tmax_alt03" in recs[0]:
        T["alt_rainday_window_mae_c"] = nm([r["tmax_alt03"]["mf"] for r in recs]); T["alt_rainday_window_bias_c"] = nm([r["tmax_alt03"]["bias"] for r in recs])
    tl = []
    for k in range(7):
        mf = np.array([r["tmax_lead"]["mf"][k] for r in recs]); mc = np.array([r["tmax_lead"]["mc"][k] for r in recs])
        tl.append({"lead_day": k + 1, "mae_c": float(np.nanmean(mf)), "mae_clim_c": float(np.nanmean(mc)), "mae_skill_vs_clim": float(1 - np.nanmean(mf) / np.nanmean(mc)),
                   "bias_c": float(np.nanmean([r["tmax_lead"]["bias"][k] for r in recs]))})
    T["by_lead_day"] = tl
    out["tmax_7d_mean_of_daily_max"] = T
    return out


# ------------------------------------------------------------------ main evaluation
def evaluate(cols_all, batches):
    """cols_all: district column indices (into master) of the evaluated sample, in cached order."""
    rain, tmax = Obs("rain"), Obs("tmax")
    log("IMD observed data end: rain", rain.last, "tmax", tmax.last)
    fc, raw_keep = build_forecasts(batches, None)
    era = build_era5(batches)
    cols = np.array(cols_all)
    if QC_ON:
        for m_ in MODELS:
            for s in start_dates(m_):
                f_ = np.nanmedian(np.nansum(fc[m_][s]["rain"], 1)); e_ = np.nanmedian(era[s]["rain"].sum(1))
                if f_ > QC_RATIO * max(e_, 1e-9) and f_ > QC_MIN_MM:
                    QC_STATS.setdefault(m_, []).append({"start": str(s), "district_median_fcst_total_mm": float(f_), "district_median_era5_total_mm": float(e_)})
                    fc[m_][s]["rain"] = np.full_like(fc[m_][s]["rain"], np.nan)
    recs = {m: {"IMD": {}, "ERA5": {}} for m in MODELS}
    skipped = []
    for m in MODELS:
        for s in start_dates(m):
            f = fc[m][s]
            if f["rain"].shape[0] != len(cols):
                skipped.append((m, str(s), "shape")); continue
            if np.isnan(f["rain"]).all():
                skipped.append((m, str(s), "QC integrity screen: stored run implausible")); continue
            o_r = rain.days(s + dt.timedelta(days=1), 7, cols); o_t = tmax.days(s + dt.timedelta(days=1), 7, cols)
            if o_r is None or o_t is None:
                skipped.append((m, str(s), "IMD obs missing")); continue
            pass                                                      # o_r, o_t are (n,7)
            cw = rain.clim_weekly(s, cols, np.sum); cm = np.nanmean(cw, 0); cmed = np.nanmedian(cw, 0)
            ct = np.nanmean(tmax.clim_weekly(s, cols, np.mean), 0)
            cdr = np.stack([rain.clim_daily(s + dt.timedelta(days=k), cols) for k in range(1, 8)], 1)
            cdt = np.stack([tmax.clim_daily(s + dt.timedelta(days=k), cols) for k in range(1, 8)], 1)
            pr = rain.days(s - dt.timedelta(days=6), 7, cols); pt = tmax.days(s - dt.timedelta(days=6), 7, cols)
            pr = pr.sum(1); pt = pt.mean(1)
            shifts = {}
            for sh in (-1, 1):
                v = rain.days(s + dt.timedelta(days=1 + sh), 7, cols)
                if v is not None:
                    shifts[sh] = v.sum(1)
            recs[m]["IMD"][s] = per_start_record(s, f["rain"], f["tmax"], f["tmax03"], {"rain": o_r, "tmax": o_t}, cm, cmed, cdr, ct, cdt, pr, pt, shifts)
            e = era[s]
            recs[m]["ERA5"][s] = per_start_record(s, f["rain"], f["tmax"], f["tmax03"], {"rain": e["rain"], "tmax": e["tmax"]}, cm, cmed, cdr, ct, cdt, e["p_rain"], e["p_tmax"])
    return recs, skipped, fc, rain, tmax, raw_keep


def seasonal(recs_by_start, months=None):
    out = []
    for s, r in sorted(recs_by_start.items()):
        if months is None or s.month in months:
            out.append(r)
    return out


def paired_diff(ra, ri, months):
    """AIFS minus IFS on common start dates (months filter). Returns dict with CI for MAE diff (mm), skill diff, tmax MAE diff."""
    common = sorted(set(ra) & set(ri))
    common = [s for s in common if months is None or s.month in months]
    if not common:
        return {"n_common_starts": 0}
    A = [ra[s] for s in common]; I = [ri[s] for s in common]
    b = Boot(len(common))
    d_mae = np.array([a["rain"]["mf"] - i["rain"]["mf"] for a, i in zip(A, I)])
    mc = np.array([a["rain"]["mc"] for a in A])
    mfa = np.array([a["rain"]["mf"] for a in A]); mfi = np.array([i["rain"]["mf"] for i in I])
    d_tmae = np.array([a["tmax"]["mf"] - i["tmax"]["mf"] for a, i in zip(A, I)])
    d_rho = np.array([a["rain"]["rho"] - i["rain"]["rho"] for a, i in zip(A, I)])
    return {"n_common_starts": len(common), "starts": [str(s) for s in common],
            "mae_diff_aifs_minus_ifs_mm": float(d_mae.mean()), "mae_diff_ci90": b.ci(lambda p: d_mae[p].mean()),
            "mae_aifs_mm": float(mfa.mean()), "mae_ifs_mm": float(mfi.mean()),
            "skill_diff_aifs_minus_ifs": float((1 - mfa.mean() / mc.mean()) - (1 - mfi.mean() / mc.mean())),
            "skill_diff_ci90": b.ci(lambda p: (1 - mfa[p].mean() / mc[p].mean()) - (1 - mfi[p].mean() / mc[p].mean())),
            "spearman_diff_aifs_minus_ifs": float(d_rho.mean()), "spearman_diff_ci90": b.ci(lambda p: d_rho[p].mean()),
            "tmax_mae_diff_aifs_minus_ifs_c": float(d_tmae.mean()), "tmax_mae_diff_ci90": b.ci(lambda p: d_tmae[p].mean())}


# ------------------------------------------------------------------ self checks
def self_check(cols, batches, fc, rain, raw_keep):
    """Recompute one district-start-date with plain python loops from the cached raw hourly file and the IMD matrix."""
    res = {}
    m = "IFS"
    s = dt.date(2024, 7, 16)
    a = dt.date(2024, 7, 1); b = dt.date(2024, 7, 23)
    rec = load_file("prev", m, a, b, batches[0])
    j = 3                                                                  # fourth district of the first batch
    col = int(cols[j])
    times = rec["data"][j]["hourly"]["time"]
    tot = []
    for k in range(1, 8):
        lo = dt.datetime(s.year, s.month, s.day) + dt.timedelta(days=k - 1, hours=4)       # 04Z of D+k-1
        hi = dt.datetime(s.year, s.month, s.day) + dt.timedelta(days=k, hours=3)           # 03Z of D+k
        v = rec["data"][j]["hourly"][f"precipitation_previous_day{k}"]
        ssum, cnt = 0.0, 0
        for t, x in zip(times, v):
            tt = dt.datetime.strptime(t, "%Y-%m-%dT%H:%M")
            if lo <= tt <= hi:
                ssum += x; cnt += 1
        assert cnt == 24, cnt
        tot.append(ssum)
    # IST-day tmax
    tm = []
    for k in range(1, 8):
        lo = dt.datetime(s.year, s.month, s.day) + dt.timedelta(days=k - 1, hours=19)
        hi = dt.datetime(s.year, s.month, s.day) + dt.timedelta(days=k, hours=18)
        v = rec["data"][j]["hourly"][f"temperature_2m_previous_day{k}"]
        mx = -1e9
        for t, x in zip(times, v):
            tt = dt.datetime.strptime(t, "%Y-%m-%dT%H:%M")
            if lo <= tt <= hi:
                mx = max(mx, x)
        tm.append(mx)
    vec_r = fc["IFS"][s]["rain"][j]; vec_t = fc["IFS"][s]["tmax"][j]
    obs = [float(rain.M[rain.pos[s + dt.timedelta(days=k)], col]) for k in range(1, 8)]
    o_tot = sum(obs)
    res["district"] = {"lgd": int(LGDS[col]), "name": str(master.district.values[col])}
    res["start"] = str(s)
    res["loop_rain_daily_mm"] = [round(x, 3) for x in tot]
    res["vector_rain_daily_mm"] = [round(float(x), 3) for x in vec_r]
    res["rain_match"] = bool(np.allclose(tot, vec_r, atol=1e-6))
    res["tmax_match"] = bool(np.allclose(tm, vec_t, atol=1e-6))
    res["loop_forecast_7d_total_mm"] = round(sum(tot), 3); res["imd_obs_7d_total_mm"] = round(o_tot, 3)
    res["abs_error_mm"] = round(abs(sum(tot) - o_tot), 3)
    res["note_previous_day1_vs_live_forecast"] = ("NOT CHECKED: comparing previous_day1 with yesterday's live forecast needs a live call archived yesterday; "
                                                  "none was stored, and today's live run is a different (newer) run")
    return res


# ------------------------------------------------------------------ report
def f1(x, d=2):
    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{d}f}"


def ci_s(ci, d=2):
    return "n/a" if not ci or ci[0] is None else f"[{ci[0]:.{d}f}, {ci[1]:.{d}f}]"


def pct(x):
    return "n/a" if x is None else f"{100 * x:.0f}%"


def rain_rows(res_by_model, key):
    L = ["| Model | Season | starts | MAE mm | clim MAE | skill vs clim (90% CI) | skill vs median-clim | skill vs persist. | Spearman (90% CI) | bias mm | wet hit | wet FA ratio | dry hit | dry FA ratio |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for mname, seasons in res_by_model.items():
        for sname, r in seasons.items():
            if not r.get("n_starts"):
                continue
            q = r["rain_7d"]
            L.append(f"| {mname} | {sname} | {r['n_starts']} | {f1(q['mae_mm'])} | {f1(q['mae_clim_mm'])} | {f1(q['mae_skill_vs_clim'], 3)} {ci_s(q['mae_skill_vs_clim_ci90'], 3)} | "
                     f"{f1(q['mae_skill_vs_clim_median'], 3)} | {f1(q['mae_skill_vs_persistence'], 3)} | {f1(q['spearman_mean_over_starts'], 3)} {ci_s(q['spearman_ci90'], 3)} | "
                     f"{f1(q['bias_mm'])} | {pct(q['wet_spell_ge35mm']['hit_rate'])} | {pct(q['wet_spell_ge35mm']['false_alarm_ratio'])} | "
                     f"{pct(q['dry_spell_lt3p5mm']['hit_rate'])} | {pct(q['dry_spell_lt3p5mm']['false_alarm_ratio'])} |")
    return L


def lead_rows(res_by_model, field="rain"):
    L = ["| Model | Season | " + " | ".join(f"D+{k}" for k in range(1, 8)) + " |", "|---|---|" + "---|" * 7]
    for mname, seasons in res_by_model.items():
        for sname, r in seasons.items():
            if not r.get("n_starts"):
                continue
            ll = r["rain_7d"]["by_lead_day"] if field == "rain" else r["tmax_7d_mean_of_daily_max"]["by_lead_day"]
            L.append(f"| {mname} | {sname} | " + " | ".join(f"{x['mae_skill_vs_clim']:.2f}" for x in ll) + " |")
    return L


def write_md(out):
    m = out["meta"]; R = out["results"]; rv = out["rules"]
    L = ["# 18 ECMWF 7-day outlook via Open-Meteo: hindcast benchmark", ""]
    L += ["## Plain-language summary", ""]
    L += out["summary_lines"]
    L += ["", "## Design and sample", ""]
    L += [f"- Sample: {m['sample']['n_districts']} of 753 districts, a fixed state-stratified random order (seed {SEED}); any prefix of the order is ~proportionally stratified. "
          f"Budget / access: {m['budget_note']}",
          f"- Start dates: IFS {m['start_dates']['IFS'][0]}..{m['start_dates']['IFS'][-1]} ({len(m['start_dates']['IFS'])}); AIFS {m['start_dates']['AIFS'][0]}..{m['start_dates']['AIFS'][-1]} ({len(m['start_dates']['AIFS'])}).",
          f"- Call weight measured from the X-RateLimit-Cost header: {m['call_weight_measured']}. Calls used by this script: {m['calls_used_total']:.1f} call-equivalents ({m['http_requests']} HTTP requests).",
          "- Alignment: " + m["alignment"], "- Truth mismatch: " + m["truth_mismatch"], ""]
    for tr, title in (("IMD", "Truth 1: IMD district daily (district mean) vs centroid point forecast"), ("ERA5", "Truth 2: ERA5 at the same centroids (Open-Meteo)")):
        L += [f"## 7-day rain total, {title}", ""]
        if tr == "ERA5":
            L += ["Climatology here is the IMD district-mean climatology (an ERA5 climatology was not fetched: cost), so 'skill vs clim' mixes products and is shown only for completeness; skill vs persistence (ERA5-based) is the cleaner column.", ""]
        L += rain_rows({k: v for k, v in R[tr].items() if k in MODELS}, "rain") + [""]
        L += [f"### Rain skill vs climatology by lead day (daily totals, climatology +-7 d), {tr} truth", ""] + lead_rows({k: v for k, v in R[tr].items() if k in MODELS}) + [""]
        L += [f"### Mean daily maximum temperature (7-day mean), {tr} truth", "", "| Model | Season | MAE C | clim MAE | skill vs clim (90% CI) | bias C (90% CI) | Spearman | persist. MAE |", "|---|---|---|---|---|---|---|---|"]
        for mname in MODELS:
            for sname, r in R[tr][mname].items():
                if not r.get("n_starts"):
                    continue
                t = r["tmax_7d_mean_of_daily_max"]
                L.append(f"| {mname} | {sname} | {f1(t['mae_c'])} | {f1(t['mae_clim_c'])} | {f1(t['mae_skill_vs_clim'], 3)} {ci_s(t['mae_skill_vs_clim_ci90'], 3)} | {f1(t['bias_c'])} {ci_s(t['bias_ci90'])} | {f1(t['spearman_mean_over_starts'], 3)} | {f1(t['mae_persistence_c'])} |")
        L += [""]
    L += ["## AIFS minus IFS on common start dates (IMD truth)", "", "| Season | common starts | MAE AIFS | MAE IFS | diff (AIFS-IFS) mm, 90% CI | skill diff, 90% CI | Spearman diff | tmax MAE diff C |", "|---|---|---|---|---|---|---|---|"]
    for sname, d in out["paired_aifs_minus_ifs"].items():
        if not d.get("n_common_starts"):
            continue
        L.append(f"| {sname} | {d['n_common_starts']} | {f1(d['mae_aifs_mm'])} | {f1(d['mae_ifs_mm'])} | {f1(d['mae_diff_aifs_minus_ifs_mm'], 3)} {ci_s(d['mae_diff_ci90'], 3)} | {f1(d['skill_diff_aifs_minus_ifs'], 3)} {ci_s(d['skill_diff_ci90'], 3)} | {f1(d['spearman_diff_aifs_minus_ifs'], 3)} {ci_s(d['spearman_diff_ci90'], 3)} | {f1(d['tmax_mae_diff_aifs_minus_ifs_c'], 3)} {ci_s(d['tmax_mae_diff_ci90'], 3)} |")
    L += ["", "## One-day-shift sensitivity of the rain alignment (IMD truth, 7-day total)", "", "| Model | Season | primary MAE (skill) | truth shifted -1 d | truth shifted +1 d |", "|---|---|---|---|---|"]
    for mname in MODELS:
        for sname, r in R["IMD"][mname].items():
            if not r.get("n_starts"):
                continue
            q = r["rain_7d"]; sh = q.get("one_day_shift_sensitivity", {})
            L.append(f"| {mname} | {sname} | {f1(q['mae_mm'])} ({f1(q['mae_skill_vs_clim'], 3)}) | " + " | ".join(f"{f1(sh[k]['mae_mm'])} ({f1(sh[k]['mae_skill_vs_clim'], 3)})" if k in sh else "n/a" for k in ("-1", "1")) + " |")
    L += ["", "## Pre-registered rules (applied literally)", ""]
    for k in ("rule_1_label", "rule_2_headline_model", "rule_3_temperature"):
        L += [f"- **{k}**: {rv[k]['verdict']}. {rv[k]['text']}"]
    L += ["", "## QC (uniform, disclosed)", "", "- " + out["qc"]["rule"], "- masked: " + json.dumps(out["qc"]["masked"]),
          "- without QC (monsoon rain): " + json.dumps(out["qc"]["no_qc_monsoon_rain"], default=str), "- without QC, paired AIFS-IFS monsoon: " + json.dumps({k: v for k, v in out["qc"]["no_qc_paired_monsoon"].items() if k != "starts"}, default=str)]
    L += ["", "## Self-checks", ""]
    for k, v in out["self_checks"].items():
        L += [f"- {k}: {json.dumps(v, default=str)}"]
    L += ["", "## Limitations", ""] + [f"- {x}" for x in out["limitations"]]
    L += ["", "## Attribution", ""] + [f"- {x}" for x in ATTRIBUTION]
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, np.ndarray):
        return clean(x.tolist())
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else float(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, (dt.date, dt.datetime)):
        return str(x)
    return x


def versions():
    import scipy
    return {"python": sys.version.split()[0], "numpy": np.__version__, "pandas": pd.__version__, "scipy": scipy.__version__}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true", help="call the Open-Meteo APIs for uncached pieces (otherwise cache only)")
    ap.add_argument("--n-districts", type=int, default=753)
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    global KEY
    try:
        from dotenv import load_dotenv
        load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    except Exception:  # noqa
        pass
    KEY = os.environ.get(KEY_ENV, "").strip()
    if KEY:
        CAPS.update({"minute": 6000.0, "hour": 45000.0, "day": 60000.0})      # plan: 5M calls / month, no minutely/hourly/daily limit; own pacing only
    stopped = None
    if a.fetch:
        stopped = run_fetch(a.n_districts, a.workers)
    order = fixed_order()
    batches = complete_batches(math.ceil(753 / BS))
    if not batches:
        log("no complete batch in cache; nothing to evaluate"); return
    cols = np.concatenate([order[bi * BS:(bi + 1) * BS] for bi in batches])
    log(f"evaluating {len(cols)} districts ({len(batches)} complete batches)")
    global QC_ON
    QC_ON = False
    recs_noqc = evaluate(cols, batches)[0]
    QC_ON = True
    QC_STATS.clear()
    recs, skipped, fc, rain, tmax, raw_keep = evaluate(cols, batches)
    noqc = {m: summarize(seasonal(recs_noqc[m]["IMD"], MONSOON)) for m in MODELS}
    noqc_paired = paired_diff(recs_noqc["AIFS"]["IMD"], recs_noqc["IFS"]["IMD"], MONSOON)
    R = {}
    for tr in ("IMD", "ERA5"):
        R[tr] = {}
        for mname in MODELS:
            r = recs[mname][tr]
            R[tr][mname] = {"all": summarize(seasonal(r)), "monsoon_JJAS": summarize(seasonal(r, MONSOON)),
                            "non_monsoon": summarize(seasonal(r, tuple(x for x in range(1, 13) if x not in MONSOON)))}
    paired = {"monsoon_JJAS": paired_diff(recs["AIFS"]["IMD"], recs["IFS"]["IMD"], MONSOON), "all": paired_diff(recs["AIFS"]["IMD"], recs["IFS"]["IMD"], None),
              "non_monsoon": paired_diff(recs["AIFS"]["IMD"], recs["IFS"]["IMD"], tuple(x for x in range(1, 13) if x not in MONSOON))}
    paired_era = {"monsoon_JJAS": paired_diff(recs["AIFS"]["ERA5"], recs["IFS"]["ERA5"], MONSOON)}
    # ---- rules
    pd_m = paired["monsoon_JJAS"]
    aifs_not_worse = pd_m.get("n_common_starts", 0) > 0 and pd_m["mae_diff_ci90"][0] <= 0
    head = "AIFS" if aifs_not_worse else "IFS"
    rule2 = {"verdict": f"headline = {head}",
             "text": (f"On {pd_m.get('n_common_starts')} common monsoon start dates AIFS-IFS rain MAE = {f1(pd_m.get('mae_diff_aifs_minus_ifs_mm'), 3)} mm, 90% CI {ci_s(pd_m.get('mae_diff_ci90'), 3)}. "
                      f"AIFS is the headline only if the CI lower bound is <= 0 (not significantly worse); lower bound = {f1(pd_m['mae_diff_ci90'][0], 3) if pd_m.get('n_common_starts') else 'n/a'}. The other model is the cross-check."),
             "numbers": pd_m}
    hm = R["IMD"][head]["monsoon_JJAS"]["rain_7d"]
    lo = hm["mae_skill_vs_clim_ci90"][0]
    rule1 = {"verdict": "forecast" if (hm["mae_skill_vs_clim"] > 0 and lo > 0) else "indicative",
             "text": (f"{head} monsoon (JJAS) 7-day rain MAE skill vs IMD climatology = {f1(hm['mae_skill_vs_clim'], 3)}, 90% CI {ci_s(hm['mae_skill_vs_clim_ci90'], 3)} over {R['IMD'][head]['monsoon_JJAS']['n_starts']} start dates. "
                      "'forecast' needs skill > 0 with the CI lower bound > 0."),
             "numbers": {"skill": hm["mae_skill_vs_clim"], "ci90": hm["mae_skill_vs_clim_ci90"], "n_starts": R["IMD"][head]["monsoon_JJAS"]["n_starts"]}}
    ht = R["IMD"][head]["all"]["tmax_7d_mean_of_daily_max"]
    cond_skill = ht["mae_c"] < ht["mae_clim_c"] and ht["mae_skill_vs_clim_ci90"][0] > 0
    cond_bias = abs(ht["bias_c"]) <= 1.5
    rule3 = {"verdict": "shown" if (cond_skill and cond_bias) else "hidden",
             "text": (f"{head} tmax (all {R['IMD'][head]['all']['n_starts']} start dates, IMD truth): MAE {f1(ht['mae_c'])} C vs climatology MAE {f1(ht['mae_clim_c'])} C, skill {f1(ht['mae_skill_vs_clim'], 3)} "
                      f"90% CI {ci_s(ht['mae_skill_vs_clim_ci90'], 3)} (condition 'lower than climatology, CI excluding 0': {'met' if cond_skill else 'NOT met'}); mean bias {f1(ht['bias_c'])} C "
                      f"(condition |bias| <= 1.5 C: {'met' if cond_bias else 'NOT met'})."),
             "numbers": {"mae_c": ht["mae_c"], "mae_clim_c": ht["mae_clim_c"], "skill": ht["mae_skill_vs_clim"], "ci90": ht["mae_skill_vs_clim_ci90"], "bias_c": ht["bias_c"]}}
    # conditions as numbers for the other model too (cross-check)
    other = "IFS" if head == "AIFS" else "AIFS"
    ot = R["IMD"][other]["all"]["tmax_7d_mean_of_daily_max"]
    rule3["cross_check_other_model"] = {"model": other, "mae_c": ot["mae_c"], "mae_clim_c": ot["mae_clim_c"], "skill": ot["mae_skill_vs_clim"], "ci90": ot["mae_skill_vs_clim_ci90"], "bias_c": ot["bias_c"]}
    rules = {"rule_1_label": rule1, "rule_2_headline_model": rule2, "rule_3_temperature": rule3}
    sc = self_check(cols, batches, fc, rain, raw_keep)
    # ---- ledger / cost
    rows = ledger_rows()
    meas = {}
    for r in rows:
        if r["n_loc"]:
            meas.setdefault(f"{r['kind']}_{r['days']}d", set()).add(round(r["cost"] / r["n_loc"], 3))
    meas_s = {k: sorted(v) for k, v in meas.items()}
    # a day/lead summary line
    sm = []
    for mname in MODELS:
        q = R["IMD"][mname]["monsoon_JJAS"]
        if q.get("n_starts"):
            sm.append(f"{mname} monsoon: 7-day rain MAE {f1(q['rain_7d']['mae_mm'])} mm vs climatology {f1(q['rain_7d']['mae_clim_mm'])} mm; skill {f1(q['rain_7d']['mae_skill_vs_clim'], 3)} {ci_s(q['rain_7d']['mae_skill_vs_clim_ci90'], 3)}; rank correlation across districts {f1(q['rain_7d']['spearman_mean_over_starts'], 2)}.")
    sm += [f"Rule 1 (label): {rule1['verdict']}. Rule 2 (headline): {head}. Rule 3 (temperature): {rule3['verdict']}.",
           f"Truth is IMD district-mean rain compared with a point forecast at the district centroid; this penalises the forecast somewhat; sample = {len(cols)} of 753 districts."]
    out = {"meta": {"versions": versions(), "generated": dt.datetime.now().isoformat(timespec="seconds"), "seed": SEED, "n_boot": NBOOT, "ci": "90% percentile, block bootstrap over start dates",
                    "thresholds": {"wet_mm_7d": WET_MM, "dry_mm_7d": DRY_MM}, "clim_years": "2000-2023 (IMD)", "models": MODELS,
                    "sample": {"definition": f"fixed state-stratified random order of the 753 districts (seed {SEED}); first {len(cols)} (= {len(batches)} batches of {BS}) evaluated",
                               "n_districts": int(len(cols)), "lgd": [int(LGDS[c]) for c in cols]},
                    "start_dates": {m: [str(s) for s in start_dates(m)] for m in MODELS},
                    "start_dates_skipped": skipped,
                    "imd_obs_end": {"rain": str(rain.last), "tmax": str(tmax.last)},
                    "alignment": ("IMD rain day d = 24 h to 08:30 IST = 03:00 UTC of d; Open-Meteo hourly precipitation is stamped at the end of the hour, so day d = stamps (d-1) 04Z..d 03Z; forecast day D+k "
                                  "uses precipitation_previous_day<k> and is compared with IMD day D+k. tmax: IST calendar day (stamps (d-1) 19Z..d 18Z) of temperature_2m_previous_day<k>; "
                                  "sensitivities: IMD truth shifted by -1/+1 day (rain), tmax over the rain-day window. Persistence = IMD days D-6..D (day D ends 03Z, 3 h after the 00Z start)."),
                    "truth_mismatch": "IMD values are district-mean gridded/realtime products; the forecasts are point values at the district centroid (0.25 deg model grid, resampled by Open-Meteo). Point-vs-area differences are not removed.",
                    "call_weight_measured": ("previous-runs API, 14 hourly variables: 1.4 per location for <=14 days, 1.4*days/14 beyond (8 d = 1.4, 24 d = 2.4); 10 variables = 1.0 per location; "
                                             "ERA5 archive hourly 2 variables: 1.0 per location up to ~70 days, then days/70 (509 d = 7.3, 214 d = 3.06); one-location probes: 1.0. "
                                             "Header X-RateLimit-Cost is recorded per request in artifacts/_om_cache/_ledger.jsonl; ledger per-location costs seen: " + json.dumps(meas_s)),
                    "calls_used_total": float(sum(r["cost"] for r in rows)), "http_requests": len(rows),
                    "budget_note": (f"measured cost ~{plan_cost_per_district():.0f} call-equivalents per district (IFS 17 monthly requests + AIFS 8 + ERA5 1); all 753 = ~{753 * plan_cost_per_district():,.0f}. "
                                    f"Access: {'customer hosts with an API key read from env var ' + KEY_ENV + ' (value never recorded)' if KEY else 'free hosts (10,000 call-equivalents/day)'}."),
                    "access": "customer hosts (customer-previous-runs-api, customer-archive-api) with apikey=*** (plan limit header 5,000,000)" if KEY else "free hosts",
                    "fetch_stopped": stopped, "attribution": ATTRIBUTION},
           "qc": {"rule": f"a (model, start date) is dropped from rain AND tmax-paired comparisons if its district-median 7-day rain total exceeds {QC_RATIO}x the ERA5 district-median total (and {QC_MIN_MM} mm). Chosen AFTER seeing results: AIFS init 2025-08-01 (cumulative values, e.g. 84, 170, 264 ... mm per day) was inflating AIFS monsoon MAE x3. Unscreened numbers are reported under no_qc.",
                  "masked": QC_STATS,
                  "no_qc_monsoon_rain": {m: {"n_starts": noqc[m]["n_starts"], "mae_mm": noqc[m]["rain_7d"]["mae_mm"], "mae_skill_vs_clim": noqc[m]["rain_7d"]["mae_skill_vs_clim"], "ci90": noqc[m]["rain_7d"]["mae_skill_vs_clim_ci90"], "bias_mm": noqc[m]["rain_7d"]["bias_mm"]} for m in MODELS},
                  "no_qc_paired_monsoon": noqc_paired},
           "results": R, "paired_aifs_minus_ifs": paired, "paired_aifs_minus_ifs_era5_truth": paired_era, "rules": rules, "self_checks": {"hand_recompute": sc},
           "needs_from_saket": [
               "Confirm the Open-Meteo plan behind the key covers the intended use of the 7-day outlook in the public product; attribution (Open-Meteo.com, ECMWF CC BY 4.0) is still required wherever the numbers appear.",
               "To extend or refresh: `python pipeline/18_bench_openmeteo.py --fetch --n-districts N --workers 6` (cache resumes; the key is read from .env at run time)."],
           "limitations": [
               "Reconstructed fixed-start forecasts: day D+k comes from the run k days earlier (Previous Runs API), so within a day the hours may come from the nearest run to that lead, not exactly the 00 UTC run of D.",
               f"Sample of {len(cols)} of 753 districts (fixed random, state-stratified); results are district-level means over the sample, state-level conclusions are weak.",
               "Only 34 (IFS) and 16 (AIFS) start dates, 1st and 16th of each month: monsoon bootstrap uses few blocks (16 IFS, 8 AIFS, 8 common); CIs are wide and the 90% CI of a skill difference is only informative for large effects.",
               "Point-vs-area truth: IMD district mean vs centroid point; ERA5 is itself a model product and shares ECMWF physics with IFS/AIFS (so ERA5-truth skill is flattered).",
               "Climatology is a mean of 24 years (2000-2023); the mean is a weak baseline for skewed rain, so skill vs the median climatology is also reported.",
               "AIFS archive covers only Mar-Oct 2025 (one monsoon): its non-monsoon skill is from Mar-May and Oct only.",
               "previous_day1 vs yesterday's live forecast could not be checked (no archived live call)."],
           "summary_lines": sm}
    out["self_checks"]["alignment_note"] = out["meta"]["alignment"]
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    out["self_checks"] = out["self_checks"]
    out_c = clean({k: v for k, v in out.items() if k != "summary_lines"})
    json.dump(out_c, open(OUT_JSON, "w"), indent=1, allow_nan=False)
    write_md(clean({**out, "self_checks": out["self_checks"], "paired_aifs_minus_ifs": paired}) if False else {**out})
    log("wrote", OUT_JSON, OUT_MD)


if __name__ == "__main__":
    main()
