"""Tests for WS /api/live/{lgd} (docs/SCHEMA.md Addendum K): fake Gemini Live session + MOCK_LLM script."""
import contextlib
import json
from types import SimpleNamespace as NS

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from api import data, live, ratelimit, voice
from api.main import advisory_cache, app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACTS_DIR", str(tmp_path / "artifacts"))
    monkeypatch.setenv("WEB_MOCK_DIR", str(tmp_path / "nomock"))
    monkeypatch.setenv("WEB_DIST_DIR", str(tmp_path / "dist"))
    monkeypatch.setenv("MOCK_LLM", "1")
    for v in ("GEMINI_API_KEY", "USE_VERTEX", "ARTIFACTS_GCS_URI", "RATE_LIMIT_BYPASS_TOKEN", "XFF_POSITION",
              "LIVE_DAILY_MINUTES"):
        monkeypatch.delenv(v, raising=False)
    ratelimit.limiter.reset()
    voice.sessions.clear()
    advisory_cache._mem.clear()
    advisory_cache._loaded_from = None
    data._cache.clear()
    with TestClient(app) as c:
        yield c


def frames(ws, until, limit=60):
    """Collect frames (json dicts / bytes) until a json frame of type `until`."""
    out = []
    for _ in range(limit):
        m = ws.receive()
        if m.get("type") == "websocket.close":
            break
        f = m["bytes"] if m.get("bytes") is not None else json.loads(m["text"])
        out.append(f)
        if isinstance(f, dict) and f.get("type") == until:
            break
    return out


def wait_released(timeout=3.0):
    import time
    end = time.time() + timeout
    while ratelimit.live_limiter._active and time.time() < end:
        time.sleep(0.01)
    assert not ratelimit.live_limiter._active


def types_of(fs):
    return [f["type"] if isinstance(f, dict) else "audio" for f in fs]


# ------------------------------------------------------------------ fake Gemini Live
def tr(text, finished=False):
    return NS(text=text, finished=finished)


def msg(**kw):
    base = dict(tool_call=None, server_content=None)
    base.update(kw)
    return NS(**base)


def sc(**kw):
    base = dict(input_transcription=None, output_transcription=None, model_turn=None, interrupted=False,
                turn_complete=False)
    base.update(kw)
    return msg(server_content=NS(**base))


def audio_msg(b):
    return sc(model_turn=NS(parts=[NS(inline_data=NS(data=b))]))


class FakeLive:
    def __init__(self, script):
        self.script, self.audio_in, self.texts, self.tool_responses = script, [], [], []
        self.release = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def send_realtime_input(self, audio=None, **kw):
        self.audio_in.append(audio.data)

    async def send_client_content(self, turns=None, turn_complete=True):
        self.texts.append(turns.parts[0].text)

    async def send_tool_response(self, function_responses=None):
        self.tool_responses.extend(function_responses)

    async def receive(self):
        import asyncio
        if self.script is None:
            await asyncio.sleep(3600)
        while self.script:
            m = self.script.pop(0)
            if callable(m):
                m = m(self)
            yield m
            if m.server_content and m.server_content.turn_complete:
                return
        await asyncio.sleep(3600)


@pytest.fixture()
def real_mode(monkeypatch):
    monkeypatch.setenv("MOCK_LLM", "0")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "test-proj")
    fake = {}

    def install(script):
        f = FakeLive(script)
        fake["f"] = f
        monkeypatch.setattr(live, "_connect", lambda sess: f)
        return f
    return install


@pytest.fixture(autouse=True)
def fixed_outlook(monkeypatch):
    """The mock artifacts carry no rain outlook: pin get_outlook so the numbers are known."""
    monkeypatch.setitem(live.TOOL_FUNCS, "get_outlook",
                        lambda sess, **k: {"district": "Nandurbar", "rain_gap_percent_rounded": 23, "rain_window": "Oct-Dec"})


def fc(name, args):
    return msg(tool_call=NS(function_calls=[NS(id="c1", name=name, args=args)]))


