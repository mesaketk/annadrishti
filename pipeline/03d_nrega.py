"""NREGA (MGNREGS) district baseline + drought response -> artifacts/nrega_district.parquet.

Why: the old action target `mgnrega_persondays` = pop x agri-worker share x 0.4 x 50 days x rainfed share counted the
per-HOUSEHOLD average (50 days) for every farm WORKER, assumed every rainfed farm worker seeks work, did not vary by
scenario and summed to ~254 crore person-days for one season (India's whole FY 2023-24: ~309 crore). See
docs/RISK_MODEL.md "NREGA work-days (v8)".

What this step does
1. Fetch the Ministry of Rural Development's "District-wise MGNREGA Data at a Glance" (data.gov.in resource
   ee03643a-ee4c-48c2-ac30-9f2ff26ab722), March rows = full financial-year cumulative totals, FY 2018-19 .. 2023-24.
   Raw rows are cached in artifacts/_nrega_raw.json, so re-runs do not refetch (FORCE_FETCH=1 to refresh).
   The API key is the public data.gov.in sample key (published in their docs; 10 rows per call), or DATA_GOV_IN_KEY.
2. Match NREGA district names to LGD (state + normalised name, then a small alias table, then difflib >= 0.88).
3. Baseline person-days per district = median of the non-COVID years (FY 2018-19, 2019-20, 2022-23, 2023-24).
4. Drought response: within-district panel, FY t person-days vs the kharif-year t foodgrain yield anomaly (yield vs the
   district's own 2012-2024 trend), district and year fixed effects (year FE absorb COVID, wage and budget changes):
       log(PD_dt) = a_d + g_t + b * min(0, yield_anom_dt) + e
   b = % more NREGA work per 1 % harvest LOSS (anomaly vs the district trend; COVID years dropped). Reported with its standard error and n in artifacts/_nrega_report.json.
"""
from __future__ import annotations
import concurrent.futures as cf
import difflib, json, os, re, time, urllib.parse, urllib.request
import numpy as np
import pandas as pd
from common import ART, districts

RES = "ee03643a-ee4c-48c2-ac30-9f2ff26ab722"
KEY = os.environ.get("DATA_GOV_IN_KEY") or "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b"  # public sample key
FYS = ["2018-2019", "2019-2020", "2020-2021", "2021-2022", "2022-2023", "2023-2024"]
BASE_FYS = ["2018-2019", "2019-2020", "2022-2023", "2023-2024"]   # COVID years (2020-21, 2021-22) left out of the baseline
RAW_CACHE = ART / "_nrega_raw.json"
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:5.1f}s]", *a, flush=True)


def _get(params: dict, tries: int = 8) -> dict:
    url = f"https://api.data.gov.in/resource/{RES}?" + urllib.parse.urlencode({"api-key": KEY, "format": "json", **params})
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (pipeline)", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=40) as r:  # the API stalls Python-urllib's default User-Agent
                return json.loads(r.read().decode())
        except Exception as e:  # noqa: BLE001 - flaky public API: back off and retry
            if i == tries - 1:
                raise RuntimeError(f"data.gov.in failed after {tries} tries: {params} ({e})")
            time.sleep(10 * (i + 1))
    return {}


def fetch() -> list[dict]:
    """Resumable: every page is cached under artifacts/_nrega_pages/, so an interrupted run picks up where it stopped."""
    if RAW_CACHE.exists() and not os.environ.get("FORCE_FETCH"):
        return json.load(open(RAW_CACHE))
    pages = ART / "_nrega_pages"; pages.mkdir(exist_ok=True)
    rows: list[dict] = []
    for fy in FYS:
        f = {"filters[fin_year]": fy, "filters[month]": "March"}
        tf = pages / f"{fy}_total.json"
        if not tf.exists():
            json.dump(_get({**f, "limit": 1}).get("total") or 0, open(tf, "w"))
        total = int(json.load(open(tf)))
        offs = list(range(0, total, 10))
        todo = [o for o in offs if not (pages / f"{fy}_{o}.json").exists()]
        log(f"{fy}: {total} rows, {len(offs)} pages, {len(todo)} to fetch")

        def one(o, f=f, fy=fy):
            j = _get({**f, "limit": 10, "offset": o})
            json.dump(j.get("records") or [], open(pages / f"{fy}_{o}.json", "w"))

        with cf.ThreadPoolExecutor(2) as ex:
            list(ex.map(one, todo))
        for o in offs:
            rows += json.load(open(pages / f"{fy}_{o}.json"))
    json.dump(rows, open(RAW_CACHE, "w"))
    return rows


def norm(s: str) -> str:
    s = str(s).lower().replace("&", "and")
    return re.sub(r"[^a-z]", "", s)


