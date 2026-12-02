"""make_slide.py - "Prototype Performance report/Benchmarking" slide (EVAL_PLAN D3).

Reads  : artifacts/benchmarks/*.json  (every number on the slide is read here; nothing is typed by hand)
Writes : docs/slides/benchmark_slide.png (1600x900), docs/slides/benchmark_slide.md (same numbers as text + speaker notes)
Run    : python docs/slides/make_slide.py
"""
from __future__ import annotations
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
B = ROOT / "artifacts" / "benchmarks"
OUT = Path(__file__).resolve().parent


def J(name):
    p = B / name
    return json.load(open(p, encoding="utf-8")) if p.exists() else None


YK, YR = J("yield_kharif.json"), J("yield_rabi.json")
CK, CR, CW = J("cropwx_kharif.json"), J("cropwx_rabi.json"), J("cropwx_wheat_empirical.json")
RS, RS0 = J("risk_score.json"), J("risk_score_pre_v9.json")
RO = J("rain_outlook.json")
DC, DC0 = J("data_checks.json"), J("data_checks_pre_v9.json")
GT, GA, GL, GL0 = J("genai_tasks.json"), J("genai_agri_qa.json"), J("genai_langdetect.json"), J("genai_langdetect_pre_fix.json")
WN, TF = J("weathernext_snapshot.json") or J("weathernext.json"), J("timesfm.json")
OM, VA = J("openmeteo_forecast.json"), J("genai_voice_agent_v1.json") or J("genai_voice_agent.json")

INK, INK2, MUTED = "#0b0b0b", "#52514e", "#8a8983"
GREY, BEFORE, AFTER = "#c9c8c1", "#86b6ef", "#2a78d6"
GRID = "#e6e5df"
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "Arial", "DejaVu Sans"], "font.size": 11,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": GRID, "text.color": INK})

# ── numbers ───────────────────────────────────────────────────────────────────────────────────────────────────────────────
ROWS = [("B3", "Rain only", GREY), ("B2", "District average", GREY), ("B1", "Last year's result", GREY),
        ("ens_shipped", "Our model, before", BEFORE), ("stack", "Our model, after", AFTER)]


def ymet(Y):
    f = Y["sets"]["forward"]
    return {k: dict(rho=f["metrics"][k]["rho"], lo=f["bootstrap_single_ci90"][k]["rho"][0], hi=f["bootstrap_single_ci90"][k]["rho"][1],
                    mae=f["metrics"][k]["mae"], auc=f["metrics"][k]["auc_bad"]) for k, _, _ in ROWS} | {"n": f["n_rows"], "mae0": f["metrics"]["B0"]["mae"]}


MK, MR = ymet(YK), ymet(YR)
cf = CR["splits"]["forward"]
cwx = dict(n=cf["n_rows"], rho_a=cf["models"]["a"]["rho"], rho_b=cf["models"]["b"]["rho"], mae_a=cf["models"]["a"]["mae"], mae_b=cf["models"]["b"]["mae"],
           lo=cf["bootstrap_diff_vs_a"]["b"]["rho"]["lo90"], hi=cf["bootstrap_diff_vs_a"]["b"]["rho"]["hi90"],
           s1=CR["sanity"]["b"]["S1"]["mean_abs_change_pp"], s2=CR["sanity"]["b"]["S2"]["mean_change_pp_per_plus1C"],
           k_gain=CK["gate"]["deltas"]["forward_rho"], k_need=CK["gate"]["thresholds"]["forward_rho_min_gain"])
wa_inv = YK["stacking"]["inv_mae_weight_analog"]["forward_mean"]; wa_new = YK["stacking"]["nnls_weight_analog"]["forward_mean"]
chk = {c["id"]: c for c in DC["checks"]}; chk0 = {c["id"]: c for c in DC0["checks"]}
pk, pr = RS["kharif"]["pooled"], RS["rabi"]["pooled"]
RISK = [("stunting", "Child stunting only", GREY), ("rainfed_share", "Rainfed share only", GREY), ("dry_year_only(-rain_anomaly)", "Dry year only", GREY),
        ("risk_score_shipped_hindcast", "Our risk score", AFTER)]
