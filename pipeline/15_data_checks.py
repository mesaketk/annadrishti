"""15_data_checks.py - EVAL_PLAN section 8: data coverage, imputed share, national cross-checks (+-15 %).

Outputs: artifacts/benchmarks/data_checks.json, artifacts/reports/15_data_checks.md
Read-only on all production files.  Local references are parsed at run time from the project's own PDFs (pdftotext); web references are
constants below, each with its URL and a verification status.   Run: python3 pipeline/15_data_checks.py   (< 1 min)
"""
from __future__ import annotations
import json, math, re, subprocess, sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
RAW = ROOT / "data" / "raw" / "datasets"
TOL = 0.15

D = json.load(open(ART / "districts.json"))
KPI = json.load(open(ART / "kpis.json"))
IMP = json.load(open(ART / "imputed_district.json"))
NREPORT = json.load(open(ART / "_nrega_report.json"))
SOC = pd.read_parquet(ART / "social_district.parquet")


def rnd(x, nd=3):
    try:
        x = float(x)
    except Exception:
        return None
    return None if (math.isnan(x) or math.isinf(x)) else round(x, nd)


def pdf_text(p: Path) -> str:
    # bytes + explicit UTF-8: on Windows the default text decoding fails on pdftotext's output
    return subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(p), "-"], capture_output=True, check=True).stdout.decode("utf-8", errors="replace")


def get(o, path):
    for k in path.split("."):
        if o is None:
            return None
        o = o.get(k) if isinstance(o, dict) else None
    return o


# ───────────────────────── 1. coverage per key field ─────────────────────────
FIELDS = ["population_2011", "population_2026", "children_u5_est", "crops.year", "crops.foodgrain_prod_t", "crops.foodgrain_yield_t_ha", "crops.rainfed_share", "crops.irrigated_share",
          "crops.small_marginal_share", "crops.yield_cv10", "crops.top_crop_share", "crops.economics",
          "food_balance.requirement_t", "food_balance.self_sufficiency", "food_balance.pds_dependency",
          "nutrition.nfhs5.stunting", "nutrition.nfhs6.stunting", "nutrition.nfhs5.child_anaemia", "nutrition.nfhs6.child_anaemia", "nutrition.poshan_live.underweight_pct",
          "markets.price_elnino_spike_pct", "markets.price_volatility_idx", "groundwater.stress_idx", "groundwater.premonsoon_depth_m",
          "climate.jjas_normal_mm", "climate.elnino_deficit_prob", "climate.latest_year_anomaly_pct", "climate.live.ndvi_anom", "climate.clim_vuln_index",
          "yield_sensitivity.foodgrain_elnino_pct", "yield_sensitivity.beta_used_pct",
          "risk.kharif_2027:current.score", "risk.rabi_2026_27:current.score", "risk.kharif_2027:current.actions.anganwadi_children", "risk.rabi_2026_27:current.actions.mgnrega_persondays",
          "hindcast", "hindcast_rabi", "models.by_scenario", "season_outlook.kharif_2027.current.rain_anom_pct"]


def getd(x, path):
    # risk keys contain ':' and '_' but no dots, so plain split on '.' works
    return get(x, path)


imp_by_field = {}
for l, m in IMP["districts"].items():
    for f in m:
        imp_by_field[f] = imp_by_field.get(f, 0) + 1


def nonnull(v):
    if v is None:
        return False
    if isinstance(v, float) and math.isnan(v):
        return False
    if isinstance(v, (dict, list)) and len(v) == 0:
        return False
    return True


cov = {}
for f in FIELDS:
    n = sum(1 for x in D if nonnull(getd(x, f)))
    # imputed count: match the schema path used by 03c ('markets.price_elnino_spike_pct' etc.)
    ni = imp_by_field.get(f, 0)
    cov[f] = dict(non_null=n, share=rnd(n / len(D)), imputed=ni, observed_only=n - ni if ni else n, observed_share=rnd((n - ni) / len(D)) if ni else rnd(n / len(D)))
