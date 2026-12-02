"""Knowledge base for the voice agent: JSON files in `api/kb/` + a small BM25 retriever (pure Python, offline).

Entry: {id, crop, topic, stage, text_en, source_title, source_url, review_status}. The reviewed lines of
`advice_lines.py` are added at load time (review_status "reviewed"). The agent paraphrases `text_en` in the farmer's
language; numbers in an entry are quoted from the cited page and reach the grounding check through the tool result.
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
            "with_numbers": sum(1 for e in es if re.search(r"\d", e["text_en"]))}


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
