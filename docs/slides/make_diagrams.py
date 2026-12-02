"""Use-case (swim-lane) and layered architecture diagrams for the submission deck.

Called from make_deck_assets.main(). Writes assets/usecase.gif, usecase.png, architecture.gif, architecture.png.
Canvas 1280 x 563 (fits the slide's free area at 9.3 in wide); every label is >= 20 px = >= 10 pt on the slide.
Frame 1 of each GIF is the complete diagram; later frames highlight one flow with a one-line caption.
"""
from pathlib import Path

from PIL import Image

import make_deck_assets as M

W, H, DH = 1280, 563, 523            # canvas, diagram height; caption bar is DH..H
ASSETS = M.ASSETS
INK, INK2, MUTED, BRAND, MODEL, ACT = M.INK, M.INK2, M.MUTED, M.BRAND, M.MODEL, M.ACT
GREY, DIMTXT, DIMLINE, DIMFILL = "#8A978E", "#76837A", "#D3DBCB", "#F4F6F1"
BATCH_T, LIVE_T = "#DCE6D3", "#E0E4F6"       # tints for highlighted containers
GCP_FILL = "#F1F6EC"
AMBER, AMBER_T = "#7A5300", "#FBEFD0"
PLAN_T = "#E0E4F6"
S = M.S
PX = 20                                      # minimum label size in px


def T(d, x, y, s, px=PX, color=INK, bold=False, maxw=400, anchor="l", lh=1.2):
    return M.text_block(d, (x, y), s, px, color, bold=bold, maxw=maxw, anchor=anchor, lh=lh)


def caption(d, text):
    d.rectangle((0, DH * S, W * S, H * S), fill=INK)
    f = M.font(22, True)
    w = d.textlength(text, font=f) / S
    d.text(((W - w) / 2 * S, (DH + 8) * S), text, font=f, fill="#FFFFFF")


def vline_arrow(d, x, y0, y1, color, w=4, head=11):
    M.arrow(d, x, y0, x, y1, color, w=w, head=head)


# ------------------------------------------------------------------------------------------------ use case
ACTORS = [
    ("planner", "State planner", PLAN_T, MODEL, [
        ("Season + scenario: map, ranked list", "reads"),
        ("What to prepare + how worked out", "exports"),
        ("District action table (CSV)", "replays"),
        ("Past years", "asks"),
        ("Questions in chat", None)]),
    ("officer", "District officer", BATCH_T, BRAND, [
        ("Open my district", "sees"),
        ("Band, confidence, reasons", "gets"),
        ("Brief for 1 of {nd} departments (Gemini)", "reads"),
        ("Actions: quantity, date, why", "asks"),
        ("Follow-ups in chat", None)]),
    ("farmer", "Farmer", AMBER_T, AMBER, [
        ("Pick district, language", "chooses"),
        ("Select crops (several)", "gets"),
        ("Written advice, listen", "or starts"),
        ("Voice call: asks, looks up, explains why", "offers"),
        ("Helplines, or Kisan Call Centre", None)]),
]
CHAIN = [("Data refresh", "{n} districts", "trains"), ("Models", "harvest model", "feed"),
         ("Risk band", "+ confidence", "drive"), ("Actions", "with reasons", "ground"), ("Gemini", "writes, talks", None)]
ACTIVE_CHAIN = {"planner": {2, 3}, "officer": {2, 3, 4}, "farmer": {2, 3, 4}, "chain": {0, 1, 2, 3, 4}}


def person(d, cx, top, color, dim):
    c = DIMLINE if dim else color
    d.ellipse(((cx - 12) * S, (top + 6) * S, (cx + 12) * S, (top + 30) * S), fill=c)
    M.rrect(d, (cx - 22, top + 34, cx + 22, top + 56), c, r=10)


def usecase_frame(D, active=None, cap=None, hi=False):
    """active: None (complete diagram) | 'chain' | 'planner' | 'officer' | 'farmer'."""
    im, d = M.canvas(W, H)
    M.rrect(d, (110, 4, 1274, 516), "#FFFFFF", outline="#9DB39F", r=18, w=3)
    T(d, 126, 8, "AnnaDrishti system", bold=True, color=BRAND)
    lane_top = [32, 150, 268]
    for (key, name, tint, strong, items), top in zip(ACTORS, lane_top):
        on = active == key
        dim = active is not None and not on
        band = DIMFILL if dim else tint
        M.rrect(d, (118, top, 1268, top + 114), band, outline=strong if on else None, r=14, w=4)
        person(d, 53, top, strong, dim)
        T(d, 53, top + 58, name, bold=True, color=DIMTXT if dim else INK, maxw=104, anchor="c", lh=1.1)
        for i, (txt, verb) in enumerate(items):
            x = 126 + i * 246
            y = top + 8
            txt = txt.format(nd=D["n_depts"])
            fill = strong if on else "#FFFFFF"
            fg = "#FFFFFF" if on else (DIMTXT if dim else INK)
            M.rrect(d, (x, y, x + 150, y + 100), fill, outline=DIMLINE if dim else strong, r=12, w=3)
            T(d, x + 8, y + 6, txt, color=fg, maxw=136, lh=1.15)
            if verb:
                ac = DIMLINE if dim else strong
                M.arrow(d, x + 154, y + 56, x + 242, y + 56, ac, w=4, head=11)
                T(d, x + 198, y + 26, verb, color=DIMTXT if dim else strong, bold=True, maxw=90, anchor="c")
    # shared back-end
    T(d, 126, 390, "▲ Shared back-end: all three read the same results", bold=True, color=INK2 if active != "chain" else BRAND, maxw=1000)
    on_set = ACTIVE_CHAIN.get(active, set()) if active else None
    for i, (t, sub, verb) in enumerate(CHAIN):
        x = 126 + i * 243
        y = 420
        on = on_set is not None and i in on_set
        dim = on_set is not None and not on
        fill = BATCH_T if on else (DIMFILL if dim else BATCH_T if active is None else "#FFFFFF")
        if active is None:
            fill = "#FFFFFF"
        M.rrect(d, (x, y, x + 160, y + 84), fill, outline=(BRAND if not dim else DIMLINE), r=12, w=5 if on else 3)
        T(d, x + 10, y + 8, t, bold=True, color=DIMTXT if dim else INK, maxw=146)
        T(d, x + 10, y + 34, sub.format(n=D["n_districts"]), color=DIMTXT if dim else INK2, maxw=146, lh=1.15)
        if verb:
            nxt_dim = on_set is not None and not (on and (i + 1) in on_set)
            ac = DIMLINE if nxt_dim else BRAND
            M.arrow(d, x + 166, y + 46, x + 238, y + 46, ac, w=4, head=11)
            T(d, x + 202, y + 14, verb, color=DIMTXT if nxt_dim else BRAND, bold=True, maxw=80, anchor="c")
    if cap:
        caption(d, cap)
    else:
        d.rectangle((0, DH * S, W * S, H * S), fill="#FFFFFF")
    return im


