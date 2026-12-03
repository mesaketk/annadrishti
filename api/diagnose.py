"""Crop photo check: POST /api/diagnose/{lgd} (multipart `photo`).

Two Gemini calls with a retrieval step between them, so the advice is written from the project's own data:
  1. Gemini (vision) looks at the photo and returns a small JSON reading: crop, likely problem, how sure, what it sees.
  2. The server looks up the knowledge base for that crop + problem and reads the district's live weather and season risk.
  3. Gemini writes short advice in the farmer's language from ONLY those entries and facts.
The response carries `facts_used` and `guidance` so the page can show what the answer was built from. The photo is not
stored. A photo reading is a suggestion, never a confirmed diagnosis: the reply always points to the KVK / Kisan Call Centre.
"""
from __future__ import annotations

import json
import logging
from types import SimpleNamespace
from typing import Any

from fastapi import HTTPException

from . import advice_lines as A
from . import config, data, knowledge, live_tools, llm, personalize, seasons, tools

log = logging.getLogger("annadrishti.diagnose")

MAX_PHOTO_BYTES = 3 * 1024 * 1024
MAX_BODY_BYTES = MAX_PHOTO_BYTES + 64 * 1024
MAX_NOTE_CHARS = 300
CATEGORIES = ("disease", "pest", "nutrient", "water_stress", "heat_or_cold", "weed", "healthy", "unclear")
CONFIDENCE = ("low", "medium", "high")


def sniff_image(raw: bytes) -> str | None:
    """MIME type from the file's first bytes (the client's content-type is not trusted)."""
    if raw[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    return None


def validate_photo(raw: bytes) -> tuple[bytes, str]:
    if not raw:
        raise HTTPException(status_code=422, detail="photo is empty")
    if len(raw) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=413, detail={"error": "payload_too_large", "max_bytes": MAX_PHOTO_BYTES})
    mime = sniff_image(raw)
    if mime is None:
        raise HTTPException(status_code=415, detail="photo must be a JPEG, PNG or WebP image")
    return raw, mime


# ------------------------------------------------------------------ step 1: read the photo
def _no_thinking():
    """Thinking off: measured 4 s instead of 7 s per call on gemini-3.8-flash with the same reading (3 Dec 2026)."""
    from google.genai import types
    return types.ThinkingConfig(thinking_budget=0)


LOOK_SYSTEM = """You look at one photo sent by an Indian farmer and describe what is visible on the crop.
Return JSON only. Rules:
- is_plant: false if the photo does not show a crop, plant, leaf, fruit, grain, soil or field. Then leave the rest empty.
- crop: the crop's common English name in lower case (for example "rice", "wheat", "cotton", "tomato"); "" if you cannot tell. Use the farmer's stated crop if the photo does not contradict it.
- problem: the single most likely problem, as a short common English name (for example "leaf blast", "yellow rust", "aphids", "nitrogen deficiency", "water stress"). "none visible" if the plant looks healthy. "unclear" if you cannot tell.
- category: one of disease, pest, nutrient, water_stress, heat_or_cold, weed, healthy, unclear.
- confidence: high only when the signs are distinctive and clearly visible; medium when likely but other causes fit; low when the photo is blurred, far away, or the signs are general (yellowing, wilting).
- seen: one or two short sentences in the REPLY LANGUAGE saying what you can see in the photo (colour, shape and place of the marks). No advice here.
- other_possible: up to two other causes that could look the same, short English names.
- search_terms: 3 to 8 English keywords for looking up guidance (crop, problem, symptom words).
Never name a pesticide or a dose. Do not guess a district, a date or a number."""

LOOK_SCHEMA = {
    "type": "object",
    "properties": {
        "is_plant": {"type": "boolean"},
        "crop": {"type": "string"},
        "problem": {"type": "string"},
        "category": {"type": "string", "enum": list(CATEGORIES)},
        "confidence": {"type": "string", "enum": list(CONFIDENCE)},
        "seen": {"type": "string"},
        "other_possible": {"type": "array", "items": {"type": "string"}},
        "search_terms": {"type": "string"},
    },
    "required": ["is_plant", "crop", "problem", "category", "confidence", "seen", "search_terms"],
}


def _look(photo: bytes, mime: str, language: str, d: dict, kind: str | None, crop: str | None, note: str | None) -> dict:
    from google.genai import types

    tops = ", ".join(personalize.district_top_crops(d, kind)[:6])
    ctx = (f"REPLY LANGUAGE: {llm.LANGUAGES.get(language, 'English')}\nDistrict: {d.get('district')}, {d.get('state')}. "
           f"Common crops here this season: {tops or 'unknown'}.\n"
           f"Farmer's crop (if stated): {crop or 'not stated'}\nFarmer's note (if any): {note or 'none'}")
    cfg = types.GenerateContentConfig(system_instruction=LOOK_SYSTEM, temperature=0.0, thinking_config=_no_thinking(),
                                      response_mime_type="application/json", response_json_schema=LOOK_SCHEMA)
    parts = [types.Part.from_bytes(data=photo, mime_type=mime), types.Part.from_text(text=ctx)]
    resp, model = llm.generate_with_fallback(llm.get_client(), llm.preferred_model(config.gemini_model()), budget_s=30.0,
                                             contents=[types.Content(role="user", parts=parts)], config=cfg)
    try:
        j = json.loads(resp.text)
    except (ValueError, TypeError):
        j = {}
    return {**(j if isinstance(j, dict) else {}), "_model": model}