# ------------------------------------------------------------------ grounding unit tests
def test_extract_numbers_indic_ranges_percent():
    assert live.extract_numbers("बारिश २३% कम, १५ से २० अक्टूबर, 2026") == ["23", "15", "20", "2026"]
    assert live.extract_numbers("రెండు 15-20 mm, ౨౩.౫") == ["15", "20", "23.5"]
    assert live.extract_numbers("1,800 and 23.0%") == ["1800", "23"]
    assert live.check_grounding("23 percent and 40", ["rain gap 23"]) == ["40"]
    assert live.check_grounding("२३ प्रतिशत", ["rain gap 23"]) == []


# ------------------------------------------------------------------ real-mode flow with a fake client
def test_ready_audio_both_ways_tool_step_grounding(client, real_mode):
    f = real_mode([
        sc(input_transcription=tr("बारिश कैसी रहेगी")),
        fc("get_outlook", {}),
        audio_msg(b"\x01\x02" * 100),
        sc(output_transcription=tr("इस बार बारिश करीब २३ प्रतिशत कम रहेगी।")),
        sc(interrupted=True),
        sc(output_transcription=tr("मैं कहता हूँ 40 प्रतिशत और 23 प्रतिशत")),
        sc(turn_complete=True),
    ])
    with client.websocket_connect("/api/live/486?language=hi") as ws:
        ready = json.loads(ws.receive_text())
        assert ready["type"] == "ready" and ready["district"] == "Nandurbar" and ready["max_seconds"] == 300
        ws.send_bytes(b"\x00\x01" * 320)
        ws.send_text(json.dumps({"type": "text", "text": "hello typed"}))
        fs = frames(ws, "turn_done")
        ws.send_text(json.dumps({"type": "end"}))
        end = frames(ws, "ended")
    t = types_of(fs)
    assert {"heard", "step", "audio", "said", "interrupted", "turn_done"} <= set(t)
    step = next(x for x in fs if isinstance(x, dict) and x["type"] == "step")
    assert step["tool"] == "get_outlook" and "Nandurbar" in step["label"]
    assert any(isinstance(x, bytes) and x == b"\x01\x02" * 100 for x in fs)
    assert f.audio_in == [b"\x00\x01" * 320] and f.texts == [live.KICKOFF, "hello typed"]  # the agent opens the call, then the typed turn
    assert f.tool_responses and f.tool_responses[0].name == "get_outlook"
    done = fs[-1]
    # 23 is in the get_outlook result (rain gap); 40 is invented. interrupted turn text was discarded.
    assert done["grounded"] is False and done["unverified_numbers"] == ["40"]
    assert end[-1] == {"type": "ended", "reason": "user"}


def test_grounding_passes_real_numbers_devanagari(client, real_mode):
    real_mode([fc("get_outlook", {}), sc(output_transcription=tr("बारिश २३% कम, अक्टूबर से दिसंबर")),
               sc(turn_complete=True)])
    with client.websocket_connect("/api/live/486?language=hi") as ws:
        ws.receive_text()
        ws.send_bytes(b"\x00" * 64)
        fs = frames(ws, "turn_done")
    assert fs[-1]["grounded"] is True and fs[-1]["unverified_numbers"] == []


def test_empty_turn_after_tool_call_is_not_a_turn_done(client, real_mode):
    real_mode([fc("get_outlook", {}), sc(output_transcription=tr(None, True)), sc(turn_complete=True),
               audio_msg(b"\x01\x02"), sc(output_transcription=tr("बारिश 23% कम")), sc(turn_complete=True)])
    with client.websocket_connect("/api/live/486?language=hi") as ws:
        ws.receive_text()
        ws.send_bytes(b"\x00" * 64)
        fs = frames(ws, "turn_done")
    t = types_of(fs)
    assert t.count("turn_done") == 1 and t.index("audio") < t.index("turn_done") and fs[-1]["grounded"] is True


