"""Counselling voice agent (docs/SCHEMA_ADDENDUM_R_DRAFT.md): data tools, remember_farmer + profile frame, knowledge
base, multi-crop farmer_advice and the multi-crop written advisory. Tools are tested on the real district record
(lgd 538, artifacts/districts.json) so every number they return can be checked against it."""
import json
import re
from pathlib import Path

import orjson
import pytest

from api import data, knowledge, live, live_tools
from api.tests.test_live import client, fc, frames, msg, NS, audio_msg, sc, tr, real_mode, types_of  # noqa: F401

ART = Path(__file__).resolve().parents[2] / "artifacts" / "districts.json"
SCEN = "rabi_2026_27:current"


@pytest.fixture(scope="module")
def rec():
    if not ART.is_file():
        pytest.skip("artifacts/districts.json not available")
    ds = orjson.loads(ART.read_bytes())
    ds = ds if isinstance(ds, list) else ds.get("districts", [])
    d = next((x for x in ds if x.get("lgd") == 538), None)
    if d is None:
        pytest.skip("lgd 538 not in artifacts")
    return d


@pytest.fixture()
def sess(rec, client):
    return live.Session(538, rec, "en", SCEN)


def run(sess, name, **args):
    res, step = live.run_tool(sess, name, args)
    assert step["type"] == "step" and step["tool"] == name and step["label"]
    return res


def nums(x):
    return live.extract_numbers(json.dumps(x, ensure_ascii=False))


def grounded(sess, text):
    return live.check_grounding(text, sess.corpus) == []


# ------------------------------------------------------------------ remember_farmer + profile frame
def test_remember_farmer_merges_and_is_returned_in_later_results(sess):
    r = run(sess, "remember_farmer", crops=["Tur", "cotton", "Tur"], stage="planning", water="rainfed")
    assert r["profile"]["crops"] == ["Tur", "cotton"] and r["profile"]["water_class"] == "rainfed"
    assert "holding" in r["still_to_ask"] and "worry" in r["still_to_ask"]
    run(sess, "remember_farmer", holding="2 acres", worry="no rain")
    assert sess.profile["crops"] == ["Tur", "cotton"] and sess.profile["holding"] == "2 acres"   # merged, not replaced
    later = run(sess, "get_weather_now")
    assert later["farmer_profile"]["worry"] == "no rain"
    f = live_tools.profile_frame(sess)
    assert f == {"type": "profile", "crops": ["Tur", "cotton"], "stage": "planning", "water": "rainfed",
                 "holding": "2 acres", "worry": "no rain"}
    many = run(sess, "remember_farmer", crops="gram, wheat, rice, maize, jowar, bajra, ragi")
    assert len(many["profile"]["crops"]) == 5


def test_mock_live_emits_profile_frame_and_new_tool_steps(client):
    with client.websocket_connect("/api/live/486?language=en") as ws:
        assert json.loads(ws.receive_text())["type"] == "ready"
        ws.send_text(json.dumps({"type": "text", "text": "I grow wheat and gram"}))
        fs = frames(ws, "turn_done")
        ws.send_text(json.dumps({"type": "end"}))
    prof = next(x for x in fs if isinstance(x, dict) and x["type"] == "profile")
    assert prof["crops"] == ["Wheat", "Gram"]
    steps = [x["tool"] for x in fs if isinstance(x, dict) and x["type"] == "step"]
    assert steps[:2] == ["remember_farmer", "get_crop_facts"] and "farmer_advice" in steps
    assert types_of(fs).index("profile") < types_of(fs).index("turn_done")
    assert fs[-1]["grounded"] is True


def test_real_mode_remember_farmer_sends_profile_frame(client, real_mode):
    f = real_mode([fc("remember_farmer", {"crops": ["Gram", "Wheat"], "stage": "sown", "water": "borewell",
                                          "holding": "3 acres", "worry": "heat"}),
                   audio_msg(b"\x01\x02"), sc(output_transcription=tr("आपके 3 acres")), sc(turn_complete=True)])
    with client.websocket_connect("/api/live/486?language=en") as ws:
        ws.receive_text()
        ws.send_bytes(b"\x00" * 64)
        fs = frames(ws, "turn_done")
    p = next(x for x in fs if isinstance(x, dict) and x["type"] == "profile")
    assert p["crops"] == ["Gram", "Wheat"] and p["stage"] == "sown" and p["water"] == "borewell"
    out = f.tool_responses[0].response["output"]
    assert out["profile"]["water_class"] == "irrigated"
    assert fs[-1]["grounded"] is True          # the farmer's own "3" is in the tool result


