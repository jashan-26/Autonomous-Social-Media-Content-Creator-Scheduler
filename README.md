# ASMCC — Autonomous Social Media Content Creator

Free to use. Start creating in seconds.

ASMCC is an editorial-grade social media content creation, RAG memory, and autonomous scheduling platform. Click **Get Started** on the landing page to enter the workspace directly — no sign-up or login required.

---

## Architecture Overview

- **Backend API (`backend/api.py`)**: FastAPI REST server with sliding-window rate limiting and clean separation of routes, services, AI pipeline, and SQLite repository layers.
- **Multi-Step AI Pipeline (`backend/ai/`)**:
  - `pipeline.py`: 4-stage Pydantic-validated Gemini workflow (**Research & Angle → Draft 3 Variants → Rubric Self-Critique & Fact/Safety Guardrails → Final Revision**) with TTL caching and deterministic offline demo mode when no `GEMINI_API_KEY` is present.
  - `platforms.py`: Enforces network-specific limits & formatting (LinkedIn, Instagram, Twitter/X 280-char hard cap, Facebook).
  - `image_builder.py`: Builds no-text visual prompts from the final caption & brand palette, generates 3 distinct image variants + WCAG alt-text, with automatic SVG fallback if Pollinations.ai is offline.
  - `posting_time.py`: Combines audience type, platform heuristics, timezone, and historical `post_metrics` learning with confidence + reasoning.
  - `features.py`: Blog/URL repurposing, 1-click weekly/monthly content plans, niche trends, A/B variant testing, and hashtag/keyword research.
- **RAG Memory (`backend/rag.py`)**: ChromaDB vector store with chunked captions, rich metadata (`user_id`, `platform`, `tone`, `date`, `performance_score`), semantic duplicate detection with fresh angle suggestions, and performance-weighted few-shot retrieval.
- **Scheduler & Publisher (`backend/scheduler.py`, `backend/services/publisher.py`)**: SQLite-backed schedule queue + APScheduler with timezone awareness, exponential-backoff retries, recurring posts (`Daily`/`Weekly`/`Monthly`), publish logs, notifications, and LinkedIn/X OAuth adapters (with mock mode).
- **Web UI (`frontend_web/`)**: React + TypeScript + Vite + Tailwind CSS + Lucide icons featuring high-contrast Light (`#FAFAF7` / `#0E0E0E`) and Dark (`#0E0E0E` / `#FAFAF7`) modes, swappable single-token accents (**Mono + Yellow** / **Mono + Green**), direct routes (`/dashboard`, `/studio`, `/calendar`, `/library`, `/analytics`, `/settings`), `Ctrl+K` command palette, live platform previews, drag-and-drop Month/Week/Day calendar, Content Library with approval workflow & comments, Analytics heatmap, and CSV/PDF export/import.

---

## Setup & Running Locally

### 1. Environment Configuration
Copy `.env.example` to `.env` inside `Autonomous-Social-Media-Content-Creator-Scheduler/`:
```bash
cp .env.example .env
```
Add `GEMINI_API_KEY` for live Gemini generation (without a key, the app runs transparently in deterministic offline demo mode).

### 2. Build Frontend & Run Server
```bash
cd frontend_web
npm install
npm run build
cd ..
uvicorn backend.api:app --reload --port 8000
```
Open **http://127.0.0.1:8000** in your browser. API docs are at **http://127.0.0.1:8000/docs**.

### 3. Run Frontend in Dev Mode (Hot Reload)
In a second terminal:
```bash
cd frontend_web
npm run dev
```
Open **http://localhost:5173** (proxies `/api` requests to FastAPI on port `8000`).

---

## Running Tests & Evaluations

### Unit & Integration Tests
```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

### Prompt Quality Evaluation Harness
```bash
python evals/evaluate_prompts.py
```
Outputs per-platform metrics and pass rates to `evals/results.json`.
