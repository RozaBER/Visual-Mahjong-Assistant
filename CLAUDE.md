# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Mahjong AI Assistant — a real-time Riichi Mahjong analysis tool. A webcam captures the table, YOLO detects tiles, a rule engine computes optimal plays, and an LLM provides natural-language explanations. The UI is in Chinese.

## Repository Layout

- `backend/` — Python FastAPI server (YOLO inference, Riichi analysis, OpenRouter LLM)
- `frontend/` — React + Vite + TypeScript single-page app (camera, ROI drawing, result display)
- `shared-samples/` — Debug sample images
- `ARCHITECTURE_FLOW.md` — Detailed data-flow and architecture documentation
- `.tools/node20/` — Local Node.js 20 runtime (no global Node required)

## Development Commands

### Backend

```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload          # Dev server on :8000
pytest -q                              # Run all tests
pytest tests/test_tile_mapper.py -v    # Run a single test file
```

Requires Python venv at `backend/.venv`. Dependencies in `requirements.txt` and `pyproject.toml`.

### Frontend

```bash
export PATH="/Volumes/Samsung T7/development/majiang/.tools/node20/bin:$PATH"
cd frontend
npm run dev          # Vite dev server on :5173
npm test             # vitest run (single pass)
npm run build        # Production build → dist/
```

### Environment

Both `backend/.env` and `frontend/.env` are needed. Copy from `.env.example` if starting fresh.

Backend env vars (see `config.py` for defaults):
| Variable | Default | Purpose |
|----------|---------|---------|
| `OPENROUTER_API_KEY` | (none) | OpenRouter API key |
| `OPENROUTER_MODEL` | (none) | LLM model identifier |
| `YOLO_CONF_THRESHOLD` | 0.54 | YOLO detection confidence |
| `YOLO_IOU_THRESHOLD` | 0.85 | YOLO NMS IoU threshold |
| `ANALYSIS_INTERVAL_MS` | 1000 | Min interval between analyses |
| `STATE_STABLE_FRAMES` | 2 | Consecutive identical frames before commit |
| `OPENROUTER_TIMEOUT_SECONDS` | 8 | LLM request timeout |
| `LOG_LEVEL` | INFO | Python logging level |

Frontend has one var: `VITE_API_BASE_URL` (defaults to `http://127.0.0.1:8000`).

## Architecture

### Backend (FastAPI)

Entry point: `app.main:create_app()` factory.

**Request flow:** Frame upload → ROI crop → YOLO detect → TileMapper → FrameStabilizer (2-frame commit) → RiichiAdvisor → OpenRouterAdvisor → AnalysisResult.

Key modules:
- `analysis_service.py` — Orchestrator tying all components together
- `yolo_adapter.py` — ONNX Runtime YOLOv8 wrapper; loads `assets/weights.onnx` + `assets/class_names.txt`
- `riichi_advisor.py` — Pure rule-based strategy engine (shanten, ukeire, discard ranking, meld opportunities). Uses the `mahjong` library.
- `openrouter_advisor.py` — LLM call via OpenAI SDK pointed at OpenRouter. Cached per state signature.
- `tile_mapper.py` — Converts YOLO class names (1B, EW, RD...) to Riichi notation (1s, 1z, 7z...). Bamboo→sou, Character→man, Dot→pin.
- `roi.py` — ROI cropper: converts normalized [0,1] ROI boxes to pixel regions on a frame
- `frame_stabilizer.py` — Requires N consecutive identical state signatures before committing
- `session_store.py` — In-memory session state (no database)
- `schemas.py` — Pydantic models for all request/response types
- `config.py` — Settings from `.env` with defaults

API endpoints:
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/health` | Health check |
| POST | `/api/session` | Create session |
| POST | `/api/session/{id}/roi` | Save ROI boxes |
| GET | `/api/session/{id}/state` | Get session state |
| POST | `/api/analyze-frame` | Submit frame (multipart: session_id + image) |
| GET | `/debug/*` | Static file serving for debug snapshots |

### Frontend (React + Vite)

Single-component app in `src/App.tsx` (~542 lines). No router, no state library.

**Data flow:** createSession → camera setup → user draws ROI → continuous loop (capture frame → analyzeFrame API → render results).

Key files:
- `src/App.tsx` — All UI logic: camera, ROI drawing (pointer events), frame capture (hidden canvas → JPEG blob), result rendering
- `src/api.ts` — API client (createSession, saveRoi, getSessionState, analyzeFrame)
- `src/types.ts` — TypeScript types mirroring backend schemas
- `src/styles.css` — Dark theme, CSS variables, glassmorphism, responsive grid

ROI coordinates are normalized to [0,1] range. Three ROI tools: hand, river, melds.

### Testing

Backend tests use pytest with fake adapters (FakeYoloAdapter, FakeOpenRouterAdvisor) and PIL-generated test images. Test files: `test_app_integration.py`, `test_frame_stabilizer.py`, `test_openrouter_advisor.py`, `test_roi_cropper.py`, `test_tile_mapper.py`. Frontend tests use Vitest + Testing Library with mocked api module (`App.test.tsx`).
