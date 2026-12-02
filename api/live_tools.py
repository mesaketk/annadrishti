"""Read-only data tools for the Gemini Live counsellor (docs/SCHEMA_ADDENDUM_R_DRAFT.md).

Every tool returns compact JSON with explicit units, pre-rounded `*_rounded` numbers (the agent must not round or
calculate), a plain-language `say_hint` and, when data is missing, a `note`. All values come from the district record
(`artifacts/districts.json` through `api.data`) or the knowledge base; nothing is computed by a model. `sess` is the
live `Session` (duck-typed: `.d`, `.scenario`, `.ctx`, `.profile`).
"""
from __future__ import annotations

from typing import Any

from . import advice_lines as A
from . import data, knowledge, personalize, seasons, tools

MAX_CROPS = 5
CROP_GROUP = {"rice": "cereals", "wheat": "cereals", "maize": "cereals", "barley": "cereals", "sorghum": "millets",
              "bajra": "millets", "ragi": "millets", "gram": "pulses", "tur": "pulses", "moong": "pulses",
              "urad": "pulses", "lentil": "pulses", "peas": "pulses", "other pulses": "pulses",
              "groundnut": "oilseeds", "soybean": "oilseeds", "rapeseed & mustard": "oilseeds",
              "sesamum": "oilseeds", "sunflower": "oilseeds", "cotton": "cash", "sugarcane": "cash"}
CALL = {"high": ("Act now", "needs attention this season, so it is worth acting early"),
        "medium": ("Watch", "worth keeping an eye on this season"),
        "low": ("Low risk", "looks comfortable this season")}
WORRY_NOTE = "Say it in plain, calm words; pair every concern with what to do."


def _num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _r(x: Any) -> int | None:
    return round(x) if _num(x) else None


def _abs_r(x: Any) -> int | None:
    return max(1, round(abs(x))) if _num(x) else None


def _dir(x: Any, up: str, down: str) -> str | None:
    return None if not _num(x) else (up if x > 0 else down)


def parse_crops(crops: Any, crop: Any = None) -> list[str]:
    """Crop names from a list or comma string (plus a single `crop`), de-duplicated, max 5, original spelling kept."""
    raw: list[str] = []
    for v in (crops, crop):
        if isinstance(v, str):
            raw += [p for p in v.replace(" and ", ",").split(",")]
        elif isinstance(v, (list, tuple)):
            raw += [str(p) for p in v]
    out, seen = [], set()
    for c in raw:
        c = " ".join(c.strip().split())[:40]
        key = (A.canonical_crop(c) or c.lower())
        if c and key not in seen:
            seen.add(key)
            out.append(c)
    return out[:MAX_CROPS]


def _ckey(name: str) -> str:
    return A.canonical_crop(name) or str(name).strip().lower()


def _kind(sess) -> str | None:
    return seasons.season_kind_of(sess.scenario, data.get_kpis()[0])


# ------------------------------------------------------------------ get_crop_facts
def _econ_row(d: dict, key: str) -> dict | None:
    econ = (d.get("crops") or {}).get("economics") or {}
    for grp in ("top", "drought_tolerant"):
        for row in econ.get(grp) or []:
            if isinstance(row, dict) and row.get("crop") and _ckey(row["crop"]) == key:
                return row
    return None


