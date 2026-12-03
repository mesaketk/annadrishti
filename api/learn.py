"""Learn more: POST /api/learn_more. Gemini with Google Search grounding finds existing pages and videos about a
crop problem; the server keeps only the links (never the model's own text, which may carry unverified doses) and sorts
them into three groups by where they come from:

  official  - the link's domain is on TRUSTED below (ICAR, government, agricultural universities, FAO, CGIAR)
  videos    - YouTube; title and channel name come from YouTube's public oEmbed endpoint
  web       - everything else, shown as "not checked"

Links are the grounding redirect links Gemini returned. The server follows each redirect one hop (no page is
downloaded) only to learn the real address for the label. `search_html` is Google's own "search suggestions" block,
which must be shown next to grounded results.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from fastapi import HTTPException

from . import config, llm

log = logging.getLogger("annadrishti.learn")

MAX_FIELD_CHARS = 80
DEFAULT_DAILY_CAP = 300          # grounded searches per day per instance (LEARN_DAILY_CAP); separate from the LLM cap
RESOLVE_TIMEOUT_S = 2.5
MAX_PER_GROUP = 3
_FIELD_RX = re.compile(r"[^\w \-/()',.&]", re.UNICODE)

# Suffix match on the link's domain. Government, public research and university domains only.
TRUSTED = ("gov.in", "nic.in", "res.in", "ac.in", "edu.in", "icar.org.in", "iiwbr.org.in", "crida.in", "vikaspedia.in",
           "fao.org", "cgiar.org", "cimmyt.org", "irri.org", "icrisat.org", "cabi.org", "plantwiseplusknowledgebank.org",
           "plantvillage.psu.edu")
YOUTUBE = ("youtube.com", "youtu.be")
GROUNDING_HOST = "vertexaisearch.cloud.google.com"

SEARCH_BUDGET_S = 14.0          # one attempt; past this the card shows only the plain YouTube search link
CACHE_TTL_S = 12 * 3600
CACHE_MAX = 500
_cache: dict[tuple, tuple[float, dict]] = {}
_lock = threading.Lock()
_day, _count = 0, 0


def _cap() -> int:
    try:
        return max(0, int(config.env("LEARN_DAILY_CAP", str(DEFAULT_DAILY_CAP)) or DEFAULT_DAILY_CAP))
    except ValueError:
        return DEFAULT_DAILY_CAP


def take_budget() -> bool:
    """True if one more grounded search fits today's cap."""
    global _day, _count
    with _lock:
        today = int(time.time() // 86400)
        if today != _day:
            _day, _count = today, 0
        if _count >= _cap():
            return False
        _count += 1
        return True


def clean_field(v: object) -> str:
    return re.sub(r"\s+", " ", _FIELD_RX.sub(" ", str(v or ""))).strip()[:MAX_FIELD_CHARS]


def _suffix(domain: str, suffixes: tuple[str, ...]) -> bool:
    d = (domain or "").lower().strip(".")
    return any(d == s or d.endswith("." + s) for s in suffixes)


def classify(domain: str) -> str:
    if _suffix(domain, YOUTUBE):
        return "videos"
    return "official" if _suffix(domain, TRUSTED) else "web"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # do not follow: we only want the Location header
        return None


def _resolve(uri: str) -> str | None:
    """The address a grounding redirect points to (one hop, nothing downloaded). Only Google's redirect host is called."""
    try:
        p = urllib.parse.urlsplit(uri)
        if p.scheme != "https" or p.hostname != GROUNDING_HOST:
            return None
        opener = urllib.request.build_opener(_NoRedirect)
        try:
            opener.open(urllib.request.Request(uri, method="HEAD"), timeout=RESOLVE_TIMEOUT_S)
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location")
            if e.code in (301, 302, 303, 307, 308) and loc and loc.startswith("https://"):
                return loc
    except Exception:  # noqa: BLE001
        pass
    return None


def _youtube_meta(url: str) -> dict:
    """Title and channel of a YouTube video from the public oEmbed endpoint; {} on any failure."""
    try:
        host = (urllib.parse.urlsplit(url).hostname or "").lower()
        if not _suffix(host, YOUTUBE):
            return {}
        q = "https://www.youtube.com/oembed?" + urllib.parse.urlencode({"url": url, "format": "json"})
        with urllib.request.urlopen(urllib.request.Request(q, headers={"User-Agent": "Mozilla/5.0"}),
                                    timeout=RESOLVE_TIMEOUT_S) as r:
            j = json.loads(r.read(200_000))
        return {"title": str(j.get("title") or "")[:140], "channel": str(j.get("author_name") or "")[:80]}
    except Exception:  # noqa: BLE001
        return {}


def _label(real: str | None, domain: str) -> str:
    if not real:
        return domain
    p = urllib.parse.urlsplit(real)
    tail = urllib.parse.unquote(p.path.rstrip("/").rsplit("/", 1)[-1])
    tail = re.sub(r"\.(pdf|html?|aspx|php)$", "", tail, flags=re.I)
    tail = re.sub(r"[-_+]+", " ", tail).strip()
    return f"{domain}: {tail[:70]}" if len(tail) > 3 and not tail.isdigit() else domain


def _enrich(chunk: dict) -> dict:
    real = _resolve(chunk["url"])
    domain = chunk["domain"]
    out = {"url": chunk["url"], "domain": domain, "group": classify(domain), "title": _label(real, domain),
           "pdf": bool(real and real.lower().split("?")[0].endswith(".pdf"))}
    if out["group"] == "videos" and real:
        meta = _youtube_meta(real)
        if meta.get("title"):
            out["title"] = meta["title"]
            out["channel"] = meta.get("channel") or None
    return out


def _prompt(crop: str, problem: str, language: str) -> str:
    lang = llm.LANGUAGES.get(language, "English")
    what = f"{problem} in {crop}" if crop else problem
    return (f"Find farmer training videos on YouTube about: {what}. "
            f"Run two or three searches on youtube.com: first in {lang}, from official channels such as ICAR institutes, "
            f"Krishi Vigyan Kendras, state agricultural universities, DD Kisan or Doordarshan Krishi Darshan; then in "
            f"Hindi or English if little is found. Prefer videos that show how to identify and manage the problem. "
            f"Reply with one short sentence naming the videos you found.")


# A video is suggested only when its YouTube channel name matches one of these public institutions. The name is what
# YouTube reports for the channel; it is a name match, not a verified identity.
TRUSTED_CHANNEL_RX = re.compile(
    r"\bICAR\b|\bKVK\b|krishi\s*vigyan|\bDD\b|doordarshan|kisan\s*call|agricultur\w*\s+universit|krishi\s+vishwa\s*vidyala|"
    r"\b(IARI|IIWBR|CRIDA|IIRR|NRRI|CICR|IIHR|IIVR|IIPR|IIMR|TNAU|PAU|ANGRAU|PJTSAU|UAS|MPKV|PDKV|GBPUAT|CCSHAU)\b|"
    r"\bFAO\b|CIMMYT|ICRISAT|\bIRRI\b|CABI|plantwise|digital\s+green|ministry\s+of\s+agriculture|agriculture\s+department|"
    r"department\s+of\s+agriculture|कृषि\s*विज्ञान\s*केंद्र|कृषि\s*विश्वविद्यालय|दूरदर्शन|डीडी\s*किसान", re.I)


def trusted_channel(name: str | None) -> bool:
    return bool(name and TRUSTED_CHANNEL_RX.search(name))


def youtube_search_url(crop: str, problem: str, language: str) -> str:
    """A plain YouTube search for the problem in the farmer's language (always available, no model involved)."""
    lang = llm.LANGUAGES.get(language, "English")
    q = " ".join(x for x in (crop, problem, "farmer advice", lang) if x)
    return "https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": q})