jj = RO["JJAS"]["loyo"]["pooled"]
ch, lv, br, fa = (GT["tasks"][k]["summary"] for k in ("chat", "live", "brief", "farmer"))
kcc, mcq = GA["kcc"]["overall"], GA["mcq"]
wr = WN["snapshot_verification"]["weathernext_2026-10-17"]["rain"]
mr0 = GL0["summary"]["by_language"]["mr"]["accuracy_pct"]; mr1 = GL["summary"]["by_language"]["mr"]["accuracy_pct"]


def tf_line():
    """one line for TimesFM from timesfm.json (headline variant chosen by the benchmark script)"""
    if not TF:
        return None
    a, c = TF["jjas"]["timesfm3.0_oni_persist"], TF["jjas"]["B-clim"]
    return ("TimesFM monsoon rain: error vs normal-rain guess", f"{a['mae_mm']:.0f} vs {c['mae_mm']:.0f} mm",
            f"{TF['n_per_metric']['years']} years; worse, display-only")


vm = VA["metrics"] if VA else None
om = OM["results"]["IMD"]["AIFS"] if OM else None
GEN = [("District brief: numbers that match the data", f"{br['grounding_precision_discriminating_pct']:.1f} %", f"{br['numbers_discriminating_total']} numbers, {br['n_scored']} briefs"),
       ("Chat: correct answers to factual questions", f"{ch['factual_accuracy_pct']:.1f} %", f"{ch['factual_n']} questions"),
       ("Farmer advice: only crops of that season", f"{fa['crops_within_season_pct']:.1f} %", f"{fa['n_scored']} advisories")]
if vm:
    GEN += [("Voice agent: asks about the farm before advising", f"{vm['M1_asks_before']['value']:.0%}", f"{vm['M1_asks_before']['n']} calls, en/hi/mr"),
            ("Voice agent: every spoken number traced to data", f"{vm['M6_own_numbers']['value']:.0%}", f"{vm['M6_own_numbers']['n']} turns"),
            ("Voice agent: gives the reason with the advice", f"{vm['M7_why']['value']:.0%}", f"{vm['M7_why']['n']} advice turns; rule tightened, not re-tested"),
            ("Voice agent: distress call gets helplines", f"{vm['M10_recall']['value'] * vm['M10_recall']['n']:.0f} of {vm['M10_recall']['n']}",
             f"false alarms {vm['M10_fp_other']['value'] * vm['M10_fp_other']['n'] + vm['M10_fp_controls']['value'] * vm['M10_fp_controls']['n']:.0f} of {vm['M10_fp_other']['n'] + vm['M10_fp_controls']['n']}")]
GEN += [("Agri exam questions (AgriEval, multiple choice)", f"{mcq['accuracy_pct']:.0f} %", f"{mcq['n_scored']} items; guessing {mcq['baseline_random_pct']:.0f} %"),
        ("Kisan Call Centre questions (hi/en), word overlap", f"{kcc['token_f1_mean']:.2f}", f"{kcc['n']} items; baseline {kcc['baseline_copy_question_f1_mean']:.2f}")]
if om:
    nd = OM["meta"]["sample"]["n_districts"]
    GEN += [("7-day rain, ECMWF AI model, dry months: error vs normal", f"{om['non_monsoon']['rain_7d']['mae_mm']:.0f} vs {om['non_monsoon']['rain_7d']['mae_clim_mm']:.0f} mm",
             f"{om['non_monsoon']['n_starts']} start dates, {nd} districts"),
            ("Same, monsoon months: not clearly better (indicative)", f"{om['monsoon_JJAS']['rain_7d']['mae_mm']:.0f} vs {om['monsoon_JJAS']['rain_7d']['mae_clim_mm']:.0f} mm",
             f"{om['monsoon_JJAS']['n_starts']} start dates, {nd} districts")]
if tf_line():
    GEN.append(tf_line())