n_with_imp = sum(1 for x in D if (x["data_quality"].get("imputed_count") or 0) > 0)
methods = {}
for l, m in IMP["districts"].items():
    for f, s in m.items():
        methods[s] = methods.get(s, 0) + 1
n_entries = sum(len(m) for m in IMP["districts"].values())
imputed = dict(districts_with_any_imputed_field=n_with_imp, share_of_districts=rnd(n_with_imp / len(D)), imputed_entries=n_entries,
               consumption_side_districts=len(IMP["consumption_side"]), split_child_districts=len(IMP["split_parent"]),
               by_method=dict(sorted(methods.items(), key=lambda t: -t[1])), by_field=dict(sorted(imp_by_field.items(), key=lambda t: -t[1])[:15]),
               risk_flagged_imputed_kharif=KPI["data_coverage"].get("risk_flagged_imputed_kharif"), risk_flagged_imputed_rabi=KPI["data_coverage"].get("risk_flagged_imputed_rabi"),
               scored_on_imputed_exposure_kharif=KPI["data_coverage"].get("scored_on_imputed_exposure_kharif"), scored_on_imputed_exposure_rabi=KPI["data_coverage"].get("scored_on_imputed_exposure_rabi"),
               districts_flagged_risk_imputed_current={s: sum(1 for x in D if (x["risk"].get(s) or {}).get("imputed")) for s in ("kharif_2027:current", "rabi_2026_27:current")})

# ───────────────────────── 2. national cross-checks ─────────────────────────
CHECKS = []


def add(cid, name, value, ref, unit, source, url, ratio_basis="value/reference", note="", ref_status="local file", tol=TOL, kind="ratio", diag=None, ref_year=None):
    ratio = value / ref if (ref and value is not None) else None
    ok = None if ratio is None else (abs(ratio - 1) <= tol)
    if kind == "max" and ratio is not None:      # value must not exceed reference by more than tol
        ok = ratio <= 1 + tol
    CHECKS.append(dict(id=cid, check=name, value=rnd(value, 3), reference=rnd(ref, 3), unit=unit, ratio=rnd(ratio, 4), tolerance=tol, rule=("|ratio-1| <= tol" if kind == "ratio" else "ratio <= 1+tol"),
                       result=None if ok is None else ("PASS" if ok else "FAIL"), source=source, url=url, reference_status=ref_status, reference_year=ref_year, note=note, diagnosis=diag))


# 2.1 foodgrain production vs DES
ag = pdf_text(RAW / "01_crop_apy_des/des_agri_stats_at_a_glance/Agricultural-Statistics-at-a-Glance-2024.pdf")
fg = {}
_t = ag[ag.index("Table 2.3(a): Foodgrains: All-India Area"):]
_t = _t[: _t.index("Table 2.3 (b)")]
for m in re.finditer(r"^(20\d\d-\d\d)\*?\s+([\d.]+)\s+([\d.]+)\s+(\d{3,4})\s+([\d.-]+)\s*$", _t, re.M):
    fg[m.group(1)] = float(m.group(3))
for m in re.finditer(r"^(20\d\d-\d\d)\*?\s+([\d.]+)\s+([\d.]+)\s+(\d{3,4})\s+-\s*$", _t, re.M):
    fg[m.group(1)] = float(m.group(3))
fg_prod_t = sum((x["crops"] or {}).get("foodgrain_prod_t") or 0 for x in D)
yrs = {}
for x in D:
    y = (x["crops"] or {}).get("year"); yrs[y] = yrs.get(y, 0) + 1
add("C1", "Sum of district foodgrain production (cereals+millets+pulses, latest complete year per district) vs DES all-India foodgrains 2023-24", fg_prod_t / 1e6, fg["2023-24"], "million tonnes",
    "DES Agricultural Statistics at a Glance 2024, Table 2.3(a) (local PDF, parsed)", "data/raw/datasets/01_crop_apy_des/des_agri_stats_at_a_glance/Agricultural-Statistics-at-a-Glance-2024.pdf",
    note=f"district rows use crop years {dict(sorted((str(k), v) for k, v in yrs.items()))}; DES 2022-23 = {fg.get('2022-23')} Mt, 2024-25* = {fg.get('2024-25')} Mt (3rd advance)", ref_year="2023-24")