def tool_get_crop_facts(sess, crops: Any = None, crop: Any = None) -> dict:
    d = sess.d
    names = parse_crops(crops, crop) or list((getattr(sess, "profile", None) or {}).get("crops") or [])
    kind = _kind(sess)
    if not names:
        names = personalize.district_top_crops(d, kind)[:3]
    c = d.get("crops") or {}
    out_crops, missing = [], []
    for name in names[:MAX_CROPS]:
        key = _ckey(name)
        item: dict[str, Any] = {"crop": name}
        found_any = False
        by_season: dict[str, Any] = {}
        for sk in ("kharif", "rabi"):
            rows = [x for x in ((c.get("by_season") or {}).get(sk) or {}).get("top") or []
                    if isinstance(x, dict) and x.get("crop")]
            for i, row in enumerate(rows):
                if _ckey(row["crop"]) == key:
                    e: dict[str, Any] = {"rank_in_season": i + 1, "of_season_crops": len(rows)}
                    if _num(row.get("share")):
                        e["area_share_percent"] = round(row["share"] * 100, 1)
                        e["area_share_percent_rounded"] = _r(row["share"] * 100)
                    for k in ("area_ha", "yield_t_ha"):
                        if _num(row.get(k)):
                            e[k] = row[k]
                    if _num(row.get("yield_trend_pct")):
                        e["yield_trend_percent"] = row["yield_trend_pct"]
                    by_season[sk] = e
                    found_any = True
        top_all = [x for x in c.get("top") or [] if isinstance(x, dict) and x.get("crop")]
        item["in_district_main_crops"] = any(_ckey(x["crop"]) == key for x in top_all)
        if by_season:
            item["seasons"] = by_season
        if _num(c.get("irrigated_share")):
            item["district_irrigated_share_percent_rounded"] = _r(c["irrigated_share"] * 100)
            item["irrigated_share_note"] = "district-wide figure, not for this crop alone"
        eco = _econ_row(d, key)
        if eco:
            item["economics"] = {k: eco[k] for k in ("year", "cost_c2_per_ha", "value_per_ha", "margin_per_ha",
                                                    "yield_q_ha", "msp_per_q") if k in eco and eco[k] is not None}
            item["economics_note"] = ("state-level cost of cultivation (C2), rupees per hectare, latest year on file; "
                                      "an indication, not this farm's accounts")
        grp = CROP_GROUP.get(key)
        ys = d.get("yield_sensitivity") or {}
        if grp and _num((ys.get("by_group") or {}).get(grp)):
            item["group"] = grp
            item["group_harvest_change_in_past_el_nino_years_percent"] = ys["by_group"][grp]
        hints = []
        if by_season:
            for sk, e in by_season.items():
                if "area_share_percent_rounded" in e:
                    hints.append(f"{name} is number {e['rank_in_season']} among {sk} crops here, about "
                                 f"{e['area_share_percent_rounded']} percent of the {sk} area")
        elif found_any is False:
            hints.append(f"{name} is not among this district's listed main crops" if not item["in_district_main_crops"]
                         else f"{name} is one of this district's main crops")
        if "economics" in item and _num(item["economics"].get("margin_per_ha")):
            m = item["economics"]["margin_per_ha"]
            hints.append(f"state-level cost data show a {'profit' if m >= 0 else 'loss'} of about {abs(round(m))} "
                         f"rupees per hectare for {name} (indicative)")
        item["say_hint"] = ". ".join(hints) if hints else f"No district numbers for {name}; use general knowledge-base guidance."
        if not by_season and not eco:
            missing.append(name)
        out_crops.append(item)
    out: dict[str, Any] = {"district": d.get("district"), "crops": out_crops,
                           "data_year": c.get("year"), "source": c.get("source")}
    if missing:
        out["note"] = f"No district crop data for: {', '.join(missing)}. Say so and use search_knowledge."
    if len(out_crops) > 1:
        out["compare_hint"] = "Compare the crops one fact at a time (area share, then returns); do not read all numbers."
    return out