def test_farmer_advice_and_handoff_tools(client, real_mode):
    f = real_mode([fc("farmer_advice", {"question_type": "sowing", "crop": "gram"}),
                   fc("handoff", {"reason": "off topic"}), audio_msg(b"\x01\x02"), sc(turn_complete=True)])
    with client.websocket_connect("/api/live/486?language=hi") as ws:
        ws.receive_text()
        ws.send_bytes(b"\x00" * 64)
        fs = frames(ws, "turn_done")
    steps = [x["tool"] for x in fs if isinstance(x, dict) and x["type"] == "step"]
    assert steps == ["farmer_advice", "handoff"]
    h = next(x for x in fs if isinstance(x, dict) and x["type"] == "handoff")
    assert h == {"type": "handoff", "label": "Kisan Call Centre", "phone": "1800-180-1551"}
    adv = f.tool_responses[0].response["output"]
    assert adv["advice_lines"] and adv["crop"].lower() == "gram"


def test_error_connect_failure_falls_back(client, real_mode, monkeypatch):
    class Boom:
        async def __aenter__(self):
            raise RuntimeError("1008 model not found")

        async def __aexit__(self, *a):
            return False
    monkeypatch.setattr(live, "_connect", lambda sess: Boom())
    monkeypatch.setenv("MOCK_LLM", "0")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "p")
    with client.websocket_connect("/api/live/486") as ws:
        assert json.loads(ws.receive_text())["type"] == "ready"
        fs = frames(ws, "error")
    assert fs[-1] == {"type": "error", "error": "model_unavailable", "fallback": "push_to_talk"}
    wait_released()  # limits released in finally


def test_error_not_configured(client, monkeypatch):
    monkeypatch.setenv("MOCK_LLM", "0")
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    with client.websocket_connect("/api/live/486") as ws:
        e = json.loads(ws.receive_text())
    assert e["type"] == "error" and e["fallback"] == "push_to_talk"


def test_validation_errors(client):
    for url in ("/api/live/1?language=hi", "/api/live/486?language=xx", "/api/live/486?scenario=nope"):
        with client.websocket_connect(url) as ws:
            e = json.loads(ws.receive_text())
            assert e["type"] == "error" and "fallback" not in e
    wait_released()


# ------------------------------------------------------------------ limits
def test_second_concurrent_rejected_then_released(client):
    with client.websocket_connect("/api/live/486") as a:
        assert json.loads(a.receive_text())["type"] == "ready"
        with client.websocket_connect("/api/live/486") as b:
            e = json.loads(b.receive_text())
            assert e["error"] == "rate_limited" and e["fallback"] == "push_to_talk"
    wait_released()
    with client.websocket_connect("/api/live/486") as c:
        assert json.loads(c.receive_text())["type"] == "ready"


def test_hourly_cap(client):
    for _ in range(ratelimit.LIVE_PER_HOUR):
        with client.websocket_connect("/api/live/486") as ws:
            assert json.loads(ws.receive_text())["type"] == "ready"
        wait_released()
    with client.websocket_connect("/api/live/486") as ws:
        e = json.loads(ws.receive_text())
        assert e["error"] == "rate_limited" and e["retry_after_s"] > 0


def test_daily_minutes_budget_and_health(client, monkeypatch):
    monkeypatch.setenv("LIVE_DAILY_MINUTES", "1")
    h = client.get("/api/health").json()
    assert h["live_minutes_today"] == 0 and h["live"]["daily_minutes_cap"] == 1 and h["live"]["max_seconds"] == 300
    ratelimit.live_limiter.acquire("9.9.9.9")
    ratelimit.live_limiter.release("9.9.9.9", 61)
    assert client.get("/api/health").json()["live_minutes_today"] == pytest.approx(1.02, abs=0.01)
    with client.websocket_connect("/api/live/486") as ws:
        e = json.loads(ws.receive_text())
        assert e["error"] == "budget_reached" and e["fallback"] == "push_to_talk"


def test_xff_ip_used_for_limits(client, monkeypatch):
    with client.websocket_connect("/api/live/486", headers={"x-forwarded-for": "1.2.3.4"}) as a:
        a.receive_text()
        with client.websocket_connect("/api/live/486", headers={"x-forwarded-for": "5.6.7.8"}) as b:
            assert json.loads(b.receive_text())["type"] == "ready"