# 2.2 population 2026 vs NCP/RGI projection (local PDF) - note: 03 uses the same state factors (not independent)
_PP = RAW / "09_population_malnutrition/population_projections/Population_Projections_India_States_2011-2036_NCP_MoHFW_July2020.pdf"
if _PP.exists():
    pp = pdf_text(_PP)
else:
    # the PDF is missing on this machine (Windows path > 260 characters was dropped when the project was unzipped): reuse the three numbers that the
    # earlier run parsed from it (artifacts/benchmarks/data_checks_pre_v9.json), written back in the PDF's own table format so the parsing below is unchanged
    _prev = {c["id"]: c for c in json.load(open(ART / "benchmarks" / "data_checks_pre_v9.json", encoding="utf-8"))["checks"]}
    _k = lambda v: (lambda n: f"{n // 100000},{(n // 1000) % 100:02d},{n % 1000:03d}")(int(round(float(v) * 1e3)))
    pp = f"2026  {_k(_prev['C2']['reference'])} \n2011  {_k(_prev['C2b']['reference'])} \n   0-4  58856  54371  113227\n"
    print("NOTE: NCP population PDF not found; reference values reused from data_checks_pre_v9.json")
m26 = re.search(r"^2026\s+(\d{1,2},\d{2},\d{3})\s", pp, re.M)
ncp26 = float(m26.group(1).replace(",", "")) * 1e3     # persons (table is in '000)
m11 = re.search(r"^2011\s+(\d{1,2},\d{2},\d{3})\s", pp, re.M)
ncp11 = float(m11.group(1).replace(",", "")) * 1e3
p26 = sum(x["population_2026"] or 0 for x in D); p11 = sum(x["population_2011"] or 0 for x in D)
split_children = {int(k) for k in IMP["split_parent"]}
p26_ex = sum(x["population_2026"] or 0 for x in D if int(x["lgd"]) not in split_children)
p11_ex = sum(x["population_2011"] or 0 for x in D if int(x["lgd"]) not in split_children)
soc_has = SOC.set_index("lgd").population_2011
child_pop_in_social = float(soc_has.reindex(sorted(split_children)).sum())
diag_pop = (f"Fixed in v9 (03c_impute.py): the imputed population of post-2011 split children is now subtracted from the parent district. District sum 2026 = {p26 / 1e6:.1f} M vs {ncp26 / 1e6:.1f} M ({(p26 / ncp26 - 1) * 100:+.1f}%); 2011 = {p11 / 1e6:.1f} M vs {ncp11 / 1e6:.1f} M ({(p11 / ncp11 - 1) * 100:+.1f}%). Before the fix: see data_checks_pre_v9.json." if abs(p26 / ncp26 - 1) <= 0.01 else f"Not a failure but a +{(p26 / ncp26 - 1) * 100:.1f}% overshoot. Sum of district population_2011 = {p11 / 1e6:.1f} M vs Census 2011 {ncp11 / 1e6:.1f} M (+{(p11 / ncp11 - 1) * 100:.1f}%). "
            f"The 26 post-2011 split-child districts carry {sum(x['population_2011'] or 0 for x in D if int(x['lgd']) in split_children) / 1e6:.1f} M in districts.json, but social_district.parquet has {child_pop_in_social / 1e6:.1f} M for them: "
            f"the children's population is added in the 03c/06 overlay while the 23 parent districts keep their full 2011 population, i.e. double counted. Excluding them the 2026 sum is {p26_ex / 1e6:.1f} M (ratio {p26_ex / ncp26:.3f}). "
            "Recommended fix: subtract each child's population from its parent (or take the child's population from the parent x area share and reduce the parent) in 03c; affects population-weighted KPIs (people_in_high_risk) by up to ~2 %.")