# ------------------------------------------------------------------ get_weather_now
def tool_get_weather_now(sess) -> dict:
    d = sess.d
    lv = (d.get("climate") or {}).get("live") or {}
    out: dict[str, Any] = {"district": d.get("district"), "data_as_of": lv.get("as_of")}
    hints = []
    if _num(lv.get("chirps_30d_anom_pct")):
        a = lv["chirps_30d_anom_pct"]
        out["rain_last_30_days"] = {"mm": lv.get("chirps_30d_mm"), "vs_normal_percent": a,
                                   "vs_normal_percent_rounded": _abs_r(a),
                                   "direction": "less than normal" if a < 0 else "more than normal",
                                   "source": "CHIRPS satellite rainfall"}
        hints.append(f"Rain in the last 30 days was about {_abs_r(a)} percent "
                     f"{'less' if a < 0 else 'more'} than normal (satellite estimate)")
    if _num(lv.get("fc_7d_rain_mm")):
        label = lv.get("fc_label") or "indicative"
        fc: dict[str, Any] = {"mm": lv["fc_7d_rain_mm"], "mm_rounded": _r(lv["fc_7d_rain_mm"]), "label": label,
                              "window": lv.get("fc_window"), "issued": lv.get("fc_as_of"),
                              "source": "ECMWF IFS and AIFS open data via Open-Meteo"}
        for k, nm in (("fc_7d_rain_mm_ifs", "ifs_mm"), ("fc_7d_rain_mm_aifs", "aifs_mm")):
            if _num(lv.get(k)):
                fc[nm] = lv[k]
        out["rain_next_7_days"] = fc
        tag = "forecast" if label == "forecast" else "indicative only"
        hints.append(f"Next 7 days: about {lv['fc_7d_rain_mm']} mm of rain in total ({tag}; ECMWF models via Open-Meteo)")
        if label != "forecast":
            out["forecast_caution"] = "Call it indicative, not a firm forecast."
    if _num(lv.get("ndvi_anom")):
        out["vegetation"] = {"vs_normal": "greener than normal" if lv["ndvi_anom"] > 0 else "less green than normal",
                             "anomaly_index": lv["ndvi_anom"]}
        hints.append(f"Crops and vegetation look {out['vegetation']['vs_normal']} (satellite)")
    if _num(lv.get("soilm_anom")):
        out["soil_moisture"] = {"vs_normal": "wetter than normal" if lv["soilm_anom"] > 0 else "drier than normal",
                                "anomaly_index": lv["soilm_anom"]}
        hints.append(f"Soil is {out['soil_moisture']['vs_normal']}")
    if not hints:
        out["note"] = "No live weather data for this district; say it is not available and suggest the IMD / KVK advisory."
    else:
        out["say_hint"] = ". ".join(hints)
    return out


# ------------------------------------------------------------------ get_season_risk
def _rank(d: dict, scenario: str) -> tuple[int | None, int]:
    districts, _ = data.get_districts()
    scored = [(x.get("lgd"), tools._risk(x, scenario).get("score")) for x in districts]
    scored = sorted([t for t in scored if _num(t[1])], key=lambda t: -t[1])
    for i, (lg, _s) in enumerate(scored):
        if lg == d.get("lgd"):
            return i + 1, len(scored)
    return None, len(scored)