def gif_usecase(D):
    nd = D["n_depts"]
    caps = [
        "Three actors, five use cases each, one shared back-end.",
        "Behind every use case: data refresh, models, risk band with confidence, actions with reasons, Gemini.",
        "State planner: map and ranked list, what to prepare, CSV export, past years, chat.",
        f"District officer: band, confidence, reasons; a Gemini brief for 1 of {nd} departments; actions with why.",
        "Farmer: crops, advice or a voice call; helplines if in distress, Kisan Call Centre if it cannot help.",
    ]
    keys = [None, "chain", "planner", "officer", "farmer"]
    ims = [usecase_frame(D, k, c) for k, c in zip(keys, caps)]
    big = ims[0]
    big.save(ASSETS / "usecase.png")                   # supersampled, 2560 x 1126
    frames = [M.finish(i, W, H) for i in ims]
    return M.save_gif(frames, [2600, 2400, 2400, 2600, 2800], ASSETS / "usecase.gif", colors=200)


# ------------------------------------------------------------------------------------------------ architecture
GROUPS = {
    "src": "batch", "pipe": "batch", "cstore": "batch", "bq": "batch",
    "clients": "live", "run": "live", "ai": "live", "kb": "live", "build": "build",
}
FRAMES = {
    None: set(),
    "batch": {"src", "pipe", "cstore", "bq", "run"},
    "officer": {"clients", "run", "ai", "cstore"},
    "voice": {"clients", "run", "ai", "cstore"},
    "build": {"build", "run"},
}