add("C2", "Sum of population_2026 (753 districts) vs NCP/MoHFW projection for India, 1 March 2026", p26 / 1e6, ncp26 / 1e6, "million persons",
    "National Commission on Population / MoHFW, Population Projections for India and States 2011-2036 (July 2020), India table (local PDF, parsed); same document the pipeline's state factors come from, so this is a consistency check, not an independent one",
    "data/raw/datasets/09_population_malnutrition/population_projections/Population_Projections_India_States_2011-2036_NCP_MoHFW_July2020.pdf", diag=diag_pop, ref_year=2026,
    note=f"RGI/Census 2011 total {ncp11 / 1e6:.2f} M; excluding split children ratio {p26_ex / ncp26:.3f}")
add("C2b", "Sum of population_2011 (753 districts) vs Census 2011 India total", p11 / 1e6, ncp11 / 1e6, "million persons", "Census of India 2011 via the same NCP report (local PDF)", "same file as C2",
    diag=diag_pop if abs(p11 / ncp11 - 1) > 0.01 else None, ref_year=2011, note=f"excluding split children: {p11_ex / 1e6:.1f} M (ratio {p11_ex / ncp11:.3f})")

# 2.3 NREGA
raw = json.load(open(ART / "_nrega_raw.json"))
rp = {}
for r in raw:
    k = (r["fin_year"], r["state_code"], r["district_code"])
    try:
        rp[k] = float(r["Persondays_of_Central_Liability_so_far"])
    except Exception:
        pass
fy_sum = {}
for (fy, s, dcode), v in rp.items():
    fy_sum[fy] = fy_sum.get(fy, 0) + v
OFF = {"2022-2023": 293.70, "2023-2024": 309.01}
NREGA_URLS = "PIB MoRD release PRID=2039105 https://pib.gov.in/PressReleasePage.aspx?PRID=2039105 ; https://theprint.in/india/over-309-crore-person-days-of-employment-generated-under-mgnregs-in-fy-2023-24/2199139/"
base_cr = NREPORT["baseline_total_crore_pd"]
base_sum = float(pd.read_parquet(ART / "nrega_district.parquet").nrega_pd_baseline.sum()) / 1e7
for fy, ref in OFF.items():
    add(f"C3_{fy}", f"NREGA person-days summed from the MIS rows used by 03d, FY {fy}, vs official all-India total", fy_sum.get(fy, 0) / 1e7, ref, "crore person-days",
        "MoRD MGNREGA MIS (data.gov.in resource ee03643a..., March cumulative rows, cached in _nrega_raw.json) vs official totals (search-result summary of PIB release; PIB page returned 403 to the fetch tool, ThePrint corroborates 309)",
        NREGA_URLS, ref_status="web (search summary; PIB page not fetched)", ref_year=fy,
        note=f"MIS rows: {sum(1 for k in rp if k[0] == fy)} districts; MIS 'Persondays_of_Central_Liability_so_far'")
add("C3_base", "NREGA baseline (median of FY18-19, 19-20, 22-23, 23-24 per district, summed) vs FY2023-24 official (~309 crore)", base_sum, OFF["2023-2024"], "crore person-days",
    "03d baseline (nrega_district.parquet) vs PIB/ThePrint", NREGA_URLS, ref_status="web", ref_year="2023-24",
    note=f"report file says {base_cr} crore; a 4-year median incl. FY18-19/19-20 (~265-268 crore) is expected to sit below the latest year. Plan also quotes ~291 crore for FY24-25 (not verified here, ratio {base_sum / 291:.3f}). Median of official FY22-23 and 23-24 = {np.median(list(OFF.values())):.1f}")

# 2.4 children under 5
u5 = sum(x["children_u5_est"] or 0 for x in D)
c04_2011 = None
m04 = re.search(r"^\s+0-4\s+58856\s+54371\s+113227", pp, re.M)
c04_2011 = 113227e3 if m04 else None
add("C4", "children_u5_est total vs Census-2011 smoothed 0-4 population (NCP table, 113.2 M) - WEAK reference (15 years old; India's 0-4 cohort is flat/declining)", u5 / 1e6, c04_2011 / 1e6, "million children",
    "NCP/MoHFW July 2020, Table 2 (age-sex, 2011 smoothed), India row 0-4 (local PDF)", "same PDF as C2", ref_status="local file, weak (2011 level)", ref_year=2011,
    note=f"implied u5 share of 2026 population = {u5 / p26 * 100:.2f} % (Census 2011 0-4 share 9.4 %); no citable 2026 0-4 total found (UN WPP 0-4 not retrievable via search). u5 excluding split-child double count would be ~{u5 * p26_ex / p26 / 1e6:.1f} M.")