def tool_get_season_risk(sess) -> dict:
    d = sess.d
    r = tools._risk(d, sess.scenario)
    out: dict[str, Any] = {"district": d.get("district"), "season": sess.ctx.get("label")}
    if not r:
        out["note"] = "No season outlook for this district; say it is not available and offer the Kisan Call Centre."
        return out
    band = r.get("band")
    if band in CALL:
        out["call"] = CALL[band][0]
        out["say_plain"] = f"{d.get('district')} {CALL[band][1]}"
    if _num(r.get("score")):
        out["score_out_of_100"] = r["score"]
        out["score_rounded"] = _r(r["score"])
    rank, n = _rank(d, sess.scenario)
    if rank:
        out["rank"], out["districts_ranked"] = rank, n
        out["rank_meaning"] = "rank 1 = needs attention most among the ranked districts"
    if _num(r.get("expected_yield_shock_pct")):
        v = r["expected_yield_shock_pct"]
        out["model_expected_harvest_change_percent"] = v
        out["model_expected_harvest_change_rounded"] = _abs_r(v) if abs(v) >= 0.5 else 0
        out["model_direction"] = "lower" if v < 0 else "higher" if v > 0 else "no change"
    if _num(r.get("expected_yield_shock_analog_pct")):
        v = r["expected_yield_shock_analog_pct"]
        out["past_el_nino_years_harvest_change_percent"] = v
        out["past_el_nino_years_rounded"] = _abs_r(v) if abs(v) >= 0.5 else 0
        out["past_el_nino_direction"] = "lower" if v < 0 else "higher" if v > 0 else "no change"
    drivers = [x for x in (r.get("drivers") or []) if isinstance(x, dict) and x.get("label")]
    if drivers:
        out["why_top_reasons"] = [x["label"] for x in drivers[:3]]
    # confidence: read defensively (added by the pipeline); never invent
    conf = r.get("confidence") if isinstance(r.get("confidence"), dict) else None
    if conf:
        cb: dict[str, Any] = {k: conf[k] for k in ("level", "band_stability", "margin", "nearest_line", "side",
                                                   "model_agreement") if conf.get(k) is not None}
        if _num(conf.get("band_stability")):
            cb["band_stability_percent_rounded"] = _r(conf["band_stability"] * 100)
        cb["reasons"] = [str(x) for x in (conf.get("reasons") or [])][:3]
        cb["what_it_means"] = ("How steady the call is when the score's weights are varied, and whether the model and "
                               "the past El Nino average agree. It is NOT the chance of a bad harvest.")
        out["confidence"] = cb
        out["confidence_say_hint"] = (f"Confidence in this call is {conf.get('level')}" +
                                      (f": it stays the same in {cb['band_stability_percent_rounded']} percent of "
                                       f"re-weightings" if "band_stability_percent_rounded" in cb else "") +
                                      ("; the model and past El Nino years differ, so treat the size of the change "
                                       "as a range" if conf.get("model_agreement") == "differ" else ""))
    else:
        out["confidence"] = {"available": False}
        out["confidence_say_hint"] = "Confidence not available for this district; say so honestly."
    kind = _kind(sess)
    try:
        note = (((data.get_kpis()[0].get("confidence_meta") or {}).get("season_note") or {}).get(kind or "") or {})
        if note.get("text"):
            out["how_it_did_in_past_bad_years"] = str(note["text"])
    except Exception:  # noqa: BLE001
        pass
    hint = [out.get("say_plain", "")]
    if "model_expected_harvest_change_rounded" in out:
        hint.append(f"The model expects the harvest about {out['model_expected_harvest_change_rounded']} percent "
                    f"{out['model_direction']} than usual")
    out["say_hint"] = ". ".join(h for h in hint if h)
    out["tone"] = "Do not say 'risk', 'danger' or 'threat'. Explain why in plain words and pair it with what to do."
    return out


# ------------------------------------------------------------------ get_actions
ACTION_LABELS = {  # key -> (plain action, unit, who it is for)
    "seed_bank_ha": ("Keep seed ready for re-sowing or replacement", "hectares", "district plan, helps farmers"),
    "protective_irrigation_ha": ("Protective (life-saving) irrigation at critical stages", "hectares",
                                 "district plan, helps farmers"),
    "mgnrega_persondays": ("Plan MGNREGA work days so families have wages", "person-days", "district plan"),
    "nrega_extra_pd": ("Extra MGNREGA work days for the expected harvest loss", "person-days", "district plan"),
    "pmfby_gap_farmers": ("Bring uninsured farmers into crop insurance (PMFBY)", "farmers", "district plan"),
    "pulses_preposition_t": ("Stock pulses ahead for ration and relief", "tonnes", "district plan"),
    "grain_preposition_t": ("Stock foodgrain ahead for ration and relief", "tonnes", "district plan"),
    "anganwadi_children": ("Reach children under five through anganwadis", "children", "district plan"),
    "women_anaemia_target": ("Reach women with iron and nutrition support", "women", "district plan"),
}


def _derived_why(key: str, r: dict) -> str | None:
    """Only from numbers/labels already in the record (never from knowledge)."""
    parts = []
    if _num(r.get("expected_yield_shock_pct")):
        parts.append(f"the model expects the harvest to change by {r['expected_yield_shock_pct']} percent")
    drivers = [x.get("label") for x in (r.get("drivers") or []) if isinstance(x, dict) and x.get("label")]
    if drivers:
        parts.append(f"main reason: {drivers[0]}")
    return ("This follows from: " + "; ".join(parts) + ".") if parts else None


