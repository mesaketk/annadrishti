# AnnaDrishti: notes for Claude Code

A climate-informed early-warning system for food security across India's 753 districts. It was built for the Google Cloud AI Builder Cup 2026. See `README.md` for the full overview.

## Current task: evaluation, method fixes and benchmark slide (resume)

**Read `docs/HANDOFF_EVAL.md` first and continue from its "What to do now" list.** It is the complete brief for
this run (the earlier conversation did not move with the project). The plan with pre-registered gates is
`docs/EVAL_PLAN.md`. The UI redesign is done (`design/HANDOFF.md` is background only).

## Layout

- `pipeline/`: Python data pipeline that writes `artifacts/`.
- `api/`: FastAPI. `main.py` holds the routes; `llm.py` holds Gemini chat, advisory and TTS.
- `web/`: React 18 + Vite + Tailwind + MapLibre + Recharts + zustand.
  - Routes: `/farmer`, `/officer`, `/planner` (`src/lib/route.ts`).
  - Colour roles come from `src/m3.css`, mirrored in `src/lib/m3.ts`. The new theme overrides them.
- `docs/`: concept, schema, risk model, pitch.
- `design/`: the redesign spec (read-only reference).

## Commands

- Web: `cd web && npm i && npm run build`. Dev server: `npm run dev` on port 5173.
- API: `MOCK_LLM=1 uvicorn api.main:app --port 8080`. This serves `web/dist` and `/api`.
- Don't run `npm run m3` after the theme is applied; it overwrites `src/lib/m3.ts`.

## Rules

- **Never delete files or data.** Stop using old code rather than removing it.
- Keep the API backward compatible. Add endpoints; don't change existing response shapes.
- Numbers on screen come from `artifacts/` through the API. Never hard-code them, and never let the LLM generate them.
- Never commit or print `.env` or `aibuildercup-*.json`.
