"""Builds docs/slides/AnnaDrishti_AI_Builder_Cup.pptx from the organisers' template.

  python docs/slides/make_deck_assets.py     # screenshots + GIFs (needs the app on :8091 for screenshots)
  python docs/slides/make_deck.py            # the deck + deck_notes.md

The template is never modified: a copy is edited with python-pptx. Template slides, their order, header and
footer art and title wording are kept. Slide 2 (the organisers' note) is removed from the slide list.
All numbers come from deck_data.py (project files).
"""
import copy
import sys
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import deck_data  # noqa: E402

TEMPLATE = ROOT / "Submission Template _ AI Builder Cup.pptx"
OUT = HERE / "AnnaDrishti_AI_Builder_Cup.pptx"
A = HERE / "assets"
SH = A / "shots"
BENCH_PNG = HERE / "benchmark_slide_deck.png"      # larger-type version made by make_slide.py
NOTES_MD = HERE / "deck_notes.md"

LIVE_URL = "https://annadrishti-801618653701.asia-south1.run.app"
REPO_URL = "https://github.com/mesaketk/annadrishti"
MEMBERS = "Arulsrinivaasan, Nymisha Herrera Nimmagadda, Saket Kumar"
TEAM_LEADER = "Arulsrinivaasan"
EV = deck_data.EXTERNAL_EVIDENCE
EVP = deck_data.EXTERNAL_EVIDENCE_PLANNER

INK, INK2, MUTED = RGBColor(0x13, 0x24, 0x1A), RGBColor(0x2D, 0x3D, 0x32), RGBColor(0x55, 0x63, 0x5A)
BRAND, BAND, PAPER, RULE = RGBColor(0x1F, 0x5C, 0x38), RGBColor(0xE7, 0xEC, 0xE2), RGBColor(0xF4, 0xF6, 0xF1), RGBColor(0xD3, 0xDB, 0xCB)
ACT, WATCH = RGBColor(0xB0, 0x36, 0x1C), RGBColor(0xE3, 0xA2, 0x1A)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Arial"

D = deck_data.load()


def usp_line():
    """The data-and-AI integration line; every count is read from the project files."""
    return (f"{D['n_datasets']} public datasets  ·  {D['n_sectors']} sectors  ·  {D['n_districts']} districts  ·  "
            "one record per district, read by AI")
NOTES = {}      # slide key -> speaker notes


# ------------------------------------------------------------------------------------------------ helpers
def emu(v):
    return Inches(v)


def tb(slide, x, y, w, h, paras, size=14, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space_after=0, name=None):
    """Text box. paras: str | list of str | list of (text, {size,bold,color}) | list of list of runs."""
    box = slide.shapes.add_textbox(emu(x), emu(y), emu(w), emu(h))
    if name:
        box.name = name
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    if isinstance(paras, str):
        paras = [paras]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        runs = para if isinstance(para, list) else [para]
        for r in runs:
            text, o = (r, {}) if isinstance(r, str) else r
            run = p.add_run()
            run.text = text
            f = run.font
            f.name = FONT
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.color.rgb = o.get("color", color)
    return box


def card(slide, x, y, w, h, fill=BAND, line=None, name=None):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, emu(x), emu(y), emu(w), emu(h))
    s.adjustments[0] = 0.05
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(1.5)
    s.shadow.inherit = False
    if name:
        s.name = name
    return s


def pic(slide, path, x, y, w=None, h=None, alt="", border=True):
    p = slide.shapes.add_picture(str(path), emu(x), emu(y), emu(w) if w else None, emu(h) if h else None)
    p._element.nvPicPr.cNvPr.set("descr", alt)
    if border:
        p.line.color.rgb = RULE
        p.line.width = Pt(1)
    return p


def set_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def content_slides(prs):
    """Template slides by their original number (1-based), captured before any structural change."""
    return {i + 1: s for i, s in enumerate(prs.slides)}


def drop_slide(prs, slide):
    lst = prs.slides._sldIdLst
    for sldId in list(lst):
        if prs.part.related_part(sldId.rId) is slide.part:
            prs.part.drop_rel(sldId.rId)
            lst.remove(sldId)
            return
    raise RuntimeError("slide not found")


def clone_into_new_slide(prs, src):
    """New slide with the same header/footer art as `src` (template slides carry their art as pictures)."""
    dst = prs.slides.add_slide(src.slide_layout)
    for ph in list(dst.placeholders):
        ph._element.getparent().remove(ph._element)
    for el in src.shapes._spTree.iterchildren():
        if el.tag not in (qn("p:sp"), qn("p:pic")):
            continue
        new = copy.deepcopy(el)
        for node in new.iter():
            for att in (qn("r:embed"), qn("r:link")):
                rid = node.get(att)
                if rid:
                    node.set(att, dst.part.relate_to(src.part.related_part(rid), RT.IMAGE))
        dst.shapes._spTree.append(new)
    return dst


def clone_title(src_slide, dst_slide, text):
    """Copy the template's title text box (same position and fonts) and set new wording."""
    box = [s for s in src_slide.shapes if s.has_text_frame and s.text_frame.text.strip() and s.top < Inches(1)][0]
    new = copy.deepcopy(box._element)
    dst_slide.shapes._spTree.append(new)
    shp = dst_slide.shapes[-1]
    runs = shp.text_frame.paragraphs[0].runs
    runs[0].text = text
    for r in runs[1:]:
        r._r.getparent().remove(r._r)
    return shp


def move_slide(prs, slide, index):
    lst = prs.slides._sldIdLst
    for sldId in list(lst):
        if prs.part.related_part(sldId.rId) is slide.part:
            lst.remove(sldId)
            lst.insert(index, sldId)
            return


def big_stat(slide, x, y, w, h, number, caption, color=BRAND, fill=BAND, num=34):
    card(slide, x, y, w, h, fill=fill)
    nh = 0.55 if num < 34 else 0.7
    tb(slide, x + 0.18, y + 0.08, w - 0.36, nh, number, size=num, bold=True, color=color, anchor=MSO_ANCHOR.MIDDLE)
    tb(slide, x + 0.18, y + 0.1 + nh, w - 0.36, h - 0.14 - nh, caption, size=14, color=INK2)


def crore(v):
    return f"{v:.1f} crore"