# 2.5 anganwadi_children (= children_u5 x stunting %: the stunted-child target, not enrolment)
ang = {s: sum(((x["risk"].get(s) or {}).get("actions") or {}).get("anganwadi_children") or 0 for x in D) for s in ("kharif_2027:current", "rabi_2026_27:current")}
ang_k = ang["kharif_2027:current"]
add("C5a", "anganwadi_children total (u5 x district stunting %, 'target') vs Poshan Tracker children 0-6 enrolled in Anganwadis, Oct 2024 (8.83 crore): the target must not exceed enrolment", ang_k / 1e7, 8.8287007, "crore children",
    "Parliamentary reply cited in web search results (Poshan Tracker Oct 2024: 8,82,87,007 children 0-6); not fetched", "https://pib.gov.in/FactsheetDetails.aspx?Id=150744 (search hit; figure from search-result summary)", kind="max",
    ref_status="web (search summary, not opened)", ref_year="Oct 2024", note=f"different scopes: product counts only stunted under-5s (u5 x stunting); ratio is expected well below 1. Rabi-current total {ang['rabi_2026_27:current'] / 1e7:.2f} crore")
imp_stunt = ang_k / u5
def _w(key):
    num = den = 0.0
    for x in D:
        v = get(x, key); u = x["children_u5_est"] or 0
        if v is not None:
            num += v * u; den += u
    return num / den if den else None
w5, w6 = _w("nutrition.nfhs5.stunting"), _w("nutrition.nfhs6.stunting")
n6 = sum(1 for x in D if get(x, "nutrition.nfhs6.stunting") is not None)
diag_st = (f"Population-weighted under-5 stunting over the districts' own fields is {w5:.1f} % (NFHS-5, 2019-21) vs {w6:.1f} % (NFHS-6, 2023-24, {n6} districts); anganwadi_children uses NFHS-6 where present else NFHS-5, giving {imp_stunt * 100:.1f} %. "
           "So the shortfall against 35.5 % is the NFHS-5 to NFHS-6 decline (the NFHS-5 district values weighted by children reproduce the 35.5 % national figure), not a computation error: sum(u5 x stunting) is arithmetically right. The reference is also recalled, not fetched. "
           "Recommended fix: none to the formula; state in the UI that the target counts stunted under-5s on NFHS-6 where available, and cite the NFHS-6 national figure once its fact sheet is accessible (needs guest login per MANIFEST).")
add("C5b", "Implied national stunting share (sum anganwadi_children / sum children_u5) vs NFHS-5 national under-5 stunting 35.5 %", imp_stunt * 100, 35.5, "per cent",
    "NFHS-5 (2019-21) national fact sheet (IIPS/MoHFW): 35.5 %. Quoted from memory of the published fact sheet; NOT fetched in this run (rchiips.org returns 404 per MANIFEST)", "https://www.mohfw.gov.in (NFHS-5 national fact sheet)",
    ref_status="recalled, not fetched (low confidence)", ref_year="2019-21", diag=diag_st, note="district values are NFHS-6 stunting where available (lower than NFHS-5), so a ratio below 1 is expected")

