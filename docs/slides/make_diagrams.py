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