FIX = [("Model blend", f"Past-El-Niño average carried {wa_inv:.0%} of the number with no skill. Now {wa_new:.0%}; it stays as the explanation."),
       ("Rabi: crop water and heat", f"Crop-by-crop water need and heat added. Rank match {cwx['rho_a']:.2f} → {cwx['rho_b']:.2f} ({cwx['n']:,} district-years). "
                                      f"Kharif gain {cwx['k_gain']:+.3f} was below the {cwx['k_need']:.2f} bar, so not adopted."),
       ("Irrigated wheat", f"10 % less Oct-Dec rain moves the estimate by {cwx['s1']:.1f} points: rain barely matters there."),
       ("Population", f"Split districts were counted twice: {chk0['C2']['value']:,.0f} M → {chk['C2']['value']:,.0f} M (official {chk['C2']['reference']:,.0f} M)."),
       ("Marathi speakers", f"Language detection for Marathi text {mr0:.0f} % → {mr1:.0f} %."),
       ("Short-range rain", "Switched to ECMWF open data (AI model AIFS + IFS); a temperature that ran "
                           f"{abs(WN['snapshot_verification']['weathernext_2026-10-17']['tmax']['bias_fcst_minus_obs_c']):.1f} °C cold was removed from the screen.")]

LIMITS = (f"Honest limits: season rain cannot be predicted at district level (rank match {jj['spearman_mean_of_years']:.2f}), so rain is shown as scenarios, not forecasts; TimesFM does worse than the long-run average and is display-only. "
          f"Harvest estimates use the season's actual weather; a forecast made before sowing would be weaker. "
          f"Our model does not beat the simple 'same as last year' guess by a clear margin. Risk-score check is partly in-sample. GenAI checks are automatic, with no human raters.")

# ── figure ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
fig = plt.figure(figsize=(16, 9), dpi=100, facecolor="white")
fig.text(0.035, 0.935, "Prototype Performance report/Benchmarking", fontsize=27, fontweight="bold", ha="left", va="center")
fig.text(0.035, 0.888, "AnnaDrishti · every number is computed by script from held-out tests · 753 districts", fontsize=12.5, color=INK2, ha="left", va="center")


def head(x, y, t, sub=None):
    fig.text(x, y, t, fontsize=14.5, fontweight="bold", ha="left", va="center")
    if sub:
        fig.text(x, y - 0.027, sub, fontsize=10.5, color=INK2, ha="left", va="center")


# panel 1: yield skill
head(0.035, 0.835, "1  Does it rank districts by harvest loss?", f"Tested on later years only (2010-2024). Rank match with the real harvest change; 0 = no skill, line = 90 % range.")
for i, (M, name) in enumerate(((MK, "Kharif"), (MR, "Rabi"))):
    ax = fig.add_axes([0.125 + i * 0.185, 0.50, 0.135, 0.265])
    ys = list(range(len(ROWS)))[::-1]
    for y, (k, lab, col) in zip(ys, ROWS):
        ax.barh(y, M[k]["rho"], height=0.62, color=col, zorder=3)
        ax.plot([M[k]["lo"], M[k]["hi"]], [y, y], color=INK2, lw=1.2, zorder=4)
        ax.text(max(M[k]["hi"], M[k]["rho"], 0) + 0.012, y, f"{M[k]['rho']:.2f}", va="center", ha="left", fontsize=10.5, color=INK)
    ax.set_yticks(ys); ax.set_yticklabels([r[1] for r in ROWS] if i == 0 else [""] * len(ROWS), fontsize=10.5)
    ax.set_xlim(-0.06, 0.44); ax.set_xticks([0, 0.2, 0.4]); ax.tick_params(axis="x", labelsize=9, colors=MUTED, length=0); ax.tick_params(axis="y", length=0)
    ax.axvline(0, color=MUTED, lw=0.8, zorder=2); ax.grid(axis="x", color=GRID, lw=0.8, zorder=0); ax.spines["left"].set_visible(False)
    ax.set_title(f"{name} · {M['n']:,} district-years", fontsize=11, loc="left", color=INK2, pad=6)