def arch_frame(D, active=None, cap=None):
    im, d = M.canvas(W, H)
    on = FRAMES[active]

    def st(group, flow):
        """-> (fill, outline, width, text colour) for a box in `group`."""
        if active is None:
            return "#FFFFFF", GREY, 3, INK
        if group in on:
            col = {"batch": BRAND, "live": MODEL, "build": BRAND}[flow]
            tint = {"batch": BATCH_T, "live": LIVE_T, "build": BATCH_T}[flow]
            return tint, col, 5, INK
        return DIMFILL, DIMLINE, 3, DIMTXT

    def arr(x0, y0, x1, y1, group_ok, color, both=False):
        act = active is None or group_ok
        c = color if act else DIMLINE
        w = 7 if (active is not None and group_ok) else 4
        M.arrow(d, x0, y0, x1, y1, c, w=w, head=11)
        if both:
            M.arrow(d, x1, y1, x0, y0, c, w=w, head=11)

    def lab(x, y, s, color, group_ok, anchor="l", maxw=300):
        act = active is None or group_ok
        T(d, x, y, s, color=color if act else DIMTXT, bold=True, maxw=maxw, anchor=anchor)

    batch_on = active == "batch" or active is None
    live_on = active in ("officer", "voice") or active is None
    # Google Cloud boundary
    M.rrect(d, (0, 72, 1056, 300), GCP_FILL, outline=BRAND, r=16, w=3)
    T(d, 900, 46, "Google Cloud", bold=True, color=BRAND)

    # --- clients
    f, o, w_, tc = st("clients", "live")
    M.rrect(d, (0, 2, 1056, 40), f, outline=o, r=12, w=w_)
    T(d, 10, 8, "Clients: React web app", bold=True, color=tc)
    x = 262
    chips = ["India map", "District page", "Farmer page", "Voice call", "How page", "9 languages"]
    for c in chips:
        cw = d.textlength(c, font=M.font(PX)) / S + 18
        hi_chip = active == "voice" and c == "Voice call" or active == "officer" and c == "District page"
        M.rrect(d, (x, 6, x + cw, 34), "#FFE9A8" if hi_chip else "#FFFFFF", outline=DIMLINE if (active and "clients" not in on) else GREY, r=8, w=2)
        T(d, x + 9, 8, c, color=tc, maxw=300)
        x += cw + 8

    # --- Cloud Run
    f, o, w_, tc = st("run", "batch" if active == "batch" else "live")
    M.rrect(d, (8, 82, 532, 204), f, outline=o, r=14, w=w_)
    for i in {"officer": {0, 2}, "voice": {1, 2}}.get(active, set()):      # lines used in this flow
        d.rectangle((14 * S, int((86 + 22.4 * (i + 1)) * S), 526 * S, int((86 + 22.4 * (i + 2)) * S)), fill="#FFE9A8")
    y = T(d, 18, 86, "Cloud Run (asia-south1): FastAPI app", bold=True, color=tc, maxw=500, lh=1.12)
    for ln in ["REST: districts, kpis, actions, advisory, chat", "WebSocket /api/live · serves the React app",
               "Tools read the data · grounding check", "Rate limits and daily caps"]:
        y = T(d, 18, y, ln, color=tc, maxw=500, lh=1.12)
    # --- Vertex AI
    f, o, w_, tc = st("ai", "live")
    M.rrect(d, (672, 82, 1048, 204), f, outline=o, r=14, w=w_)
    for i in {"officer": {0}, "voice": {1, 2}}.get(active, set()):
        d.rectangle((678 * S, int((86 + 22.4 * (i + 1)) * S), 1042 * S, int((86 + 22.4 * (i + 2)) * S)), fill="#FFE9A8")
    y = T(d, 682, 86, "Vertex AI (Gemini)", bold=True, color=tc, maxw=360, lh=1.12)
    for ln in ["Flash: briefs, advice, chat", "Live: voice agent + data tools", "Cited knowledge base (%d)" % D["n_kb"], "Text-to-speech: listen"]:
        y = T(d, 682, y, ln, color=tc, maxw=360, lh=1.12)
    # --- storage
    f, o, w_, tc = st("cstore", "batch")
    if active in ("officer", "voice"):
        f, o, w_, tc = LIVE_T, MODEL, 5, INK
    M.rrect(d, (8, 236, 520, 294), f, outline=o, r=12, w=w_)
    T(d, 18, 240, "Cloud Storage: JSON artifacts", bold=True, color=tc, maxw=490)
    T(d, 18, 265, "synced to the app at start-up", color=tc, maxw=490)
    f, o, w_, tc = st("bq", "batch")
    M.rrect(d, (540, 236, 1048, 294), f, outline=o, r=12, w=w_)
    T(d, 550, 240, "BigQuery warehouse", bold=True, color=tc, maxw=490)
    T(d, 550, 265, "AI.FORECAST: TimesFM, display only", color=tc, maxw=490)

    def chip_flow(x0, y0, x1, items, group, flow, sep=None):
        f, o, w_, tc = st(group, flow)
        x, y = x0, y0
        pos = []
        for it in items:
            cw = d.textlength(it, font=M.font(PX)) / S + 18
            if x + cw > x1:
                x, y = x0, y + 31
            pos.append((it, x, y, cw))
            x += cw + (28 if sep else 8)
        return pos, (f, o, w_, tc)

    # --- batch pipeline
    steps = ["Ingest, %d districts" % D["n_districts"], "Fill gaps", "Harvest model (LightGBM)", "Risk score + bands",
             "Confidence (%d re-weights)" % D["n_reweights"], "Action reasons", "7-day outlook", "Export JSON"]
    pos, (f, o, w_, tc) = chip_flow(128, 332, 1046, steps, "pipe", "batch", sep=True)
    M.rrect(d, (0, 326, 1056, 394), f, outline=o, r=12, w=w_)
    T(d, 10, 332, "Pipeline", bold=True, color=tc, maxw=110)
    T(d, 10, 356, "(Python)", color=tc, maxw=110)
    for i, (it, x, y, cw) in enumerate(pos):
        M.rrect(d, (x, y, x + cw, y + 29), "#FFFFFF", outline=DIMLINE if tc == DIMTXT else GREY, r=7, w=2)
        T(d, x + 9, y + 3, it, color=tc, maxw=400)
        if i < len(pos) - 1 and pos[i + 1][2] == y:
            T(d, x + cw + 5, y + 3, "→", color=tc, maxw=30)
    # --- sources
    srcs = ["IMD rain, temperature", "NOAA ENSO outlook", "Crop stats: DES/APY, ICRISAT", "NFHS, Poshan, Census",
            "Groundwater, prices, PDS", "NREGA records", "Satellites: Earth Engine", "ECMWF AIFS + IFS via Open-Meteo"]
    pos, (f, o, w_, tc) = chip_flow(128, 424, 1046, srcs, "src", "batch")
    M.rrect(d, (0, 418, 1056, 519), f, outline=o, r=12, w=w_)
    T(d, 10, 424, "Public", bold=True, color=tc, maxw=110)
    T(d, 10, 448, "sources", bold=True, color=tc, maxw=110)
    for it, x, y, cw in pos:
        M.rrect(d, (x, y, x + cw, y + 29), "#FFFFFF", outline=DIMLINE if tc == DIMTXT else GREY, r=7, w=2)
        T(d, x + 9, y + 3, it, color=tc, maxw=400)

    # --- arrows: batch flow (green, upwards)
    bt = batch_on or active == "batch"
    arr(300, 416, 300, 396, bt, BRAND)
    lab(312, 394, "daily · monthly · each season", BRAND, bt, maxw=330)
    arr(110, 324, 110, 302, bt, BRAND)
    lab(122, 301, "export JSON", BRAND, bt, maxw=200)
    arr(780, 324, 780, 302, bt, BRAND)
    lab(792, 301, "load", BRAND, bt, maxw=200)
    arr(260, 234, 260, 206, bt, BRAND)
    lab(272, 209, "read at start-up", BRAND, bt, maxw=250)
    # --- live flow (indigo)
    lt = live_on
    arr(60, 42, 60, 80, lt, MODEL)
    lab(72, 46, "ask, tap, speak", MODEL, lt, maxw=230)
    arr(400, 80, 400, 42, lt, MODEL)
    lab(412, 46, "grounded answer", MODEL, lt, maxw=230)
    arr(536, 130, 668, 130, lt, MODEL, both=True)
    lab(602, 88, "tool calls,", MODEL, lt, anchor="c", maxw=130)
    lab(602, 148, "audio both", MODEL, lt, anchor="c", maxw=130)
    lab(602, 170, "ways", MODEL, lt, anchor="c", maxw=130)

    # --- build and deploy (right column)
    bx0, bx1 = 1076, 1276
    on_b = active == "build"
    dim_b = active is not None and not on_b
    T(d, bx0, 4, "Build and deploy", bold=True, color=DIMTXT if dim_b else BRAND, maxw=200)
    items = [("GitHub", "source code", False), ("Cloud Build", "builds the image", True),
             ("Artifact Registry", "stores the image", True), ("Cloud Run", "new revision", True)]
    y = 34
    for k, (a, b, gcp) in enumerate(items):
        fill = BATCH_T if on_b else (DIMFILL if dim_b else "#FFFFFF")
        out = DIMLINE if dim_b else (BRAND if (gcp or on_b) else GREY)
        M.rrect(d, (bx0, y, bx1, y + 62), fill, outline=out, r=12, w=5 if on_b else 3)
        T(d, bx0 + 8, y + 4, a, bold=True, color=DIMTXT if dim_b else INK, maxw=186)
        T(d, bx0 + 8, y + 31, b, color=DIMTXT if dim_b else INK2, maxw=186, lh=1.1)
        if k < 3:
            M.arrow(d, bx0 + 100, y + 64, bx0 + 100, y + 86, DIMLINE if dim_b else BRAND, w=4, head=10)
        y += 88
    # legend
    ly = 400
    T(d, bx0, ly, "Legend", bold=True, color=INK, maxw=200)
    M.arrow(d, bx0, ly + 40, bx0 + 44, ly + 40, BRAND, w=5, head=11)
    T(d, bx0 + 54, ly + 28, "Batch flow", color=INK, maxw=150)
    M.arrow(d, bx0, ly + 74, bx0 + 44, ly + 74, MODEL, w=5, head=11)
    T(d, bx0 + 54, ly + 62, "Live flow", color=INK, maxw=150)
    M.rrect(d, (bx0, ly + 94, bx0 + 44, ly + 112), GCP_FILL, outline=BRAND, r=5, w=3)
    T(d, bx0 + 54, ly + 91, "Google Cloud", color=INK, maxw=150)
    if cap:
        caption(d, cap)
    else:
        d.rectangle((0, DH * S, W * S, H * S), fill="#FFFFFF")
    return im