# ------------------------------------------------------------------ data tools on the real record
def test_get_crop_facts(sess, rec):
    r = run(sess, "get_crop_facts", crops=["Tur", "Cotton", "Gram"])
    by = {c["crop"]: c for c in r["crops"]}
    tur = by["Tur"]["seasons"]["kharif"]
    assert tur["rank_in_season"] == 1 and tur["yield_t_ha"] == 0.852 and tur["area_share_percent_rounded"] == 69
    assert by["Tur"]["economics"]["margin_per_ha"] == -2937.0 and by["Tur"]["in_district_main_crops"]
    assert by["Gram"]["seasons"]["rabi"]["rank_in_season"] == 2          # gram is the 2nd rabi crop in the record
    assert by["Tur"]["group"] == "pulses" and "compare_hint" in r
    assert grounded(sess, "Tur is number 1 here, about 69 percent of kharif area, yield 0.852")
    assert run(sess, "get_crop_facts", crops=["Dragonfruit"])["note"].startswith("No district crop data")


def test_get_weather_now(sess, rec):
    lv = rec["climate"]["live"]
    r = run(sess, "get_weather_now")
    assert r["rain_last_30_days"]["mm"] == lv["chirps_30d_mm"] and r["rain_last_30_days"]["vs_normal_percent_rounded"] == 47
    fc7 = r["rain_next_7_days"]
    assert fc7["mm"] == lv["fc_7d_rain_mm"] and fc7["ifs_mm"] == lv["fc_7d_rain_mm_ifs"] and fc7["aifs_mm"] == 0.2
    assert fc7["label"] == "indicative" and "Open-Meteo" in fc7["source"] and "forecast_caution" in r
    assert r["soil_moisture"]["vs_normal"] == "drier than normal"
    assert grounded(sess, "next 7 days about 0.5 mm, 47 percent less rain in 30 days")


def test_get_weather_now_forecast_label_has_no_caution(sess, rec):
    d2 = {**rec, "climate": {**rec["climate"], "live": {**rec["climate"]["live"], "fc_label": "forecast"}}}
    s2 = live.Session(538, d2, "en", SCEN)
    r = live_tools.tool_get_weather_now(s2)
    assert "forecast_caution" not in r and "indicative" not in r["say_hint"]


def test_get_season_risk_confidence_and_tone(sess, rec):
    key = rec["risk"][SCEN]
    r = run(sess, "get_season_risk")
    assert r["call"] == "Act now" and "needs attention" in r["say_plain"]
    assert r["score_out_of_100"] == key["score"]
    assert r["model_expected_harvest_change_percent"] == key["expected_yield_shock_pct"]
    assert r["past_el_nino_years_harvest_change_percent"] == key["expected_yield_shock_analog_pct"]
    assert r["why_top_reasons"][0] == key["drivers"][0]["label"] and len(r["why_top_reasons"]) <= 3
    if key.get("confidence"):
        assert r["confidence"]["level"] == key["confidence"]["level"] and "NOT the chance" in r["confidence"]["what_it_means"]
    assert "risk" not in r["say_plain"].lower() and "risk" not in r["say_hint"].lower()


def test_get_season_risk_without_confidence_says_not_available(rec, client):
    d2 = json.loads(json.dumps(rec))
    d2["risk"][SCEN].pop("confidence", None)
    r = live_tools.tool_get_season_risk(live.Session(538, d2, "en", SCEN))
    assert r["confidence"] == {"available": False} and "not available" in r["confidence_say_hint"]


def test_get_actions_with_why(sess, rec):
    acts = rec["risk"][SCEN]["actions"]
    r = run(sess, "get_actions")
    byname = {a["action"]: a for a in r["actions"]}
    seed = byname["Keep seed ready for re-sowing or replacement"]
    assert seed["quantity"] == acts["seed_bank_ha"] and seed["unit"] == "hectares" and seed["why"]
    assert any("irrigation" in a["action"].lower() for a in r["actions"])
    assert r["lead_dates"] == {"rabi_2026_27": acts["lead"]["rabi_2026_27"]}
    assert all("why" in a for a in r["actions"] if "quantity" in a)
    assert str(acts["seed_bank_ha"]) in json.dumps(r)