# NREGA name (normalised) -> our district (normalised master name). Renamed districts map to the old name used by the
# boundary file; districts created after it map to their PARENT (their person-days are summed into the parent LGD).
ALIAS = {
    "gulbarga": "kalaburagi", "bengaluru": "bangalore", "dharwar": "dharwad",
    "nellore": "sripottisriramulunell", "kamrupmetro": "kamrupmetropolitan", "tamulpur": "baksa",
    "bemetara": "bametara", "dantewada": "dakshinbastardantewada", "kanker": "uttarbastarkanker", "kawardha": "kabeerdham",
    "korea": "koriya", "manendragarhchirmiribharatpur": "koriya", "khairagarhchhuikhadangandai": "rajnandgaon",
    "mohlamanpurambagarhchowki": "rajnandgaon", "sakti": "janjgirchampa", "sarangarhbilaigarh": "raigarh",
    "dadraandnagarhaveli": "dadraandnagarhaveli", "chhotaudepur": "chotaudaipur", "dang": "thedangs", "mewat": "nuh",
    "poonch": "punch", "rajauri": "rajouri", "shopian": "shupiyan", "eastsinghbum": "purbisinghbhum",
    "westsinghbhum": "pashchimisinghbhum", "koderma": "kodarma", "lehladakh": "leh", "lakshadweepdistrict": "lakshadweep",
    "khandwa": "eastnimar", "khargone": "westnimar", "narmadapuram": "hoshangabad", "narsinghpur": "narsimhapur",
    "beed": "bid", "chatrapatisambhajinagar": "aurangabad", "dharashiv": "osmanabad", "raigad": "raigarh",
    "siaha": "saiha", "bolangir": "balangir", "boudh": "baudh", "pondicherry": "puducherry", "bhatinda": "bathinda",
    "ferozepur": "firozpur", "mukatsar": "srimuktsarsahib", "nawanshahr": "shahidbhagatsinghnagar", "ropar": "rupnagar",
    "sasnagarmohali": "sahibzadaajitsinghnag", "chittorgarh": "chittaurgarh", "dholpur": "dhaulpur",
    "sriganganagar": "ganganagar", "gangtokdistrict": "eastdistrict", "pakyong": "eastdistrict",
    "mangandistrict": "northdistrict", "namchidistrict": "southdistrict", "gyalshingdistrict": "westdistrict",
    "soreng": "westdistrict", "tirupathur": "tiruppattur", "hanumakonda": "warangalurban", "warangal": "warangalrural",
    "jangaon": "jangoan", "jayashankerbhopalapally": "jayashankar", "medchal": "medchalmalkajgiri", "unakoti": "unokoti",
    "paurigarhwal": "garhwal", "ayodhya": "faizabad", "santravidasnagar": "bhadohi",
    "darjeelinggorkhahillcouncildghc": "darjiling", "siligurimahakumaparisad": "darjiling",
    "dinajpurdakshin": "dakshindinajpur", "dinajpuruttar": "uttardinajpur", "parganasnorth": "northtwentyfourpargan",
    "parganassouth": "southtwentyfourpargana", "paschimmedinipur": "medinipurwest",
}
STATE_ALIAS = {"orissa": "odisha", "dnhavelianddd": "dadranagarhavelidamananddiu",
               "thedadraandnagarhavelianddamananddiu": "dadranagarhavelidamananddiu"}


def match(raw: pd.DataFrame) -> pd.DataFrame:
    m = districts()[["lgd", "district", "state"]].copy()
    m["s"] = m.state.map(norm); m["d"] = m.district.map(norm)
    raw = raw.copy()
    raw["s"] = raw.state_name.map(norm).replace(STATE_ALIAS)
    raw["d"] = raw.district_name.map(norm).replace(ALIAS)
    out = []
    for (s, d), g in raw.groupby(["s", "d"]):
        cand = m[m.s == s]
        if cand.empty:  # state spelling differs: fall back to closest state name
            st = difflib.get_close_matches(s, m.s.unique().tolist(), n=1, cutoff=0.8)
            cand = m[m.s == st[0]] if st else m.iloc[0:0]
        hit = cand[cand.d == d]
        how = "name"
        if hit.empty and not cand.empty:
            best = difflib.get_close_matches(d, cand.d.tolist(), n=1, cutoff=0.88)
            hit = cand[cand.d == best[0]] if best else hit
            how = "fuzzy"
        out.append({"s": s, "d": d, "lgd": int(hit.lgd.iloc[0]) if len(hit) else None, "how": how if len(hit) else "none",
                    "nrega_name": g.district_name.iloc[0], "nrega_state": g.state_name.iloc[0]})
    return pd.DataFrame(out)