_NUM_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen",
              "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"]


def _words(n):
    return _NUM_WORDS[n] if 0 <= n < len(_NUM_WORDS) else str(n)


def _thousands(n):
    return _words(round(n / 1000))


# ------------------------------------------------------------------------------------------------ slides
def slide1(s):
    box = [sh for sh in s.shapes if sh.has_text_frame and "Team name" in sh.text_frame.text][0]
    paras = box.text_frame.paragraphs

    def fill(p, text):
        label = p.runs[0]
        r = copy.deepcopy(label._r)
        r.find(qn("a:t")).text = text
        label._r.addnext(r)

    fill(paras[2], "Sangam (theme: Sustainability & Social Impact)")
    fill(paras[3], f"{TEAM_LEADER}. Members: {MEMBERS}")
    fill(paras[4], "A strong El Niño is building. Farmers and planners must act early, but the facts they need sit in separate datasets.")
    blank = paras[1]._p.find(qn("a:endParaRPr"))     # shrink the template's empty spacer line so the text fits
    if blank is not None:
        blank.set("sz", "600")
    NOTES["s1"] = (f"Team Sangam, led by {TEAM_LEADER}. Members: {MEMBERS}. "
                   f"The problem: a strong El Niño is building ({D['enso_advisory']}, {D['enso_source']}). Two people must act before the season. "
                   "The state planner has to move grain, seed and work to the right districts before the shortfall; the small farmer has to decide what to sow, and when, and fewer than half get any expert advice. "
                   "The facts both need sit in separate public datasets. "
                   f"AnnaDrishti joins those datasets for each of the {D['n_districts']} districts and answers before every sowing season, again whenever the outlook changes.")


def slide_problem(s):
    """The farmer's problem: situation, outside evidence (deck_data.EXTERNAL_EVIDENCE), and what the prototype gives."""
    rows = [
        ("Small, rain-fed farm", f"{EV['small_holdings']['figure']}; {EV['rainfed']['figure']}", "A season outlook for their district, before sowing"),
        ("No expert to ask", EV["advice_access"]["figure"], "An advisor that asks about their crops, then answers"),
        ("Timing decides the season", EV["forecast_timing"]["figure"], "Recent rain, the week ahead and groundwater, in one answer"),
        ("Advice must be heard, not read", EV["voice_uptake"]["figure"], f"A voice call in {D['n_langs']} languages"),
    ]
    xs, ws = (0.35, 2.95, 6.35), (2.45, 3.25, 3.3)
    for x, w, h in zip(xs, ws, ("The farmer's situation", "Evidence", "What AnnaDrishti gives")):
        tb(s, x + 0.12, 1.4, w - 0.2, 0.3, h.upper(), size=12, bold=True, color=MUTED)
    for i, (a, b, c) in enumerate(rows):
        y = 1.75 + i * 0.83
        card(s, xs[0], y, ws[0] + ws[1] + 0.05, 0.73, fill=WHITE, line=RULE)
        card(s, xs[2], y, ws[2], 0.73, fill=BAND)
        tb(s, xs[0] + 0.15, y, ws[0] - 0.25, 0.73, a, size=15, bold=True, color=INK, anchor=MSO_ANCHOR.MIDDLE)
        tb(s, xs[1] + 0.05, y, ws[1] - 0.2, 0.73, b, size=14, color=INK2, anchor=MSO_ANCHOR.MIDDLE)
        tb(s, xs[2] + 0.15, y, ws[2] - 0.3, 0.73, c, size=14, bold=True, color=BRAND, anchor=MSO_ANCHOR.MIDDLE)
    tb(s, 0.35, 5.1, 9.3, 0.3, "Sources: Agriculture Census 2015-16; NSS 77th round; ICAR-CRIDA; Burlig et al. 2024; Cole & Fernando. Links in the notes.", size=12, color=MUTED)
    src = " ".join(f"{e['figure']}: {e['detail']} ({e['source']}, {e['url']})." for e in EV.values())
    NOTES["sP"] = ("Start with the farmer. Before sowing they must choose crop, variety and date without knowing the season. "
                   "Most farms are small and rain-fed, fewer than half of farm households get any expert advice, timing matters, and advice works better heard than read. "
                   "Each row pairs one of those facts with what the prototype gives the farmer today. "
                   "The evidence figures on this slide are from outside sources, not from our data. " + src +
                   " Honest limits: the voice study was a phone line, ours is a web app; we have not yet tested with real farmers.")


def _below(v):
    """'26% below trend' / 'about on trend' from a mean % deviation."""
    if abs(v) < 3:
        return "about on trend"
    return f"{abs(round(v))}% {'below' if v < 0 else 'above'} trend"