def tool_get_actions(sess) -> dict:
    d = sess.d
    r = tools._risk(d, sess.scenario)
    out: dict[str, Any] = {"district": d.get("district"), "season": sess.ctx.get("label")}
    acts = r.get("actions") if isinstance(r.get("actions"), dict) else None
    if not acts:
        out["note"] = "No action plan on file for this district and season; offer the Kisan Call Centre or the KVK."
        return out
    why_map = r.get("actions_why") if isinstance(r.get("actions_why"), dict) else {}
    items = []
    for key, (label, unit, who) in ACTION_LABELS.items():
        v = acts.get(key)
        if not _num(v) or v <= 0:
            continue
        w = (why_map.get(key) or {}).get("why") if isinstance(why_map.get(key), dict) else None
        it: dict[str, Any] = {"action": label, "quantity": v, "unit": unit, "for": who}
        if w:
            it["why"] = str(w)
        else:
            dw = _derived_why(key, r)
            if dw:
                it["why"], it["why_source"] = dw, "derived from the district's own numbers"
        items.append(it)
    if acts.get("groundwater_budget_flag"):
        items.append({"action": "Plan the irrigation water as a budget (groundwater is under pressure)",
                      "for": "farmers", **({"why": str((why_map.get("groundwater_budget_flag") or {}).get("why"))}
                                         if isinstance(why_map.get("groundwater_budget_flag"), dict)
                                         and (why_map["groundwater_budget_flag"] or {}).get("why") else {})})
    if acts.get("fodder_flag"):
        items.append({"action": "Secure fodder early for animals", "for": "farmers"})
    out["actions"] = items
    lead = acts.get("lead") if isinstance(acts.get("lead"), dict) else {}
    season = sess.ctx.get("season")
    if lead:
        out["lead_dates"] = {k: v for k, v in lead.items() if not season or k == season} or lead
    if _num(acts.get("priority_rank_state")):
        out["priority_rank_in_state"] = acts["priority_rank_state"]
    out["say_hint"] = ("These are district-level plans; tell the farmer which ones touch them (seed, protective "
                       "irrigation, MGNREGA work, insurance), and give the reason for each.") if items else \
        "No action quantities this season; give the practical steps from search_knowledge."
    if not items:
        out["note"] = "No action quantities above zero for this season."
    return out


# ------------------------------------------------------------------ get_past_years
def tool_get_past_years(sess, crop: Any = None) -> dict:
    d = sess.d
    hc = d.get("hindcast") if isinstance(d.get("hindcast"), dict) else {}
    rows = []
    for yr in sorted(hc):
        h = hc[yr]
        if not isinstance(h, dict):
            continue
        row: dict[str, Any] = {"year": int(yr) if str(yr).isdigit() else yr}
        try:
            hist = data.get_history_year(int(yr))
        except Exception:  # noqa: BLE001
            hist = None
        if isinstance(hist, dict) and (hist.get("enso") or {}).get("phase"):
            row["enso_phase"] = hist["enso"]["phase"]
        ra, yd = h.get("rain_anomaly_pct"), h.get("actual_foodgrain_yield_dev_pct")
        if _num(ra):
            row["rain_vs_normal_percent"] = ra
            row["rain_vs_normal_rounded"] = _abs_r(ra)
            row["rain_direction"] = "less than normal" if ra < 0 else "more than normal"
        if _num(yd):
            row["foodgrain_yield_vs_trend_percent"] = yd
            row["foodgrain_yield_vs_trend_rounded"] = _abs_r(yd)
            row["yield_direction"] = "below trend" if yd < 0 else "above trend"
        if len(row) > 1:
            rows.append(row)
    out: dict[str, Any] = {"district": d.get("district"), "years": rows}
    key = _ckey(crop) if crop else None
    grp = CROP_GROUP.get(key or "")
    ys = d.get("yield_sensitivity") or {}
    if grp and _num((ys.get("by_group") or {}).get(grp)):
        out["crop_group_in_past_el_nino_years"] = {"crop": crop, "group": grp,
                                                  "harvest_change_percent": ys["by_group"][grp],
                                                  "harvest_change_rounded": _abs_r(ys["by_group"][grp])}
    if crop:
        out["crop_note"] = "Yields on file are for all foodgrains together, not per crop."
    if _num(ys.get("foodgrain_elnino_pct")):
        out["foodgrain_in_el_nino_years_percent"] = ys["foodgrain_elnino_pct"]
        out["foodgrain_in_el_nino_years_rounded"] = _abs_r(ys["foodgrain_elnino_pct"])
        out["el_nino_years_counted"] = ys.get("n_elnino_years")
    if not rows and "foodgrain_in_el_nino_years_percent" not in out:
        out["note"] = "No past-year record for this district; say it is not available."
    else:
        bad = [x for x in rows if _num(x.get("foodgrain_yield_vs_trend_percent")) and x["foodgrain_yield_vs_trend_percent"] < -5]
        out["say_hint"] = ("; ".join(f"in {x['year']} rain was {x.get('rain_vs_normal_rounded', '?')} percent "
                                     f"{'less' if x.get('rain_direction', '').startswith('less') else 'more'} than normal and "
                                     f"foodgrain yield was {x['foodgrain_yield_vs_trend_rounded']} percent below trend"
                                     for x in bad[:2]) or "Pick one past year to tell; do not read the table.")
    return out