def run(crop: str, problem: str, language: str) -> dict:
    crop, problem = clean_field(crop), clean_field(problem)
    if len(problem) < 3 or problem.lower() in ("unclear", "none visible"):
        raise HTTPException(status_code=422, detail="`problem` is required")
    base = {"crop": crop, "problem": problem, "language": language,
            "video_search_url": youtube_search_url(crop, problem, language),
            "official": [], "videos": [], "web": [], "search_html": None, "searched": False}
    if config.mock_llm():
        return {**base, "model": "mock-llm"}
    ck = (crop.lower(), problem.lower(), language)
    with _lock:
        hit = _cache.get(ck)
    if hit and hit[0] > time.time():
        return {**hit[1], "cached": True}
    if not take_budget():
        return {**base, "model": None, "note": "daily_search_cap"}
    from google.genai import types

    model = llm.preferred_model(config.gemini_model())
    try:
        resp, model = llm.generate_with_fallback(
            llm.get_client(), model, budget_s=SEARCH_BUDGET_S, allow_fallback=False, contents=_prompt(crop, problem, language),
            config=types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())], temperature=0.0,
                                               thinking_config=types.ThinkingConfig(thinking_budget=0)))
    except llm.LLMUnavailable:
        raise
    except Exception:  # noqa: BLE001  (search is an extra: the card still shows the plain video search link)
        log.exception("grounded search failed")
        return {**base, "model": model, "note": "search_failed"}
    g = resp.candidates[0].grounding_metadata if resp.candidates else None
    chunks, seen = [], set()
    for ch in (getattr(g, "grounding_chunks", None) or []):
        w = getattr(ch, "web", None)
        uri, domain = getattr(w, "uri", None), (getattr(w, "domain", None) or getattr(w, "title", None) or "")
        if not uri or not domain or uri in seen:
            continue
        seen.add(uri)                    # several YouTube results share one domain: keep each link
        chunks.append({"url": uri, "domain": str(domain).lower()[:80]})
    with ThreadPoolExecutor(max_workers=6) as ex:
        items = list(ex.map(_enrich, chunks[:12]))
    uniq, titles = [], set()
    for it in items:                     # the same video can come back under two redirect links
        key = (it["domain"], it["title"])
        if key not in titles:
            titles.add(key); uniq.append(it)
    items = uniq
    out = {**base, "model": model, "searched": True,
           "queries": [str(q)[:120] for q in (getattr(g, "web_search_queries", None) or [])][:4]}
    for it in items:
        grp = it.pop("group")
        if grp == "videos" and not trusted_channel(it.get("channel")):
            continue                     # only videos from channels of public institutions are suggested
        if len(out[grp]) < MAX_PER_GROUP:
            out[grp].append(it)
    sep = getattr(g, "search_entry_point", None)
    html = getattr(sep, "rendered_content", None)
    out["search_html"] = html if isinstance(html, str) and len(html) < 20_000 else None
    if out["videos"]:                    # keep good answers: the same problem asked again is instant
        with _lock:
            if len(_cache) >= CACHE_MAX:
                _cache.pop(next(iter(_cache)))
            _cache[ck] = (time.time() + CACHE_TTL_S, out)
    return out