def slide_why(s):
    """Why now: the El Niño signal, how much the answer moves with it, and how far rainfall has already shifted. All from kpis.json."""
    x0, w, g, y, h = 0.35, 3.0, 0.15, 1.42, 2.28
    # 1. the signal
    card(s, x0, y, w, h, fill=BAND)
    tb(s, x0 + 0.18, y + 0.12, w - 0.36, 0.3, "NIÑO 3.4 SEA TEMPERATURE", size=12, bold=True, color=MUTED)
    tb(s, x0 + 0.18, y + 0.42, w - 0.36, 0.7, f"{D['enso_nino34']:+.1f} °C", size=36, bold=True, color=ACT, anchor=MSO_ANCHOR.MIDDLE)
    tb(s, x0 + 0.18, y + 1.16, w - 0.36, 1.1,
       [[(D["enso_advisory"] + ": ", {"bold": True}), (f"{D['enso_gist']}.", {})]],
       size=14, color=INK2)
    # 2. same districts, different year
    x = x0 + w + g
    card(s, x, y, w, h, fill=BAND)
    tb(s, x + 0.18, y + 0.12, w - 0.36, 0.3, "DISTRICTS IN ACT NOW", size=12, bold=True, color=MUTED)
    top = max(n for _, n in D["act_by_phase"])
    cols = (BRAND, RGBColor(0x8A, 0x5E, 0x00), ACT)
    for i, (lab, n) in enumerate(D["act_by_phase"]):
        yy = y + 0.5 + i * 0.47
        tb(s, x + 0.18, yy, 0.62, 0.42, f"{n}", size=20, bold=True, color=cols[i], anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.RIGHT)
        bw = max(0.06, 0.62 * n / top)
        bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, emu(x + 0.9), emu(yy + 0.08), emu(bw), emu(0.26))
        bar.fill.solid(); bar.fill.fore_color.rgb = cols[i]; bar.line.fill.background(); bar.shadow.inherit = False
        bar.name = f"Bar: {lab} {n}"
        tb(s, x + 0.98 + bw, yy, 1.9 - bw, 0.42, lab, size=14, color=INK, anchor=MSO_ANCHOR.MIDDLE)
    tb(s, x + 0.18, y + 1.98, w - 0.36, 0.3, f"Same districts, {D['season_label']}", size=12, color=INK2)
    # 3. the climate has shifted
    x = x0 + 2 * (w + g)
    card(s, x, y, w, h, fill=BAND)
    tb(s, x + 0.18, y + 0.12, w - 0.36, 0.3, "THE BASELINE HAS MOVED", size=12, bold=True, color=MUTED)
    tb(s, x + 0.18, y + 0.42, w - 0.36, 0.7, f"{D['shift_n']} of {D['shift_of']}", size=32, bold=True, color=BRAND, anchor=MSO_ANCHOR.MIDDLE)
    tb(s, x + 0.18, y + 1.16, w - 0.36, 1.1,
       f"districts: monsoon rain since 2013 differs by more than 15% from {D['shift_from']}-12.", size=14, color=INK2)
    # the 2015 fact, then the takeaway
    card(s, 0.35, 3.82, 9.3, 0.62, fill=WHITE, line=RULE)
    tb(s, 0.55, 3.82, 8.9, 0.62,
       [[("2015 El Niño: ", {"bold": True}),
         (f"the third of districts our score ranks highest harvested {_below(D['h2015_top'])}; the lowest third, {_below(D['h2015_bottom'])}.", {})]],
       size=14, color=INK, anchor=MSO_ANCHOR.MIDDLE)
    tb(s, 0.35, 4.56, 9.3, 0.7, "Past averages no longer tell a district what to expect. The answer has to be worked out again every season.",
       size=16, bold=True, color=BRAND)
    a, b, c = D["act_by_phase"]
    au = EVP["august_2023"]
    NOTES["sW"] = (f"Why now. NOAA's {D['enso_advisory']} ({D['enso_source']}) puts the Niño 3.4 sea temperature at {D['enso_nino34']:+.1f} degrees: \"{D['enso_text']}\" "
                   f"The same districts look very different depending on the year: for {D['season_label']}, {a[1]} are in the Act now band in a normal year, {b[1]} under El Niño and {c[1]} under a strong El Niño, with the same thresholds each time. "
                   f"And the baseline itself has moved: in {D['shift_n']} of {D['shift_of']} districts, average June to September rainfall in 2013 to {D['shift_to']} differs by more than 15% from 2000 to 2012 "
                   f"({D['shift_wetter']} districts have a significant wetter trend, {D['shift_drier']} a drier one). "
                   f"Losses are also uneven. In the 2015 El Niño kharif season, the third of districts our risk score ranks highest had foodgrain yields {_below(D['h2015_top'])} "
                   f"(their own trend over the previous ten years), while the lowest third were {_below(D['h2015_bottom'])} ({D['h2015_n']} districts). "
                   "That is a hindsight test: the score for 2015 uses that year's observed rainfall, so it shows that losses concentrate where the score points, not that we forecast them. "
                   "So a fixed map of 'drought-prone districts' is not enough; the answer has to be worked out again every season and whenever the outlook changes. "
                   f"Outside context, not our data: {au['figure']} ({au['detail']}; {au['source']}, {au['url']}).")


def slide_problem2(s):
    """Two people must act before the season: farmer and planner, three rows each (situation, evidence, what the prototype gives)."""
    farmer = [
        ("Small, rain-fed farm", f"{EV['small_holdings']['figure']}; {EV['rainfed']['figure']}", "A district season outlook, before sowing"),
        ("No expert to ask", EV["advice_access"]["figure"], "An advisor that asks first, then answers"),
        ("Advice must be heard, not read", EV["voice_uptake"]["figure"], f"A voice call in {D['n_langs']} languages"),
    ]
    planner = [
        ("Must move stocks before the shock", EVP["drought_declaration"]["figure"], "What to prepare, and how much"),
        ("Losses are concentrated, not even",
         f"2015 El Niño: highest-risk third of districts {_below(D['h2015_top'])}; lowest third {_below(D['h2015_bottom'])}",
         f"{D['n_districts']} districts ranked: where to act first"),
        ("Facts sit in separate departments", f"{D['n_datasets']} datasets across weather, farms and people",
         f"One record, briefs for {D['n_depts']} departments"),
    ]
    W_, H_, G_ = 4.57, 1.08, 0.05
    for k, (head, rows) in enumerate((("Farmer", farmer), ("Planner", planner))):
        x = 0.35 + k * (W_ + 0.16)
        tb(s, x + 0.05, 1.36, W_, 0.3, head.upper(), size=14, bold=True, color=BRAND)
        for i, (a, b, c) in enumerate(rows):
            y = 1.7 + i * (H_ + G_)
            card(s, x, y, W_, H_, fill=WHITE, line=RULE)
            tb(s, x + 0.16, y + 0.07, W_ - 0.3, 0.27, a, size=15, bold=True, color=INK)
            tb(s, x + 0.16, y + 0.34, W_ - 0.3, 0.44, b, size=14, color=INK2)
            tb(s, x + 0.16, y + H_ - 0.27, W_ - 0.3, 0.24, [[("→ ", {"color": BRAND, "bold": True}), (c, {"color": BRAND, "bold": True})]], size=14)
    tb(s, 0.35, 5.13, 9.3, 0.3, "Each card: the situation, the evidence, and what AnnaDrishti gives (green). Sources and links are in the notes.", size=12, color=MUTED)
    src = " ".join(f"{e['figure']}: {e['detail']} ({e['source']}, {e['url']})." for k_, e in EV.items() if k_ != "forecast_timing")
    dd = EVP["drought_declaration"]
    ft = EV["forecast_timing"]
    NOTES["sP"] = ("Two people must act before the season. The farmer chooses crop, variety and sowing date without knowing how the season will turn out: most farms are small and rain-fed, "
                   "fewer than half of farm households get any expert advice, and advice works better heard than read. "
                   "The state planner must move grain, pulses, seed and work to the right districts before the shortfall, yet a drought is formally declared only around the end of the season, "
                   "losses are concentrated in some districts, and the facts sit in separate departments. "
                   "Each card pairs the situation with one piece of evidence and what the prototype gives today. "
                   "Farmer evidence is from outside sources: " + src +
                   f" Timing also matters: {ft['detail']} ({ft['source']}, {ft['url']}). "
                   f"Planner evidence: {dd['figure']}: {dd['detail']} ({dd['source']}, {dd['url']}). "
                   "The 2015 figure and the dataset count are from our own data (the 2015 figure is a hindsight test using that year's observed rainfall). "
                   "Honest limits: the voice study was a phone line, ours is a web app; we have not yet tested with real farmers or district officials.")