def _clean(raw: dict) -> dict:
    s = lambda k, n=120: str(raw.get(k) or "").strip()[:n]  # noqa: E731
    cat = s("category", 20)
    conf = s("confidence", 10)
    other = raw.get("other_possible")
    return {"is_plant": raw.get("is_plant") is True,
            "crop": s("crop", 40).lower(), "problem": s("problem", 80),
            "category": cat if cat in CATEGORIES else "unclear",
            "confidence": conf if conf in CONFIDENCE else "low",
            "seen": s("seen", 400),
            "other_possible": [str(x).strip()[:60] for x in other if str(x).strip()][:2] if isinstance(other, list) else [],
            "search_terms": s("search_terms", 160)}


# ------------------------------------------------------------------ step 2: the project's own facts
def _facts(d: dict, scenario: str) -> tuple[list[dict], dict]:
    """(facts shown to the user, raw blocks handed to the model). Every value comes from the district record."""
    sess = SimpleNamespace(d=d, scenario=scenario, profile={})
    w = live_tools.tool_get_weather_now(sess)
    facts: list[dict] = []
    r30, r7 = w.get("rain_last_30_days"), w.get("rain_next_7_days")
    if r30:
        facts.append({"label": "Rain, last 30 days",
                      "value": f"{r30.get('vs_normal_percent_rounded')}% {r30.get('direction')}", "source": r30.get("source")})
    if r7:
        facts.append({"label": "Rain, next 7 days", "value": f"about {r7.get('mm_rounded')} mm ({r7.get('label')})",
                      "source": r7.get("source")})
    if w.get("soil_moisture"):
        facts.append({"label": "Soil moisture", "value": w["soil_moisture"]["vs_normal"], "source": "ERA5-Land"})
    if w.get("vegetation"):
        facts.append({"label": "Crop greenness", "value": w["vegetation"]["vs_normal"], "source": "MODIS satellite"})
    risk = tools._risk(d, scenario)
    if risk.get("band"):
        facts.append({"label": "Season risk for this district", "value": str(risk["band"]), "source": "AnnaDrishti risk score"})
    return facts, {"weather": {k: v for k, v in w.items() if k != "say_hint"}, "weather_summary": w.get("say_hint"),
                   "season_risk_band": risk.get("band")}


def _guidance(reading: dict, crop: str | None) -> tuple[list[dict], list[dict]]:
    """(entries for the model, entries listed to the user). Uses the same safe presentation as the voice agent."""
    q = " ".join(x for x in (reading["problem"], reading["search_terms"], reading["category"].replace("_", " ")) if x)
    sess = SimpleNamespace(profile={})
    out = live_tools.tool_search_knowledge(sess, q, reading["crop"] or crop or None, None)
    results = out.get("results") or []
    shown = [{"id": r["id"], "crop": r["crop"], "topic": r["topic"], "source": r.get("source"),
              "source_url": r.get("source_url"), "review_status": r.get("review_status")} for r in results]
    return results, shown


# ------------------------------------------------------------------ step 3: write the advice
ADVISE_SYSTEM = """You are AnnaDrishti's crop helper for Indian farmers. You are given a reading of the farmer's photo, \
guidance entries from a knowledge base, and facts about the farmer's district. Write the reply in the REPLY LANGUAGE, in \
plain words a farmer uses, at most 130 words, as markdown with exactly these three parts:
1. One sentence: what the problem may be, with how sure you are ("this may be", "it looks like"). If confidence is low, say \
the photo is not enough to be sure.
2. A list of two to four short steps to take now.
3. One closing sentence: show the plant to the Krishi Vigyan Kendra or call the Kisan Call Centre on the number given, to confirm.
Rules:
- Take the steps ONLY from the GUIDANCE entries. If an entry has a "caution", give no figure for it. If there is no guidance, \
give only these general steps: keep the affected plants under watch, do not spray without advice, take a clear photo and a \
leaf sample to the KVK.
- Never give a pesticide name, dose, amount or date that is not written in a GUIDANCE entry.
- If a DISTRICT FACT about rain or soil explains or changes the advice (dry spell, wet week ahead), say so in one short clause. \
Do not invent weather.
- If the plant looks healthy, say so and give one or two care steps from the guidance, or none.
- No greeting, no headings, no English words when the reply language is not English, except crop or product names.
Return JSON: "advice" is the markdown reply; "used_guidance_ids" lists the "id" of every GUIDANCE entry whose text you actually used for a step (empty if none); "used_district_facts" is true only if a district fact appears in the reply."""