def gif_arch(D):
    caps = [
        "Two flows: data refresh (green) and live requests (indigo), all on Google Cloud.",
        "Batch flow: sources, pipeline, JSON artifacts and BigQuery; the app reads them at start-up.",
        "Officer brief: the app reads the district's numbers, Gemini 3.8 Flash writes, a grounding check verifies.",
        "Voice call: audio over WebSocket; Gemini Live calls data tools and the knowledge base, then explains why.",
        "Build and deploy: GitHub to Cloud Build to Artifact Registry to a new Cloud Run revision.",
    ]
    keys = [None, "batch", "officer", "voice", "build"]
    ims = [arch_frame(D, k, c) for k, c in zip(keys, caps)]
    ims[0].save(ASSETS / "architecture.png")
    frames = [M.finish(i, W, H) for i in ims]
    return M.save_gif(frames, [2800, 2600, 2600, 2800, 2200], ASSETS / "architecture.gif", colors=200)


if __name__ == "__main__":
    import deck_data
    Dd = deck_data.load()
    gif_usecase(Dd)
    gif_arch(Dd)


# =================================================================================================
# Simple flow diagrams in the style of the How page (web/src/pages/how/FlowDiagram.tsx): paper background,
# circles for data and people, a dashed ring for the joined district record, indigo boxes for AI,
# thin connectors with moving dots. Canvas 1280 x 460 shown 9.3 in wide: 28 px = 14.6 pt on the slide.
# Writes assets/usecase_flow.{png,gif} and assets/architecture_flow.{png,gif}. The older diagrams above stay.
# =================================================================================================
import math

FW, FH = 1280, 460
PAPER_F, CARD_F, RULE_F, EDGE_F = M.PAPER, "#FFFFFF", M.RULE, "#7D8A76"
FPX = 28                                         # smallest label, px


