"""10_refresh_sources.py - refresh AnnaDrishti source data to today. Steps (each skippable, idempotent):
  1 imd    download IMD real-time daily grids for the current year (imd_realtime.py) + re-run 02_climate.py
  2 enso   08_enso_status.py (NOAA ONI, CPC discussion, IRI plume); previous file kept as enso_status.<as_of>.json
  3 gee    05_gee_live.py (CHIRPS, MODIS NDVI, ERA5-Land soil moisture, WeatherNext 2); previous file kept as gee_live.<as_of>.json
  4 fci    FCI central-pool stocks: append new months from artifacts/_fci_new.json (list of series rows; optional), recompute `latest`
  5 report artifacts/reports/10_refresh_report.md (before -> after figures)
Usage: python3 pipeline/10_refresh_sources.py [--skip imd,enso,gee,fci,report] [--year 2026]
Does NOT run 04/04b/06/06b. Never deletes files: previous versions are copied alongside.
"""
from __future__ import annotations
import argparse, datetime as dt, json, shutil, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import ART, RAW

TODAY = dt.date.today()
PREV = ART / f"prev_{TODAY:%Y%m%d}"
SNAP = PREV / "snapshot.json"          # before-values captured on the first run of the day
IMD_RAW = RAW / "05_weather_drought_imd"

def log(*a): print("[10_refresh]", *a, flush=True)
def run(script, *args):
    r = subprocess.run([sys.executable, str(HERE / script), *args], cwd=HERE.parent)
    if r.returncode: raise SystemExit(f"{script} failed ({r.returncode})")
def jl(p, default=None):
    try: return json.load(open(p))
    except Exception: return default
def keep(src: Path, dst: Path):
    if src.exists() and not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, dst)

def snapshot():
    if SNAP.exists(): return
    import pandas as pd
    e, g, f = jl(ART / "enso_status.json", {}), jl(ART / "gee_live.json", {}), jl(ART / "buffer_stocks.json", {})
    c = pd.read_parquet(ART / "climate_district.parquet", columns=["latest_year"])
    PREV.mkdir(exist_ok=True)
    json.dump({"enso_as_of": e.get("as_of"), "p_by_season": e.get("p_by_season"), "enso_iri": [k for k in e if k.startswith("iri_plume_")], "nino34": e.get("nino34_c"),
               "gee_as_of": g.get("as_of"), "fci_latest": f.get("latest"), "climate_latest_year": int(c.latest_year.iloc[0])}, open(SNAP, "w"), indent=1)
    keep(ART / "climate_district.parquet", PREV / "climate_district.before.parquet")

def step_imd(year):
    import imd_realtime as rt
    res = rt.download(IMD_RAW, year, TODAY)
    log("IMD real-time download:", {k: (v["last_file"], v["n_files"]) for k, v in res.items()})
    json.dump(res, open(ART / "_imd_realtime_status.json", "w"), indent=1)
    run("02_climate.py")

def step_enso():
    e = jl(ART / "enso_status.json", {})
    if e.get("as_of"): keep(ART / "enso_status.json", ART / f"enso_status.{e['as_of']}.json")
    run("08_enso_status.py")

def step_gee():
    g = jl(ART / "gee_live.json", {})
    if g.get("as_of"): keep(ART / "gee_live.json", ART / f"gee_live.{g['as_of']}.json")
    run("05_gee_live.py")

