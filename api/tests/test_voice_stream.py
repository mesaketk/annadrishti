"""Tests for POST /api/chat/stream (SSE) and POST /api/voice/{lgd} (docs/SCHEMA.md Addendum J)."""
import asyncio
import base64
import copy
import io
import json
import re
import wave

import pytest
from fastapi.testclient import TestClient

from api import advice_lines as A
from api import chat_stream, data, llm, ratelimit, tools, voice
from api.main import advisory_cache, app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACTS_DIR", str(tmp_path / "artifacts"))
    monkeypatch.setenv("WEB_MOCK_DIR", str(tmp_path / "nomock"))
    monkeypatch.setenv("WEB_DIST_DIR", str(tmp_path / "dist"))
    monkeypatch.setenv("MOCK_LLM", "1")
    for v in ("GEMINI_API_KEY", "USE_VERTEX", "ARTIFACTS_GCS_URI", "RATE_LIMIT_BYPASS_TOKEN", "XFF_POSITION",
              "LLM_DAILY_CAP", "TTS_DAILY_CAP", "LLM_PER_MIN_CAP"):
        monkeypatch.delenv(v, raising=False)
    ratelimit.limiter.reset()
    voice.sessions.clear()
    voice.audio_cache.clear()
    advisory_cache._mem.clear()
    advisory_cache._loaded_from = None
    data._cache.clear()
    with TestClient(app) as c:
        yield c


def sse_events(text: str) -> list[tuple[str, dict]]:
    out = []
    for block in text.strip().split("\n\n"):
        ev = re.search(r"^event: (.+)$", block, re.M).group(1)
        out.append((ev, json.loads(re.search(r"^data: (.+)$", block, re.M).group(1))))
    return out


def wav_bytes(seconds: float = 0.2, rate: int = 8000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(rate * seconds))
    return buf.getvalue()