ADVISE_SCHEMA = {
    "type": "object",
    "properties": {"advice": {"type": "string"},
                   "used_guidance_ids": {"type": "array", "items": {"type": "string"}},
                   "used_district_facts": {"type": "boolean"}},
    "required": ["advice", "used_guidance_ids", "used_district_facts"],
}


def _advise(reading: dict, guidance: list[dict], blocks: dict, language: str, d: dict) -> tuple[str, str, set, bool]:
    from google.genai import types

    prompt = (f"REPLY LANGUAGE: {llm.LANGUAGES.get(language, 'English')}\n"
              f"KISAN CALL CENTRE NUMBER: {A.KCC_PHONE}\n"
              f"PHOTO READING: {json.dumps({k: v for k, v in reading.items() if k != 'search_terms'}, ensure_ascii=False)}\n"
              f"DISTRICT: {d.get('district')}, {d.get('state')}\n"
              f"DISTRICT FACTS: {json.dumps(blocks, ensure_ascii=False, default=str)}\n"
              f"GUIDANCE ({len(guidance)} entries): {json.dumps(guidance, ensure_ascii=False)}\n\nWrite the reply now.")
    resp, model = llm.generate_with_fallback(
        llm.get_client(), llm.preferred_model(config.gemini_model()), budget_s=30.0, contents=prompt,
        config=types.GenerateContentConfig(system_instruction=ADVISE_SYSTEM, temperature=0.2,
                                           thinking_config=_no_thinking(), response_mime_type="application/json",
                                           response_json_schema=ADVISE_SCHEMA))
    try:
        j = json.loads(resp.text)
    except (ValueError, TypeError):
        j = {}
    text = str((j if isinstance(j, dict) else {}).get("advice") or "").strip()
    if not text:
        raise RuntimeError("Gemini returned an empty response")
    ids = j.get("used_guidance_ids")
    return text, model, {str(x) for x in ids} if isinstance(ids, list) else set(), j.get("used_district_facts") is True


# ------------------------------------------------------------------ mock + entry point
def _mock(d: dict, language: str, crop: str | None) -> dict:
    c = (crop or (personalize.district_top_crops(d, None) or ["crop"])[0]).lower()
    return {"is_plant": True, "crop": c, "problem": "leaf spot (demo)", "category": "disease", "confidence": "low",
            "seen": "Demo reading: brown spots on the leaf." if language == "en" else "डेमो: पत्ती पर भूरे धब्बे।",
            "other_possible": [], "search_terms": f"{c} leaf spot disease"}


def run(lgd: int, photo: bytes, mime: str, *, language: str, scenario: str, crop: str | None, note: str | None) -> dict:
    d = data.district_by_lgd(lgd)
    if d is None:
        raise HTTPException(status_code=404, detail=f"unknown district lgd {lgd}")
    kind = seasons.season_kind_of(scenario, data.get_kpis()[0])
    mock = config.mock_llm()
    try:
        reading = _mock(d, language, crop) if mock else _clean(_look(photo, mime, language, d, kind, crop, note))
    except llm.LLMUnavailable:
        raise
    except Exception as e:  # noqa: BLE001
        log.exception("photo reading failed")
        raise HTTPException(status_code=502, detail={"error": f"Gemini request failed: {type(e).__name__}: {e}"})
    model = "mock-llm" if mock else config.gemini_model()
    base: dict[str, Any] = {"lgd": lgd, "district": d.get("district"), "language": language, "model": model,
                            "kcc_phone": A.KCC_PHONE, "stored": False}
    if not reading["is_plant"]:
        return {**base, "is_plant": False, "reading": None, "advice_markdown": None, "facts_used": [], "guidance": []}
    facts, blocks = _facts(d, scenario)
    for_model, shown = _guidance(reading, crop)
    if mock:
        advice = (f"**Demo text.** This may be {reading['problem']} on {reading['crop']}. Do not spray without advice; "
                  f"show a leaf to the Krishi Vigyan Kendra or call the Kisan Call Centre on {A.KCC_PHONE}.")
    else:
        try:
            advice, model, used, used_facts = _advise(reading, for_model, blocks, language, d)
            facts = [f for f in facts if used_facts or f["label"].startswith("Season risk")]  # weather only if the reply used it
            shown = [g for g in shown if g["id"] in used]      # list only the entries the reply was written from
        except llm.LLMUnavailable:
            raise
        except Exception as e:  # noqa: BLE001
            log.exception("photo advice failed")
            raise HTTPException(status_code=502, detail={"error": f"Gemini request failed: {type(e).__name__}: {e}"})
    public = {k: v for k, v in reading.items() if k != "search_terms"}
    return {**base, "model": model, "is_plant": True, "reading": public, "advice_markdown": advice,
            "facts_used": facts, "guidance": shown}