def slide3(s):
    tb(s, 0.35, 1.4, 9.3, 0.8,
       f"Before every Rabi and Kharif season, AnnaDrishti tells each of India's {D['n_districts']} districts how much attention its food system needs, why, and what to prepare.",
       size=17, bold=True, color=INK)
    y = 2.3
    big_stat(s, 0.35, y, 3.0, 1.3, f"{D['n_districts']}", "districts scored, every season")
    big_stat(s, 3.55, y, 3.0, 1.3, f"{D['n_act_now']}", f"need to act now, {D['season_label']}", color=ACT)
    big_stat(s, 6.75, y, 3.0, 1.3, crore(D["people_high_crore"]), "people live in those districts")
    roles = [
        ("Farmer", f"Advice for the farm and a voice call, in {D['n_langs']} languages."),
        ("District officer", f"A brief and actions for {D['n_depts']} departments, each with a reason."),
        ("State planner", "India map and a ranked list: where to act first."),
    ]
    for i, (h, t) in enumerate(roles):
        x = 0.35 + i * 3.2
        card(s, x, 3.82, 3.0, 1.45, fill=WHITE, line=RULE)
        tb(s, x + 0.18, 3.92, 2.65, 0.35, h, size=16, bold=True, color=BRAND)
        tb(s, x + 0.18, 4.32, 2.65, 0.9, t, size=14, color=INK)
    NOTES["s3"] = (f"One sentence: before each sowing season, every one of the {D['n_districts']} districts gets a plain answer: how much attention does its food system need, why, and what should be prepared. "
                   f"For {D['season_label']}, which is sowing now, {D['n_act_now']} districts are in the Act now band, and {crore(D['people_high_crore'])} people live in them (assuming El Niño holds). "
                   f"Three people use it, all from the same district record: the farmer, who can talk to it in {D['n_langs']} languages, the district officer ({D['n_depts']} departments), and the state planner.")


def slide4(s):
    box = [sh for sh in s.shapes if sh.has_text_frame and "Opportunities" in sh.text_frame.text][0]
    txBody = box.text_frame._txBody
    ps = txBody.findall(qn("a:p"))
    for p in ps[1:]:           # remove the organisers' three prompt bullets; the title paragraph stays
        txBody.remove(p)
    box.height = Inches(0.62)
    cols = [
        ("How is it different?", ["Ranked action list for every district", "Shows confidence and a reason for each action", "Publishes what failed in testing too"]),
        ("How does it solve the problem?", ["Re-scores every district when the El Niño outlook changes", f"What to prepare, how much, for {D['n_depts']} departments", "Voice advice for farmers, in their language"]),
        ("Our edge (USP)", [f"{D['n_datasets']} public datasets from {D['n_sectors']} sectors, joined for {D['n_districts']} districts", "One record per district, read by AI models", "So one answer uses rain, groundwater, past harvests and prices together"]),
    ]
    for i, (h, items) in enumerate(cols):
        x = 0.35 + i * 3.2
        card(s, x, 1.5, 3.0, 3.6, fill=BAND)
        tb(s, x + 0.2, 1.65, 2.6, 0.7, h, size=16, bold=True, color=BRAND)
        tb(s, x + 0.2, 2.45, 2.65, 2.6, items, size=15, color=INK, space_after=12)
    NOTES["s4"] = ("How is it different: most tools show weather or crop numbers. We turn them into a ranked action list for every district, show how confident we are, give a reason for each action, and publish what failed in our tests. "
                   f"How it solves the problem: it warns before sowing, when action is still possible, scores every district under each El Niño scenario and again when the outlook changes, "
                   f"and says what to prepare and how much for {D['n_depts']} departments; farmers get advice by voice in their language. "
                   f"USP: depth of data joined across sectors. {D['n_datasets']} public datasets from {D['n_sectors']} sectors ({', '.join(D['sectors'])}) are joined into one record for each of {D['n_districts']} districts. "
                   f"A harvest model tested on about {D['n_district_years']:,} district-years, ECMWF's AI weather model for 7-day rain, and Gemini all read that record, "
                   "so a farmer's answer can combine the season outlook, recent rain, groundwater, past harvests and prices instead of one fact at a time. "
                   "Built today: the join, the models, the advice and the voice call. Planned: a phone line, agronomist review of the knowledge base, a field pilot.")