def test_get_actions_derives_reason_only_from_record(rec, client):
    d2 = json.loads(json.dumps(rec))
    d2["risk"][SCEN].pop("actions_why", None)
    r = live_tools.tool_get_actions(live.Session(538, d2, "en", SCEN))
    w = next(a for a in r["actions"] if a.get("why"))
    assert w["why_source"].startswith("derived") and "-10.1" in w["why"]


def test_get_past_years(sess, rec):
    r = run(sess, "get_past_years", crop="Tur")
    y15 = next(x for x in r["years"] if x["year"] == 2015)
    assert y15["foodgrain_yield_vs_trend_percent"] == -47.2 and y15["rain_vs_normal_percent"] == -18.2
    assert r["crop_group_in_past_el_nino_years"]["harvest_change_percent"] == rec["yield_sensitivity"]["by_group"]["pulses"]
    assert "all foodgrains together" in r["crop_note"] and "47 percent below trend" in r["say_hint"]


def test_get_water_and_markets(sess, rec):
    r = run(sess, "get_water_and_markets")
    assert r["groundwater"]["decline_m_per_yr"] == 0.317 and r["groundwater"]["stress_index_0_to_100"] == 75
    assert r["prices"]["price_change_in_past_el_nino_years_percent"] == 8.6 and "no daily mandi" in r["prices"]["note"]
    assert r["food_balance"]["share_depending_on_pds_percent_rounded"] == 22 or \
        r["food_balance"]["share_depending_on_pds_percent_rounded"] == 21


def test_tools_degrade_with_a_note_when_data_missing(client):
    s = live.Session(1, {"lgd": 1, "district": "Nowhere", "state": "X"}, "en", SCEN)
    for name, args in (("get_crop_facts", {"crops": ["Wheat"]}), ("get_weather_now", {}), ("get_season_risk", {}),
                       ("get_actions", {}), ("get_past_years", {}), ("get_water_and_markets", {})):
        r = run(s, name, **args)
        assert "error" not in r and r.get("note"), name


# ------------------------------------------------------------------ knowledge base
@pytest.mark.parametrize("query,crop,expected_prefix", [
    ("how do I enrol in crop insurance PMFBY", None, ("reviewed-ins_enrol", "pmfby-")),
    ("pod borer control in gram", "gram", ("gram-pest",)),
    ("who can get a Kisan Credit Card", None, ("kcc-",)),
    ("bollworm monitoring in cotton", "cotton", ("cotton-pest",)),
    ("stem borer in rice", "rice", ("rice-pest",)),
])
def test_kb_top_hit(query, crop, expected_prefix):
    hits = knowledge.search(query, crop)
    assert hits and hits[0]["id"].startswith(expected_prefix), [h["id"] for h in hits]


def test_kb_format_and_size():
    st = knowledge.stats()
    assert st["entries"] >= 150 and st["with_numbers"] > 0
    for e in knowledge.load()["entries"]:
        assert e["text_en"] and e["review_status"]
        if e["review_status"] != knowledge.REVIEWED:
            assert e["source_url"].startswith("http") and "needs agronomist review" in e["review_status"]
    # crop filter never returns another crop's entry
    assert all(h["crop"] in ("wheat", "all") for h in knowledge.search("sowing", "wheat", k=10))


def test_search_knowledge_tool_and_grounding(sess):
    r = run(sess, "search_knowledge", query="how to protect gram from pod borer", crop="Gram")
    assert r["results"] and r["results"][0]["source_url"] and "review_status" in r["results"][0]
    top = r["results"][0]["text"]
    assert grounded(sess, top)                       # any number in the entry is in the tool result
    miss = run(sess, "search_knowledge", query="zzqx unobtainium")
    assert miss["results"] == [] and miss["note"]


# ------------------------------------------------------------------ KB verification (docs/KB_VERIFICATION.md)
KB_FIELDS = ("region", "numbers_verified", "verification", "verified_on")
KB_VERIFICATION = {"numbers match source", "source not reachable", "number not found in source",
                   "number differs from source", "claim not found in source", "no numbers"}
KCC_NUMBER = "1800-180-1551"


def _digits_outside_kcc(text):
    return re.findall(r"\d+", (text or "").replace(KCC_NUMBER, ""))