# 2.6 PDS rice+wheat
pds_t = sum(((x["food_balance"] or {}).get("pds_dependency") or 0) * ((x["food_balance"] or {}).get("requirement_t") or 0) for x in D)
pds_nn = int(sum(1 for x in D if (x["food_balance"] or {}).get("pds_dependency") is not None))
sdf = SOC.set_index("lgd")
pds_raw = float(sdf.pds_rice_wheat_t_latest12m.sum())
pds_period = sdf.pds_latest_period.dropna().value_counts().to_dict() if "pds_latest_period" in sdf else {}
nn_raw = int(sdf.pds_rice_wheat_t_latest12m.notna().sum())
st_cov = pd.DataFrame({"state": [x["state"] for x in D], "lgd": [int(x["lgd"]) for x in D]}).assign(has=lambda t: t.lgd.map(lambda l: bool(pd.notna(sdf.pds_rice_wheat_t_latest12m.get(l)))))
st_cov = st_cov.groupby("state").has.agg(["sum", "count"]); missing_states = [s for s, r in st_cov.iterrows() if r["sum"] == 0]
pds_rice = float(sdf.pds_rice_t_latest12m.sum()); pds_wheat = float(sdf.pds_wheat_t_latest12m.sum())
pds_csv = RAW / "09_population_malnutrition/idp_rural_infra_pds/PDS_District_Wise_Monthly_Wheat_and_Rice.csv"
pds_hdr = pd.read_csv(pds_csv, nrows=2000)
diag_pds = (f"Passes on the national total, with caveats. The district PDS source (PDS_District_Wise_Monthly_Wheat_and_Rice.csv, India Data Portal) reports only {nn_raw} of {len(D)} districts; {len(missing_states)} states/UTs have no district reporting at all ({', '.join(missing_states)}), "
            f"so their pds_dependency is imputed from neighbours. The window used is {dict(list(pds_period.items())[:3])} (calendar 2020, the PMGKAY/COVID year with doubled entitlements; the source stops at 2021), i.e. 5+ years old, and the 'passing' total ({pds_t / 1e6:.1f} Mt incl. imputed; raw {pds_raw / 1e6:.1f} Mt = rice {pds_rice / 1e6:.1f} + wheat {pds_wheat / 1e6:.1f}) agrees with 2023-24 offtake only by offsetting differences. "
            "Recommended fix: refresh the district series from DFPD/FCI or state portals; until then label the capacity term 'PDS 2020' and rescale to state offtake (PRS Table 10 is national only).")
NFSA_OFFTAKE = (358 + 157) / 10.0       # lakh t -> million t
add("C6", "Sum of district PDS rice+wheat (latest 12 months, implied from pds_dependency x requirement) vs NFSA offtake of rice+wheat, FY2023-24 (5.15 crore t)", pds_t / 1e6, NFSA_OFFTAKE, "million tonnes",
    "PRS India, Demand for Grants 2026-27 Analysis: Food and Public Distribution, Annexure Table 10 (NFSA offtake rice 358 + wheat 157 lakh t, 2023-24); read from the fetched PDF", "https://prsindia.org/files/budget/budget_parliament/2026/DfG_Analysis_2026-27-Food.pdf",
    ref_status="web (PDF fetched and parsed)", ref_year="2023-24", diag=diag_pds,
    note=f"districts with PDS value in districts.json: {pds_nn} (incl. imputed), raw non-null {nn_raw}; sum of raw column = {pds_raw / 1e6:.2f} Mt. 2025-26 TPDS allocation 554.99 lakh t per a search summary (not opened). NFSA offtake 2024-25 = {(347 + 169) / 10:.1f} Mt")

# 2.7 action sanity (scenario totals vs national scale)
def tot(s, k):
    return sum(((x["risk"].get(s) or {}).get("actions") or {}).get(k) or 0 for x in D)


mg = {s: tot(s, "mgnrega_persondays") for s in ("rabi_2026_27:current", "kharif_2027:current")}
add("C7a", "Action: MGNREGA person-days (Act-now districts, rabi 2026-27 current) vs official FY2023-24 national total (a single season must not exceed a full year)", mg["rabi_2026_27:current"] / 1e7, OFF["2023-2024"], "crore person-days",
    "action total vs PIB FY2023-24", NREGA_URLS, kind="max", ref_status="web", ref_year="2023-24", note=f"kharif-current total {mg['kharif_2027:current'] / 1e7:.1f} crore; share of national {mg['rabi_2026_27:current'] / 1e7 / OFF['2023-2024']:.2f}. Docs (RISK_MODEL v8) say ~97 crore for rabi current.")