def slide5(s):
    items = [
        ("India map", f"{D['n_districts']} districts in Act now, Watch or Low"),
        ("Confidence and reasons", "How stable each band is, and why for every action"),
        ("Officer briefs", f"Actions for {D['n_depts']} departments, with amounts and dates"),
        ("Farmer advice", f"Pick all your crops; {D['n_langs']} languages"),
        ("Voice advisor", "Asks, checks district data, explains why"),
        ("What-if and rain", "Normal, El Niño or strong El Niño; 7-day rain outlook"),
    ]
    for i, (h, t) in enumerate(items):
        x = 0.35 + (i % 3) * 3.2
        y = 1.5 + (i // 3) * 1.95
        card(s, x, y, 3.0, 1.75, fill=BAND)
        tb(s, x + 0.2, y + 0.15, 2.6, 0.4, h, size=16, bold=True, color=BRAND)
        tb(s, x + 0.2, y + 0.62, 2.65, 1.05, t, size=15, color=INK)
    NOTES["s5"] = ("Six things the prototype does. The India map for planners. A confidence level and a reason for every action. Briefs for officers. Farmer advice where the farmer picks every crop they grow. "
                   "A voice advisor in the farmer's language. And what-if scenarios with a 7-day rain outlook from the ECMWF open data models, credited to Open-Meteo.")


def slide6(s):
    tb(s, 0.35, 1.3, 9.3, 0.36, "One El Niño, two decisions, one record", size=18, bold=True, color=BRAND)
    pic(s, A / "usecase_flow2.gif", 0.35, 1.72, w=9.3, alt="Two flows from the same district record. Planner: El Niño alert, India map showing where to act first, what to prepare (grain, pulses, seed and how much), district list for seven departments, stocks moved before sowing. Farmer: worried about rain for wheat and gram, picks district and language and taps Call, the Gemini voice advisor asks about the farm, checks the district record, and the farmer hears what to do and why and decides before sowing.", border=False)
    tb(s, 0.35, 5.12, 9.3, 0.3, usp_line(), size=14, color=INK2, align=PP_ALIGN.CENTER)
    NOTES["s6"] = ("A strong El Niño is building, and two people must act before the season. The state planner opens the India map and sees which districts need attention first, "
                   f"then what to prepare: how much grain, pulses and seed, with how each total is worked out, and downloads the district list for {_words(D['n_depts'])} departments. "
                   "Stocks can move before the shortfall, not after. The farmer, in one of those districts, taps call. The advisor asks what they grow, checks the same district record, "
                   "rain, groundwater and past El Niño years, and says what to do and why. Planner and farmer act on one story, before sowing.")
    return
    NOTES["s6"] = ("Meet a farmer in Kalaburagi who grows wheat and gram and worries there will be too little rain. Before sowing, they open AnnaDrishti on a phone, pick their district and language, and tap call. "
                   "The advisor first asks what they grow and whether it is sown yet. Then it looks up that district: the season outlook, recent rain and the week ahead, groundwater, and how these crops fared in past El Niño years. "
                   "It answers in their language, one step at a time, with the reason, such as choosing an early-maturing gram variety and keeping moisture in the soil. The farmer decides before the seed goes in.")
    return
    nd = D["n_depts"]
    NOTES["s6"] = (f"Frame 1 is the whole picture: three actors inside one system, five use cases each, and the same back-end behind them. "
                   "Frame 2, the back-end that all three trigger: data refresh feeds the models, the models feed a risk band with a confidence level, the band drives actions with reasons, and Gemini turns those results into briefs, advice and speech. "
                   "Frame 3, the state planner: reads the India map and ranked list for a season and weather scenario, exports what to prepare with how each total is worked out, downloads the district action table as CSV, replays past years, and can ask questions in chat. "
                   f"Frame 4, the district officer: opens a district, sees the band with its confidence and reasons, gets a brief for one of {nd} departments written by Gemini from the district's own numbers, reads each action with quantity, date and why, and asks follow-ups in chat. "
                   "Frame 5, the farmer: picks district and language, selects several crops, gets written advice they can listen to, or starts a voice call where the agent asks about the farm, looks up district data and the knowledge base, and explains what to do and why. "
                   "If the farmer sounds distressed it offers helplines, and when it cannot help it hands off to the Kisan Call Centre. The picture animates in slideshow mode.")


def slide7(s):
    pic(s, SH / "planner.png", 0.3, 1.45, w=3.85, alt="Screenshot of the State planner page: India map with Act now, Watch and Low districts and a ranked list.")
    pic(s, SH / "district_conf.png", 4.3, 1.45, w=3.85, alt="Screenshot of a district page showing Act now, a confidence level with reasons, and key numbers.")
    pic(s, SH / "farmer_form.png", 8.3, 1.45, h=3.4, alt="Phone screenshot of the farmer page: land, water and multi-select crops.")
    tb(s, 0.3, 3.98, 3.85, 0.9, [[("State planner", {"bold": True, "color": BRAND, "size": 16})], "Map and ranked list: where to act first"], size=14)
    tb(s, 4.3, 3.98, 3.85, 0.9, [[("District officer", {"bold": True, "color": BRAND, "size": 16})], "Confidence, reasons and actions"], size=14)
    tb(s, 8.3, 4.9, 1.45, 0.4, [[("Farmer", {"bold": True, "color": BRAND, "size": 16})]], size=14)
    tb(s, 0.3, 5.1, 7.6, 0.3, "Real screens of the running prototype, not mock-ups.", size=12, color=MUTED)
    NOTES["s7"] = ("These are real screenshots of the running prototype, one per role, not mock-ups. The planner sees the map and a ranked list. The district officer sees the band, how confident we are and why, then actions. "
                   "The farmer, on a phone, tells us the land, water and every crop they grow (up to five).")


def slide8(s):
    tb(s, 0.35, 1.3, 9.3, 0.36, "From public data to a decision before the season", size=18, bold=True, color=BRAND)
    pic(s, A / "architecture_flow2.gif", 0.35, 1.72, w=9.3, alt="Flow: public data in three sectors (weather and climate including the El Niño outlook, farms and food, people) is joined into one district record in BigQuery and Cloud Storage; a harvest model and ECMWF AI weather read it; the harvest model feeds the planner's map, and Gemini on Vertex AI writes the officer's brief and speaks to the farmer, who asks back. Runs on Cloud Run; re-scored each season and when the El Niño outlook changes.", border=False)
    tb(s, 0.35, 5.12, 9.3, 0.3, usp_line(), size=14, color=INK2, align=PP_ALIGN.CENTER)
    NOTES["s8"] = (f"Behind both are four blocks. First, {_words(D['n_datasets'])} public datasets from {_words(D['n_sectors'])} sectors: weather and climate, including the El Niño outlook; farms and food; and people. "
                   f"Second, we join them into one record for each of {D['n_districts']} districts. That join is our core. "
                   f"Third, a harvest model tested on {_thousands(D['n_district_years'])} thousand district-years reads the record under each El Niño scenario, alongside ECMWF's AI weather forecast for the week. "
                   "Fourth, Gemini on Vertex AI writes the officer's brief and speaks to the farmer, looking every number up, never guessing. "
                   "When the El Niño outlook changes, every district is scored again. Everything is served from Cloud Run.")
    return
    NOTES["s8"] = (f"Behind that call are four blocks. First, {_words(D['n_datasets'])} public datasets from {_words(D['n_sectors'])} sectors: weather and climate, farms and food, and people. "
                   f"Second, we join them into one record for each of {D['n_districts']} districts. That join is our core. "
                   f"Third, models read the record: a harvest model tested on {_thousands(D['n_district_years'])} thousand district-years, and ECMWF's AI weather model for the week's rain. "
                   "Fourth, Gemini on Vertex AI turns the record into advice and speaks it, and it must look every number up, never guess. Everything is served from Cloud Run. "
                   "The same record gives officers their action list, so farmer and officer hear one story.")
    return
    pic(s, A / "architecture.gif", 0.35, 1.35, w=9.3, alt="Layered architecture: public sources, Python batch pipeline, BigQuery and Cloud Storage, Cloud Run FastAPI app with Vertex AI Gemini, React clients, and build and deploy. Two flows: batch data (green) and live requests (indigo). Animated.", border=False)
    NOTES["s8"] = ("Frame 1 shows the two flows. Green is the batch data flow, bottom to top: public sources (IMD, NOAA, crop statistics, NFHS and Poshan, Census, groundwater, prices, PDS, NREGA, satellite layers from Earth Engine, and the ECMWF rain outlook through Open-Meteo) "
                   "go into a Python pipeline that runs daily, monthly or each season. It maps everything to 753 districts, fills gaps, runs the harvest model (LightGBM, with crop water and heat features for rabi), the risk score and bands, the confidence check with 500 re-weightings, the action reasons and the 7-day outlook, then exports JSON artifacts. "
                   "Those are loaded into BigQuery (TimesFM is a display-only second opinion) and stored as JSON that the app reads at start-up. "
                   "Indigo is the live request flow, top to bottom: the React web app calls the FastAPI app on Cloud Run in asia-south1 over REST or a WebSocket. The app has rate limits, daily caps and a grounding check, so every number spoken or written must come from the data. "
                   "Frame 3, an officer brief: the app reads the district's numbers and Gemini 3.8 Flash on Vertex AI writes the brief. Frame 4, a voice call: audio goes over the WebSocket to Gemini Live, which calls data tools and searches the cited knowledge base, then explains why; audio and tool calls travel both ways. "
                   "Frame 5, delivery: GitHub, Cloud Build, Artifact Registry, then a new Cloud Run revision.")


def slide9(s):
    cols = [
        ("On Google Cloud", ["Cloud Run (app, asia-south1)", "Vertex AI: Gemini 3.8 Flash and Gemini Live voice", "BigQuery, AI.FORECAST (TimesFM)", "Earth Engine: satellite rain, greenness, soil moisture", "Cloud Storage"]),
        ("Models and data", ["LightGBM harvest model", "Risk score: exposure, sensitivity, ability to cope", "ECMWF IFS and AIFS rain outlook via Open-Meteo", "IMD, NOAA, crop statistics, NFHS, Census"]),
        ("The app", ["FastAPI (Python)", "React 18, Vite, Tailwind", "MapLibre map, Recharts", f"{D['n_langs']} languages, phone first"]),
    ]
    for i, (h, items) in enumerate(cols):
        x = 0.35 + i * 3.2
        card(s, x, 1.45, 3.0, 3.55, fill=BAND)
        tb(s, x + 0.2, 1.58, 2.6, 0.4, h, size=16, bold=True, color=BRAND)
        tb(s, x + 0.2, 2.1, 2.65, 2.9, items, size=14, color=INK, space_after=7)
    tb(s, 0.35, 5.1, 9.3, 0.3, "Weather data by Open-Meteo.com; ECMWF open data, CC BY 4.0.", size=12, color=MUTED)
    NOTES["s9"] = ("Google Cloud carries the product: Cloud Run for the app, Vertex AI for Gemini 3.8 Flash and Gemini Live voice, BigQuery with AI.FORECAST for the TimesFM second opinion, Earth Engine for satellite layers, Cloud Storage. "
                   "The models are a LightGBM harvest model and the risk score; the 7-day rain outlook is ECMWF open data through Open-Meteo, credited on screen. The app is FastAPI and React.")


def slide10(s):
    rows = [
        ("Cloud Run", "Hosts the app"),
        ("Vertex AI", "Gemini briefs, advice and voice calls"),
        ("BigQuery", "Joined data and the TimesFM view"),
        ("Earth Engine", "Satellite rain, greenness, soil moisture"),
        ("Public data", "Free to use; credit given"),
    ]
    tb(s, 0.35, 1.45, 5.3, 0.4, "What the running cost depends on", size=16, bold=True, color=BRAND)
    for i, (a, b) in enumerate(rows):
        y = 1.95 + i * 0.67
        card(s, 0.35, y, 5.6, 0.56, fill=BAND)
        tb(s, 0.55, y, 1.7, 0.56, a, size=14, bold=True, color=INK, anchor=MSO_ANCHOR.MIDDLE)
        tb(s, 2.3, y, 3.6, 0.56, b, size=14, color=INK, anchor=MSO_ANCHOR.MIDDLE)
    card(s, 6.3, 1.95, 3.4, 3.2, fill=WHITE, line=ACT)
    tb(s, 6.5, 2.15, 3.0, 0.4, "Estimate", size=16, bold=True, color=ACT)
    tb(s, 6.5, 2.7, 3.0, 0.9, "to be added", size=28, bold=True, color=ACT)
    tb(s, 6.5, 3.6, 3.0, 1.3, "Cost figures are not measured in the project files, so none are shown here.", size=14, color=INK2)
    NOTES["s10"] = ("This slide is optional. We list what the running cost depends on: Cloud Run hosting, Vertex AI calls for Gemini text and voice, BigQuery, Earth Engine. The data itself is public. "
                   "We have no measured cost figures in the project files, so the estimate is left as 'to be added' for the owner to fill in.")


def slide11(s):
    pic(s, A / "prototype_tour.gif", 0.3, 1.4, w=5.8, alt="Animated tour of the prototype: India map, district confidence, actions with reasons, farmer form, voice advisor, How it works.", border=False)
    pic(s, SH / "crop_why.png", 6.35, 1.4, w=3.35, alt="Screenshot: the Why this district card with plain-language reasons.")
    pic(s, SH / "crop_confidence.png", 6.35, 2.6, w=3.35, alt="Screenshot: the Confidence line expanded with its reasons.")
    pic(s, SH / "crop_actions.png", 6.35, 4.05, w=3.35, alt="Screenshot: an action with its quantity and a Why line.")
    tb(s, 0.3, 5.1, 5.8, 0.3, "Animated tour (plays in slideshow mode)", size=12, color=MUTED)
    tb(s, 6.35, 4.8, 3.35, 0.3, "Real captures of the running app.", size=12, color=MUTED)
    NOTES["s11"] = (f"A tour of the real running app, six screens: the India map of {D['n_districts']} districts; a district page with its confidence line; the action list where each action has a quantity and a Why; the farmer's form with several crops picked; the voice advisor; and the How it works page. "
                   "The two screenshots on the right are the 'Why this district' reasons and the Confidence line expanded. The live call screen itself is not shown because it needs a microphone.")


def slide12(s):
    from PIL import Image
    w, h = Image.open(BENCH_PNG).size
    H = 4.1
    W = H * w / h
    pic(s, BENCH_PNG, (10 - W) / 2, 1.33, h=H, alt="Benchmark summary: harvest-loss ranking against simple baselines, what testing made us fix, risk score check and Gemini checks.", border=False)
    NOTES["s12"] = BENCH_NOTES


def slide13(s):
    n = D["n_kb"]
    limits = ["Season rain cannot be predicted per district, so we show scenarios",
              "Our harvest model is about level with 'same as last year'",
              "TimesFM tested worse than the long-run average: display only",
              f"Farm advice ({n} entries) is machine-drafted from ICAR and state sources, not yet reviewed by agronomists"]
    nxt = [f"Agronomist review of all {n} knowledge entries",
           f"Native-speaker checks in {D['n_langs']} languages (our language tests are automatic)",
           "Re-test with forecasts made before sowing; current tests use the season's actual weather",
           "Pilot with district officers and farmers"]
    card(s, 0.35, 1.5, 4.55, 3.75, fill=BAND)
    tb(s, 0.55, 1.62, 4.1, 0.4, "What it cannot do yet", size=16, bold=True, color=ACT)
    tb(s, 0.55, 2.12, 4.15, 3.1, limits, size=14, color=INK, space_after=9)
    card(s, 5.1, 1.5, 4.55, 3.75, fill=BAND)
    tb(s, 5.3, 1.62, 4.1, 0.4, "Next", size=16, bold=True, color=BRAND)
    tb(s, 5.3, 2.12, 4.15, 3.1, nxt, size=14, color=INK, space_after=9)
    NOTES["s13"] = ("We say the limits out loud. District rainfall for a whole season cannot be predicted, so we show scenarios. Our harvest model is about as good as 'same as last year', not clearly better. TimesFM did worse than a long-run average, so it is display only. "
                   f"The farm-advice knowledge base ({n} entries) was drafted by machine from ICAR, agricultural university and government sources and still needs agronomist review. "
                   "Next: agronomist and native-speaker review, a test with forecasts made before sowing, and a pilot with real users.")


def slide14(s):
    box = [sh for sh in s.shapes if sh.has_text_frame and "Provide links" in sh.text_frame.text][0]
    paras = box.text_frame.paragraphs
    vals = [(" - ", REPO_URL, REPO_URL), (" - ", "to be added", None), (" - ", LIVE_URL, LIVE_URL)]
    targets = [p for p in paras if p.runs and p.runs[0].text.strip() in ("GitHub Public Repository", "Demo Video Link (3 Minutes)", "Final Product Link")]
    for p, (sep, text, url) in zip(targets, vals):
        label = p.runs[0]
        r0 = copy.deepcopy(label._r)
        r0.find(qn("a:t")).text = ": "
        label._r.addnext(r0)
        r = copy.deepcopy(label._r)
        r.find(qn("a:t")).text = text
        r0.addnext(r)
        run = p.runs[-1]
        if url:
            run.hyperlink.address = url
        else:
            run.font.bold = True
            run.font.color.rgb = ACT
    box.height = Inches(1.9)
    tb(s, 0.35, 2.6, 9.3, 0.4, f"Team Sangam: {MEMBERS}", size=14, color=INK2)
    pic(s, SH / "planner.png", 0.35, 3.15, w=3.4, alt="Screenshot of the live product: the State planner map.")
    pic(s, SH / "district_conf.png", 3.95, 3.15, w=3.4, alt="Screenshot of the live product: a district page with confidence.")
    pic(s, SH / "farmer_form.png", 7.55, 3.15, h=2.12, alt="Phone screenshot of the live product: farmer page.")
    tb(s, 8.6, 3.3, 1.1, 1.2, "Live on Cloud Run", size=14, bold=True, color=BRAND)
    NOTES["s14"] = ("Public repository: github.com/mesaketk/annadrishti. Live product on Cloud Run: the annadrishti run.app address. The 3-minute demo video link is still to be added by the owner.")


def slide_conf(s):
    lv = D["conf_levels"]
    tot = sum(lv.values())
    stats = [(lv["high"], "districts with high confidence", BRAND), (lv["medium"], "medium confidence", INK2), (lv["low"], "low confidence", ACT)]
    for i, (n, label, col) in enumerate(stats):
        big_stat(s, 0.35 + i * 3.2, 1.42, 3.0, 1.3, f"{n}", label, color=col)
    tb(s, 0.35, 2.82, 9.3, 0.3, f"{D['season_label']}: {tot} districts scored", size=14, color=MUTED)
    tb(s, 0.35, 3.3, 4.4, 2.1,
       [f"Confidence: does the band hold if the score weights change? We re-draw them {D['n_reweights']} times.",
        "Do the model and past El Niño years agree?",
        "Estimated inputs lower the confidence."],
       size=14, color=INK, space_after=9)
    pic(s, SH / "crop_confidence.png", 4.95, 3.25, w=4.5, alt="Screenshot: a district's Confidence line expanded, showing how often the band held and whether model and history agree.")
    tb(s, 4.95, 5.12, 4.5, 0.3, "Kalaburagi, from the running app", size=12, color=MUTED)
    NOTES["s15"] = (f"Every district now carries a confidence level. For {D['season_label']}: {lv['high']} high, {lv['medium']} medium, {lv['low']} low, of {tot} scored. "
                    f"The level comes from three checks: does the band stay the same when we re-weight the score {D['n_reweights']} times, do the model and past El Niño years agree, and were any key inputs estimated. "
                    "It measures how sensitive the band is to our weighting, not forecast uncertainty. Every action also carries a 'Why' line built from the district's own data.")


def slide_voice(s):
    v = D["voice"]
    pic(s, A / "voice_call.gif", 0.3, 1.4, w=6.9, alt="Animated voice call: agent asks about the farm, farmer asks, agent looks up district data, agent explains why; then helplines for a farmer who sounds low.", border=False)
    got = round(v["distress_recall_pct"] / 100 * v["distress_calls"])
    fp = round(v["false_pos_pct"] / 100 * v["non_distress_calls"])
    big_stat(s, 7.4, 1.4, 2.3, 1.2, f"{v['asks_pct']:.0f}%", f"asks first ({v['asks_n']} calls)", num=28)
    big_stat(s, 7.4, 2.7, 2.3, 1.2, f"{v['numbers_pct']:.0f}%", f"numbers from data ({v['numbers_n']} turns)", num=28)
    big_stat(s, 7.4, 4.0, 2.3, 1.2, f"{got} of {v['distress_calls']}", f"distress calls got helplines ({fp} false)", num=28)
    tb(s, 0.3, 5.23, 7.0, 0.3, f"{v['n_calls']} recorded test calls in English, Hindi and Marathi; sentences are real agent output.", size=12, color=MUTED)
    NOTES["s16"] = (f"How a voice call goes, from recorded test calls of the redesigned agent. It opens with the season message and asks about the farm, one question at a time. "
                    f"When the farmer asks what to do, it looks up the district's data and a knowledge base, then explains the step and the reason. "
                    f"In {v['n_calls']} automatic test calls it asked about the farm before advising in {v['asks_pct']:.0f}% of calls, every spoken number traced to data in {v['numbers_pct']:.0f}% of turns, "
                    f"and {got} of {v['distress_calls']} distress calls were offered helplines with {fp} of {v['non_distress_calls']} by mistake. "
                    f"Answers grew from a median of {v['words_before']:.0f} to {v['words_after']:.1f} words. These were text-in tests with spoken answers; no human raters yet.")


BENCH_NOTES = ("We tested the prototype the hard way: train on earlier years, predict later ones, and compare with simple guesses. "
               "Our harvest-loss estimate ranks districts better than rain alone or a district's own average, and is about level with 'same as last year', which we say plainly. "
               "The picture also lists what testing made us fix, the risk-score check against districts that really had bad harvests, and the checks on Gemini. "
               "Limits are on the slide: season rain cannot be forecast per district, TimesFM is display only, and language checks still need native speakers. "
               "The full numbers are in docs/BENCHMARKS.md and artifacts/benchmarks.")


# ------------------------------------------------------------------------------------------------ main
def main():
    prs = Presentation(str(TEMPLATE))
    t = content_slides(prs)

    # structural work first
    extra_b = clone_into_new_slide(prs, t[15])
    extra_p = clone_into_new_slide(prs, t[15])         # the problem: farmer and planner (cloned before t[15] gets its own title)
    extra_w = clone_into_new_slide(prs, t[15])         # why now: El Niño in a shifting climate
    clone_title(t[13], extra_p, "Two people must act before the season")
    clone_title(t[13], extra_w, "Why now: El Niño in a shifting climate")
    clone_title(t[13], t[15], "How confident, and why")
    clone_title(t[13], extra_b, "How a voice call goes")
    drop_slide(prs, t[2])                              # organisers' note
    move_slide(prs, extra_w, 1)
    move_slide(prs, extra_p, 2)
    move_slide(prs, extra_b, len(prs.slides) - 2)      # before the closing slide

    slide1(t[1]); slide_why(extra_w); slide_problem2(extra_p); slide3(t[3]); slide4(t[4]); slide5(t[5]); slide6(t[6]); slide7(t[7]); slide8(t[8])
    slide9(t[9]); slide10(t[10]); slide11(t[11]); slide12(t[12]); slide13(t[13]); slide14(t[14])
    slide_conf(t[15]); slide_voice(extra_b)

    order = [("s1", t[1]), ("sW", extra_w), ("sP", extra_p), ("s3", t[3]), ("s4", t[4]), ("s5", t[5]), ("s6", t[6]), ("s7", t[7]), ("s8", t[8]), ("s9", t[9]),
             ("s10", t[10]), ("s11", t[11]), ("s12", t[12]), ("s13", t[13]), ("s14", t[14]), ("s15", t[15]), ("s16", extra_b)]
    NOTES["closing"] = "Thank you. Team Sangam: " + MEMBERS + ". Live product and code links are on the links slide."
    order.append(("closing", t[16]))
    md = ["# AnnaDrishti: speaker notes (the use-case and architecture slides together take about 90 seconds)\n",
          f"Numbers are read from the project files by `make_deck.py` (data as of {D['as_of']}).\n"]
    for n, (k, sl) in enumerate(order, 1):
        title = next((sh.text_frame.paragraphs[0].text for sh in sl.shapes if sh.has_text_frame and sh.text_frame.text.strip() and sh.top < Inches(1.4) and sh.top > Inches(0.5)), "Team Details" if k == "s1" else "Thank you")
        set_notes(sl, NOTES[k])
        md.append(f"## Slide {n}: {title.strip()}\n\n{NOTES[k]}\n")
    NOTES_MD.write_text("\n".join(md), encoding="utf-8")
    out = OUT
    try:
        prs.save(str(out))
    except PermissionError:                 # the deck is open in PowerPoint: write next to it instead of failing
        out = OUT.with_name(OUT.stem + "_new.pptx")
        prs.save(str(out))
        print("NOTE:", OUT.name, "is open in another program; saved to", out.name, "instead")
    print("saved", out, len(prs.slides), "slides")


if __name__ == "__main__":
    main()