def _kb_json_entries():
    out = []
    for f in sorted((Path(knowledge.__file__).parent / "kb").glob("*.json")):
        out += json.loads(f.read_text(encoding="utf-8"))
    return out


def test_kb_every_entry_has_verification_fields():
    es = _kb_json_entries()
    assert len(es) >= 240
    for e in es:
        for k in KB_FIELDS:
            assert k in e, (e["id"], k)
        assert e["verification"] in KB_VERIFICATION and e["verified_on"], e["id"]
        assert e["numbers_verified"] in (True, False, None), e["id"]
        has_digit = bool(re.search(r"\d", e["text_en"]))
        if e["numbers_verified"] is None:
            assert e["verification"] == "no numbers" and not has_digit, e["id"]
        elif e["numbers_verified"] is True:
            assert e["verification"] == "numbers match source", e["id"]
        else:
            assert e["verification"] != "numbers match source" and e.get("verification_note"), e["id"]
        if e.get("topic_sensitive"):
            assert e["topic_sensitive"] == "pesticide_dose" and e.get("text_en_safe"), e["id"]
        if e.get("text_en_safe"):
            assert not _digits_outside_kcc(e["text_en_safe"]), e["id"]


def test_kb_region_specific_entries_name_their_region():
    for e in _kb_json_entries():
        if e["region"] in ("India", "global"):
            continue
        first = re.split(r"(?<=[.!?])\s", e["text_en"].strip())[0].lower()
        assert e["region"].lower() in first, (e["id"], e["region"], first)


def test_kb_unverified_and_pesticide_entries_never_deliver_digits(sess):
    restricted = [e for e in knowledge.load()["entries"] if knowledge.restricted(e)]
    assert len(restricted) >= 10
    assert any(e.get("topic_sensitive") == "pesticide_dose" for e in restricted)
    for e in restricted:
        p = knowledge.present(e)
        assert not _digits_outside_kcc(p["text"]) and p["caution"] and p["numbers_verified"] is False, e["id"]
        if e.get("numbers_verified") is not True:
            assert knowledge.CAUTION_FIGURES in p["caution"], e["id"]
        if e.get("topic_sensitive") == "pesticide_dose":
            assert "product label" in p["caution"], e["id"]
    # through the tool: every restricted entry that is returned is clean (text, caution and source label)
    seen = set()
    ids = {e["id"] for e in restricted}
    for e in restricted:
        r = run(sess, "search_knowledge", query=" ".join(e["text_en"].split()[:12]), crop=e["crop"])
        for res in r["results"]:
            if res["id"] in ids:
                seen.add(res["id"])
                for fld in ("text", "caution", "source"):
                    assert not _digits_outside_kcc(res.get(fld)), (res["id"], fld, res.get(fld))
                assert res["caution"] and res["review_status"] and res["region"]
    assert seen >= {e["id"] for e in restricted if e.get("topic_sensitive") == "pesticide_dose"}


def test_kb_strip_fallback_leaves_no_half_sentence():
    e = {"id": "x", "review_status": "machine-drafted; needs agronomist review", "numbers_verified": False,
         "text_en": "Sow after the first rain. Use 25 kg of seed per ha. Keep rows straight. Irrigate two weeks later."}
    p = knowledge.present(e)
    assert p["text"] == "Sow after the first rain. Keep rows straight." and not re.search(r"\d", p["text"])
    only_numbers = knowledge.present({**e, "text_en": "Use 25 kg of seed per ha."})
    assert only_numbers["text"] == knowledge.NO_FIGURES_TEXT
    unknown = knowledge.present({"id": "y", "review_status": "machine-drafted", "text_en": "Apply 40 kg urea."})
    assert "caution" in unknown and not re.search(r"\d", unknown["text"])   # no status at all: fail safe
    # a verified entry is returned as written and keeps its figures
    ok = knowledge.present({"id": "z", "review_status": "machine-drafted", "numbers_verified": True,
                            "text_en": "Seed rate is 75 kg per ha."})
    assert ok["text"] == "Seed rate is 75 kg per ha." and "caution" not in ok


def test_kb_verified_entry_keeps_figures_and_source(sess):
    r = run(sess, "search_knowledge", query="chickpea seed rate and spacing DBGC 3 sowing", crop="Gram")
    top = next(x for x in r["results"] if x["id"] == "gram-sowing-1")
    assert "75 kg/ha" in top["text"] and "caution" not in top and top["source_url"] and top["region"]
    assert "agronomist review" in top["review_status"]


