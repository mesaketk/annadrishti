"""Builds every image and GIF for the submission deck into docs/slides/assets/.

  python docs/slides/make_deck_assets.py            # screenshots (needs the app on :8091) + GIFs
  python docs/slides/make_deck_assets.py --no-shots # reuse existing screenshots, rebuild GIFs only

Screenshots are real captures of the running app (headless Edge, software WebGL so the map renders).
GIF text comes from deck_data.py (project files), never typed numbers.
"""
import re
import sys
import textwrap
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import deck_data  # noqa: E402

ASSETS = HERE / "assets"
SHOTS = ASSETS / "shots"
ASSETS.mkdir(exist_ok=True)
SHOTS.mkdir(exist_ok=True)
APP = "http://localhost:8091"

# palette from web/src/theme/khet.css
INK, INK2, MUTED = "#13241A", "#2D3D32", "#55635A"
BRAND, BAND, PAPER, RULE = "#1F5C38", "#E7ECE2", "#F4F6F1", "#D3DBCB"
ACT, WATCH, MODEL = "#B0361C", "#E3A21A", "#2C3E91"
DONE = "#CFE0D2"

FONT = "C:/Windows/Fonts/arial.ttf"
FONTB = "C:/Windows/Fonts/arialbd.ttf"
S = 2  # supersample


def font(px, bold=False):
    return ImageFont.truetype(FONTB if bold else FONT, int(px * S))


def wrap(draw, text, fnt, maxw):
    words, lines, cur = text.split(' '), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= maxw * S:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def text_block(d, xy, text, px, color, bold=False, maxw=400, lh=1.25, anchor="l"):
    f = font(px, bold)
    y = xy[1]
    for ln in wrap(d, text, f, maxw):
        x = xy[0]
        if anchor == "c":
            x = xy[0] - d.textlength(ln, font=f) / S / 2
        d.text((x * S, y * S), ln, font=f, fill=color)
        y += px * lh
    return y


def block_h(d, text, px, maxw, bold=False, lh=1.25):
    return len(wrap(d, text, font(px, bold), maxw)) * px * lh


def rrect(d, box, fill, outline=None, r=14, w=3):
    x0, y0, x1, y1 = [v * S for v in box]
    d.rounded_rectangle((x0, y0, x1, y1), radius=r * S, fill=fill, outline=outline, width=w * S if outline else 0)


def arrow(d, x0, y0, x1, y1, color, w=5, head=14):
    d.line((x0 * S, y0 * S, x1 * S, y1 * S), fill=color, width=w * S)
    import math
    a = math.atan2(y1 - y0, x1 - x0)
    p = [(x1, y1), (x1 - head * math.cos(a - 0.45), y1 - head * math.sin(a - 0.45)), (x1 - head * math.cos(a + 0.45), y1 - head * math.sin(a + 0.45))]
    d.polygon([(px * S, py * S) for px, py in p], fill=color)


def canvas(w, h, bg="#FFFFFF"):
    im = Image.new("RGB", (w * S, h * S), bg)
    return im, ImageDraw.Draw(im)