# ------------------------------------------------------------------ get_water_and_markets
def tool_get_water_and_markets(sess) -> dict:
    d = sess.d
    out: dict[str, Any] = {"district": d.get("district")}
    hints = []
    gw = d.get("groundwater") if isinstance(d.get("groundwater"), dict) else {}
    if gw:
        g = {k: gw[k] for k in ("premonsoon_depth_m", "decline_m_per_yr", "as_of_year", "n_wells") if gw.get(k) is not None}
        if _num(gw.get("stress_idx")):
            g["stress_index_0_to_100"] = _r(gw["stress_idx"] * 100)
        g["source"] = gw.get("source")
        out["groundwater"] = g
        if _num(gw.get("decline_m_per_yr")) and gw["decline_m_per_yr"] > 0:
            hints.append(f"The water table has been falling about {gw['decline_m_per_yr']} metres a year "
                         f"(measured up to {gw.get('as_of_year')}), so ration irrigation")
    mk = d.get("markets") if isinstance(d.get("markets"), dict) else {}
    if mk:
        m: dict[str, Any] = {"crop": mk.get("price_crop")}
        if _num(mk.get("price_elnino_spike_pct")):
            m["price_change_in_past_el_nino_years_percent"] = mk["price_elnino_spike_pct"]
            hints.append(f"In past El Nino years {mk.get('price_crop')} prices in this district moved about "
                         f"{mk['price_elnino_spike_pct']} percent; avoid distress selling at harvest")
        if _num(mk.get("price_volatility_idx")):
            m["price_volatility_index"] = mk["price_volatility_idx"]
        m["source"] = mk.get("source")
        m["note"] = "Historic farm-harvest prices only, no daily mandi prices; check e-NAM or the nearest mandi."
        out["prices"] = m
    fb = d.get("food_balance") if isinstance(d.get("food_balance"), dict) else {}
    if fb:
        f: dict[str, Any] = {}
        if _num(fb.get("self_sufficiency")):
            f["self_sufficiency_ratio"] = fb["self_sufficiency"]
        if _num(fb.get("pds_dependency")):
            f["share_depending_on_pds_percent_rounded"] = _r(fb["pds_dependency"] * 100)
        out["food_balance"] = f
        if f:
            hints.append("Ration (PDS) is part of the household food safety net")
    if not (gw or mk or fb):
        out["note"] = "No groundwater, market or food-balance data for this district; say it is not available."
    else:
        out["say_hint"] = ". ".join(hints)
    return out


