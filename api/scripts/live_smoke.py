"""Smoke test for WS /api/live/{lgd} against a running server (deploy check, not a pytest test).

  python3 api/scripts/live_smoke.py --url ws://localhost:8091 --lgd 538 --language hi --text "कलबुर्गी में इस बार बारिश कैसी रहेगी?"
  python3 api/scripts/live_smoke.py --url wss://HOST --audio question.wav        # 16 kHz mono 16-bit WAV, or raw PCM16 (.pcm)

Prints every JSON frame with a timestamp, the transcripts, and timings (first audio byte, turn done). Saves the reply to
--out (24 kHz WAV) if given. Needs `pip install websockets`.
"""
import argparse
import asyncio
import json
import time
import wave

import websockets


def load_pcm(path: str) -> bytes:
    if path.lower().endswith(".wav"):
        with wave.open(path) as w:
            if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (16000, 1, 2):
                raise SystemExit("WAV must be 16 kHz mono 16-bit")
            return w.readframes(w.getnframes())
    return open(path, "rb").read()


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="ws://localhost:8080")
    ap.add_argument("--lgd", type=int, default=538)
    ap.add_argument("--language", default="hi")
    ap.add_argument("--scenario")
    ap.add_argument("--text")
    ap.add_argument("--audio")
    ap.add_argument("--out")
    ap.add_argument("--timeout", type=float, default=60)
    ap.add_argument("--hint", default=None, help="with --language auto: starting language")
    ap.add_argument("--after-greeting", action="store_true", help="wait for the agent's opening turn, then ask")
    ap.add_argument("--turns", type=int, default=1, help="stop after this many turn_done frames")
    a = ap.parse_args()
    if not (a.text or a.audio):
        raise SystemExit("give --text or --audio")
    qs = f"?language={a.language}" + (f"&scenario={a.scenario}" if a.scenario else "") + (f"&hint={a.hint}" if a.hint else "")
    t0 = time.monotonic()
    ts = lambda: f"{time.monotonic() - t0:6.2f}s"  # noqa: E731
    pcm_out = bytearray()
    heard, said, steps, done = [], [], [], None
    first_audio = None
    async with websockets.connect(f"{a.url.rstrip('/')}/api/live/{a.lgd}{qs}", max_size=None) as ws:
        async def send():
            if a.text:
                await ws.send(json.dumps({"type": "text", "text": a.text}))
            else:
                pcm = load_pcm(a.audio)
                step = 16000 * 2 // 20  # 50 ms frames, real time
                for i in range(0, len(pcm), step):
                    await ws.send(pcm[i:i + step])
                    await asyncio.sleep(0.05)
                await ws.send(b"\x00" * (16000 * 2))  # 1 s of silence so server VAD ends the turn
        sender = None if a.after_greeting else asyncio.create_task(send())
        n_done = 0
        try:
            while True:
                m = await asyncio.wait_for(ws.recv(), a.timeout)
                if isinstance(m, bytes):
                    first_audio = first_audio or time.monotonic() - t0
                    pcm_out += m
                    continue
                j = json.loads(m)
                print(ts(), json.dumps(j, ensure_ascii=False))
                t = j.get("type")
                if t == "heard":
                    heard.append(j["text"])
                elif t == "said":
                    said.append(j["text"])
                elif t == "step":
                    steps.append(j["tool"])
                elif t == "turn_done":
                    done = j
                    n_done += 1
                    if sender is None:
                        print(ts(), "--- opening turn done; asking")
                        heard.append(" | "); said.append(" | ")
                        sender = asyncio.create_task(send())
                        continue
                    if n_done >= a.turns:
                        break
                elif t == "error":
                    break
        except (asyncio.TimeoutError, websockets.ConnectionClosed) as e:
            print("stopped:", type(e).__name__)
        finally:
            if sender:
                sender.cancel()
            try:
                await ws.send(json.dumps({"type": "end"}))
            except Exception:  # noqa: BLE001
                pass
    print("\n--- summary")
    print("heard:", "".join(heard))
    print("said :", "".join(said))
    print("steps:", steps)
    print(f"first audio byte: {first_audio and round(first_audio, 2)}s; audio {len(pcm_out) / 48000:.1f}s; "
          f"turn done at {time.monotonic() - t0:.2f}s")
    print("turn_done:", done)
    if a.out and pcm_out:
        with wave.open(a.out, "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(24000)
            w.writeframes(bytes(pcm_out))
    return 0 if done and done.get("grounded") is not None else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
