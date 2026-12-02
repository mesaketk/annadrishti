"""05c_openmeteo_live.py - 7-day rain and temperature outlook per district from ECMWF open data, served by Open-Meteo.

Replaces the WeatherNext layer of 05_gee_live.py (v10, Dec 2026: WeatherNext needs per-account approval and its terms for
public display are unclear; 05_gee_live.py is kept and still provides NDVI, CHIRPS and soil moisture).

Reads  : district centroids (common.districts)
         https://api.open-meteo.com/v1/forecast   models ecmwf_ifs025 (physics) and ecmwf_aifs025_single (ECMWF's AI model)
Writes : artifacts/forecast_live.json
           {as_of, issued_utc, source, attribution, licence, window: [first_day, last_day], models: {...},
            districts: {lgd: {ifs: {rain_7d_mm, tmax_mean_c, rain_daily_mm: [7]}, aifs: {...}}}}
         the previous file is kept as artifacts/forecast_live.<as_of>.json

Window : days D+1 .. D+7 in India time (D = the day of the run), the horizon that 18_bench_openmeteo.py verifies.
Point  : the forecast at the district centroid (0.25 degree grid), not a district mean.
Terms  : Open-Meteo free tier, non-commercial, no key; about 2 x 753 call-equivalents per run (limit 10,000 a day).
         Data CC BY 4.0: show "Weather data by Open-Meteo.com" and credit ECMWF wherever the numbers appear.
Only coordinates, dates and variable names are sent.

Run: python pipeline/05c_openmeteo_live.py            (about 1 minute)
"""
from __future__ import annotations
import datetime as dt
import json
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import districts, ART, save_json

URL = "https://api.open-meteo.com/v1/forecast"
MODELS = {"ifs": "ecmwf_ifs025", "aifs": "ecmwf_aifs025_single"}
MODEL_NAMES = {"ifs": "ECMWF IFS 0.25 degree (physics model)", "aifs": "ECMWF AIFS 0.25 degree (AI model)"}
DAYS = 7
BATCH = 100                      # locations per request
PAUSE_S = 1.0                    # between requests (free tier: 600 calls a minute; a batch counts as many calls)
OUT = ART / "forecast_live.json"
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:5.1f}s]", *a, flush=True)


def fetch(model: str, lats: list[float], lons: list[float]) -> list[dict]:
    q = dict(latitude=",".join(f"{v:.4f}" for v in lats), longitude=",".join(f"{v:.4f}" for v in lons),
             daily="precipitation_sum,temperature_2m_max", forecast_days=DAYS + 1, models=model, timezone="Asia/Kolkata")
    req = urllib.request.Request(URL + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "research-client"})
    for attempt in range(4):
        try:
            j = json.loads(urllib.request.urlopen(req, timeout=90).read())
            return j if isinstance(j, list) else [j]
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")[:200]
            if e.code == 429:                       # rate limit: wait once per attempt, never work around it
                log(f"429 from Open-Meteo ({body}); waiting 65 s"); time.sleep(65); continue
            raise RuntimeError(f"Open-Meteo HTTP {e.code}: {body}")
        except (urllib.error.URLError, TimeoutError) as e:
            log("network error, retrying:", str(e)[:100]); time.sleep(5 * (attempt + 1))
    raise RuntimeError("Open-Meteo: gave up after 4 attempts")


def main():
    m = districts()[["lgd", "centroid_lat", "centroid_lon"]].dropna()
    lg = m.lgd.astype(int).tolist(); la = m.centroid_lat.astype(float).tolist(); lo = m.centroid_lon.astype(float).tolist()
    today = (dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).date()
    out: dict[str, dict] = {str(l): {} for l in lg}
    window = None; n_req = 0
    for key, model in MODELS.items():
        got = 0
        for s in range(0, len(lg), BATCH):
            res = fetch(model, la[s:s + BATCH], lo[s:s + BATCH]); n_req += 1
            if len(res) != len(lg[s:s + BATCH]):
                raise RuntimeError(f"{model}: {len(res)} locations returned for {len(lg[s:s + BATCH])} requested")
            for l, r in zip(lg[s:s + BATCH], res):
                d = r.get("daily") or {}
                days = d.get("time") or []; rain = d.get("precipitation_sum") or []; tx = d.get("temperature_2m_max") or []
                # keep days strictly after the run day (D+1 .. D+7)
                idx = [i for i, t in enumerate(days) if dt.date.fromisoformat(t) > today][:DAYS]
                if len(idx) < DAYS or any(rain[i] is None for i in idx):
                    continue
                window = window or [days[idx[0]], days[idx[-1]]]
                tv = [tx[i] for i in idx if tx[i] is not None]
                out[str(l)][key] = {"rain_7d_mm": round(max(0.0, sum(rain[i] for i in idx)), 1),
                                    "tmax_mean_c": round(sum(tv) / len(tv), 1) if len(tv) == DAYS else None,
                                    "rain_daily_mm": [round(max(0.0, rain[i]), 1) for i in idx]}
                got += 1
            time.sleep(PAUSE_S)
        log(f"{model}: {got} of {len(lg)} districts")
        if got < 0.9 * len(lg):
            raise RuntimeError(f"{model}: only {got} districts returned data; forecast_live.json not written")
    doc = {"as_of": today.isoformat(), "issued_utc": dt.datetime.utcnow().isoformat(timespec="seconds") + "Z",
           "source": "ECMWF open data via the Open-Meteo forecast API", "url": URL,
           "attribution": "Weather data by Open-Meteo.com; forecasts from ECMWF open data",
           "licence": "CC BY 4.0 (Open-Meteo API data and ECMWF open data); Open-Meteo free tier is for non-commercial use",
           "window": window, "days": DAYS, "point": "district centroid on a 0.25 degree grid (not a district mean)",
           "models": {k: {"id": MODELS[k], "name": MODEL_NAMES[k]} for k in MODELS},
           "requests": n_req, "districts": {k: v for k, v in out.items() if v}}
    if OUT.exists():
        try:
            prev = json.load(open(OUT, encoding="utf-8")).get("as_of")
            if prev and prev != doc["as_of"]:
                shutil.copyfile(OUT, ART / f"forecast_live.{prev}.json")      # keep the previous day's file, never delete
        except Exception as e:  # noqa
            log("could not keep the previous file:", e)
    save_json(doc, OUT)
    both = sum(1 for v in doc["districts"].values() if "ifs" in v and "aifs" in v)
    log(f"wrote {OUT.name}: {len(doc['districts'])} districts ({both} with both models), window {window}, {n_req} requests")


if __name__ == "__main__":
    main()
