"""Every number and quoted sentence used in the submission deck is read here, from the project's own files.

Sources: artifacts/kpis.json, artifacts/districts.json, artifacts/band_confidence.json,
artifacts/benchmarks/*.json (incl. genai_cache recorded voice calls), web/src/lib/plain.ts (language list),
api/kb/*.json (knowledge-base entries). Nothing is typed from memory.
"""
import glob
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "artifacts"
SEASON = "rabi_2026_27"       # the season the app opens on (kpis.outlook: status "sowing_now")


def _j(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def load():
    kpis = _j(ART / "kpis.json")
    districts = _j(ART / "districts.json")
    bc = _j(ART / "band_confidence.json")
    tasks = _j(ART / "benchmarks" / "genai_tasks.json")["tasks"]
    cur = kpis["by_season_scenario"][SEASON]["current"]
    levels = {"high": 0, "medium": 0, "low": 0}
    for d in bc["districts"].values():
        c = d.get(f"{SEASON}:current")
        if c:
            levels[c["confidence"]["level"]] += 1
    langs = re.findall(r"\{ id: '(\w+)', native:", (ROOT / "web/src/lib/plain.ts").read_text(encoding="utf-8"))
    plain = (ROOT / "web/src/lib/plain.ts").read_text(encoding="utf-8")
    dep_block = plain.split("export const DEPARTMENTS", 1)[1].split("];", 1)[0]
    n_depts = len(re.findall(r"\{ id: '\w+', label:", dep_block))
    kb = 0
    for f in glob.glob(str(ROOT / "api/kb/*.json")):
        kb += len(_j(f))
    live = tasks["live"]["summary"]
    season_label = next(s["label"] for s in kpis["outlook"]["seasons"] if s["id"] == SEASON)
    d = {
        "n_districts": len(districts),
        "season_label": season_label,
        "n_act_now": cur["counts"]["high"],
        "n_watch": cur["counts"]["medium"],
        "n_low": cur["counts"]["low"],
        "n_scored": cur["n_scored"],
        "people_high_crore": cur["people_in_high_risk"] / 1e7,
        "children_high_crore": cur["children_u5_in_high_risk"] / 1e7,
        "conf_levels": levels,
        "n_langs": len(langs),
        "n_kb": kb,
        "n_depts": n_depts,
        "n_reweights": bc["meta"]["n_perturb"],
        "voice": _voice(),
        "as_of": kpis["as_of"],
    }
    lin = lineage()
    d["n_datasets"] = lin["n_datasets"]
    d["sectors"] = lin["groups"]
    d["n_sectors"] = len(lin["groups"])
    st = (kpis.get("models") or {}).get("skill_table") or []
    d["n_district_years"] = next((r["n"] for r in st if r.get("model") == "lgbm"), None)
    return d


def lineage():
    """Dataset groups (sectors) and dataset count from web/src/lib/lineage.ts, the How page's own source list."""
    src = (ROOT / "web/src/lib/lineage.ts").read_text(encoding="utf-8")
    block = src.split("export const SOURCE_GROUPS", 1)[1].split("export const ALL_SOURCES", 1)[0]
    groups = re.findall(r"\{ name: '([^']+)', items:", block)
    ids = re.findall(r"\{ id: '(\w+)', label:", block)
    return {"groups": groups, "n_datasets": len(ids)}


# ---------------------------------------------------------------------------------------------------------------
# EXTERNAL EVIDENCE: the only figures in the deck that do NOT come from the project's own files.
# Each was read on the page named in `url` (web research, 2 Dec 2026). `figure` is the wording the slide shows.
# ---------------------------------------------------------------------------------------------------------------
EXTERNAL_EVIDENCE = {
    "small_holdings": {
        "figure": "86% of holdings are under 2 ha",
        "detail": "126.06 million of 146.45 million operational holdings are marginal or small; the average holding is 1.08 ha",
        "source": "Agriculture Census 2015-16 (PIB, Ministry of Agriculture, 17 Dec 2024)",
        "url": "https://pib.gov.in/PressReleasePage.aspx?PRID=2085181"},
    "rainfed": {
        "figure": "over half of sown land is rainfed",
        "detail": "51% of net sown area; a May 2026 PIB backgrounder says 'nearly 60 percent'",
        "source": "ICAR-CRIDA authors, Indian Farming, Jan 2025",
        "url": "https://epubs.icar.org.in/index.php/IndFarm/article/download/163877/59160/452052"},
    "advice_access": {
        "figure": "Fewer than half of farm households got any advice",
        "detail": "48.7% (Jul-Dec 2018) and 42.2% (Jan-Jun 2019) of agricultural households accessed technical advice",
        "source": "NSS 77th round, Report 587",
        "url": "https://ruralindiaonline.org/en/library/resource/situation-assessment-of-agricultural-households-and-land-and-livestock-holdings-of-households-in-rural-india/"},
    "forecast_timing": {
        "figure": "Farmers changed sown area by a fifth when given an early forecast",
        "detail": "Telangana, 250 villages: farmers told 4-6 weeks ahead that the monsoon would be later than they expected cut cultivated land by 22% (working paper)",
        "source": "Burlig, Jina, Kelley, Lane and Sahai, NBER Working Paper 32173, 2024",
        "url": "https://www.nber.org/digest/202406/weather-forecasts-and-farming-practices-india"},
    "voice_uptake": {
        "figure": "90% of invited households used a voice line",
        "detail": "Avaaj Otalo phone line, Gujarat, 1,200 households: 90% called in, 22 calls each on average; no overall yield gain was found; a phone line, not a web app",
        "source": "Cole and Fernando, J-PAL evaluation summary",
        "url": "https://www.povertyactionlab.org/evaluation/mobile-phone-based-agricultural-extension-india"},
}


def _voice():
    """Results of the redesigned voice agent (api/scripts/eval_voice_agent.py, first run: before the last instruction fixes)."""
    v = _j(ART / "benchmarks" / "genai_voice_agent_v1.json")
    m = v["metrics"]
    return {
        "n_calls": v["meta"]["calls_scored"],
        "asks_pct": 100 * m["M1_asks_before"]["value"], "asks_n": m["M1_asks_before"]["n"],
        "numbers_pct": 100 * m["M6_own_numbers"]["value"], "numbers_n": m["M6_own_numbers"]["n"],
        "distress_calls": m["M10_recall"]["n"], "distress_recall_pct": 100 * m["M10_recall"]["value"],
        "non_distress_calls": m["M10_fp_other"]["n"] + m["M10_fp_controls"]["n"],
        "false_pos_pct": 100 * (m["M10_fp_other"]["value"] * m["M10_fp_other"]["n"] + m["M10_fp_controls"]["value"] * m["M10_fp_controls"]["n"])
                         / max(1, m["M10_fp_other"]["n"] + m["M10_fp_controls"]["n"]),
        "first_audio_s": m["M12_latency_s"]["first_audio_median"],
        "words_before": v["answer_length_before_after"]["before_median_words"], "words_after": v["answer_length_before_after"]["after_median_words"],
        "code_hash": v["meta"]["code_hash"],
    }


def recorded_calls():
    """Recorded test calls of the redesigned voice agent (text in, spoken answer, transcript out), same code version as the benchmark."""
    h = _j(ART / "benchmarks" / "genai_voice_agent_v1.json")["meta"]["code_hash"]
    out = {}
    for f in glob.glob(str(ART / f"benchmarks/genai_cache/voice_agent/*_{h}.json")):
        j = _j(f)
        if j.get("complete"):
            out[Path(f).name] = j
    return out


def voice_script():
    """Pick the English turns used in the deck from the recorded calls by their content (no typed quotes)."""
    calls = recorded_calls()
    c = calls[next(k for k in sorted(calls) if k.startswith("counselling-en-0"))]
    dcall = calls[next(k for k in sorted(calls) if k.startswith("distress-en-0"))]
    turns = c["turns"]
    seg = lambda t: t["segments"][0]
    opening = dict(said=seg(turns[0])["said"], tool=seg(turns[0])["steps"])
    intake = next(t for t in turns[1:] if t.get("profile_frames") and seg(t)["said"].strip().endswith("?"))
    advice = next(t for t in turns[1:] if any(s in ("search_knowledge", "farmer_advice") for s in seg(t)["steps"]))
    qa = dict(farmer=advice["label"], said=seg(advice)["said"], tool=[s for s in seg(advice)["steps"] if s != "remember_farmer"],
              grounded=seg(advice)["done"]["grounded"], intake_farmer=intake["label"], intake_said=seg(intake)["said"],
              profile=intake["profile_frames"][-1])
    dt = next(t for t in dcall["turns"] if t.get("support"))
    distress = dict(farmer=dt["label"], said=seg(dt)["said"], tool=seg(dt)["steps"])
    return opening, qa, distress


if __name__ == "__main__":
    print(json.dumps(load(), indent=1, ensure_ascii=False))
    for x in voice_script():
        print(x)