# ------------------------------------------------------------------ mock mode
def test_mock_script_and_end(client):
    # mock script uses the real farmer_advice lines + the pinned outlook
    with client.websocket_connect("/api/live/486?language=hi") as ws:
        r = json.loads(ws.receive_text())
        assert r["type"] == "ready", r
        ws.send_bytes(b"\x00" * 640)
        fs = frames(ws, "turn_done")
        t = types_of(fs)
        assert t[0] == "heard" and t.count("step") == 2 and "said" in t and "audio" in t
        assert [x["tool"] for x in fs if isinstance(x, dict) and x["type"] == "step"] == ["get_outlook", "farmer_advice"]
        assert fs[-1]["grounded"] is True and fs[-1]["unverified_numbers"] == []
        pcm = next(x for x in fs if isinstance(x, bytes))
        assert len(pcm) % 2 == 0 and len(pcm) == int(24000 * 0.4) * 2
        ws.send_text(json.dumps({"type": "end"}))
        assert frames(ws, "ended")[-1] == {"type": "ended", "reason": "user"}


# ------------------------------------------------------------------ auto language
def test_langdetect_scripts_and_hindi_marathi():
    from api import langdetect as L
    assert L.detect("कलबुर्गी में इस बार चना बोऊँ या नहीं?") == "hi"
    assert L.detect("यंदा हरभरा पेरू का?") == "mr"
    assert L.detect("ఈ సారి శనగ వేయాలా?") == "te"
    assert L.detect("Should I sow gram this year?") == "en"
    assert L.detect("இந்த ஆண்டு என்ன விதைக்கலாம்?") == "ta"
    assert L.detect("चना gram बोऊँ?") == "hi"          # Indic script wins over an English crop name
    assert L.detect("ok") is None and L.detect("") is None
    assert L.detect("गेहूँ चना", prefer="mr") == "mr"         # no marker words: keep the language in use


def test_live_auto_language_switches_on_typed_marathi(client):
    with client.websocket_connect("/api/live/486?language=auto&hint=hi") as ws:
        r = json.loads(ws.receive_text())
        assert r["type"] == "ready" and r["language"] == "hi" and r["auto"] is True
        ws.send_text(json.dumps({"type": "text", "text": "यंदा पाऊस कधी येईल? पाणी किती द्यावे?"}))
        fs = frames(ws, "turn_done")
        assert {"type": "language", "language": "mr"} in fs
        # the advice lines the agent was handed are the Marathi ones
        said = " ".join(x["text"] for x in fs if isinstance(x, dict) and x["type"] == "said")
        assert any("ऀ" <= ch <= "ॿ" for ch in said)
        ws.send_text(json.dumps({"type": "end"}))


def test_live_fixed_language_never_switches(client):
    with client.websocket_connect("/api/live/486?language=hi") as ws:
        assert json.loads(ws.receive_text())["auto"] is False
        ws.send_text(json.dumps({"type": "text", "text": "Should I water my wheat this week?"}))
        fs = frames(ws, "turn_done")
        assert not any(isinstance(x, dict) and x["type"] == "language" for x in fs)
        ws.send_text(json.dumps({"type": "end"}))


def test_live_auto_prompt_and_no_pinned_speech_language():
    d = {"district": "Nandurbar", "state": "Maharashtra", "lgd": 486}
    s = live.Session.__new__(live.Session)
    s.d, s.lang, s.auto, s.scenario = d, "hi", True, "rabi_2026_27:current"
    s.ctx = {"label": "Rabi 2026-27"}
    assert "reply in the language the farmer last spoke" in live.system_instruction(s)
    s.auto = False
    assert "speak Hindi" in live.system_instruction(s)