def _bez(p0, p1, p2, p3, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n
        a, b, c, e = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
        pts.append((a * p0[0] + b * p1[0] + c * p2[0] + e * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + e * p3[1]))
    return pts


def _hpath(x0, y0, x1, y1):
    """Horizontal S-curve, the same shape as edgePath() on the How page."""
    h = (x1 - x0) / 2
    return _bez((x0, y0), (x0 + h, y0), (x1 - h, y1), (x1, y1))


def _edge(d, pts, color=EDGE_F, w=3, head=13):
    d.line([(x * S, y * S) for x, y in pts], fill=color, width=w * S, joint="curve")
    (xa, ya), (xb, yb) = pts[-2], pts[-1]
    a = math.atan2(yb - ya, xb - xa)
    tri = [(xb, yb), (xb - head * math.cos(a - 0.45), yb - head * math.sin(a - 0.45)), (xb - head * math.cos(a + 0.45), yb - head * math.sin(a + 0.45))]
    d.polygon([(x * S, y * S) for x, y in tri], fill=color)


def _dot(d, pts, t, r=7):
    x, y = pts[min(len(pts) - 1, int(t * (len(pts) - 1)))]
    d.ellipse(((x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S), fill=MODEL)


def _circle(d, cx, cy, r, fill=CARD_F, outline=INK, w=3, dashed=False):
    box = ((cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S)
    if not dashed:
        d.ellipse(box, fill=fill, outline=outline, width=w * S)
        return
    d.ellipse(box, fill=fill)
    for k in range(0, 360, 20):
        d.arc(box, k, k + 12, fill=outline, width=w * S)


def _ring(d, cx, cy, r):
    d.ellipse(((cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S), outline=M.WATCH, width=5 * S)


def _person(d, cx, cy, color, k=1.0):
    r = 13 * k
    d.ellipse(((cx - r) * S, (cy - 26 * k) * S, (cx + r) * S, (cy - 26 * k + 2 * r) * S), fill=color)
    d.pieslice(((cx - 26 * k) * S, (cy + 4 * k) * S, (cx + 26 * k) * S, (cy + 56 * k) * S), 180, 360, fill=color)


def _phone(d, cx, cy, color):
    d.rounded_rectangle(((cx - 19) * S, (cy - 32) * S, (cx + 19) * S, (cy + 32) * S), radius=7 * S, outline=color, width=4 * S)
    d.ellipse(((cx - 4) * S, (cy + 19) * S, (cx + 4) * S, (cy + 27) * S), fill=color)


def _db(d, cx, cy, color, k=1.0):
    w, h, e = 26 * k, 18 * k, 9 * k
    for i in (-1, 0, 1):
        y = cy + i * h
        d.arc(((cx - w) * S, (y - e) * S, (cx + w) * S, (y + e) * S), 0, 180, fill=color, width=4 * S)
    d.ellipse(((cx - w) * S, (cy - h - e) * S, (cx + w) * S, (cy - h + e) * S), outline=color, width=4 * S)
    d.line(((cx - w) * S, (cy - h) * S, (cx - w) * S, (cy + h) * S), fill=color, width=4 * S)
    d.line(((cx + w) * S, (cy - h) * S, (cx + w) * S, (cy + h) * S), fill=color, width=4 * S)


def _aibox(d, cx, cy, w, h, title, sub=None, ring=False):
    if ring:
        M.rrect(d, (cx - w / 2 - 8, cy - h / 2 - 8, cx + w / 2 + 8, cy + h / 2 + 8), None, outline=M.WATCH, r=20, w=5)
    M.rrect(d, (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), MODEL, r=14)
    if sub:
        T(d, cx, cy - 35, title, px=FPX, color="#FFFFFF", bold=True, maxw=w - 10, anchor="c")
        T(d, cx, cy + 1, sub, px=FPX, color="#DDE2F5", maxw=w - 10, anchor="c")
    else:
        T(d, cx, cy - FPX * 0.6, title, px=FPX, color="#FFFFFF", bold=True, maxw=w - 10, anchor="c")


# ------------------------------------------------------------------------------------------------ use-case flow
def kalaburagi_lookups():
    """Step-4 lookups that actually return data for Kalaburagi (the district of the recorded test call)."""
    import json
    ds = json.loads((M.HERE.parents[1] / "artifacts" / "districts.json").read_text(encoding="utf-8"))
    d = next(x for x in ds if x.get("district") == "Kalaburagi")
    lv = (d.get("climate") or {}).get("live") or {}
    num = lambda v: isinstance(v, (int, float))
    gw = d.get("groundwater") or {}
    out = []
    if any(num(r.get("score")) for r in (d.get("risk") or {}).values()):
        out.append("Season outlook")
    if num(lv.get("chirps_30d_anom_pct")) or num(lv.get("fc_7d_rain_mm")):
        out.append("Rain")
    if num(gw.get("decline_m_per_yr")) or num(gw.get("premonsoon_depth_m")):
        out.append("Groundwater")
    if num((d.get("yield_sensitivity") or {}).get("foodgrain_elnino_pct")) or d.get("hindcast"):
        out.append("Past years")
    return out


UC_X = [128, 384, 640, 896, 1152]
UC_Y, UC_R = 168, 60


def usecase_flow_frame(lookups, step=None, t=None):
    im, d = M.canvas(FW, FH, PAPER_F)
    heads = ["Farmer", "App", "Advisor asks", "District record", "Farmer"]
    hx = [UC_X[0], UC_X[1], UC_X[2] - 22, UC_X[3] + 22, UC_X[4]]      # nudge the two long headers apart
    body = [["“Enough rain", "for my wheat", "and gram?”"], ["District,", "language,", "tap Call"],
            ["Which crops?", "Sown yet?", "How watered?"], lookups, ["What to do,", "and why"]]
    half = [UC_R, UC_R, 108, UC_R, UC_R]
    paths = [_hpath(UC_X[i] + half[i] + 6, UC_Y, UC_X[i + 1] - half[i + 1] - 8, UC_Y) for i in range(4)]
    for i, p in enumerate(paths):
        _edge(d, p, MODEL if step == i + 1 else EDGE_F)
    for i, cx in enumerate(UC_X):
        on = step == i
        T(d, hx[i], 28, heads[i].upper(), px=FPX, color=MODEL if on else MUTED, bold=True, maxw=300, anchor="c")
        if i == 2:
            _aibox(d, cx, UC_Y, 216, 92, "Voice advisor", "Gemini", ring=on)
        elif i == 3:
            if on:
                _ring(d, cx, UC_Y, UC_R + 10)
            _circle(d, cx, UC_Y, UC_R, outline=MODEL, w=4, dashed=True)
            _db(d, cx, UC_Y, MODEL)
        else:
            last = i == 4
            if on:
                _ring(d, cx, UC_Y, UC_R + 10)
            _circle(d, cx, UC_Y, UC_R, fill=INK if last else CARD_F)
            if i == 1:
                _phone(d, cx, UC_Y, INK)
            else:
                _person(d, cx, UC_Y - 6, "#FFFFFF" if last else INK)
        y = 252
        for ln in body[i]:
            T(d, cx, y, ln, px=FPX, color=INK, maxw=300, anchor="c")
            y += 35
    T(d, UC_X[4], 252 + 35 * 2 + 8, "Decides before", px=FPX, color=MODEL, bold=True, maxw=300, anchor="c")
    T(d, UC_X[4], 252 + 35 * 3 + 8, "sowing", px=FPX, color=MODEL, bold=True, maxw=300, anchor="c")
    if step and t is not None:
        _dot(d, paths[step - 1], t)
    return im


def gif_usecase_flow(D=None):
    lookups = kalaburagi_lookups()
    full = usecase_flow_frame(lookups)
    full.save(ASSETS / "usecase_flow.png")
    ims, dur = [full], [2600]
    ims.append(usecase_flow_frame(lookups, 0)); dur.append(1100)
    for s in range(1, 5):
        for t, ms in ((0.3, 260), (0.75, 260)):
            ims.append(usecase_flow_frame(lookups, s, t)); dur.append(ms)
        ims.append(usecase_flow_frame(lookups, s)); dur.append(1300 if s < 4 else 2200)
    return M.save_gif([M.finish(i, FW, FH) for i in ims], dur, ASSETS / "usecase_flow.gif", colors=96)


# ------------------------------------------------------------------------------------------------ architecture flow
def arch_flow_frame(groups, t=None):
    im, d = M.canvas(FW, FH, PAPER_F)
    ys = [130, 222, 314]
    sx, hub, mx, gx, fx = 292, (462, 222), 735, 1000, 1200
    T(d, 170, 28, "PUBLIC DATA", px=FPX, color=MUTED, bold=True, anchor="c")
    T(d, hub[0], 28, "JOINED", px=FPX, color=MUTED, bold=True, anchor="c")
    T(d, (mx + gx) / 2 + 30, 28, "READ BY AI", px=FPX, color=MUTED, bold=True, anchor="c")
    T(d, fx, 28, "PEOPLE", px=FPX, color=MUTED, bold=True, anchor="c")
    my = [150, 294]
    paths = [_hpath(sx + 30, y, hub[0] - 70, hub[1]) for y in ys]
    paths += [_hpath(hub[0] + 68, hub[1], mx - 142, y) for y in my]
    paths += [_hpath(mx + 138, y, gx - 83, hub[1] + (-18 if y < hub[1] else 18)) for y in my]
    paths.append(_hpath(gx + 77, hub[1] - 14, fx - 60, hub[1] - 14))
    back = _bez((fx, hub[1] + 58), (fx, hub[1] + 150), (gx, hub[1] + 150), (gx, hub[1] + 60))
    for p in paths:
        _edge(d, p)
    _edge(d, back, MODEL)
    T(d, (gx + fx) / 2, hub[1] + 134, "asks", px=FPX, color=MODEL, bold=True, anchor="c")
    f = M.font(FPX)
    for g, y in zip(groups, ys):
        w = d.textlength(g, font=f) / S
        d.text(((sx - 40 - w) * S, (y - FPX * 0.6) * S), g, font=f, fill=INK)
        _circle(d, sx, y, 24, w=3)
    _circle(d, hub[0], hub[1], 62, outline=MODEL, w=4, dashed=True)
    _db(d, hub[0], hub[1], MODEL)
    T(d, hub[0], hub[1] + 74, "One district", px=FPX, color=INK, bold=True, anchor="c")
    T(d, hub[0], hub[1] + 74 + 33, "record", px=FPX, color=INK, bold=True, anchor="c")
    T(d, hub[0], hub[1] + 74 + 72, "BigQuery + Storage", px=FPX, color=MUTED, anchor="c")
    _aibox(d, mx, my[0], 272, 76, "Harvest model")
    _aibox(d, mx, my[1], 272, 76, "ECMWF AI weather")
    _aibox(d, gx, hub[1], 150, 104, "Gemini", "Vertex AI")
    _circle(d, fx, hub[1], 52, fill=INK)
    _person(d, fx, hub[1] - 6, "#FFFFFF", k=0.9)
    T(d, fx, hub[1] - 96, "Farmer", px=FPX, color=INK, bold=True, anchor="c")
    T(d, 900, 412, "Runs on Cloud Run  ·  also serves officers and planners", px=FPX, color=MUTED, anchor="c", maxw=900)
    if t is not None:
        for p in paths:
            _dot(d, p, t)
        _dot(d, back, t)
    return im


def gif_arch_flow(D=None):
    import deck_data
    groups = deck_data.lineage()["groups"]
    full = arch_flow_frame(groups)
    full.save(ASSETS / "architecture_flow.png")
    ims, dur = [full], [2400]
    for k in range(8):
        ims.append(arch_flow_frame(groups, (k + 0.5) / 8)); dur.append(240)
    return M.save_gif([M.finish(i, FW, FH) for i in ims], dur, ASSETS / "architecture_flow.gif", colors=96)


# =================================================================================================
# Version 2 of the simple flows: the El Niño trigger and the planner are in the picture.
# Writes assets/usecase_flow2.{png,gif} and assets/architecture_flow2.{png,gif}; the version-1 files stay.
# =================================================================================================
def _L(d, pts, color, w=4):
    d.line([(x * S, y * S) for x, y in pts], fill=color, width=w * S, joint="curve")


def _wave(d, cx, cy, color):
    for dy in (-11, 9):
        _L(d, [(cx - 27 + i, cy + dy + 8 * math.sin(i / 54 * 4 * math.pi)) for i in range(0, 55, 2)], color)


def _map(d, cx, cy, color):
    xs = [cx - 27, cx - 9, cx + 9, cx + 27]
    top = [cy - 16, cy - 24, cy - 16, cy - 24]
    bot = [cy + 24, cy + 16, cy + 24, cy + 16]
    _L(d, list(zip(xs, top)) + list(zip(reversed(xs), reversed(bot))) + [(xs[0], top[0])], color)
    for i in (1, 2):
        _L(d, [(xs[i], top[i]), (xs[i], bot[i])], color, w=3)


def _sacks(d, cx, cy, color):
    for bx, by in ((cx - 15, cy + 10), (cx + 15, cy + 10), (cx, cy - 14)):
        d.rounded_rectangle(((bx - 13) * S, (by - 11) * S, (bx + 13) * S, (by + 11) * S), radius=5 * S, outline=color, width=4 * S)


def _list(d, cx, cy, color):
    for dy in (-16, 0, 16):
        d.ellipse(((cx - 26) * S, (cy + dy - 4) * S, (cx - 18) * S, (cy + dy + 4) * S), fill=color)
        _L(d, [(cx - 10, cy + dy), (cx + 26, cy + dy)], color)


def _check(d, cx, cy, color):
    _L(d, [(cx - 22, cy + 2), (cx - 7, cy + 17), (cx + 24, cy - 16)], color, w=7)


def _doc(d, cx, cy, color, k=1.0):
    d.rounded_rectangle(((cx - 17 * k) * S, (cy - 22 * k) * S, (cx + 17 * k) * S, (cy + 22 * k) * S), radius=4 * S, outline=color, width=4 * S)
    for dy in (-9, 1, 11):
        _L(d, [(cx - 9 * k, cy + dy * k), (cx + 9 * k, cy + dy * k)], color, w=3)


U2_X = [248, 474, 700, 926, 1140]
U2_R = 42
U2_ROW = {"planner": 64, "farmer": 292}


def _short_lookups(lookups):
    """Step-4 lookups (only those that return data) as two or three short lines."""
    short = {"Season outlook": "outlook", "Rain": "rain", "Groundwater": "groundwater", "Past years": "past years"}
    items = [short.get(x, x.lower()) for x in lookups]
    lines, cur = [], ""
    for it in items:
        nxt = (cur + ", " + it) if cur else it
        if len(nxt) > 15 and cur:
            lines.append(cur + ","); cur = it
        else:
            cur = nxt
    lines.append(cur)
    lines[0] = lines[0][:1].upper() + lines[0][1:]
    return lines


def usecase_flow2_frame(lookups, row=None, step=None, t=None):
    im, d = M.canvas(FW, FH, PAPER_F)
    rows = {
        "planner": [["El Niño", "alert"], ["Where to", "act first"], ["Grain, pulses,", "seed: how much"], ["District list,", "7 departments"], ["Stocks moved", "before sowing"]],
        "farmer": [["“Enough rain for", "wheat and gram?”"], ["District,", "language, Call"], ["Gemini asks", "about the farm"], _short_lookups(lookups), ["What to do, why", "Decides before", "sowing"]],
    }
    icons = {"planner": [_wave, _map, _sacks, _list, _check], "farmer": [_person, _phone, None, _db, _person]}
    # the shared record line between the two rows
    ym = 208
    lab = "Same district record"
    f = M.font(FPX, True)
    lw = d.textlength(lab, font=f) / S
    cxm = (U2_X[0] + U2_X[-1]) / 2
    gap = lw / 2 + 18
    x = cxm - gap - 12
    while x > U2_X[0] - U2_R:                              # dashes outwards from the label, the same on both sides
        d.line((x * S, ym * S, (x + 12) * S, ym * S), fill=MODEL, width=3 * S)
        xr = 2 * cxm - x - 12
        d.line((xr * S, ym * S, (xr + 12) * S, ym * S), fill=MODEL, width=3 * S)
        x -= 22
    T(d, cxm, ym - FPX * 0.62, lab, px=FPX, color=MODEL, bold=True, maxw=600, anchor="c")
    paths_on = None
    for name, cy in U2_ROW.items():
        T(d, 20, cy - FPX * 0.62, name.upper(), px=FPX, color=MODEL if row == name else MUTED, bold=True, maxw=200)
        half = [U2_R] * 5
        if name == "farmer":
            half[2] = 104
        paths = [_hpath(U2_X[i] + half[i] + 6, cy, U2_X[i + 1] - half[i + 1] - 8, cy) for i in range(4)]
        if row == name:
            paths_on = paths
        for i, p in enumerate(paths):
            _edge(d, p, MODEL if (row == name and step == i + 1) else EDGE_F)
        for i, cx in enumerate(U2_X):
            on = row == name and step == i
            last = i == 4
            if name == "farmer" and i == 2:
                _aibox(d, cx, cy, 208, 66, "Voice advisor", ring=on)
            else:
                if on:
                    _ring(d, cx, cy, U2_R + 9)
                if name == "farmer" and i == 3:
                    _circle(d, cx, cy, U2_R, outline=MODEL, w=4, dashed=True)
                    _db(d, cx, cy, MODEL, k=0.72)
                else:
                    _circle(d, cx, cy, U2_R, fill=INK if last else CARD_F)
                    col = "#FFFFFF" if last else INK
                    ic = icons[name][i]
                    if ic is _person:
                        _person(d, cx, cy - 4, col, k=0.72)
                    elif ic is _phone:
                        d.rounded_rectangle(((cx - 14) * S, (cy - 24) * S, (cx + 14) * S, (cy + 24) * S), radius=6 * S, outline=col, width=4 * S)
                        d.ellipse(((cx - 3) * S, (cy + 13) * S, (cx + 3) * S, (cy + 19) * S), fill=col)
                    else:
                        ic(d, cx, cy, col)
            y = cy + U2_R + 10
            for k, ln in enumerate(rows[name][i]):
                strong = last and (name == "planner" or k >= 1)
                T(d, cx, y, ln, px=FPX, color=MODEL if strong else INK, bold=strong, maxw=300, anchor="c")
                y += 34
    if row and step and t is not None and paths_on:
        _dot(d, paths_on[step - 1], t)
    return im


def gif_usecase_flow2(D=None):
    lookups = kalaburagi_lookups()
    full = usecase_flow2_frame(lookups)
    full.save(ASSETS / "usecase_flow2.png")
    ims, dur = [full], [2800]
    for name in ("planner", "farmer"):
        ims.append(usecase_flow2_frame(lookups, name, 0)); dur.append(1000)
        for s in range(1, 5):
            ims.append(usecase_flow2_frame(lookups, name, s, 0.5)); dur.append(300)
            ims.append(usecase_flow2_frame(lookups, name, s)); dur.append(1200 if s < 4 else 2000)
    return M.save_gif([M.finish(i, FW, FH) for i in ims], dur, ASSETS / "usecase_flow2.gif", colors=96)


def arch_flow2_frame(groups, t=None):
    im, d = M.canvas(FW, FH, PAPER_F)
    ys = [130, 222, 314]
    sx, hub, mx, gx, fx = 292, (462, 222), 735, 990, 1196
    py = [104, 214, 324]                                   # planner, officer, farmer
    T(d, 170, 28, "PUBLIC DATA", px=FPX, color=MUTED, bold=True, anchor="c")
    T(d, hub[0], 28, "JOINED", px=FPX, color=MUTED, bold=True, anchor="c")
    T(d, (mx + gx) / 2 + 10, 28, "READ BY AI", px=FPX, color=MUTED, bold=True, anchor="c")
    T(d, fx, 22, "PEOPLE", px=FPX, color=MUTED, bold=True, anchor="c")
    my = [150, 294]
    paths = [_hpath(sx + 30, y, hub[0] - 70, hub[1]) for y in ys]
    paths += [_hpath(hub[0] + 68, hub[1], mx - 142, y) for y in my]
    paths += [_hpath(mx + 138, y + (10 if y < hub[1] else 0), gx - 83, hub[1] + (-18 if y < hub[1] else 18)) for y in my]
    paths.append(_hpath(mx + 138, my[0] - 14, fx - 42, py[0]))                 # harvest model -> planner's map
    paths.append(_hpath(gx + 77, hub[1] - 8, fx - 42, py[1]))                  # Gemini -> officer's brief
    paths.append(_hpath(gx + 77, hub[1] + 22, fx - 42, py[2] - 6))             # Gemini -> farmer
    back = _bez((fx - 30, py[2] + 26), (fx - 90, py[2] + 74), (gx, py[2] + 70), (gx, hub[1] + 60))
    for p in paths:
        _edge(d, p)
    _edge(d, back, MODEL)
    T(d, gx - 62, py[2] + 8, "asks", px=FPX, color=MODEL, bold=True, anchor="c")
    f = M.font(FPX)
    for k, (g, y) in enumerate(zip(groups, ys)):
        w = d.textlength(g, font=f) / S
        yy = y - FPX * 0.6 - (17 if k == 0 else 0)
        d.text(((sx - 40 - w) * S, yy * S), g, font=f, fill=INK)
        if k == 0:
            sub = "incl. El Niño outlook"
            w2 = d.textlength(sub, font=f) / S
            d.text(((sx - 40 - w2) * S, (yy + 33) * S), sub, font=f, fill=MUTED)
        _circle(d, sx, y, 24, w=3)
    _circle(d, hub[0], hub[1], 62, outline=MODEL, w=4, dashed=True)
    _db(d, hub[0], hub[1], MODEL)
    T(d, hub[0], hub[1] + 74, "One district", px=FPX, color=INK, bold=True, anchor="c")
    T(d, hub[0], hub[1] + 74 + 33, "record", px=FPX, color=INK, bold=True, anchor="c")
    T(d, hub[0], hub[1] + 74 + 70, "BigQuery + Storage", px=FPX, color=MUTED, anchor="c")
    _aibox(d, mx, my[0], 272, 76, "Harvest model")
    _aibox(d, mx, my[1], 272, 76, "ECMWF AI weather")
    _aibox(d, gx, hub[1], 150, 104, "Gemini", "Vertex AI")
    people = [("Planner", _map), ("Officer", _doc), ("Farmer", _person)]
    for (name, ic), y in zip(people, py):
        farmer = name == "Farmer"
        _circle(d, fx, y, 36, fill=INK if farmer else CARD_F)
        if farmer:
            _person(d, fx, y - 4, "#FFFFFF", k=0.62)
        elif ic is _map:
            _map(d, fx, y, INK) if False else None
            xs = [fx - 19, fx - 6, fx + 6, fx + 19]
            top = [y - 11, y - 17, y - 11, y - 17]; bot = [y + 17, y + 11, y + 17, y + 11]
            _L(d, list(zip(xs, top)) + list(zip(reversed(xs), reversed(bot))) + [(xs[0], top[0])], INK, w=3)
            for i in (1, 2):
                _L(d, [(xs[i], top[i]), (xs[i], bot[i])], INK, w=3)
        else:
            _doc(d, fx, y, INK, k=0.75)
        T(d, fx, y + 38, name, px=FPX, color=INK, bold=True, anchor="c")
    T(d, 40, 420, "Cloud Run  ·  re-scored each season and when the El Niño outlook changes", px=FPX, color=MUTED, maxw=1100)
    if t is not None:
        for p in paths:
            _dot(d, p, t)
        _dot(d, back, t)
    return im


def gif_arch_flow2(D=None):
    import deck_data
    groups = deck_data.lineage()["groups"]
    full = arch_flow2_frame(groups)
    full.save(ASSETS / "architecture_flow2.png")
    ims, dur = [full], [2400]
    for k in range(8):
        ims.append(arch_flow2_frame(groups, (k + 0.5) / 8)); dur.append(240)
    return M.save_gif([M.finish(i, FW, FH) for i in ims], dur, ASSETS / "architecture_flow2.gif", colors=96)


if __name__ == "__main__":
    gif_usecase_flow()
    gif_arch_flow()
    gif_usecase_flow2()
    gif_arch_flow2()