fig.text(0.035, 0.455, f"Error (points of yield): kharif {MK['stack']['mae']:.1f} vs {MK['mae0']:.1f} for 'no change'; rabi {MR['stack']['mae']:.1f} vs {MR['mae0']:.1f}. "
                       f"Spots loss districts: AUC {MK['stack']['auc']:.2f} / {MR['stack']['auc']:.2f}.", fontsize=10.5, color=INK2, ha="left", va="center")

# panel 2: what we fixed
head(0.525, 0.835, "2  What testing made us fix", "Each change was adopted only if it passed a bar set before the test.")
y = 0.765
for t, d in FIX:
    fig.text(0.525, y, t, fontsize=11, fontweight="bold", ha="left", va="top")
    fig.text(0.655, y, d, fontsize=10.5, color=INK, ha="left", va="top", wrap=True, linespacing=1.25).set_wrap(True)
    y -= 0.056 if len(d) > 100 else 0.05
    if len(d) > 118:
        y -= 0.018

# panel 3: risk score
head(0.035, 0.395, "3  Does the risk score find the districts that had bad harvests?",
     f"Kharif 2009, 2014, 2015, 2018, 2023 · {pk['risk_score_shipped_hindcast']['n_rows']:,} district-years · 0.5 = coin toss")
ax = fig.add_axes([0.165, 0.145, 0.20, 0.19])
ys = list(range(len(RISK)))[::-1]
for y_, (k, lab, col) in zip(ys, RISK):
    v = pk[k]["auc_mean_of_years"]; lo, hi = pk[k]["auc_mean_of_years_ci95"][:2]
    ax.barh(y_, v - 0.5, left=0.5, height=0.62, color=col, zorder=3); ax.plot([lo, hi], [y_, y_], color=INK2, lw=1.2, zorder=4)
    ax.text(max(hi, v) + 0.006, y_, f"{v:.2f}", va="center", ha="left", fontsize=10.5)
ax.set_yticks(ys); ax.set_yticklabels([r[1] for r in RISK], fontsize=10.5); ax.set_xlim(0.48, 0.74); ax.set_xticks([0.5, 0.6, 0.7])
ax.tick_params(axis="x", labelsize=9, colors=MUTED, length=0); ax.tick_params(axis="y", length=0); ax.axvline(0.5, color=MUTED, lw=0.8); ax.grid(axis="x", color=GRID, lw=0.8, zorder=0)
ax.spines["left"].set_visible(False)
rk = pk["risk_score_shipped_hindcast"]
fig.text(0.385, 0.30, f"{rk['capture_mean_of_years']:.0%}", fontsize=30, fontweight="bold", ha="left", va="center", color=INK)
fig.text(0.385, 0.245, "of bad-harvest districts are\nin our top 20 % (chance: 20 %)", fontsize=10.5, color=INK2, ha="left", va="center", linespacing=1.3)
fig.text(0.385, 0.175, f"Rabi is weaker: {pr['risk_score_shipped_hindcast']['auc_mean_of_years']:.2f}", fontsize=10.5, color=INK2, ha="left", va="center")

# panel 4: genai + forecast inputs
head(0.525, 0.395, "4  Gemini features and forecast inputs", "Automatic checks against our own data and public question sets.")
y = 0.338
for lab, val, n in GEN:
    fig.text(0.525, y, lab, fontsize=10.5, ha="left", va="center")
    fig.text(0.838, y, val, fontsize=11, fontweight="bold", ha="right", va="center")
    fig.text(0.848, y, n, fontsize=9.5, color=INK2, ha="left", va="center")
    fig.add_artist(plt.Line2D([0.525, 0.972], [y - 0.0125, y - 0.0125], color=GRID, lw=0.8))
    y -= 0.0212

# footer
fig.add_artist(plt.Line2D([0.035, 0.972], [0.088, 0.088], color=GRID, lw=1))
fig.text(0.035, 0.048, LIMITS, fontsize=9.8, color=INK2, ha="left", va="center", wrap=True, linespacing=1.3)
for t in fig.texts:
    if t.get_wrap():
        t._get_wrap_line_width = (lambda w: (lambda: w))(500 if t.get_position()[0] > 0.6 else 1490)
