"""Tiny Chrome-DevTools-Protocol screenshot helper (headless Edge, software WebGL so the MapLibre map renders).

Used by make_deck_assets.py. Needs: websockets, requests. The app must be running (default http://localhost:8091).
"""
import base64
import json
import subprocess
import tempfile
import time
from pathlib import Path

import requests
from websockets.sync.client import connect

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


class Browser:
    def __init__(self, width=1440, height=900, mobile=False, port=9333, extra=()):
        self.port = port
        self.prof = tempfile.mkdtemp(prefix="edgecdp_")
        self.proc = subprocess.Popen([
            EDGE, "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={self.prof}",
            "--hide-scrollbars", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
            "--no-first-run", "--disable-extensions", *extra, f"--window-size={width},{height}", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:
                tabs = requests.get(f"http://127.0.0.1:{port}/json", timeout=1).json()
                page = [t for t in tabs if t["type"] == "page"][0]
                break
            except Exception:
                time.sleep(0.5)
        else:
            raise RuntimeError("Edge did not start")
        self.ws = connect(page["webSocketDebuggerUrl"], max_size=None)
        self._id = 0
        self.cmd("Page.enable")
        self.cmd("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=mobile)

    def cmd(self, method, **params):
        self._id += 1
        self.ws.send(json.dumps({"id": self._id, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == self._id:
                if "error" in m:
                    raise RuntimeError(m["error"])
                return m.get("result", {})

    def goto(self, url, wait=8):
        self.cmd("Page.navigate", url=url)
        time.sleep(wait)

    def js(self, expr):
        r = self.cmd("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        return r.get("result", {}).get("value")

    def shot(self, path, clip=None):
        p = {"format": "png"}
        if clip:
            p["clip"] = {"x": clip[0], "y": clip[1], "width": clip[2], "height": clip[3], "scale": 1}
        d = self.cmd("Page.captureScreenshot", **p)["data"]
        Path(path).write_bytes(base64.b64decode(d))

    def click_text(self, text, tag="button, a, [role=button], [role=tab], label"):
        return self.js("""(()=>{const t=%s;for(const e of document.querySelectorAll(%s)){
          if((e.innerText||'').trim().toLowerCase().includes(t.toLowerCase())){e.click();return true}}return false})()""" % (json.dumps(text), json.dumps(tag)))

    def click_xy(self, x, y):
        for t in ("mousePressed", "mouseReleased"):
            self.cmd("Input.dispatchMouseEvent", type=t, x=x, y=y, button="left", clickCount=1)

    def close(self):
        try:
            self.ws.close()
        finally:
            self.proc.terminate()
