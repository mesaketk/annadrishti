"""Knowledge base for the voice agent: JSON files in `api/kb/` + a small BM25 retriever (pure Python, offline).

Entry: {id, crop, topic, stage, region, text_en, source_title, source_url, review_status, numbers_verified,
verification, verified_on[, verification_note, topic_sensitive, text_en_safe]}. The reviewed lines of `advice_lines.py`
are added at load time (review_status "reviewed"). The agent paraphrases the text in the farmer's language.

Numbers: only an entry whose `numbers_verified` is true (checked against the cited page, see docs/KB_VERIFICATION.md)
may deliver digits, and never a pesticide dose (`topic_sensitive` == "pesticide_dose"). `present()` is the single
place that decides what text the agent receives; everything else about an entry stays in the JSON.
"""
from __future__ import annotations

import json
import math
import re
import threading
from pathlib import Path
from typing import Any

from . import advice_lines as A

KB_DIR = Path(__file__).parent / "kb"
REVIEWED = "reviewed"
_STOP = set("a an and are as at be by for from how in is it of on or the to what when which with you your do i my can "
            "should this that".split())
KCC_PHONE = "1800-180-1551"
CAUTION_FIGURES = ("exact figures not verified; refer the farmer to the KVK or Kisan Call Centre (1800-180-1551) "
                   "for doses and dates")
CAUTION_PESTICIDE = ("pesticide and fungicide doses are not given; follow the product label and local extension advice "
                     "(KVK or Kisan Call Centre 1800-180-1551)")
NO_FIGURES_TEXT = ("The knowledge base has general guidance on this topic, but the exact amounts or dates are not "
                   "verified. Ask your Krishi Vigyan Kendra or the Kisan Call Centre for the recommended amount or time "
                   "for your area.")
_lock = threading.Lock()
_cache: dict[str, Any] = {}

# query word -> crop key (kb keys); mirrors advice_lines aliases
_CROP_FIX = {"sorghum": "jowar", "rapeseed & mustard": "mustard", "rapeseed": "mustard", "peanut": "groundnut",
             "pigeonpea": "tur", "chickpea": "gram", "paddy": "rice", "corn": "maize"}
_TOPIC_HINTS = {  # words in the query that imply a topic (used only to boost, never to filter)
    "insurance": "pmfby", "pmfby": "pmfby", "kcc": "kcc", "credit": "kcc", "loan": "kcc", "msp": "msp",
    "mandi": "market", "sell": "market", "price": "msp", "mgnrega": "mgnrega", "nrega": "mgnrega", "ration": "pds",
    "pds": "pds", "pest": "pest", "insect": "pest", "disease": "pest", "worm": "pest", "sow": "sowing",
    "sowing": "sowing", "seed": "variety", "variety": "variety", "irrigat": "water", "water": "water",
    "drought": "drought", "dry": "drought", "heat": "heat", "waterlog": "excess_rain", "flood": "excess_rain",
    "drain": "excess_rain", "storage": "harvest_storage", "store": "harvest_storage", "harvest": "harvest_storage"}


def crop_key(name: str | None) -> str | None:
    """KB crop key for a crop name (English, alias or local name), else None."""
    if not name:
        return None
    k = A.canonical_crop(name)
    if k is None:
        k = str(name).strip().lower()
    k = _CROP_FIX.get(k, k)
    return k