# ------------------------------------------------------------------ chat stream
def test_stream_mock_order_and_memo_from_tool_output(client):
    r = client.post("/api/chat/stream", json={"messages": [{"role": "user", "content": "Which districts are riskiest?"}],
                                               "scenario": "elnino"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    assert r.headers["content-encoding"] == "identity"
    ev = sse_events(r.text)
    names = [e for e, _ in ev]
    assert names == ["step", "step", "step", "answer", "done"]
    call, result, model = (d for _, d in ev[:3])
    assert call["kind"] == "tool_call" and call["tool"] == "rank_districts" and call["n"] == 1
    assert call["label"] == "Ranking districts by risk score"
    assert result["kind"] == "tool_result" and result["n"] == 1 and result["summary"].endswith("districts")
    assert model["kind"] == "model" and model["n"] == 2
    ans = ev[3][1]
    assert ans["reply"] and ans["citations"] and ans["model"]
    expect = tools.rank_districts("risk_score", "elnino", None, 5, False)["results"]
    memo = ans["memo"]
    assert memo["table"]["columns"] == ["District", "State", "Risk score"]
    assert [row[0] for row in memo["table"]["rows"]] == [x["district"] for x in expect]
    assert memo["table"]["lgds"] == [x["lgd"] for x in expect]
    assert memo["source"] == "District data: rank_districts" and memo["sentence"]


def _fake_gemini(monkeypatch, script):
    from google.genai import types

    monkeypatch.setenv("MOCK_LLM", "0")
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    n = {"i": 0}

    class Resp:
        def __init__(self, fc=None, text=None):
            self.function_calls = fc
            self.text = text
            self.candidates = [types.Candidate(content=types.Content(role="model", parts=[
                types.Part(function_call=fc[0]) if fc else types.Part.from_text(text=text)]))]

    class Models:
        def generate_content(self, model, contents, config):
            n["i"] += 1
            return script(n["i"], Resp, types)

    monkeypatch.setattr(llm, "get_client", lambda: type("C", (), {"models": Models()})())
    return n


def test_stream_real_path_table_never_parsed_from_model_text(client, monkeypatch):
    def script(i, Resp, types):
        if i == 1:
            return Resp(fc=[types.FunctionCall(name="rank_districts",
                                               args={"metric": "pulses_preposition_t", "top_n": 3})])
        return Resp(text="Kendujhar needs 99,999 t first. The rest can wait.")

    _fake_gemini(monkeypatch, script)
    r = client.post("/api/chat/stream", json={"messages": [{"role": "user", "content": "pulses?"}]})
    ev = sse_events(r.text)
    assert [e for e, _ in ev] == ["step", "step", "step", "answer", "done"]
    assert ev[0][1]["label"] == "Ranking districts by pulses to move"
    memo = ev[3][1]["memo"]
    assert memo["sentence"] == "Kendujhar needs 99,999 t first."
    assert memo["table"]["columns"][2] == "Pulses to move"
    expect = tools.rank_districts("pulses_preposition_t", "elnino", None, 3, False)["results"]
    assert [row[0] for row in memo["table"]["rows"]] == [x["district"] for x in expect]
    assert all(row[2].endswith(" t") or row[2] == "data not available" for row in memo["table"]["rows"])
    assert "99,999" not in json.dumps(memo["table"])


def test_stream_error_event_then_done(client, monkeypatch):
    def script(i, Resp, types):
        raise RuntimeError("boom")

    _fake_gemini(monkeypatch, script)
    ev = sse_events(client.post("/api/chat/stream", json={"messages": [{"role": "user", "content": "x"}]}).text)
    assert [e for e, _ in ev] == ["error", "done"] and "boom" in ev[0][1]["error"]


def test_stream_validation_and_rate_limit(client, monkeypatch):
    body = {"messages": [{"role": "user", "content": "x"}]}
    assert client.post("/api/chat/stream", json={"messages": [{"role": "assistant", "content": "x"}]}).status_code == 422
    assert client.post("/api/chat/stream", json={**body, "lgd": 9999999}).status_code == 404
    assert client.post("/api/chat/stream", json={"messages": [{"role": "user", "content": "x" * 2001}]}).status_code == 413
    monkeypatch.setattr(ratelimit, "LLM_WINDOWS", ((1, 60),))
    assert client.post("/api/chat/stream", json=body).status_code == 200
    r = client.post("/api/chat/stream", json=body)
    assert r.status_code == 429 and "retry-after" in r.headers


def test_stream_stops_worker_on_disconnect():
    seen = {"events": 0, "cancelled": False}

    def run(on_event):
        try:
            for _ in range(500):
                on_event({"kind": "model", "label": "x"})
                seen["events"] += 1
                import time
                time.sleep(0.005)
        except llm.ChatCancelled:
            seen["cancelled"] = True
            raise
        return "done", []

    polls = {"n": 0}

    async def is_disc():
        polls["n"] += 1
        return polls["n"] > 3

    async def consume():
        return [c async for c in chat_stream.stream_chat(is_disc, run, "m", poll_s=0.02)]

    chunks = asyncio.run(consume())
    assert not any(b"event: answer" in c for c in chunks)
    import time
    time.sleep(0.2)
    assert seen["cancelled"] and seen["events"] < 500


def test_memo_helpers():
    assert chat_stream.first_sentence("*[MOCK_LLM]* **Nandurbar** is highest. Then Dhule.") == "Nandurbar is highest."
    m = chat_stream.build_memo("Hi there", [])
    assert m["table"] is None and m["source"].startswith("District data: none")
    cmp_res = tools.compare_scenarios(486)
    m = chat_stream.build_memo("x.", [("compare_scenarios", cmp_res)])
    assert m["table"]["columns"][0] == "Scenario" and len(m["table"]["rows"]) == len(cmp_res["scenarios"])


# ------------------------------------------------------------------ advice lines
def _sample_districts():
    """Builtin mock districts + variants covering every hazard and a district without season_outlook."""
    base = data.get_districts()[0]
    out = list(base)
    for i, (rain, tmax) in enumerate([(-20, 0.2), (18, 0.0), (0, 0.9), (1, 0.0)]):
        d = copy.deepcopy(base[i % len(base)])
        d["lgd"] = 9000 + i
        d["season_outlook"] = {sid: {"current": {"rain_anom_pct": rain, "rain_window": "Oct–Dec", "tmax_anom_c": tmax,
                                                 "heat_window": "Feb–Mar"}} for sid in ("rabi_2026_27", "kharif_2027")}
        out.append(d)
    bare = copy.deepcopy(base[0])
    bare.pop("season_outlook", None)
    return out + [bare]


@pytest.mark.parametrize("scenario", ["rabi_2026_27:current", "kharif_2027:current"])
@pytest.mark.parametrize("lang", list(A.LANGS))
def test_advice_lines_have_no_unfilled_placeholders(client, scenario, lang):
    ds = _sample_districts()
    assert len(ds) >= 5
    seen_hazards = set()
    for d in ds:
        seen_hazards.add(A.hazard_for(d, scenario)[0])
        for qt in A.QUESTION_TYPES:
            out = A.build_answer(d, scenario, qt, lang)
            assert 2 <= len(out["lines"]) <= 4, (d["lgd"], qt, out)
            for line in out["lines"]:
                assert not re.search(r"[{}]", line) and not re.search(r"\bNone\b", line) and line.strip(), line
            assert len(out["followups"]) == 2
            assert out["picture"] in (None, "sow_on_time", "save_water", "insurance", "dry_spell", "heat")
        assert not re.search(r"[{}]", A.confirm_prompt(d, "sowing", lang, None, scenario))
    assert seen_hazards >= {"dry", "wet", "normal"} and "heat" in seen_hazards or scenario.startswith("kharif")


def test_advice_table_is_complete_and_numbers_come_from_data(client):
    assert len(A.ADVICE) == len(A.QUESTION_TYPES) * len(A.KINDS) * len(A.HAZARDS)
    d = copy.deepcopy(data.get_districts()[0][0])
    d["season_outlook"] = {"rabi_2026_27": {"current": {"rain_anom_pct": -23.4, "rain_window": "Oct–Dec",
                                                        "tmax_anom_c": 0.1, "heat_window": "Feb–Mar"}}}
    out = A.build_answer(d, "rabi_2026_27:current", "sowing", "en", "Wheat")
    assert out["hazard"] == "dry"
    assert any("23 percent below normal" in x and "October to December" in x for x in out["lines"])
    assert any("Wheat" in x for x in out["lines"]) and out["picture"] == "dry_spell"
    d["season_outlook"]["rabi_2026_27"]["current"].update(rain_anom_pct=2.0, tmax_anom_c=0.9)
    assert A.build_answer(d, "rabi_2026_27:current", "sowing", "hi")["hazard"] == "heat"


# ------------------------------------------------------------------ voice
def vpost(client, lgd=486, **kw):
    return client.post(f"/api/voice/{lgd}", json=kw)


def test_voice_text_ask_confirm_answer(client):
    j = vpost(client, text="इस बार चना बोऊँ या नहीं?", language="hi", session="sess-abc123").json()
    assert j["stage"] == "confirm" and j["session"] == "sess-abc123" and j["misses"] == 0
    assert j["intent"] == {"crop": "Gram", "district_lgd": 486, "question_type": "sowing"}
    assert "चना" in j["confirm_prompt"] and j["heard"] == "इस बार चना बोऊँ या नहीं?"
    assert base64.b64decode(j["audio_b64"])[:4] == b"RIFF"
    a = vpost(client, stage="confirm_yes", language="hi", session="sess-abc123").json()
    assert a["stage"] == "answer" and 2 <= len(a["answer_lines"]) <= 4 and len(a["followups"]) == 2
    assert a["picture"] in ("sow_on_time", "dry_spell", "heat") and a["handoff"] is None and a["misses"] == 0
    assert a["audio_b64"] and not any(re.search(r"[{}]", x) for x in a["answer_lines"])
    assert not any("MOCK" in x for x in a["answer_lines"])


def test_voice_typed_defaults_and_options(client):
    j = vpost(client, text="how do I insure my wheat", language="en", tts=False).json()
    assert j["intent"]["question_type"] == "insurance" and j["intent"]["crop"] == "Wheat"
    assert j["audio_b64"] is None and "Nandurbar" in j["confirm_prompt"]
    a = vpost(client, stage="confirm_yes", session=j["session"], language="en", tts=False).json()
    assert a["picture"] == "insurance" and any("PMFBY" in x for x in a["answer_lines"])
    # unsupported reply language falls back to Hindi lines; invalid input is 422/404
    assert vpost(client, text="गेहूँ", language="bn").json()["language"] == "hi"
    assert vpost(client, text="x", language="zz").status_code == 422
    assert vpost(client, text="x", stage="nope").status_code == 422
    assert vpost(client, text="x", scenario="bogus").status_code == 422
    assert vpost(client, lgd=9999999, text="x").status_code == 404
    assert vpost(client).status_code == 422  # neither audio nor text


def test_voice_missed_then_handoff(client):
    j = vpost(client, text="गेहूँ कब बोऊँ", session="sess-miss01").json()
    m1 = vpost(client, stage="confirm_no", session=j["session"]).json()
    assert m1["stage"] == "missed" and m1["misses"] == 1 and m1["handoff"] is None and m1["answer_lines"]
    j2 = vpost(client, text="गेहूँ कब बोऊँ", session=j["session"], misses=1).json()
    assert j2["stage"] == "confirm" and j2["misses"] == 1
    m2 = vpost(client, stage="confirm_no", session=j["session"], misses=1).json()
    assert m2["stage"] == "handoff" and m2["misses"] == 2
    assert m2["handoff"] == {"label": "Kisan Call Centre", "phone": "1800-180-1551"}
    # a correct answer resets the counter
    vpost(client, text="गेहूँ कब बोऊँ", session="sess-ok-001")
    assert vpost(client, stage="confirm_yes", session="sess-ok-001").json()["misses"] == 0


def test_voice_low_confidence_and_unknown_session(client):
    m = vpost(client, text="?!").json()
    assert m["stage"] == "missed" and m["misses"] == 1
    assert vpost(client, text="?!", misses=1).json()["stage"] == "handoff"
    assert vpost(client, stage="confirm_yes", session="never-seen-1").json()["stage"] == "missed"


def test_voice_audio_upload_validation(client):
    def up(content, ctype, **extra):
        return client.post("/api/voice/486", files={"audio": ("a", content, ctype)}, data={"language": "hi", **extra})

    ok = up(wav_bytes(), "audio/wav")
    assert ok.status_code == 200 and ok.json()["stage"] == "confirm"
    assert ok.json()["heard"] == voice.MOCK_AUDIO_TRANSCRIPT and ok.json()["intent"]["crop"] == "Gram"
    assert up(b"\x1aE\xdf\xa3" + b"0" * 100, "audio/webm;codecs=opus").status_code == 200
    assert up(b"abc", "audio/mpeg").status_code == 415
    assert up(b"abc", "application/octet-stream").status_code == 415
    assert up(b"0" * (2 * 1024 * 1024 + 1), "audio/webm").status_code == 413            # in-handler cap
    assert up(b"0" * (3 * 1024 * 1024), "audio/webm").status_code == 413                # middleware cap
    assert up(b"0" * 100, "audio/webm", duration_s="75").status_code == 413             # > 60 s
    assert up(wav_bytes(61, 8000), "audio/wav").status_code == 413
    assert up(b"not a wav", "audio/wav").status_code == 422


def test_voice_per_ip_limit(client):
    codes = [vpost(client, text="गेहूँ", tts=False).status_code for _ in range(7)]
    assert codes[:6] == [200] * 6 and codes[6] == 429
    r = vpost(client, text="गेहूँ", tts=False)
    assert r.status_code == 429 and "retry-after" in r.headers
    # other IPs are unaffected
    assert client.post("/api/voice/486", json={"text": "गेहूँ", "tts": False},
                       headers={"X-Forwarded-For": "203.0.113.9"}).status_code == 200


def test_voice_counts_llm_and_tts_only_on_misses(client):
    vpost(client, text="गेहूँ कब बोऊँ")        # ask: 1 llm + confirm TTS
    snap = ratelimit.limiter.snapshot()
    assert snap["llm_calls_today"] == 1 and snap["tts_calls_today"] == 1
    vpost(client, text="गेहूँ कब बोऊँ")        # same confirm audio comes from the cache: llm +1, tts +0
    snap = ratelimit.limiter.snapshot()
    assert snap["llm_calls_today"] == 2 and snap["tts_calls_today"] == 1
    # confirm stages never call the LLM
    s = vpost(client, text="गेहूँ कब बोऊँ", tts=False).json()["session"]
    before = ratelimit.limiter.snapshot()["llm_calls_today"]
    vpost(client, stage="confirm_yes", session=s, tts=False)
    assert ratelimit.limiter.snapshot()["llm_calls_today"] == before


def test_voice_503_without_key_in_real_mode(client, monkeypatch):
    monkeypatch.setenv("MOCK_LLM", "0")
    assert vpost(client, text="x").status_code == 503


def test_voice_real_path_gemini_only_classifies(client, monkeypatch):
    from google.genai import types

    monkeypatch.setenv("MOCK_LLM", "0")
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    seen = []
    reply = {"heard": "मेरे गेहूँ के लिए क्या करूँ, कलबुर्गी", "crop": "Wheat", "district": "Kalaburagi",
             "question_type": "sowing", "confidence": 0.93, "advice": "SELL EVERYTHING NOW"}

    class Models:
        def generate_content(self, model, contents, config):
            seen.append((contents, config))
            return type("R", (), {"text": json.dumps(reply)})()

    monkeypatch.setattr(llm, "get_client", lambda: type("C", (), {"models": Models()})())
    monkeypatch.setattr(llm, "synthesize_speech", lambda text: llm.silent_wav(0.1))
    kal = tools._find("Kalaburagi")
    if len(kal) != 1:  # mock data may not contain it; the classifier then falls back to the path district
        kal = []
    r = client.post("/api/voice/486", files={"audio": ("a.webm", b"\x1aE\xdf\xa3" + b"0" * 50, "audio/webm")},
                    data={"language": "hi"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["stage"] == "confirm" and j["heard"] == reply["heard"] and j["intent"]["crop"] == "Wheat"
    contents, cfg = seen[0]
    parts = contents[0].parts
    assert parts[0].inline_data.mime_type == "audio/webm" and parts[0].inline_data.data.startswith(b"\x1aE")
    assert cfg.response_mime_type == "application/json" and cfg.response_json_schema["required"]
    if kal:
        assert j["intent"]["district_lgd"] == kal[0]["lgd"]
    a = vpost(client, stage="confirm_yes", session=j["session"]).json()
    assert a["stage"] == "answer" and "SELL EVERYTHING" not in json.dumps(a, ensure_ascii=False)
    # low confidence from the model -> missed
    reply.update(confidence=0.2)
    assert vpost(client, text="mumble", session="x-low-conf1").json()["stage"] == "missed"
    # garbage model output -> missed, never a 500
    monkeypatch.setattr(voice, "_gemini_classify", lambda *a, **k: {})
    assert vpost(client, text="whatever", session="x-garbage1").json()["stage"] == "missed"


def test_voice_auto_language_follows_the_question(client):
    j = vpost(client, text="यंदा हरभरा पेरू का?", language="auto", hint="hi", tts=False).json()
    assert j["language"] == "mr" and j["stage"] == "confirm"
    a = vpost(client, stage="confirm_yes", session=j["session"], language="auto", hint="hi", tts=False).json()
    assert a["language"] == "mr" and a["stage"] == "answer"
    e = vpost(client, text="should I sow gram now", language="auto", hint="mr", tts=False).json()
    assert e["language"] == "en"
    # no detectable language: keep the hint
    assert vpost(client, text="ok", language="auto", hint="te", tts=False).json()["language"] == "te"