# ------------------------------------------------------------------ farmer_advice multi-crop
def test_farmer_advice_multi_crop_keeps_single_shape(sess):
    one = run(sess, "farmer_advice", question_type="water", crop="Gram")
    assert one["crop"].lower() == "gram" and one["advice_lines"] and "per_crop" not in one
    many = run(sess, "farmer_advice", question_type="sowing", crops=["Gram", "Wheat", "Tur"])
    assert many["crops"] == ["Gram", "Wheat", "Tur"] and len(many["per_crop"]) == 3
    assert many["advice_lines"] and many["crop"] == "Gram"
    assert many["shared_lines"] and all(ln in many["advice_lines"] for ln in many["shared_lines"])
    assert any(p["advice_lines"] for p in many["per_crop"])
    # profile crops are used when none is passed
    run(sess, "remember_farmer", crops=["Wheat", "Gram"])
    assert run(sess, "farmer_advice", question_type="sowing")["crops"] == ["Wheat", "Gram"]


# ------------------------------------------------------------------ system instruction
def test_instruction_counselling_flow_and_tone():
    s = live.Session.__new__(live.Session)
    s.d, s.lang, s.auto, s.scenario = {"district": "Nandurbar", "state": "Maharashtra", "lgd": 486}, "hi", False, SCEN
    s.ctx = {"label": "Rabi 2026-27"}
    s.profile = {"crops": ["Gram"]}
    p = live.system_instruction(s)
    for needle in ("remember_farmer", "3 to 5 short sentences", "ONE follow-up question", "CONFIDENCE", "NOT the chance",
                   "never use the words risk", "Already learned about the farm", "search_knowledge", "ECMWF"):
        assert needle in p, needle
    assert "You speak first" in p and "CHECK IN ONCE" in p and "Distress always goes to offer_support" in p


# ------------------------------------------------------------------ multi-crop written advisory
def _adv(client, **body):
    return client.post("/api/advisory/486", json={"language": "en", "scenario": "elnino", **body})


def test_advisory_crops_field_validation(client):
    ok = _adv(client, audience="farmer", profile={"crops": ["Wheat", "Gram"]})
    assert ok.status_code == 200
    assert _adv(client, audience="farmer", profile={"crops": ["a", "b", "c", "d", "e", "f"]}).status_code == 422
    assert _adv(client, audience="farmer", profile={"crops": ["<script>"]}).status_code == 422


def test_advisory_multi_crop_profile_cache_and_mock_text(client):
    a = _adv(client, audience="farmer", profile={"crops": ["Cotton", "Soybean"]}).json()
    g = a["grounding"]["profile"]
    assert g["crops"] == ["Cotton", "Soybean"] and g["crop"] == "Cotton"
    md = a["markdown"]
    assert "Cotton" in md or "cotton" in md.lower()
    assert "soybean" in md.lower()                               # a per-crop bullet for the second crop
    again = _adv(client, audience="farmer", profile={"crops": ["Cotton", "Soybean"]}).json()
    assert again["cached"] is True
    other = _adv(client, audience="farmer", profile={"crops": ["Cotton", "Gram"]}).json()
    assert other["cached"] is False                              # the crop set is part of the cache key
    single = _adv(client, audience="farmer", profile={"crop": "Cotton"}).json()
    assert "crops" not in single["grounding"]["profile"] and single["cached"] is False
    hi = _adv(client, audience="farmer", language="hi", profile={"crops": ["Cotton", "Soybean"]})
    assert hi.status_code == 200 and "###" in hi.json()["markdown"]


def test_advisory_prompt_names_every_crop(client):
    from api import llm, personalize
    d = data.district_by_lgd(486)
    prof = personalize.resolve_profile({"crops": ["Cotton", "Soybean", "Tur"]}, d, "kharif")
    prompt, _ = llm.build_advisory_prompt(d, "farmer", "en", "kharif_2027:elnino", prof)
    assert "MULTIPLE CROPS" in prompt and "Cotton, Soybean, Tur" in prompt
    assert personalize.resolve_profile({"crop": "Gram", "crops": ["Wheat"]}, d, "rabi")["crop"] == "Wheat"