def _tok(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", (text or "").lower()):
        if w in _STOP:
            continue
        if len(w) > 4 and w.endswith("ing"):
            w = w[:-3]
        elif len(w) > 3 and w.endswith("es"):
            w = w[:-2]
        elif len(w) > 3 and w.endswith("s"):
            w = w[:-1]
        out.append(w)
    return out


def _reviewed_entries() -> list[dict]:
    out = []
    for lid, langs in A.L.items():
        text = langs["en"]
        if "{" in text:
            text = text.replace("{crop}", "your crop").replace("{kcc_phone}", A.KCC_PHONE)
            if "{" in text:   # needs district-specific windows: not a standalone fact
                continue
        topic = ("pmfby" if lid.startswith("ins_") else "pest" if lid.startswith(("pest_", "wet_disease")) else
                 "water" if lid.startswith("water_") else "drought" if lid.startswith("dry_") else
                 "heat" if lid.startswith("heat_") else "excess_rain" if lid.startswith("wet_") else
                 "sowing" if lid.startswith("sow_") else "msp" if lid.startswith("price_") else "helpline")
        out.append({"id": f"reviewed-{lid}", "crop": "all", "topic": topic, "stage": "any", "text_en": text,
                    "source_title": "AnnaDrishti reviewed advice lines (advice_lines.py)", "source_url": "",
                    "review_status": REVIEWED})
    return out


def load() -> dict:
    """Load and index all entries once (re-read when the file set or mtimes change)."""
    files = sorted(KB_DIR.glob("*.json")) if KB_DIR.exists() else []
    sig = tuple((str(f), f.stat().st_mtime) for f in files)
    with _lock:
        if _cache.get("sig") == sig:
            return _cache["idx"]
    entries: list[dict] = []
    for f in files:
        try:
            raw = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for e in raw if isinstance(raw, list) else []:
            if isinstance(e, dict) and e.get("id") and e.get("text_en"):
                entries.append({**e, "crop": str(e.get("crop") or "all").lower()})
    entries += _reviewed_entries()
    docs = [_tok(" ".join([e["text_en"], e.get("crop", ""), e.get("topic", ""), e.get("stage", "")])) for e in entries]
    df: dict[str, int] = {}
    for toks in docs:
        for t in set(toks):
            df[t] = df.get(t, 0) + 1
    idx = {"entries": entries, "docs": docs, "df": df, "avgdl": (sum(map(len, docs)) / len(docs)) if docs else 1.0}
    with _lock:
        _cache["sig"], _cache["idx"] = sig, idx
    return idx


def stats() -> dict:
    es = load()["entries"]
    by: dict[str, int] = {}
    for e in es:
        by[e["crop"]] = by.get(e["crop"], 0) + 1
    return {"entries": len(es), "by_crop": by,
            "with_numbers": sum(1 for e in es if re.search(r"\d", e["text_en"])),
            "numbers_verified": sum(1 for e in es if e.get("numbers_verified") is True),
            "restricted": sum(1 for e in es if restricted(e))}


def search(query: str, crop: str | None = None, topic: str | None = None, k: int = 4) -> list[dict]:
    """BM25 over the entries. `crop` boosts that crop and cross-crop ('all') entries and excludes other crops;
    `topic` boosts matching topic. Returns up to k entries with a `score`."""
    idx = load()
    entries, docs, df = idx["entries"], idx["docs"], idx["df"]
    if not entries:
        return []
    ck = crop_key(crop)
    q = _tok(query)
    n = len(entries)
    hinted = {_TOPIC_HINTS[w] for w in re.findall(r"[a-z]+", (query or "").lower()) if w in _TOPIC_HINTS}
    hinted |= {_TOPIC_HINTS[w] for w in q if w in _TOPIC_HINTS}
    hinted |= {_TOPIC_HINTS[p] for w in q for p in _TOPIC_HINTS if len(p) > 3 and w.startswith(p)}
    k1, b = 1.5, 0.75
    scored = []
    for e, toks in zip(entries, docs):
        if ck and e["crop"] not in (ck, "all"):
            continue
        tf: dict[str, int] = {}
        for t in toks:
            tf[t] = tf.get(t, 0) + 1
        s = 0.0
        for t in q:
            f = tf.get(t, 0)
            if not f:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            s += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * len(toks) / idx["avgdl"]))
        if s <= 0 and not (topic and e["topic"] == topic):
            continue
        if topic and e["topic"] == topic:
            s += 1.5
        elif e["topic"] in hinted:
            s += 0.8
        if ck and e["crop"] == ck:
            s *= 1.25
        if e["review_status"] == REVIEWED:
            s *= 1.1
        scored.append((s, e))
    scored.sort(key=lambda x: -x[0])
    return [{**e, "score": round(s, 3)} for s, e in scored[:k]]


# ------------------------------------------------------------------ what the agent may receive
_NUMWORD = (r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|"
            r"hundred|thousand|lakh|crore|half|quarter)")
_UNIT = (r"(?:kg|kilogram|gram|g|litre|liter|ml|cm|mm|metre|meter|day|week|month|hour|minute|per ?cent|percent|rupee|"
         r"acre|hectare|ha|quintal|tonne|fortnight)")
_QTY = re.compile(r"\b" + _NUMWORD + r"\b[\w\s-]{0,20}?\b" + _UNIT + r"s?\b", re.I)
_SENT = re.compile(r"(?<=[.!?])\s+")


def _has_digit(text: str) -> bool:
    return bool(re.search(r"\d", text or ""))


def strip_numbers(text: str) -> str:
    """Fallback when an entry has no hand-written `text_en_safe`: drop every sentence that contains a digit or a spelled-out
    quantity (whole sentences, so no half-sentence is left behind). If nothing is left, a fixed generic sentence."""
    keep = [s for s in _SENT.split((text or "").strip()) if s and not _has_digit(s) and not _QTY.search(s)]
    return " ".join(keep) if keep else NO_FIGURES_TEXT


def restricted(e: dict) -> bool:
    """True when the entry's digits must not reach the agent: numbers not verified, a pesticide dose, or no
    verification status at all while the text contains digits (fail safe)."""
    if e.get("review_status") == REVIEWED:
        return False
    if e.get("numbers_verified") is False or e.get("topic_sensitive") == "pesticide_dose":
        return True
    return "numbers_verified" not in e and _has_digit(e.get("text_en", ""))


def present(e: dict) -> dict:
    """The text and caution the agent receives for one entry: {text, numbers_verified, caution?}.
    Verified entries and reviewed advice lines go through unchanged. Restricted entries get the hand-written
    `text_en_safe` (or sentence-level stripping as a fallback), never a digit, plus a caution."""
    if not restricted(e):
        return {"text": e.get("text_en", ""),
                "numbers_verified": None if e.get("review_status") == REVIEWED else e.get("numbers_verified")}
    safe = e.get("text_en_safe") or strip_numbers(e.get("text_en", ""))
    if _has_digit(safe) or _QTY.search(safe):      # a bad hand-written variant must not leak figures either
        safe = strip_numbers(safe)
    cautions = []
    if e.get("topic_sensitive") == "pesticide_dose":
        cautions.append(CAUTION_PESTICIDE)
    if e.get("numbers_verified") is not True:
        cautions.append(CAUTION_FIGURES)
    return {"text": safe, "numbers_verified": False, "caution": "; ".join(cautions)}

