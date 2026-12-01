# Handoff: evaluation + benchmarking run (moving from Mac to the Windows PC, 1 Dec 2026)

Start the new Claude Code session in the project folder and tell it: "Read docs/HANDOFF_EVAL.md and docs/EVAL_PLAN.md
and continue the run." Everything it needs is in these two files plus the repo.

## Rules (unchanged)
- Follow `docs/EVAL_PLAN.md` literally: pre-registered gates, never change thresholds after seeing results.
- Never delete files or data. Commit and push as the user (`git -c user.name=mesaketk -c user.email=54958582+mesaketk@users.noreply.github.com`),
  no Claude co-author line. Never commit or print `.env` or `aibuildercup-*.json`.
- Model preference: plan in the main thread, execute heavy pieces with Sonnet subagents.

## State at handoff
| Plan part | Status | Files |
|---|---|---|
| §5 risk score, §6 rain outlook, §8 data checks (agent C) | **Done** | `pipeline/14_bench_risk_rain.py`, `pipeline/15_data_checks.py`, `artifacts/benchmarks/{risk_score,rain_outlook,data_checks}.json`, `artifacts/reports/14_bench_risk_rain.md`, `15_data_checks.md` |
| §7 GenAI (agent D) incl. §7d agri Q&A | **Running on the Mac at handoff** (light: API calls). If its outputs below are missing or incomplete on the Windows PC, re-run `python -m api.scripts.eval_genai` (responses are cached in `artifacts/benchmarks/genai_cache/`; copy that folder). | `api/scripts/eval_genai.py`, `artifacts/benchmarks/genai_*.json`, `artifacts/reports/genai_eval.md` |
| §2/§4 yield benchmarks + ensemble stacking (agent A) | **Stopped before finishing**: script written (`pipeline/11_bench_yield.py`, untested end to end), no outputs. Next: run it, fix errors, self-check that shipped LOYO metrics reproduce (kharif LGBM rho ~0.31 / MAE ~16.1; rabi 0.324 / 17.39), write `artifacts/benchmarks/yield_{kharif,rabi}.json` + `artifacts/reports/11_bench_yield.md`. |
| §3 crop-specific water/heat model CropWX (agent B) | **Stopped mid-run** (the heavy part: LightGBM forward-chaining, ~8 cores). Features built: `artifacts/cropwx_crop_year.parquet`, `cropwx_district_year.parquet`; partial `artifacts/benchmarks/cropwx_rabi.json`, `artifacts/reports/13_cropwx.md` and `cropwx_scenario_rows.parquet` exist but may be from an incomplete run — treat as unverified. Next: re-run `pipeline/12_cropwx_features.py` then `pipeline/13_cropwx_model.py` (both seasons), apply the §3 gate literally. |
| Integration (main thread) | Not started | gates → `04b`/`04_risk`, rerun `04b` (kharif, rabi) → `04_risk` → `06_export` → `06b_history`; snapshot first to `artifacts/_v7_pre_eval/` |
| Report + slide | Not started | `docs/BENCHMARKS.md`, `docs/slides/benchmark_slide.png` (16:9, title "Prototype Performance report/Benchmarking", white, matching the deck), `docs/slides/benchmark_slide.md` (table + speaker notes). Every number from `artifacts/benchmarks/*.json`. |

## Results so far (agent C)
- Risk score hindcast: kharif mean AUC 0.68 [0.66, 0.70] for bad-year districts (≤ −10 %), capture of bad districts in
  the top 20 % 0.33 (chance 0.20), lift 2.7; beats rainfed share (0.52), stunting (0.60), random. Not fully
  out-of-sample (kharif β fit on all years, actual rain used as "forecast"); with the LOYO shock AUC 0.66.
  Rabi mean AUC 0.60, not better than the heat indicator alone.
- Weight robustness (±25 %): Kendall τ ~0.86, Act-now Jaccard ~0.81–0.84.
- Rain outlook (perfect ENSO phase): almost no district skill (JJAS ρ 0.07, RPSS +0.015 ns; OND none). Present rain
  numbers as scenarios, not forecasts.
- Data checks 13/14 pass. Real bug: 26 split-child districts are double counted in population (~2 % inflation);
  recommended fix in `pipeline/03c_impute.py` — verify and fix in integration under the usual rules.

## Also open from earlier
- Live voice distress flow: user is testing on a phone.
- NREGA v8 is live (see `docs/RISK_MODEL.md` §12).

## What must be copied to the Windows PC (not in git)
- `data/raw/` (2.2 GB) — the raw datasets.
- `artifacts/` untracked files: `_rain_v7.pkl`, `_v6_baseline/`, `_nrega_raw.json`, `_nrega_pages/`, `cropwx_*.parquet`,
  `benchmarks/` (incl. `genai_cache/`), and the large caches `_climate_cache/`, `_gee_cache/`, `_audio_cache/`,
  `_advisory_cache.json`, `_district_month_rain.parquet`, `_imd_grid_lgd.parquet`, `_ml_*` (whatever `git status --ignored` lists).
- Secrets, by a private channel only (never git, chat or email): `.env` and the `aibuildercup-*.json` service-account
  file (needed for Gemini/Vertex calls and deploys).

## Windows setup (recommended: WSL2 Ubuntu, because `deploy/deploy.sh` and the pipeline assume bash)
1. `wsl --install -d Ubuntu`, then inside Ubuntu: Python 3.11 (or Miniconda) with `pip install -r api/requirements-dev.txt`
   plus `lightgbm pandas numpy scipy pyarrow shapely`; Node 20 for `web/`; Google Cloud SDK and Docker Desktop (WSL backend) for deploys.
2. `git clone https://github.com/mesaketk/annadrishti.git`, copy the untracked files above into the same paths.
3. Install Claude Code (desktop app or CLI) on the PC and open the folder (inside WSL, keep the repo on the Linux
   filesystem, e.g. `~/annadrishti`, not `/mnt/c`, for speed).
4. Smoke test: `cd api && python -m pytest -q` (105 pass), `cd web && npm i && npm run build`.
