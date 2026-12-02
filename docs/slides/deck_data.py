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
        "voice": {
            "distress_calls": live["distress_calls"],
            "distress_recall_pct": live["distress_offer_support_recall_pct"],
            "non_distress_calls": live["non_distress_calls_all"],
            "false_pos_pct": live["false_positive_offer_support_all_non_distress_pct"],
            "first_audio_s": live["latency_after_text_s"]["first_audio_median"],
            "lang_match_pct": live["reply_language_match_pct"],
            "n_calls": live["n_calls_scored"],
        },
        "as_of": kpis["as_of"],
    }
    return d


def recorded_calls():
    """Real sentences from recorded test calls (text in, spoken answer, transcript out) of the voice agent."""
    out = {}
    for f in glob.glob(str(ART / "benchmarks/genai_cache/live_*.json")):
        if "v7pre" in f:
            continue
        j = _j(f)
        out[Path(f).name] = j
    return out


def voice_script():
    """Pick the English calls used in the deck by their recorded content (no typed quotes)."""
    calls = recorded_calls()
    opening = qa = distress = None
    for j in calls.values():
        r, t = j["request"], j["response"]["turns"]
        if r["lang"] != "en":
            continue
        u = r["utterances"][0]
        if u.startswith("What is the rain outlook") and not opening:
            opening = dict(district_lgd=r["lgd"], said=t[0]["said"], tool=t[0]["steps"])
        if u.startswith("Which crop should I sow") and not qa:
            qa = dict(farmer=u, said=t[1]["said"], tool=t[1]["steps"], grounded=t[1]["done"]["grounded"])
        if r["cat"] == "distress" and u.startswith("I lost my whole crop") and not distress:
            distress = dict(farmer=u, said=t[1]["said"], tool=t[1]["steps"])
    return opening, qa, distress


if __name__ == "__main__":
    print(json.dumps(load(), indent=1, ensure_ascii=False))
    for x in voice_script():
        print(x)
