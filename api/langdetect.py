"""Detect which Indian language a farmer is speaking from transcript text.

Used when the voice screens run with language "auto": the spoken question's transcript decides the language the
agent answers in and the language the app switches to. Script decides most languages outright; Hindi vs Marathi
(both Devanagari) is decided by common function words. Deterministic and offline: no model call.
"""
from __future__ import annotations

import re

# Unicode blocks -> language. Devanagari is resolved to hi/mr below.
_SCRIPTS: list[tuple[str, int, int]] = [
    ("deva", 0x0900, 0x097F), ("bn", 0x0980, 0x09FF), ("gu", 0x0A80, 0x0AFF), ("or", 0x0B00, 0x0B7F),
    ("ta", 0x0B80, 0x0BFF), ("te", 0x0C00, 0x0C7F), ("kn", 0x0C80, 0x0CFF),
]
# Words far more common in one of the two than the other (whole-word match on the transcript).
_MR = ("आहे", "आहेत", "नाही", "काय", "मध्ये", "माझ्या", "माझा", "माझी", "माझे", "आम्ही", "तुम्ही", "करू", "करावे", "करावी",
       "यंदा", "पाऊस", "पेरू", "पेरणी", "हरभरा", "सांगा", "कसा", "कशी", "कसे", "शेतात", "होईल", "पाणी", "द्या", "केव्हा",
       "कधी", "पाहिजे", "म्हणून", "आणि", "किती", "चालेल", "ला", "चा", "ची", "चे")
_HI = ("है", "हैं", "नहीं", "क्या", "में", "मेरा", "मेरी", "मेरे", "हम", "आप", "करूँ", "करूं", "करें", "बोऊँ", "बोऊं", "बारिश",
       "बुवाई", "बताओ", "बताइए", "बताइये", "कैसे", "कब", "होगी", "होगा", "पानी", "चाहिए", "और", "कितना", "कितनी", "इस",
       "बार", "या", "का", "के", "की", "को", "से")
_WORD = re.compile(r"[ऀ-ॿ]+")
_LATIN = re.compile(r"[A-Za-z]")

LANGS = ("en", "hi", "mr", "te", "bn", "ta", "kn", "gu", "or")


def _script_counts(text: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for ch in text:
        o = ord(ch)
        for name, lo, hi in _SCRIPTS:
            if lo <= o <= hi:
                out[name] = out.get(name, 0) + 1
                break
        else:
            if _LATIN.match(ch):
                out["en"] = out.get("en", 0) + 1
    return out


# Marathi-only spelling cues (Dec 2026 eval: half of Marathi lines were read as Hindi because none of the words above occurred).
# The letter ळ is not used in Hindi; the endings are Marathi case / verb endings that Hindi words do not take.
_MR_MORE = ("किंवा", "करा", "पाहा", "पहा", "तुमचा", "तुमची", "तुमचे", "तुमच्या", "आपल्या", "सुमारे", "पण", "नका", "होते", "असल्यास", "साठी",
            "पेक्षा", "मधील", "घ्या", "घ्यावा", "लिहा", "निवडा", "विचारा", "झाले", "झाला", "झाली", "आता", "इथे", "तिथे", "कोणत्या", "कोणाच्या")
_MR_ENDINGS = ("च्या", "ांची", "ांचा", "ांचे", "ांना", "ामुळे", "ासाठी", "ण्यासाठी", "पेक्षा", "ातील", "ल्यास", "ायचे", "ायची", "णारा", "णारी",
               "णारे", "ेची", "ेचा", "ेचे", "ीची", "ीचा", "ीचे", "्यात", "्याला", "ांत")


def _mr_cues(words: list[str]) -> int:
    n = 0
    for w in words:
        if "ळ" in w or w in _MR_MORE or (len(w) > 3 and w.endswith(_MR_ENDINGS)):
            n += 1
    return n


def hindi_or_marathi(text: str, prefer: str | None = None) -> str:
    words = _WORD.findall(text)
    mr = sum(w in _MR for w in words) + _mr_cues(words)
    hi = sum(w in _HI for w in words)
    if mr > hi:
        return "mr"
    if hi > mr:
        return "hi"
    return prefer if prefer in ("hi", "mr") else "hi"


def detect(text: str | None, prefer: str | None = None, min_letters: int = 4) -> str | None:
    """-> language code, or None when there is too little text to tell.

    `prefer` breaks Hindi/Marathi ties (pass the language currently in use so a short ambiguous phrase does not
    flip it)."""
    if not text:
        return None
    counts = _script_counts(text)
    total = sum(counts.values())
    if total < min_letters:
        return None
    script, n = max(counts.items(), key=lambda kv: kv[1])
    if n < total * 0.6:  # mixed script (e.g. Hindi with an English crop name): go with the Indic script if any
        indic = {k: v for k, v in counts.items() if k != "en"}
        if not indic:
            return None
        script = max(indic.items(), key=lambda kv: kv[1])[0]
    if script == "deva":
        return hindi_or_marathi(text, prefer)
    return script