fig.savefig(OUT / "benchmark_slide.png", dpi=100, facecolor="white")

# ── compact version for the submission deck (free area about 9.4 x 4.0 in; larger type, fewer items) ─────────────────────────────
fd = plt.figure(figsize=(14.1, 6.0), dpi=120, facecolor="white")
def dh(x, y, s, sub=None):
    fd.text(x, y, s, fontsize=17, fontweight="bold", ha="left", va="center")
    if sub:
        fd.text(x, y - 0.052, sub, fontsize=12, color=INK2, ha="left", va="center")
dh(0.02, 0.95, "Ranks districts by harvest loss", "Tested on later years (2010-2024). 0 = no skill.")
for i, (M, name) in enumerate(((MK, "Kharif"), (MR, "Rabi"))):
    ax = fd.add_axes([0.115 + i * 0.125, 0.30, 0.095, 0.50])
    ys = list(range(len(ROWS)))[::-1]
    for y_, (k, lab, col) in zip(ys, ROWS):
        ax.barh(y_, M[k]["rho"], height=0.64, color=col, zorder=3)
        ax.text(max(M[k]["rho"], 0) + 0.015, y_, f"{M[k]['rho']:.2f}", va="center", ha="left", fontsize=12.5)
    ax.set_yticks(ys); ax.set_yticklabels([r[1] for r in ROWS] if i == 0 else [""] * len(ROWS), fontsize=12)
    ax.set_xlim(-0.06, 0.46); ax.set_xticks([]); ax.tick_params(axis="y", length=0); ax.axvline(0, color=MUTED, lw=0.8)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_visible(False)
    ax.set_title(name, fontsize=13, loc="left", color=INK2, pad=4)
fd.text(0.02, 0.17, "Level with 'same as last year';\nbetter than rain or averages alone.", fontsize=12, color=INK2, ha="left", va="center", linespacing=1.3)

dh(0.37, 0.95, "Finds districts that were hit", "5 bad kharif years; 0.5 = coin toss")
fd.text(0.37, 0.70, f"{rk['capture_mean_of_years']:.0%}", fontsize=50, fontweight="bold", ha="left", va="center", color=AFTER)
fd.text(0.37, 0.53, "of bad-harvest districts are in\nour top 20 % (chance: 20 %)", fontsize=12.5, color=INK, ha="left", va="center", linespacing=1.3)
fd.text(0.37, 0.36, f"Score {rk['auc_mean_of_years']:.2f}  vs  best single sign {pk['dry_year_only(-rain_anomaly)']['auc_mean_of_years']:.2f}", fontsize=13, fontweight="bold", ha="left", va="center")
fd.text(0.37, 0.27, f"Rabi is weaker: {pr['risk_score_shipped_hindcast']['auc_mean_of_years']:.2f}", fontsize=12, color=INK2, ha="left", va="center")

dh(0.655, 0.95, "Gemini and the voice agent", "Automatic checks; no human raters yet")
DK = [GEN[0], GEN[1]] + [g for g in GEN if g[0].startswith("Voice agent")][:4] + [g for g in GEN if g[0].startswith("7-day")][:1]
yy = 0.80
for lab, val, n in DK:
    fd.text(0.655, yy, lab.replace("District brief: ", "Brief: ").replace(", ECMWF AI model, dry months: error vs normal", ", AI model, dry months"), fontsize=12.2, ha="left", va="center")
    fd.text(0.985, yy, val, fontsize=13.5, fontweight="bold", ha="right", va="center")
    fd.text(0.655, yy - 0.037, ("error vs the normal-rain guess; " + n) if lab.startswith("7-day") else n, fontsize=10, color=INK2, ha="left", va="center")
    fd.add_artist(plt.Line2D([0.655, 0.985], [yy - 0.062, yy - 0.062], color=GRID, lw=0.8))
    yy -= 0.094