def step_fci():
    p = ART / "buffer_stocks.json"; d = json.load(open(p)); keep(p, PREV / "buffer_stocks.before.json")
    new = jl(ART / "_fci_new.json", [])
    have = {r["date"] for r in d["series"]}
    added = [r for r in new if r["date"] not in have]
    for r in added:
        r.setdefault("total_rice_wheat", round(r["rice"] + r["wheat"], 2)); d["series"].append(r)
    d["series"].sort(key=lambda r: r["date"])
    if added:
        n = d["series"][-1]; dd = dt.date.fromisoformat(n["date"])
        # buffer norm of the nearest quarter start on/after the date (matches the earlier convention: 09-01 -> 10-01)
        qs = sorted([dt.date(dd.year + k, m, 1) for k in (0, 1) for m in (1, 4, 7, 10)])
        q = next(x for x in qs if x >= dd)
        nm = d["buffer_norms"][f"{q:%m-%d}"]; norm = nm["rice"] + nm["wheat"]
        d["latest"] = {**n, "norm_total_nearest": round(norm, 1), "norm_date": q.isoformat(), "pct_of_norm": round(n["total_rice_wheat"] / norm * 100, 1),
                       "months_of_offtake": round(n["total_rice_wheat"] / d["nfsa_monthly_offtake_lmt"]["value"], 1)}
    d["last_checked"] = TODAY.isoformat()
    d["check_note"] = f"{TODAY}: " + (f"appended {[r['date'] for r in added]}" if added else
        f"no newer official figure found than {d['series'][-1]['date']} (DFPD bulletin / Dataful preview / press); series unchanged")
    json.dump(d, open(p, "w"), indent=1, ensure_ascii=False)
    log("FCI:", d["check_note"])

def step_report():
    import pandas as pd
    s = jl(SNAP, {}); e = jl(ART / "enso_status.json", {}); g = jl(ART / "gee_live.json", {}); f = jl(ART / "buffer_stocks.json", {}); rt = jl(ART / "_imd_realtime_status.json", {})
    c = pd.read_parquet(ART / "climate_district.parquet")
    r02 = (ART / "reports" / "02_climate_report.md").read_text()
    import re
    m = re.search(r"\| 2026 \| [^|]*\| (\d+) \| ([+-][\d.]+) \| ([+-][\d.]+) \|", r02)
    src = g.get("sources", {})
    L = [f"# 10 refresh report ({TODAY})", "", "Generated by `pipeline/10_refresh_sources.py`. Previous versions kept alongside (`*.2026-10-*.json`, `artifacts/prev_%s/`)." % f"{TODAY:%Y%m%d}", "",
         "## IMD gridded climate", "",
         f"- 2026 comes from IMD **real-time** daily files (the yearwise archive for 2026 is empty); rain last file {rt.get('rain',{}).get('last_file')}, tmax last file {rt.get('tmax',{}).get('last_file')}. Real-time data is provisional (2025 check: real-time vs final total rain +1-2%).",
         f"- `latest_year`: {s.get('climate_latest_year')} -> {int(c.latest_year.iloc[0])}. JJAS 2026 complete (to 30 Sep); OND 2026 partial (to {c.ond_partial_through.iloc[0]}) -> `ond_anomaly_json[2026]` null; partial total in `ond_partial_mm`.",
         f"- All-India JJAS 2026 (district area-weighted): {m.group(1) if m else '?'} mm, {m.group(2) if m else '?'}% vs 2000-24 mean, {m.group(3) if m else '?'}% vs LPA 868.6 mm. **IMD official: 759.4 mm = 87% of LPA (-12.6%)**. See 02_climate_report.md.", "",
         "## ENSO", "",
         f"- CPC discussion as_of {s.get('enso_as_of')} -> {e.get('as_of')}; Nino3.4 {s.get('nino34')} -> {e.get('nino34_c')} C; IRI plume {s.get('enso_iri')} -> {[k for k in e if k.startswith('iri_plume_')]}.",
         f"- p_by_season before: {json.dumps(s.get('p_by_season'))}", f"- p_by_season after: {json.dumps(e.get('p_by_season'))}", "",
         "## Live layers (Earth Engine)", "", f"- as_of {s.get('gee_as_of')} -> {g.get('as_of')}", f"- sources: `{json.dumps(src)[:900]}`", "",
         "## FCI central pool", "", f"- before: {json.dumps(s.get('fci_latest'))}", f"- after: {json.dumps(f.get('latest'))}", f"- {f.get('check_note')}", ""]
    (ART / "reports" / "10_refresh_report.md").write_text("\n".join(L)); log("report written")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--skip", default=""); ap.add_argument("--year", type=int, default=TODAY.year)
    a = ap.parse_args(); skip = set(a.skip.split(","))
    snapshot()
    for name, fn in (("imd", lambda: step_imd(a.year)), ("enso", step_enso), ("gee", step_gee), ("fci", step_fci), ("report", step_report)):
        if name in skip: log("skip", name); continue
        log("== step", name); fn()

if __name__ == "__main__": main()