def test_farmer_advice_emits_suggestion_chips(client):
    with client.websocket_connect("/api/live/486?language=hi") as ws:
        json.loads(ws.receive_text())
        ws.send_text(json.dumps({"type": "text", "text": "पानी कब दूँ?"}))
        fs = frames(ws, "turn_done")
        sug = [x for x in fs if isinstance(x, dict) and x["type"] == "suggestions"]
        assert sug and 1 <= len(sug[-1]["items"]) <= 3 and all(isinstance(x, str) and x for x in sug[-1]["items"])
        ws.send_text(json.dumps({"type": "end"}))


def test_prompt_tells_agent_to_lead_the_call():
    s = live.Session.__new__(live.Session)
    s.d, s.lang, s.auto, s.scenario = {"district": "Nandurbar", "state": "Maharashtra", "lgd": 486}, "hi", False, "rabi_2026_27:current"
    s.ctx = {"label": "Rabi 2026-27"}
    p = live.system_instruction(s)
    assert "You speak first" in p and "yes/no question" in p and "Do not repeat it on every turn" in p


def test_auto_tool_results_restate_reply_language(client):
    d = data.district_by_lgd(486)
    s = live.Session(486, d, "hi", "rabi_2026_27:current", auto=True)
    s.set_lang("en")
    r, _ = live.run_tool(s, "farmer_advice", {"question_type": "water"})
    assert r["reply_language"] == "English" and r["advice_lines"] and all(ch < "\u0900" for ch in " ".join(r["advice_lines"]))
    fixed = live.Session(486, d, "hi", "rabi_2026_27:current")
    assert "reply_language" not in live.run_tool(fixed, "farmer_advice", {"question_type": "water"})[0]


def test_offer_support_tool_emits_helplines(client, real_mode):
    f = real_mode([fc("offer_support", {"reason": "debt"}), audio_msg(b"\x01\x02"), sc(turn_complete=True)])
    with client.websocket_connect("/api/live/486?language=hi") as ws:
        ws.receive_text()
        ws.send_bytes(b"\x00" * 64)
        fs = frames(ws, "turn_done")
    sup = next(x for x in fs if isinstance(x, dict) and x["type"] == "support")
    phones = [x["phone"] for x in sup["items"]]
    assert phones == ["1800-180-1551", "14416", "112"]
    out = f.tool_responses[0].response["output"]
    assert "14416" in out["say"] and "टेली-मानस" in out["say"]


def test_mock_distress_words_offer_support(client):
    with client.websocket_connect("/api/live/486?language=hi") as ws:
        json.loads(ws.receive_text())
        ws.send_text(json.dumps({"type": "text", "text": "कर्ज बहुत है, फसल खराब हो गई"}))
        fs = frames(ws, "turn_done")
        assert any(isinstance(x, dict) and x["type"] == "support" for x in fs)
        ws.send_text(json.dumps({"type": "end"}))


def test_prompt_checks_in_once_and_routes_distress():
    s = live.Session.__new__(live.Session)
    s.d, s.lang, s.auto, s.scenario = {"district": "Nandurbar", "state": "Maharashtra", "lgd": 486}, "hi", False, "rabi_2026_27:current"
    s.ctx = {"label": "Rabi 2026-27"}
    p = live.system_instruction(s)
    assert "CHECK IN ONCE" in p and "offer_support" in p and "Distress always goes to offer_support" in p


def test_suggest_videos_tool_is_declared_and_returns_at_once(monkeypatch):
    from api import data, live
    d = data.get_districts()[0][0]
    sess = live.Session(d["lgd"], d, "hi", "elnino")
    result, step = live.run_tool(sess, "suggest_videos", {"topic": "heat tolerant wheat varieties", "crop": "wheat", "x": 1})
    assert result["status"] == "searching" and step["tool"] == "suggest_videos"
    assert sess.video_request == ("wheat", "heat tolerant wheat varieties")
    assert live.run_tool(sess, "suggest_videos", {"topic": ""})[0]["status"] == "need_topic"
    for _ in range(live.MAX_VIDEO_SEARCHES):
        last = live.run_tool(sess, "suggest_videos", {"topic": "yellow rust"})[0]
    assert last["status"] == "limit"
    names = [f.name for t in live.tool_declarations() for f in t.function_declarations]
    assert "suggest_videos" in names