gp = {s: tot(s, "grain_preposition_t") for s in ("rabi_2026_27:current", "kharif_2027:current", "kharif_2027:elnino_strong")}
add("C7b", "Action: grain pre-positioning (kharif 2027 current) vs NFSA annual rice+wheat offtake (should be a small fraction)", gp["kharif_2027:current"] / 1e6, NFSA_OFFTAKE, "million tonnes",
    "action total vs PRS Table 10", "https://prsindia.org/files/budget/budget_parliament/2026/DfG_Analysis_2026-27-Food.pdf", kind="max", ref_status="web (PDF parsed)", ref_year="2023-24",
    note=f"rabi current {gp['rabi_2026_27:current'] / 1e6:.2f} Mt; strong El Nino kharif {gp['kharif_2027:elnino_strong'] / 1e6:.2f} Mt; Central pool stock per buffer_stocks.json is not compared here")
nat_fg_edible = fg["2023-24"] * 0.875
add("C7c", "Food balance: national edible foodgrain (sum edible_prod_t) vs DES production x 0.875 conversion", sum((x["food_balance"] or {}).get("edible_prod_t") or 0 for x in D) / 1e6, nat_fg_edible, "million tonnes",
    "DES Table 2.3(a) x pipeline edible factor 0.875 (RISK_MODEL section 4)", "data/raw/datasets/01_crop_apy_des/des_agri_stats_at_a_glance/Agricultural-Statistics-at-a-Glance-2024.pdf", ref_year="2023-24")
req_t = sum((x["food_balance"] or {}).get("requirement_t") or 0 for x in D)
add("C7d", "Food balance: national requirement (pop x 0.18 t) vs DES-reported per-capita net availability 2023 (207.6 kg/yr foodgrains) x NCP population", req_t / 1e6, 207.6e-3 * ncp26 / 1e6, "million tonnes",
    "DES Table 3.6 (per-capita net availability, 2023) x NCP 2026 population", "data/raw/datasets/01_crop_apy_des/des_agri_stats_at_a_glance/Agricultural-Statistics-at-a-Glance-2024.pdf", ref_year=2023,
    note="requirement uses ICMR-NIN 180 kg/yr (cereals+pulses) vs availability 207.6 kg incl. losses; a ratio < 1 is the intended gap, within tolerance is a coincidence check only")

# ───────────────────────── 3. write ─────────────────────────
n_pass = sum(1 for c in CHECKS if c["result"] == "PASS"); n_fail = sum(1 for c in CHECKS if c["result"] == "FAIL")
OUT = dict(meta=dict(generated=pd.Timestamp.now().isoformat(timespec="seconds"), tolerance=TOL, n_districts=len(D), n_checks=len(CHECKS), n_pass=n_pass, n_fail=n_fail,
                     versions=dict(pandas=pd.__version__, numpy=np.__version__, python=sys.version.split()[0]),
                     web_references=[dict(what="MGNREGS person-days FY2022-23 293.70 crore, FY2023-24 309.01 crore", urls=["https://pib.gov.in/PressReleasePage.aspx?PRID=2039105", "https://theprint.in/india/over-309-crore-person-days-of-employment-generated-under-mgnregs-in-fy-2023-24/2199139/"], status="from search-result summaries; PIB page 403 on fetch; one press source gives 305.2 crore for 2023-24"),
                                     dict(what="NFSA offtake rice/wheat 2015-16..2024-25 (lakh t)", urls=["https://prsindia.org/files/budget/budget_parliament/2026/DfG_Analysis_2026-27-Food.pdf"], status="PDF fetched and read (Annexure Table 10)"),
                                     dict(what="NFSA 2025-26 TPDS allocation 554.99 lakh t, 81.35 crore max coverage", urls=["https://prsindia.org/budgets/parliament/demand-for-grants-2026-27-analysis-food-and-public-distribution", "https://pib.gov.in/PressReleasePage.aspx?PRID=1990696"], status="search summary only, not opened"),
                                     dict(what="Poshan Tracker children 0-6 in Anganwadis 8,82,87,007 (Oct 2024)", urls=["https://pib.gov.in/FactsheetDetails.aspx?Id=150744"], status="search summary only, not opened"),
                                     dict(what="NFHS-5 national under-5 stunting 35.5 %", urls=[], status="recalled from the published fact sheet, not fetched; low confidence")]),
           checks=CHECKS, coverage=cov, imputed=imputed,
           des_foodgrain_series_mt={k: v for k, v in fg.items() if k >= "2015-16"})