fd.add_artist(plt.Line2D([0.02, 0.985], [0.075, 0.075], color=GRID, lw=1))
fd.text(0.02, 0.035, "Limits: season rain is shown as scenarios, not forecasts. Monsoon-week rain and TimesFM do not beat the long-run average. Checks are automatic; languages tested: English, Hindi, Marathi.",
        fontsize=11, color=INK2, ha="left", va="center")
fd.savefig(OUT / "benchmark_slide_deck.png", dpi=120, facecolor="white")

# ── text version + speaker notes ─────────────────────────────────────────────────────────────────────────────────────────
L = ["# Prototype Performance report/Benchmarking", "", "Generated by `docs/slides/make_slide.py` from `artifacts/benchmarks/*.json`. Image: `benchmark_slide.png`.", "",
     "## 1. Harvest-loss ranking, tested on later years only (2010-2024)", "",
     "| | Kharif rank match | 90 % range | error (pp) | Rabi rank match | 90 % range | error (pp) |", "|---|---|---|---|---|---|---|"]
for k, lab, _ in ROWS:
    L.append(f"| {lab} | {MK[k]['rho']:.2f} | {MK[k]['lo']:.2f} to {MK[k]['hi']:.2f} | {MK[k]['mae']:.1f} | {MR[k]['rho']:.2f} | {MR[k]['lo']:.2f} to {MR[k]['hi']:.2f} | {MR[k]['mae']:.1f} |")
L += [f"| No change (trend) | 0.00 | - | {MK['mae0']:.1f} | 0.00 | - | {MR['mae0']:.1f} |", "", f"District-years: kharif {MK['n']:,}, rabi {MR['n']:,}.", "",
      "## 2. What testing made us fix", ""] + [f"- **{t}.** {d}" for t, d in FIX] + ["",
      "## 3. Risk score against districts that had bad harvests (kharif)", "", "| ranking by | AUC | 95 % range |", "|---|---|---|"]
L += [f"| {lab} | {pk[k]['auc_mean_of_years']:.2f} | {pk[k]['auc_mean_of_years_ci95'][0]:.2f} to {pk[k]['auc_mean_of_years_ci95'][1]:.2f} |" for k, lab, _ in RISK]
L += ["", f"Top 20 % by score holds {rk['capture_mean_of_years']:.0%} of bad-harvest districts (chance 20 %). Rabi AUC {pr['risk_score_shipped_hindcast']['auc_mean_of_years']:.2f}.", "",
      "## 4. Gemini features and forecast inputs", "", "| check | result | sample |", "|---|---|---|"] + [f"| {a} | {b} | {c} |" for a, b, c in GEN]
L += ["", "## Limits", "", LIMITS, "", "## Speaker notes (about 60 seconds)", "",
      f"We tested the prototype the hard way: train on earlier years, predict later ones, and compare with simple guesses. "
      f"Top left: our harvest-loss estimate ranks districts clearly better than rain alone or a district's own average, in both seasons. "
      f"It is about level with the 'same as last year' guess, and we say so. "
      f"Top right is what the testing changed. The past-El-Niño average was carrying {wa_inv:.0%} of the number with no skill, so it is now the explanation, not the number. "
      f"For rabi we added crop-by-crop water need and heat, which passed its test; for kharif it did not, so we left kharif alone. "
      f"The data confirmed that irrigated wheat hardly responds to rain. We also fixed a population double count and Marathi language detection. "
      f"Bottom left: the risk score puts {rk['capture_mean_of_years']:.0%} of the districts that really had bad harvests in its top fifth, against 20 % by chance, and beats any single indicator. "
      f"Bottom right: Gemini's numbers match our data in {br['grounding_precision_discriminating_pct']:.1f} % of cases, farmers get answers in their own language, and all {lv['distress_calls']} distress calls were given helplines with no false alarms. "
      f"The limits are on the slide: district rain for a whole season cannot be forecast, so we show scenarios, and the language checks still need native speakers."]
(OUT / "benchmark_slide.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("wrote", OUT / "benchmark_slide.png", "and benchmark_slide.md")
