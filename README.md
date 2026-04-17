<div align="center">

# 🀄 Mahjong AI Assistant

**Real-time Riichi Mahjong assistant** — webcam detects tiles, AI recommends the best play

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18.3-61DAFB?logo=react&logoColor=white)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-5.3-646CFF?logo=vite&logoColor=white)](https://vitejs.dev/)
[![YOLOv8](https://img.shields.io/badge/YOLOv8-ONNX-00FFFF?logo=opencv&logoColor=white)](https://github.com/ultralytics/ultralytics)

</div>

---

## ✨ Overview

Point a webcam at the table → **YOLOv8** detects the tiles → a rule engine computes **shanten / ukeire / optimal discard** → an **LLM** explains the recommendation in natural language.

| Module | Stack | Role |
|--------|-------|------|
| 🎯 **Backend** | FastAPI + ONNX Runtime | YOLO inference, tile analysis, LLM calls |
| 🎨 **Frontend** | React + Vite + TypeScript | Camera preview, ROI drawing, result display |
| 🧠 **Analysis engine** | `mahjong` (Python) | Riichi shanten / ukeire / discard ranking |
| 💬 **Explanation** | OpenRouter (any LLM) | Natural-language advice |

---

## 📋 Requirements

- **Python** ≥ 3.10 (backend ships with a local `.venv`)
- **Node.js** ≥ 20 (or use the bundled `.tools/node20/`)
- **Webcam** (browser permission required)
- **OpenRouter API key** (optional — only needed for LLM explanations)

---

## 🚀 Quick Start

### 1️⃣ Clone the repo

```bash
git clone https://github.com/RozaBER/Visual-Mahjong-Assistant.git
cd majiang
```

### 2️⃣ Run the backend

```bash
cd backend
python3 -m venv .venv                    # first-time only
source .venv/bin/activate
pip install -r requirements.txt          # first-time only
cp .env.example .env                     # fill in your API key
uvicorn app.main:app --reload            # serves on http://127.0.0.1:8000
```

<details>
<summary>📝 Example <code>backend/.env</code></summary>

```env
OPENROUTER_API_KEY=sk-or-v1-xxxxxxxx
OPENROUTER_MODEL=anthropic/claude-3.5-sonnet
YOLO_CONF_THRESHOLD=0.54
YOLO_IOU_THRESHOLD=0.85
ANALYSIS_INTERVAL_MS=1000
STATE_STABLE_FRAMES=2
LOG_LEVEL=INFO
```
</details>

### 3️⃣ Run the frontend

```bash
# If you don't have a global Node, use the bundled one
export PATH="$PWD/.tools/node20/bin:$PATH"

cd frontend
cp .env.example .env                     # defaults to 127.0.0.1:8000
npm install                              # first-time only
npm run dev                              # serves on http://127.0.0.1:5173
```

### 4️⃣ Use it

1. Open **http://127.0.0.1:5173** in your browser
2. Grant camera access
3. Draw the three ROIs: **hand / river / melds**
4. Sit back and let the AI recommend discards in real time 🎉

---

## 🧪 Testing

**Backend:**

```bash
cd backend && source .venv/bin/activate
pytest -q                                # run all tests
pytest tests/test_tile_mapper.py -v      # run a single test file
```

**Frontend:**

```bash
cd frontend
npm test                                 # vitest single run
npm run build                            # production build → dist/
```

---

## 🏗️ Project Structure

```
majiang/
├── backend/                 # FastAPI backend
│   ├── app/
│   │   ├── main.py                 # app entry
│   │   ├── analysis_service.py     # orchestrator
│   │   ├── yolo_adapter.py         # ONNX YOLOv8 wrapper
│   │   ├── riichi_advisor.py       # rule-based engine
│   │   ├── openrouter_advisor.py   # LLM integration
│   │   ├── tile_mapper.py          # YOLO classes → Riichi notation
│   │   ├── roi.py                  # ROI cropping
│   │   └── frame_stabilizer.py     # frame-stability check
│   ├── assets/
│   │   ├── weights.onnx            # YOLOv8 weights
│   │   └── class_names.txt         # tile class labels
│   └── tests/
├── frontend/                # React + Vite frontend
│   └── src/
│       ├── App.tsx          # main component (camera / ROI / rendering)
│       ├── api.ts           # API client
│       ├── types.ts
│       └── styles.css
├── shared-samples/          # debug sample images
├── ARCHITECTURE_FLOW.md     # architecture & data flow
└── PIPELINE.md              # processing pipeline notes
```

---

## 🔌 API Reference

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/health` | Health check |
| `POST` | `/api/session` | Create a session |
| `POST` | `/api/session/{id}/roi` | Save ROI boxes |
| `GET` | `/api/session/{id}/state` | Get session state |
| `POST` | `/api/analyze-frame` | Upload a frame for analysis |
| `GET` | `/debug/*` | Debug snapshots |

---

## 🎯 Features

- ✅ Live single-camera preview
- ✅ Manual ROI drawing for hand / river / melds
- ✅ Automatic frame capture every second
- ✅ Two-frame stability check (debounce) before committing state
- ✅ Shanten, ukeire, and recommended discard
- ✅ LLM-powered natural-language explanation (OpenRouter)
- ✅ Debug snapshot viewer

---

## 📚 Further Reading

- [`ARCHITECTURE_FLOW.md`](./ARCHITECTURE_FLOW.md) — data flow and architecture
- [`PIPELINE.md`](./PIPELINE.md) — processing pipeline
- [`CLAUDE.md`](./CLAUDE.md) — Claude Code development guide

---

## 📄 License

MIT