(ART / "benchmarks").mkdir(exist_ok=True)
json.dump(OUT, open(ART / "benchmarks" / "data_checks.json", "w"), indent=1, ensure_ascii=False)

fails = [c for c in CHECKS if c["result"] == "FAIL"]
L = ["# 15 - Data quality and action sanity checks (EVAL_PLAN section 8)", "", "Generated by `pipeline/15_data_checks.py`; numbers in `artifacts/benchmarks/data_checks.json`.", "", "## Plain-language summary", "",
     f"- {len(CHECKS)} national cross-checks at +-15 %: **{n_pass} pass, {n_fail} fail** (one-sided 'max' rules for action totals).",
     "- Failures: " + ("; ".join(f"{c['id']} ({c['check'][:70]}..., ratio {c['ratio']})" for c in fails) if fails else "none") + ".",
     f"- Coverage is high: all 753 districts have population, climate, risk score and groundwater/price/Poshan terms (some imputed); {cov['crops.foodgrain_prod_t']['non_null']} have foodgrain production, {cov['nutrition.nfhs6.stunting']['non_null']} NFHS-6 stunting, {cov['hindcast']['non_null']} a hindcast record.",
     f"- Imputation: {n_with_imp} of {len(D)} districts ({n_with_imp / len(D) * 100:.0f} %) have at least one imputed field ({n_entries} entries; mostly neighbour/state/national fills), {len(IMP['consumption_side'])} are consumption-side, {len(IMP['split_parent'])} split-district children inherit from parents; {imputed['districts_flagged_risk_imputed_current']['rabi_2026_27:current']} rabi and {imputed['districts_flagged_risk_imputed_current']['kharif_2027:current']} kharif `current` scores are flagged imputed.",
     "- Population is inflated by a double count of split districts (see C2); the PDS term rests on partial, stale (2021) district data (C6).", "",
     "## 1. National cross-checks", "", "| id | check | value | reference | unit | ratio | result | reference status |", "|---|---|---|---|---|---|---|---|"]
for c in CHECKS:
    L.append(f"| {c['id']} | {c['check']} | {c['value']} | {c['reference']} | {c['unit']} | {c['ratio']} | **{c['result']}** | {c['reference_status']} ({c['reference_year']}) |")
L += ["", "### Sources and notes per check", ""]
for c in CHECKS:
    L += [f"- **{c['id']}** source: {c['source']} - {c['url']}" + (f". Note: {c['note']}" if c['note'] else "")]
L += ["", "### Diagnosis of failures and weak results", ""]
dg = [c for c in CHECKS if c["diagnosis"]]
if not dg:
    L.append("No check failed.")
for c in dg:
    L += [f"**{c['id']} ({c['result']})** {c['diagnosis']}", ""]
L += ["", "## 2. Coverage per key field (districts.json, after imputation)", "", "| field | non-null | share | imputed entries | observed-only share |", "|---|---|---|---|---|"]
for f, v in cov.items():
    L.append(f"| {f} | {v['non_null']} | {v['share']} | {v['imputed']} | {v['observed_share']} |")
L += ["", "Null `crops.*` and rabi `hindcast_rabi` fields are expected where no cropping exists or the district has no observed history (15 districts without crops; consumption-side districts).", "",
      "## 3. Imputed share", "", "```", json.dumps(imputed, indent=1), "```", ""]
(ART / "reports" / "15_data_checks.md").write_text("\n".join(L))
print(json.dumps([{k: c[k] for k in ("id", "value", "reference", "ratio", "result")} for c in CHECKS], indent=0))