def main():
    rows = fetch()
    raw = pd.DataFrame(rows)
    log("raw rows", len(raw))
    num = ["Persondays_of_Central_Liability_so_far", "Total_Households_Worked", "Total_Individuals_Worked"]
    for c in num:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    # several snapshots per district-year can exist: the full-year figure is the largest cumulative value
    fy = (raw.groupby(["state_name", "district_name", "fin_year"], as_index=False)[num].max())
    mt = match(fy.drop_duplicates(["state_name", "district_name"]))
    fy["s"] = fy.state_name.map(norm).replace(STATE_ALIAS)
    fy["d"] = fy.district_name.map(norm).replace(ALIAS)
    fy = fy.merge(mt[["s", "d", "lgd", "how"]], on=["s", "d"], how="left")
    log("match:", mt.how.value_counts().to_dict())
    fy = fy[fy.lgd.notna()].copy(); fy["lgd"] = fy.lgd.astype(int)
    # a district split after 2018 maps several NREGA names to one LGD or vice versa: sum by lgd-year
    fy = fy.groupby(["lgd", "fin_year"], as_index=False)[num].sum()
    fy["year"] = fy.fin_year.str[:4].astype(int)
    fy = fy[fy.Persondays_of_Central_Liability_so_far > 0]

    base = (fy[fy.fin_year.isin(BASE_FYS)].groupby("lgd")
              .agg(nrega_pd_baseline=("Persondays_of_Central_Liability_so_far", "median"),
                   nrega_hh_baseline=("Total_Households_Worked", "median"),
                   nrega_years=("fin_year", "nunique")).reset_index())
    base["nrega_days_per_hh"] = base.nrega_pd_baseline / base.nrega_hh_baseline

    # ── drought response (panel FE) ──
    # harvest anomaly = log foodgrain yield vs the district's own 2012-2024 linear trend (so slow growth is not a "gain");
    # COVID years (FY 2020-21, 2021-22) dropped: work then tracked lockdown return migration, not harvests.
    p = pd.read_parquet(ART / "crops_district_year.parquet")[["lgd", "crop_year", "foodgrain_yield_t_ha"]]
    p = p[(p.crop_year >= 2012) & (p.foodgrain_yield_t_ha > 0)].copy()

    def _trend(g):
        g = g.copy()
        if len(g) >= 6:
            b_ = np.polyfit(g.crop_year, np.log(g.foodgrain_yield_t_ha), 1)
            g["anom"] = (np.log(g.foodgrain_yield_t_ha) - np.polyval(b_, g.crop_year)) * 100
        else:
            g["anom"] = np.nan
        return g
    p = p.groupby("lgd", group_keys=False).apply(_trend)
    pan = fy[~fy.year.isin([2020, 2021])].merge(p.rename(columns={"crop_year": "year"})[["lgd", "year", "anom"]],
                                               on=["lgd", "year"], how="inner").dropna(subset=["anom"])
    pan = pan[pan.groupby("lgd").year.transform("count") >= 3].copy()
    pan["y"] = np.log(pan.Persondays_of_Central_Liability_so_far)
    pan["loss"] = np.minimum(0, pan.anom)            # negative when harvest is below the district trend
    for c in ("y", "loss"):
        v = pan[c].copy()
        for _ in range(30):
            v = v - v.groupby(pan.lgd).transform("mean"); v = v - v.groupby(pan.year).transform("mean")
        pan[c + "_w"] = v
    x, y = pan.loss_w.values, pan.y_w.values
    b = float((x @ y) / (x @ x))
    res = y - b * x
    # cluster-robust (by district) standard error
    g = pd.DataFrame({"lgd": pan.lgd.values, "xe": x * res}).groupby("lgd").xe.sum().values
    se = float(np.sqrt((g @ g) / (x @ x) ** 2))
    # b is the change in log PD per 1 pp of harvest anomaly on the loss side; a LOSS is negative, so the % rise in
    # work per 1 % harvest loss is -b * 100 (log points ~ %).
    elast = -b * 100
    rep = {"source": f"data.gov.in resource {RES} (MoRD, District-wise MGNREGA Data at a Glance), March = full FY",
           "fin_years": FYS, "baseline_years": BASE_FYS,
           "match": mt.how.value_counts().to_dict(), "lgd_with_baseline": int(len(base)),
           "baseline_total_crore_pd": round(float(base.nrega_pd_baseline.sum()) / 1e7, 1),
           "panel": {"obs": int(len(pan)), "districts": int(pan.lgd.nunique()), "years": sorted(pan.year.unique().tolist())},
           "elasticity_pct_per_pct_loss": round(elast, 3), "elasticity_se": round(se * 100, 3),
           "unmatched": mt[mt.how == "none"][["nrega_state", "nrega_name"]].values.tolist()}
    json.dump(rep, open(ART / "_nrega_report.json", "w"), indent=1)
    base["nrega_elasticity"] = elast
    base.to_parquet(ART / "nrega_district.parquet", index=False)
    log(json.dumps({k: v for k, v in rep.items() if k != "unmatched"}))
    log("unmatched NREGA districts:", len(rep["unmatched"]))


if __name__ == "__main__":
    main()
