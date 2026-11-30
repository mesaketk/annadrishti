"""Server-Sent Events for POST /api/chat/stream (docs/SCHEMA.md Addendum J).

Step labels, tool-result summaries and the answer `memo` are all derived server-side from the tool calls/results
(never from model text), so the memo table is always copied from the real data.
"""
from __future__ import annotations

import asyncio
import contextvars
import queue
import re
import threading
from typing import Any, Awaitable, Callable

import orjson

from . import llm

# ------------------------------------------------------------------ plain-words labels
# metric -> (plain words for the step label, column title, unit suffix)
METRIC_WORDS: dict[str, tuple[str, str, str]] = {
    "risk_score": ("risk score", "Risk score", ""),
    "expected_yield_shock_pct": ("expected yield loss", "Yield shock", "%"),
    "self_sufficiency": ("grain self-sufficiency", "Self-sufficiency", ""),
    "pds_dependency": ("dependence on ration shops", "PDS dependency", "%"),
    "stunting": ("child stunting", "Stunting", "%"),
    "wasting": ("child wasting", "Wasting", "%"),
    "underweight": ("underweight children", "Underweight", "%"),
    "child_anaemia": ("child anaemia", "Child anaemia", "%"),
    "women_anaemia": ("anaemia in women", "Women's anaemia", "%"),
    "women_bmi_low": ("underweight women", "Low BMI women", "%"),
    "elnino_mean_anomaly_pct": ("rain in El Niño years", "Rain in El Niño years", "%"),
    "lanina_mean_anomaly_pct": ("rain in La Niña years", "Rain in La Niña years", "%"),
    "foodgrain_elnino_pct": ("foodgrain change in El Niño years", "Foodgrain change", "%"),
    "population_2026": ("population", "Population", ""),
    "children_u5_est": ("children under 5", "Children under 5", ""),
    "rainfed_share": ("share of rainfed farmland", "Rainfed share", ""),
    "pulses_preposition_t": ("pulses to move", "Pulses to move", " t"),
    "grain_preposition_t": ("grain to move", "Grain to move", " t"),
    "anganwadi_children": ("anganwadi children to reach", "Anganwadi children", ""),
    "seed_bank_ha": ("seed bank area", "Seed bank area", " ha"),
    "poshan_underweight_live": ("live Poshan underweight rate", "Underweight (Poshan)", "%"),
    "irrigated_share": ("share of irrigated farmland", "Irrigated share", ""),
    "yield_cv10": ("yield variability", "Yield variability", ""),
    "clim_vuln_index": ("climate vulnerability", "Climate vulnerability", ""),
}


def _metric_words(metric: Any) -> tuple[str, str, str]:
    m = str(metric or "")
    return METRIC_WORDS.get(m) or (m.replace("_", " ") or "the metric", m.replace("_", " ").capitalize() or "Value", "")


def step_label(tool: str, args: dict) -> str:
    a = args or {}
    if tool == "rank_districts":
        words = _metric_words(a.get("metric"))[0]
        state = f" in {a['state']}" if a.get("state") else ""
        return f"Ranking districts by {words}{state}"
    if tool == "get_district":
        return f"Reading the record for {a.get('name_or_lgd', 'the district')}"
    if tool == "compare_scenarios":
        return f"Comparing scenarios for district {a.get('lgd', '')}".strip()
    if tool == "farmer_advice":
        return "Fetching the farmer advisory"
    if tool == "national_summary":
        return "Reading the national summary"
    return f"Running {tool}"


def summarize(tool: str, result: Any) -> str:
    if not isinstance(result, dict):
        return "done"
    if result.get("error"):
        return "no result"
    if tool == "rank_districts":
        return f"{len(result.get('results') or [])} districts"
    if tool in ("get_district", "compare_scenarios", "farmer_advice") and result.get("district"):
        return f"{result['district']}, {result.get('state', '')}".rstrip(", ")
    if tool == "national_summary":
        return f"{result.get('n_districts', '?')} districts"
    return "done"


# ------------------------------------------------------------------ memo
def first_sentence(text: str) -> str:
    t = re.sub(r"^\s*\*\[MOCK_LLM[^\]]*\]\*\s*", "", text or "")
    t = llm.strip_markdown(t).replace("\n", " ").strip()
    m = re.search(r"(?<=[.!?।])\s", t)
    return (t[: m.start()] if m else t).strip()


def _fmt_value(v: Any, suffix: str) -> str:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return "data not available"
    s = f"{v:,.0f}" if abs(v) >= 100 or float(v).is_integer() else f"{v:,.1f}"
    return s + suffix


