"""Voice question flow for POST /api/voice/{lgd} (docs/SCHEMA.md Addendum J).

Gemini is used ONLY to (a) transcribe the farmer's audio and (b) classify it into {crop, district, question_type}
with a constrained JSON schema. The confirm question is a fixed template and every advice sentence comes from the
reviewed list in `advice_lines.py`, with numbers filled from district data. Gemini never writes advice or numbers.

Stages (request `stage`): ask -> response `confirm`; confirm_yes -> `answer`; confirm_no / low confidence ->
`missed`; second consecutive miss -> `handoff` (Kisan Call Centre).
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import logging
import re
import secrets
import threading
import time
import wave
from collections import OrderedDict
from typing import Any

from fastapi import HTTPException

from . import advice_lines as A
from . import config, data, langdetect, llm, personalize, ratelimit, seasons, tools

log = logging.getLogger("annadrishti.voice")

MAX_AUDIO_BYTES = 2 * 1024 * 1024
MAX_AUDIO_SECONDS = 60
MAX_TEXT_CHARS = 500
ALLOWED_MIME = {"audio/webm": "audio/webm", "audio/ogg": "audio/ogg", "audio/wav": "audio/wav",
                "audio/x-wav": "audio/wav", "audio/wave": "audio/wav", "audio/vnd.wave": "audio/wav"}
STAGES = ("ask", "confirm_yes", "confirm_no")
LANGUAGES = ("en", "hi", "mr", "te", "bn", "ta", "kn", "gu", "or")
MIN_CONFIDENCE = 0.5
MOCK_AUDIO_TRANSCRIPT = "इस बार चना बोऊँ या नहीं?"
SESSION_TTL_S = 900
SESSION_MAX = 5000
_SESSION_RX = re.compile(r"^[A-Za-z0-9_-]{6,40}$")
_CROP_RX = re.compile(r"^[A-Za-z][A-Za-z &()/.,'-]{0,39}$")


# ------------------------------------------------------------------ session store (in memory, per instance)
class Sessions:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._d: "OrderedDict[str, dict]" = OrderedDict()

    def get(self, sid: str) -> dict | None:
        with self._lock:
            v = self._d.get(sid)
            if v and time.monotonic() - v["ts"] > SESSION_TTL_S:
                del self._d[sid]
                return None
            return dict(v) if v else None

    def put(self, sid: str, value: dict) -> None:
        with self._lock:
            self._d[sid] = {**value, "ts": time.monotonic()}
            self._d.move_to_end(sid)
            while len(self._d) > SESSION_MAX:
                self._d.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._d.clear()


sessions = Sessions()


# ------------------------------------------------------------------ TTS (cached: only a miss costs quota)
class _AudioCache:
    def __init__(self, cap: int = 128) -> None:
        self._lock = threading.Lock()
        self._d: "OrderedDict[str, str]" = OrderedDict()
        self._cap = cap

    def get(self, k: str) -> str | None:
        with self._lock:
            v = self._d.get(k)
            if v is not None:
                self._d.move_to_end(k)
            return v

    def put(self, k: str, v: str) -> None:
        with self._lock:
            self._d[k] = v
            while len(self._d) > self._cap:
                self._d.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._d.clear()


audio_cache = _AudioCache()


def speak(text: str, lang: str, who: ratelimit.Caller) -> str | None:
    """base64 WAV of `text`, or None when TTS is unavailable (the caller still returns the captions)."""
    key = hashlib.sha256(f"{config.mock_llm()}|{lang}|{text}".encode()).hexdigest()
    hit = audio_cache.get(key)
    if hit:
        return hit
    if not config.mock_llm() and not llm.llm_ready():
        return None
    ratelimit.limiter.acquire("voice_tts", who)  # cache miss only
    try:
        wav = llm.silent_wav(0.5) if config.mock_llm() else llm.synthesize_speech(text)
    except Exception:  # noqa: BLE001 - captions are still useful without audio
        log.exception("voice TTS failed")
        return None
    b64 = base64.b64encode(wav).decode()
    audio_cache.put(key, b64)
    return b64


# ------------------------------------------------------------------ intent classification
CLASSIFY_SCHEMA = {
    "type": "object",
    "properties": {
        "heard": {"type": "string", "description": "verbatim transcript, in the language spoken"},
        "crop": {"type": "string", "description": "crop named, in English (e.g. Wheat, Gram, Rice); '' if none"},
        "district": {"type": "string", "description": "district named, in English; '' if none"},
        "question_type": {"type": "string", "enum": list(A.QUESTION_TYPES)},
        "confidence": {"type": "number", "description": "0-1: how sure you are of the transcript and the classes"},
    },
    "required": ["heard", "crop", "district", "question_type", "confidence"],
}
CLASSIFY_SYSTEM = (
    "You transcribe a farmer's short spoken question and classify it. You do NOT answer it, advise, or add facts. "
    "Return JSON only. question_type: sowing (what/when to sow or plant), water (irrigation, rain, drought), "
    "insurance (crop insurance, PMFBY, compensation), pest (insects, disease), price (market price, MSP, selling), "
    "other (anything else). Set crop and district only if the farmer said them; else empty strings. "
    "If the audio is unclear or silent, set confidence below 0.3.")

_KEYWORDS = [  # (question_type, regex) - first match wins; used by the MOCK_LLM classifier only
    ("insurance", r"insur|pmfby|बीमा|विमा|బీమా|compensation"),
    ("pest", r"pest|insect|disease|कीड़|कीट|कीड|रोग|పురుగు|తెగుళ్"),
    ("price", r"price|mandi|msp|भाव|कीमत|मंडी|किंमत|ధర"),
    ("water", r"water|irrigat|rain|drought|पानी|सिंचाई|बारिश|पाणी|पाऊस|నీరు|వర్ష"),
    ("sowing", r"sow|plant|बो[ऊएँ]|बोना|बुवाई|पेर|విత్త|what to grow|kya bo"),
]


def _mock_classify(text: str | None, audio: bool, d: dict, scenario: str) -> dict:
    heard = text.strip() if text else MOCK_AUDIO_TRANSCRIPT
    low = heard.lower()
    qt = next((q for q, rx in _KEYWORDS if re.search(rx, low)), "other")
    if audio and not text:
        qt, crop = "sowing", "gram"
    else:
        crop = None
        for key, names in A.CROPS.items():
            if re.search(rf"\b{re.escape(key)}\b", low) or any(n.lower() in low for n in names.values()):
                crop = key
                break
        if crop is None:
            crop = next((v for k, v in A.CROP_ALIASES.items() if re.search(rf"\b{re.escape(k)}\b", low)), None)
    district = ""
    for x in data.get_districts()[0]:
        nm = str(x.get("district") or "")
        if len(nm) >= 3 and re.search(rf"\b{re.escape(nm.lower())}\b", low):
            district = nm
            break
    conf = 0.9 if len(re.sub(r"\W", "", heard)) >= 3 else 0.2
    return {"heard": heard, "crop": crop or "", "district": district, "question_type": qt, "confidence": conf}


def _gemini_classify(text: str | None, audio: tuple[bytes, str] | None, lang: str, d: dict, scenario: str,
                     auto: bool = False) -> dict:
    from google.genai import types

    kind = seasons.season_kind_of(scenario, data.get_kpis()[0])
    tops = ", ".join(personalize.district_top_crops(d, kind)[:5])
    spoken = (f"Language spoken: any Indian language (most likely {llm.LANGUAGES.get(lang, lang)}); transcribe in "
              f"the language and script actually spoken." if auto else f"Language spoken: {llm.LANGUAGES.get(lang, lang)}.")
    ctx = (f"{spoken} The farmer is probably in district "
           f"{d.get('district')}. Common crops here: {tops or 'unknown'}.")
    parts: list[Any] = []
    if audio:
        parts.append(types.Part.from_bytes(data=audio[0], mime_type=audio[1]))
        parts.append(types.Part.from_text(text=ctx + " Transcribe and classify the audio above."))
    else:
        parts.append(types.Part.from_text(text=ctx + f"\nFarmer's typed question: {text}"))
    cfg = types.GenerateContentConfig(system_instruction=CLASSIFY_SYSTEM, temperature=0.0,
                                      response_mime_type="application/json", response_json_schema=CLASSIFY_SCHEMA)
    client = llm.get_client()
    resp, _ = llm.generate_with_fallback(client, llm.preferred_model(config.gemini_model()), budget_s=20.0,
                                         contents=[types.Content(role="user", parts=parts)], config=cfg)
    try:
        j = json.loads(resp.text)
        return j if isinstance(j, dict) else {}
    except (ValueError, TypeError):
        return {}


def classify(text: str | None, audio: tuple[bytes, str] | None, lang: str, d: dict, scenario: str,
             auto: bool = False) -> dict:
    """-> {heard, crop, district, question_type, confidence} (raw, unvalidated)."""
    if config.mock_llm():
        return _mock_classify(text, audio is not None, d, scenario)
    if not llm.llm_ready():
        raise llm.LLMUnavailable("GEMINI_API_KEY not set")
    try:
        return _gemini_classify(text, audio, lang, d, scenario, auto)
    except llm.LLMUnavailable:
        raise
    except Exception as e:  # noqa: BLE001
        log.exception("voice classify failed")
        raise HTTPException(status_code=502, detail={"error": f"Gemini request failed: {type(e).__name__}: {e}"})


def _clean_intent(raw: dict, d: dict, scenario: str) -> tuple[dict, str, float]:
    """Validate the model output into the public intent + sanitised transcript + confidence."""
    heard = re.sub(r"\s+", " ", str(raw.get("heard") or "")).strip()[:300]
    qt = raw.get("question_type")
    qt = qt if qt in A.QUESTION_TYPES else "other"
    try:
        conf = max(0.0, min(1.0, float(raw.get("confidence"))))
    except (TypeError, ValueError):
        conf = 0.0
    if not heard:
        conf = 0.0
    target = d
    name = str(raw.get("district") or "").strip()
    if name:
        found = tools._find(name[:60])
        if len(found) == 1:
            target = found[0]
    crop_raw = str(raw.get("crop") or "").strip()
    key = A.canonical_crop(crop_raw)
    if key:
        crop = key.title() if key != "rapeseed & mustard" else "Rapeseed & Mustard"
    elif crop_raw and _CROP_RX.match(crop_raw):
        crop = crop_raw.title()
    else:
        crop = A.default_crop(target, scenario)
    return {"crop": crop, "district_lgd": target.get("lgd"), "question_type": qt}, heard, conf


# ------------------------------------------------------------------ audio validation
def validate_audio(raw: bytes, content_type: str | None, duration_s: float | None) -> tuple[bytes, str]:
    base = (content_type or "").split(";")[0].strip().lower()
    mime = ALLOWED_MIME.get(base)
    if not mime:
        raise HTTPException(status_code=415, detail={"error": "unsupported_media_type",
                                                     "message": "audio must be webm, ogg or wav"})
    if len(raw) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail={"error": "payload_too_large",
                                                     "message": f"audio must be at most {MAX_AUDIO_BYTES} bytes"})
    if not raw:
        raise HTTPException(status_code=422, detail="empty audio")
    secs = duration_s
    if mime == "audio/wav":
        try:
            with wave.open(io.BytesIO(raw)) as w:
                secs = w.getnframes() / float(w.getframerate() or 1)
        except Exception:  # noqa: BLE001
            raise HTTPException(status_code=422, detail="could not read the wav file")
    if secs is not None and secs > MAX_AUDIO_SECONDS:
        raise HTTPException(status_code=413, detail={"error": "audio_too_long",
                                                     "message": f"audio must be at most {MAX_AUDIO_SECONDS} seconds"})
    return raw, mime


# ------------------------------------------------------------------ the flow
def _resp(sid: str, stage: str, lang: str, *, heard: str | None = None, intent: dict | None = None,
          confirm: str | None = None, lines: list[str] | None = None, picture: str | None = None,
          followups: list[str] | None = None, audio: str | None = None, handoff: dict | None = None,
          misses: int = 0) -> dict:
    return {"session": sid, "stage": stage, "language": lang, "heard": heard, "intent": intent,
            "confirm_prompt": confirm, "answer_lines": lines or [], "picture": picture,
            "followups": followups or [], "audio_b64": audio, "handoff": handoff, "misses": misses,
            "advice_version": A.ADVICE_VERSION}


def _miss(sid: str, lang: str, prev: int, who: ratelimit.Caller, tts: bool, heard: str | None,
          intent: dict | None, sess: dict) -> dict:
    n = prev + 1
    if n >= 2:
        line = A.HANDOFF[lang]
        out = _resp(sid, "handoff", lang, heard=heard, intent=intent, lines=[line], handoff=dict(A.HANDOFF_INFO),
                    audio=speak(line, lang, who) if tts else None, misses=n)
    else:
        line = A.MISSED[lang]
        out = _resp(sid, "missed", lang, heard=heard, intent=intent, lines=[line],
                    audio=speak(line, lang, who) if tts else None, misses=n)
    sessions.put(sid, {**sess, "misses": n, "intent": None})
    return out


def handle(lgd: int, *, stage: str, text: str | None, audio: tuple[bytes, str] | None, language: str,
           scenario: str | None, session: str | None, misses: int, tts: bool, who: ratelimit.Caller,
           hint: str = "hi") -> dict:
    d = data.district_by_lgd(lgd)
    if d is None:
        raise HTTPException(status_code=404, detail=f"unknown district lgd {lgd}")
    auto = language == "auto"
    lang = (hint if auto else language)
    lang = lang if lang in A.LANGS else "hi"  # bn/ta/... have no reviewed lines yet
    scenario = scenario or A.sowing_now_scenario()
    sid = session if session and _SESSION_RX.match(session) else secrets.token_urlsafe(9)
    sess = sessions.get(sid) or {}
    prev = max(misses, int(sess.get("misses") or 0))
    if auto and stage != "ask" and sess.get("language") in A.LANGS:
        lang = sess["language"]  # keep answering in the language the question was asked in

    if stage == "ask":
        if not text and not audio:
            raise HTTPException(status_code=422, detail="provide `audio` or `text`")
        ratelimit.limiter.acquire("voice", who)
        if not config.mock_llm() and not llm.llm_ready():
            raise llm.LLMUnavailable("GEMINI_API_KEY not set")
        ratelimit.limiter.acquire("llm", who)  # classification is never cached
        raw = classify(text, audio, lang, d, scenario, auto=auto)
        intent, heard, conf = _clean_intent(raw, d, scenario)
        if auto:  # answer in the language the farmer spoke; lines exist for A.LANGS only, else English
            found = langdetect.detect(heard, prefer=lang)
            if found:
                lang = found if found in A.LANGS else "en"
        base = {"lgd": lgd, "language": lang, "scenario": scenario, "heard": heard}
        if conf < MIN_CONFIDENCE:
            return _miss(sid, lang, prev, who, tts, heard or None, None, base)
        target = data.district_by_lgd(intent["district_lgd"]) or d
        prompt = A.confirm_prompt(target, intent["question_type"], lang, intent["crop"], scenario)
        sessions.put(sid, {**base, "intent": intent, "misses": prev})
        return _resp(sid, "confirm", lang, heard=heard, intent=intent, confirm=prompt,
                     audio=speak(prompt, lang, who) if tts else None, misses=prev)

    intent = sess.get("intent")
    if stage == "confirm_no" or not intent:
        # no pending question (expired / unknown session) is treated like a miss: ask them to say it again
        return _miss(sid, lang, prev, who, tts, sess.get("heard"), None, {**sess, "lgd": lgd})
    # confirm_yes
    target = data.district_by_lgd(intent["district_lgd"]) or d
    ans = A.build_answer(target, sess.get("scenario") or scenario, intent["question_type"], lang, intent["crop"])
    sessions.put(sid, {**sess, "intent": None, "misses": 0})
    return _resp(sid, "answer", lang, heard=sess.get("heard"), intent=intent, lines=ans["lines"],
                 picture=ans["picture"], followups=ans["followups"],
                 audio=speak(" ".join(ans["lines"]), lang, who) if tts else None, misses=0)