# ------------------------------------------------------------------ search_knowledge
def tool_search_knowledge(sess, query: Any = "", crop: Any = None, topic: Any = None) -> dict:
    q = str(query or "").strip()[:200]
    prof_crops = (getattr(sess, "profile", None) or {}).get("crops") or []
    c = crop or (prof_crops[0] if len(prof_crops) == 1 else None)
    hits = knowledge.search(q, c, str(topic) if topic else None, k=4)
    import re as _re
    results = []
    for h in hits:
        p = knowledge.present(h)       # restricted entries (numbers not verified, pesticide doses) never carry digits
        src = h.get("source_title")
        if "caution" in p and src:
            src = _re.sub(r"\([^)]*\)", "", src)                       # no volume/year digits next to a caution
            src = _re.sub(r"[\s,]*\b\d[\d./-]*\b", "", src).strip(" ,-") or "cited source"
        r = {"id": h["id"], "crop": h["crop"], "topic": h["topic"], "stage": h["stage"], "text": p["text"],
             "region": h.get("region") or None, "source": src, "source_url": h.get("source_url") or None,
             "review_status": h["review_status"]}
        if "caution" in p:
            r["caution"] = p["caution"]
        results.append(r)
    out: dict[str, Any] = {"query": q, "results": results}
    if not hits:
        out["note"] = "No matching guidance in the knowledge base; say you are not sure and offer the Kisan Call Centre."
    else:
        out["instruction"] = ("Paraphrase in the farmer's language; say only what the text says, keep numbers as written "
                              "with their conditions, and name the region if the text or 'region' names one (it is not "
                              "advice for the whole country). Never add a dose, date or amount that is not in the text. "
                              "If a result has a 'caution', do not give figures for it: say the exact amount or date "
                              "must come from the KVK or the Kisan Call Centre, and follow the product label for any "
                              "pesticide. If review_status is not 'reviewed', say it is general guidance and the local "
                              "KVK can confirm for their area; name the source briefly if asked.")
    return out


# ------------------------------------------------------------------ remember_farmer
STAGES = ("planning", "sown", "mixed")


def tool_remember_farmer(sess, crops: Any = None, stage: Any = None, water: Any = None, holding: Any = None,
                         worry: Any = None) -> dict:
    prof = dict(getattr(sess, "profile", None) or {})
    names = parse_crops(crops)
    if names:
        prof["crops"] = names
    if isinstance(stage, str) and stage.strip():
        s = stage.strip().lower()
        prof["stage"] = s if s in STAGES else ("sown" if any(w in s for w in ("sown", "sowed", "planted", "already")) else
                                               "planning" if any(w in s for w in ("plan", "will", "going", "not yet")) else s[:30])
    if isinstance(water, str) and water.strip():
        prof["water"] = water.strip()[:60]
        low = water.lower()
        prof["water_class"] = ("irrigated" if any(w in low for w in ("irrigat", "canal", "borewell", "bore well", "well", "drip", "tube", "pump"))
                               and "rainfed" not in low else "rainfed" if "rain" in low else prof.get("water_class"))
        if prof["water_class"] is None:
            prof.pop("water_class")
    if isinstance(holding, str) and holding.strip():
        prof["holding"] = holding.strip()[:40]
    if isinstance(worry, str) and worry.strip():
        prof["worry"] = worry.strip()[:120]
    sess.profile = prof
    missing = [k for k in ("crops", "stage", "water", "holding", "worry") if not prof.get(k)]
    return {"ok": True, "profile": prof, "still_to_ask": missing,
            "instruction": ("Saved. Ask about the next missing item only, one question at a time; if nothing is missing, "
                            "move on to the plan across the crops.")}


def profile_frame(sess) -> dict:
    p = getattr(sess, "profile", None) or {}
    return {"type": "profile", "crops": list(p.get("crops") or []), "stage": p.get("stage"), "water": p.get("water"),
            "holding": p.get("holding"), "worry": p.get("worry")}


DATA_TOOLS = {"get_crop_facts": tool_get_crop_facts, "get_weather_now": tool_get_weather_now,
              "get_season_risk": tool_get_season_risk, "get_actions": tool_get_actions,
              "get_past_years": tool_get_past_years, "get_water_and_markets": tool_get_water_and_markets,
              "search_knowledge": tool_search_knowledge, "remember_farmer": tool_remember_farmer}
ALLOWED_ARGS = {"get_crop_facts": {"crops", "crop"}, "get_weather_now": set(), "get_season_risk": set(),
                "get_actions": set(), "get_past_years": {"crop"}, "get_water_and_markets": set(),
                "search_knowledge": {"query", "crop", "topic"},
                "remember_farmer": {"crops", "stage", "water", "holding", "worry"}}