def finish(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def save_gif(frames, durations, path, colors=128):
    """One shared palette for all frames (no colour flicker); flat brand colours are pinned to their exact values."""
    w, h = frames[0].size
    seeds = ["#FFFFFF", PAPER, BAND, DONE, BRAND, INK, RULE, "#FFF6DD", ACT, MODEL, "#B9C7B0"]
    strip = Image.new("RGB", (w, h * len(frames) + 30 * len(seeds)))
    for i, f in enumerate(frames):
        strip.paste(f, (0, i * h))
    for k, c in enumerate(seeds):
        strip.paste(Image.new("RGB", (w, 30), _rgb(c)), (0, h * len(frames) + 30 * k))
    pal = strip.quantize(colors=colors, method=Image.MEDIANCUT, dither=Image.NONE)
    p = pal.getpalette()[: colors * 3]
    used = set()
    for c in seeds:
        r, g, b = _rgb(c)
        best = min((i for i in range(colors) if i not in used), key=lambda i: (p[i * 3] - r) ** 2 + (p[i * 3 + 1] - g) ** 2 + (p[i * 3 + 2] - b) ** 2)
        used.add(best)
        p[best * 3:best * 3 + 3] = [r, g, b]
    pal.putpalette(p)
    import numpy as np
    palarr = np.array(p, dtype=int).reshape(-1, 3)
    q = []
    for f in frames:                      # exact nearest-colour mapping (Pillow's own lookup rounds white to 252)
        arr = np.asarray(f.convert("RGB")).reshape(-1, 3)
        uniq, inv = np.unique(arr, axis=0, return_inverse=True)
        idx = ((uniq[:, None, :].astype(int) - palarr[None, :, :]) ** 2).sum(2).argmin(1)[inv.reshape(-1)]
        im = Image.fromarray(idx.reshape(f.height, f.width).astype("uint8"), "P")
        im.putpalette(p)
        q.append(im)
    q[0].save(path, save_all=True, append_images=q[1:], duration=durations, loop=0, optimize=False, disposal=1)
    kb = Path(path).stat().st_size / 1024
    print(f"  {Path(path).name}: {len(frames)} frames, {w}x{h}, {kb:.0f} KB")
    return kb


# ----------------------------------------------------------------------------------------------- screenshots
def shots():
    from cdp_shot import Browser
    print("screenshots (real app captures)")
    b = Browser(1440, 900, port=9341)
    try:
        b.goto(f"{APP}/planner", wait=16)
        b.shot(SHOTS / "planner.png")
        b.goto(f"{APP}/district/538", wait=10)
        b.click_text("Confidence")
        time.sleep(1.2)
        b.shot(SHOTS / "district_conf.png")
        b.goto(f"{APP}/district/538", wait=10)
        sc = """(h)=>{const e=[...document.querySelectorAll('h2')].find(x=>x.innerText.startsWith(h));e.scrollIntoView({block:'start'});window.scrollBy(0,-170)}"""
        b.js(f"({sc})('Why this district')")
        time.sleep(1)
        b.shot(SHOTS / "district_why.png")
        b.js(f"({sc})('What to do now')")
        time.sleep(1)
        b.shot(SHOTS / "district_actions.png")
        b.goto(f"{APP}/how", wait=10)
        b.js("window.scrollTo(0,0)")
        b.shot(SHOTS / "how.png", clip=(0, 0, 1440, 900))
    finally:
        b.close()
    m = Browser(412, 2300, mobile=True, port=9342)
    try:
        m.goto(f"{APP}/district/538", wait=8)      # sets the saved district (Kalaburagi)
        m.goto(f"{APP}/farmer", wait=8)
        m.click_text("Wheat")
        m.click_text("Gram")                        # multi-select crops
        time.sleep(1.5)
        m.shot(SHOTS / "farmer_tall.png")
    finally:
        m.close()
    v = Browser(412, 900, mobile=True, port=9343)
    try:
        v.goto(f"{APP}/district/538", wait=8)
        v.goto(f"{APP}/farmer", wait=8)
        v.click_text("Talk to the advisor")
        time.sleep(3)
        v.js("""(()=>{const s=document.querySelector('select');const set=Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set;set.call(s,'en');s.dispatchEvent(new Event('change',{bubbles:true}))})()""")
        time.sleep(2)
        v.shot(SHOTS / "voice_idle.png")
    finally:
        v.close()
    # derived crops (still real pixels)
    t = Image.open(SHOTS / "farmer_tall.png")
    t.crop((0, 0, 412, 1535)).save(SHOTS / "farmer_full.png")
    t.crop((0, 575, 412, 1535)).save(SHOTS / "farmer_form.png")
    c = Image.open(SHOTS / "district_conf.png")
    c.crop((60, 320, 620, 545)).save(SHOTS / "crop_confidence.png")
    a = Image.open(SHOTS / "district_actions.png")
    a.crop((760, 270, 1370, 400)).save(SHOTS / "crop_actions.png")
    w = Image.open(SHOTS / "district_why.png")
    w.crop((70, 190, 850, 405)).save(SHOTS / "crop_why.png")


# ----------------------------------------------------------------------------------------------- GIF 1: process flow
def gif_process(D):
    W, H = 960, 400
    steps = [
        ("Data", "Rain, crops, nutrition, satellites",
         f"We gather public rain, crop, nutrition and satellite data for all {D['n_districts']} districts."),
        ("Models", "Harvest estimate and risk score",
         "Models estimate the harvest change and score how much attention each district needs."),
        ("Decisions", "Act now, Watch or Low",
         "Each district gets a band, a confidence level, and what to prepare and how much."),
        ("People", "Planner, officer, farmer",
         "Planners, officers and farmers each get their own view, in their own language."),
    ]
    first = "Four steps: from public data to a farmer's phone."
    last = "Every action comes with a reason built from the data."
    bw, gap, x0, y0, bh = 212, 32, 8, 14, 172
    frames, dur = [], []
    states = [(None, first), (0, steps[0][2]), (1, steps[1][2]), (2, steps[2][2]), (3, steps[3][2]), ("all", last)]
    for lit, sentence in states:
        im, d = canvas(W, H)
        for i, (name, sub, _) in enumerate(steps):
            x = x0 + i * (bw + gap)
            on = lit == i or lit == "all"
            past = isinstance(lit, int) and i < lit
            fill = BRAND if on else (DONE if past else BAND)
            fg = "#FFFFFF" if on else INK
            rrect(d, (x, y0, x + bw, y0 + bh), fill, outline=BRAND if not on else None, r=16, w=3)
            d.text(((x + 16) * S, (y0 + 16) * S), f"{i + 1}", font=font(26, True), fill=("#F5D27A" if on else ACT))
            d.text(((x + 44) * S, (y0 + 14) * S), name, font=font(30, True), fill=fg)
            text_block(d, (x + 16, y0 + 68), sub, 23, fg if on else INK2, maxw=bw - 28, lh=1.22)
            if i < 3:
                ax = x + bw + 4
                arrow(d, ax, y0 + bh / 2, ax + gap - 8, y0 + bh / 2, BRAND if (isinstance(lit, int) and i < lit) or lit == "all" else "#B9C7B0", w=5, head=13)
        rrect(d, (8, 204, W - 8, 392), PAPER, outline=RULE, r=16, w=2)
        text_block(d, (34, 236), sentence, 34, INK, bold=True, maxw=W - 90, lh=1.22)
        frames.append(finish(im, W, H))
        dur.append(1300 if lit is None else 1100)
    return save_gif(frames, dur, ASSETS / "process_flow.gif")


# ----------------------------------------------------------------------------------------------- GIF 2: architecture
def gif_arch(D):
    W, H = 960, 470
    boxes = [
        ("Public data", "IMD, NOAA, Census, crop and health surveys"),
        ("Joined data", "Earth Engine + BigQuery"),
        ("Models", "LightGBM harvest model, risk score, ECMWF rain outlook"),
        ("Gemini", "Writes briefs and advice, and talks (Vertex AI)"),
        ("The app", "Cloud Run, asia-south1"),
        ("Three users", "State planner, district officer, farmer"),
    ]
    bw, bh, gx = 270, 160, 55
    xs = [20 + i * (bw + gx) for i in range(3)]
    ys = [20, 290]
    pos = [(xs[i % 3], ys[i // 3]) for i in range(6)]
    frames, dur = [], []
    for lit in [None, 0, 1, 2, 3, 4, 5]:
        im, d = canvas(W, H)
        # connectors
        for i in range(5):
            on = lit is not None and i < lit
            col = BRAND if on else "#B9C7B0"
            (xa, ya), (xb, yb) = pos[i], pos[i + 1]
            if i != 2:
                arrow(d, xa + bw + 4, ya + bh / 2, xb - 4, yb + bh / 2, col, w=6, head=16)
            else:
                cx = xa + bw / 2
                d.line((cx * S, (ya + bh + 4) * S, cx * S, 232 * S), fill=col, width=6 * S)
                d.line((cx * S, 232 * S, (xb + bw / 2) * S, 232 * S), fill=col, width=6 * S)
                arrow(d, xb + bw / 2, 232, xb + bw / 2, yb - 4, col, w=6, head=16)
        for i, (name, sub) in enumerate(boxes):
            x, y = pos[i]
            on = lit == i
            past = lit is not None and i < lit
            fill = BRAND if on else (DONE if past else BAND)
            fg = "#FFFFFF" if on else INK
            rrect(d, (x, y, x + bw, y + bh), fill, outline=BRAND if not on else None, r=16, w=3)
            d.text(((x + 18) * S, (y + 12) * S), name, font=font(32, True), fill=fg)
            text_block(d, (x + 18, y + 60), sub, 24, fg if on else INK2, maxw=bw - 34, lh=1.2)
        frames.append(finish(im, W, H))
        dur.append(1400 if lit is None else 1000)
    return save_gif(frames, dur, ASSETS / "architecture.gif")


# ----------------------------------------------------------------------------------------------- GIF 3: prototype tour
def gif_tour(D):
    W, H = 960, 600
    bar = 62
    n = D["n_districts"]
    items = [
        ("planner.png", f"State planner: the map of {n} districts", "desktop", None),
        ("district_conf.png", "District officer: confidence and the reasons", "desktop", None),
        ("district_actions.png", "Every action has a quantity and a Why", "desktop", None),
        ("farmer_form.png", "Farmer: pick every crop you grow", "phone", None),
        ("voice_idle.png", "Farmer: talk to the advisor in your language", "phone", None),
        ("how.png", "How it works: sources, models and people", "desktop", None),
    ]
    frames = []
    for fn, cap, kind, _ in items:
        im, d = canvas(W, H, PAPER)
        shot = Image.open(SHOTS / fn).convert("RGB")
        area_h = H - bar
        if kind == "desktop":
            sh = shot.crop((0, 0, 1440, 900))
            scale = min(W / sh.width, area_h / sh.height)
        else:
            sh = shot.crop((0, 0, 412, shot.height))
            scale = (area_h - 16) / sh.height
        tw, th = int(sh.width * scale * S), int(sh.height * scale * S)
        sh = sh.resize((tw, th), Image.LANCZOS)
        px, py = (W * S - tw) // 2, ((area_h * S) - th) // 2
        im.paste(sh, (px, py))
        d.rectangle((px, py, px + tw, py + th), outline=RULE, width=2 * S)
        d.rectangle((0, area_h * S, W * S, H * S), fill=INK)
        f = font(32, True)
        tw2 = d.textlength(cap, font=f) / S
        d.text(((W - tw2) / 2 * S, (area_h + 12) * S), cap, font=f, fill="#FFFFFF")
        frames.append(finish(im, W, H))
    return save_gif(frames, [1200] * len(frames), ASSETS / "prototype_tour.gif", colors=200)


# ----------------------------------------------------------------------------------------------- GIF 4: voice call
def gif_voice(D):
    W, H = 960, 525
    opening, qa, distress = deck_data.voice_script()
    import re
    helpline = " ".join(re.split(r"(?<=[.!?])\s+", distress["said"])[:5])
    # bubbles: (who, label, text)
    call = [
        ("agent", "Agent opens and asks", opening["said"]),
        ("farmer", "Farmer asks", qa["farmer"]),
        ("tool", "Agent looks up district data", "Checks this district's data and the knowledge base (" + ", ".join(qa["tool"][:2]) + ")"),
        ("agent", "Agent explains what to do, and why", " ".join(re.split(r"(?<=[.!?])\s+", qa["said"])[:2])),
    ]
    low = [
        ("farmer", "If a farmer sounds low", distress["farmer"]),
        ("agent", "Agent offers helplines", helpline),
    ]

    def draw_set(items, upto, highlight):
        im, d = canvas(W, H)
        y = 10
        for k, (who, label, text) in enumerate(items[:upto]):
            tpx, lpx = 25, 21
            maxw = 780
            th = block_h(d, text, tpx, maxw - 36)
            bhh = th + lpx * 1.3 + 30
            if who == "agent":
                x0, x1, fill, fg, lab = 12, 12 + maxw + 40, BAND, INK, BRAND
            elif who == "farmer":
                x1 = W - 12
                x0 = x1 - maxw - 40 if len(text) > 40 else x1 - (d.textlength(text, font=font(tpx)) / S + 60)
                x0 = min(x0, x1 - 300)
                fill, fg, lab = BRAND, "#FFFFFF", "#CFE0D2"
            else:
                x0, x1, fill, fg, lab = 12, 12 + 560, "#FFF6DD", INK, "#7A5300"
            rrect(d, (x0, y, x1, y + bhh), fill, outline=(MODEL if (highlight == k) else None), r=14, w=3)
            d.text(((x0 + 18) * S, (y + 8) * S), label.upper(), font=font(lpx, True), fill=lab)
            text_block(d, (x0 + 18, y + 12 + lpx * 1.3), text, tpx, fg, maxw=x1 - x0 - 36)
            y += bhh + 12
        return im, d

    frames, dur = [], []
    sets = [(call, 4, None, 1800)] + [(call, k, k - 1, 1100) for k in range(1, 5)] + [(low, 2, 1, 2200)]
    for items, upto, hi, ms in sets:
        im, d = draw_set(items, upto, hi)
        frames.append(finish(im, W, H))
        dur.append(ms)
    return save_gif(frames, dur, ASSETS / "voice_call.gif")


def main():
    D = deck_data.load()
    if "--no-shots" not in sys.argv:
        shots()
    import make_diagrams                      # use-case + layered architecture (replace the older simple GIFs)
    make_diagrams.gif_usecase(D)
    make_diagrams.gif_arch(D)
    make_diagrams.gif_usecase_flow(D)         # simple How-page-style flows used on the use-case and architecture slides
    make_diagrams.gif_arch_flow(D)
    make_diagrams.gif_usecase_flow2(D)        # version 2: El Niño trigger and the planner row
    make_diagrams.gif_arch_flow2(D)
    gif_tour(D)
    gif_voice(D)


if __name__ == "__main__":
    main()
