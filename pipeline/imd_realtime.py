"""imd_realtime.py - download IMD *real-time* daily grids for the current year (the yearwise archive is not published yet).

rain: 0.25 deg, 129x135 (same grid as the yearwise archive); tmax: 0.5 deg, 61x61 (yearwise archive is 1 deg, 31x31; every second node coincides).
Files: data/raw/datasets/05_weather_drought_imd/imd_realtime_<year>/{rain,tmax}/<name>.grd  (existing valid files are never overwritten).
Real-time (provisional) IMD data uses fewer stations than the final archive; treat as provisional.
"""
from __future__ import annotations
import datetime as dt, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, requests

URL = {"rain": "https://imdpune.gov.in/cmpg/Realtimedata/Rainfall/rain.php", "tmax": "https://imdpune.gov.in/cmpg/Realtimedata/max/max.php"}
FORM = {"rain": "rain", "tmax": "max"}
SIZE = {"rain": 129 * 135 * 4, "tmax": 61 * 61 * 4}

def fname(var, day):
    return f"rain_ind0.25_{day:%y_%m_%d}.grd" if var == "rain" else f"max{day:%d%m%Y}.grd"

def get_one(var, day, d: Path):
    f = d / fname(var, day)
    if f.exists() and f.stat().st_size == SIZE[var]:
        return day, True
    try:
        r = requests.post(URL[var], data={FORM[var]: f"{day:%d%m%Y}"}, timeout=60)
        if r.status_code == 200 and len(r.content) == SIZE[var]:
            f.write_bytes(r.content); return day, True
    except Exception:  # noqa: BLE001
        pass
    return day, False

def download(raw_root: Path, year: int, upto: dt.date | None = None, workers=6) -> dict:
    """Returns {var: last_available_day (ISO) or None}; missing days are reported in 'missing_<var>'."""
    upto = upto or dt.date.today()
    days = [dt.date(year, 1, 1) + dt.timedelta(i) for i in range((min(upto, dt.date(year, 12, 31)) - dt.date(year, 1, 1)).days + 1)]
    res = {}
    for var in ("rain", "tmax"):
        d = raw_root / f"imd_realtime_{year}" / var; d.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(workers) as ex:
            ok = dict(ex.map(lambda x: get_one(var, x, d), days))
        good = [x for x in days if ok[x]]
        # last day with a file that is not all-missing
        res[var] = {"last_file": good[-1].isoformat() if good else None, "n_files": len(good), "missing": [x.isoformat() for x in days if not ok[x]][:40]}
    return res

def read_year(raw_root: Path, year: int, var: str):
    """-> (lat, lon, time[datetime64], array days x lat x lon) with the year's available days; tmax subsampled to the 1 deg archive grid."""
    d = raw_root / f"imd_realtime_{year}" / var
    if var == "rain":
        lat, lon = np.linspace(6.5, 38.5, 129), np.linspace(66.5, 100.0, 135)
    else:
        lat, lon = np.linspace(7.5, 37.5, 61), np.linspace(67.5, 97.5, 61)
    ts, arr = [], []
    for i in range((dt.date(year, 12, 31) - dt.date(year, 1, 1)).days + 1):
        day = dt.date(year, 1, 1) + dt.timedelta(i)
        f = d / fname(var, day)
        if not (f.exists() and f.stat().st_size == SIZE[var]):
            continue
        a = np.fromfile(f, dtype="<f4").reshape(len(lat), len(lon))   # file order: lat-major (as imdlib reshape order C)
        ts.append(np.datetime64(day)); arr.append(a)
    if not arr:
        return None
    a = np.stack(arr)
    if var == "tmax":
        a = a[:, ::2, ::2]; lat, lon = lat[::2], lon[::2]
    return lat, lon, np.array(ts, dtype="datetime64[ns]"), a

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from common import RAW
    print(download(RAW / "05_weather_drought_imd", int(sys.argv[1]) if len(sys.argv) > 1 else dt.date.today().year))