def _rank_table(res: dict) -> dict | None:
    rows = res.get("results") or []
    if not rows:
        return None
    _, title, unit = _metric_words(res.get("metric"))
    return {"columns": ["District", "State", title],
            "rows": [[r.get("district"), r.get("state"), _fmt_value(r.get("value"), unit)] for r in rows],
            "lgds": [r.get("lgd") for r in rows]}


def _compare_table(res: dict) -> dict | None:
    sc = res.get("scenarios") or {}
    if not sc:
        return None
    return {"columns": ["Scenario", "Risk score", "Band", "Yield shock"],
            "rows": [[k, _fmt_value(v.get("score"), ""), v.get("band") or "data not available",
                      _fmt_value(v.get("expected_yield_shock_pct"), "%")] for k, v in sc.items()],
            "lgds": [res.get("lgd")] if res.get("lgd") is not None else []}


def build_memo(reply: str, calls: list[tuple[str, dict]]) -> dict:
    """`calls` = [(tool, result)] in call order. Table = the LAST rank_districts / compare_scenarios result."""
    table = None
    for tool, res in reversed(calls):
        if tool in ("rank_districts", "compare_scenarios") and isinstance(res, dict) and not res.get("error"):
            table = _rank_table(res) if tool == "rank_districts" else _compare_table(res)
            if table:
                break
    used: list[str] = []
    for tool, _ in calls:
        if tool not in used:
            used.append(tool)
    return {"sentence": first_sentence(reply), "table": table,
            "source": "District data: " + (", ".join(used) if used else "none (no tool used)")}


# ------------------------------------------------------------------ SSE
def sse(event: str, data: dict) -> bytes:
    return b"event: " + event.encode() + b"\ndata: " + orjson.dumps(data) + b"\n\n"


_DONE = object()


async def stream_chat(is_disconnected: Callable[[], Awaitable[bool]],
                      run: Callable[[Callable[[dict], None]], tuple[str, list[int]]],
                      model: str, poll_s: float = 0.05,
                      ctx: contextvars.Context | None = None):
    """Async generator of SSE byte chunks. `run(on_event)` is the blocking chat loop (runs in a worker thread, in a
    copy of the caller's context). On client disconnect the worker is cancelled at its next event/round."""
    q: "queue.Queue[Any]" = queue.Queue()
    cancel = threading.Event()
    ctx = ctx or contextvars.copy_context()

    def on_event(ev: dict) -> None:
        if cancel.is_set():
            raise llm.ChatCancelled()
        q.put(("ev", ev))

    def worker() -> None:
        try:
            q.put(("ok", run(on_event)))
        except llm.ChatCancelled:
            pass
        except llm.LLMUnavailable as e:
            q.put(("err", str(e) or "AI service unavailable"))
        except Exception as e:  # noqa: BLE001
            q.put(("err", f"Gemini request failed: {type(e).__name__}: {e}"))
        finally:
            q.put(_DONE)

    t = threading.Thread(target=ctx.run, args=(worker,), daemon=True)
    t.start()
    n = 0
    calls: list[tuple[str, dict]] = []
    model_sent = False
    try:
        while True:
            if await is_disconnected():
                cancel.set()
                return
            try:
                item = await asyncio.to_thread(q.get, True, poll_s)
            except queue.Empty:
                continue
            if item is _DONE:
                break
            kind, payload = item
            if kind == "ev":
                k = payload["kind"]
                if k == "tool_call":
                    n += 1
                    args = {a: v for a, v in (payload.get("args") or {}).items() if v is not None}
                    yield sse("step", {"n": n, "kind": "tool_call", "tool": payload["tool"], "args": args,
                                       "label": step_label(payload["tool"], args)})
                elif k == "tool_result":
                    res = payload.get("result")
                    calls.append((payload["tool"], res))
                    lg: list[int] = []
                    from . import tools as _tools
                    _tools.collect_lgds(res, lg)
                    yield sse("step", {"n": n, "kind": "tool_result", "tool": payload["tool"],
                                       "summary": summarize(payload["tool"], res), "lgds": lg[:15]})
                elif k == "model" and not model_sent:
                    model_sent = True
                    yield sse("step", {"n": n + 1, "kind": "model", "label": payload.get("label", "Writing the answer")})
            elif kind == "ok":
                reply, lgds = payload
                yield sse("answer", {"reply": reply, "citations": lgds, "model": model,
                                     "memo": build_memo(reply, calls)})
            elif kind == "err":
                yield sse("error", {"error": payload})
        yield sse("done", {})
    finally:
        cancel.set()
