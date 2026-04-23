# Chess Analyses — Design Spec

**Date:** 2026-04-23
**Status:** Approved

## Overview

Self-hosted web app that analyzes chess games. User pastes a chess.com game URL (or raw PGN), backend fetches the game, Stockfish analyzes every move, frontend renders an interactive board, evaluation graph, move classifications, principal variation lines, and key moments. Results persist in SQLite so re-visiting a game returns instantly. Ships as a single Docker container.

## Goals

1. Analyze a complete chess.com game end-to-end from a shareable URL.
2. Render chess.com-style analysis UI: classified moves, eval bar, eval graph, PV lines, key moments, per-side accuracy.
3. Stream progress during analysis via SSE (user sees live updates).
4. Cache analyses keyed by `(pgn_hash, depth)` so identical requests are instant.
5. Run as one Docker container with one mounted volume.

## Non-Goals

- User accounts / auth.
- Coach-style natural language comments ("you missed a fork").
- Brilliant/great move detection heuristics.
- Non-chess.com platforms at launch (PGN paste is the fallback for now).
- Real-time game following.

## Architecture

```
┌───────────────────────┐       HTTP + SSE        ┌────────────────────────┐
│  React SPA (Vite)     │ ◀────────────────────▶ │  FastAPI (Python 3.12) │
│  - Landing            │                         │  - Routes              │
│  - Game view          │                         │  - Job registry        │
└───────────────────────┘                         │  - Static file server  │
                                                  └────────────┬───────────┘
                                                               │
                                        ┌──────────────────────┼──────────────────────┐
                                        ▼                      ▼                      ▼
                                ┌───────────────┐     ┌────────────────┐    ┌───────────────┐
                                │ Stockfish     │     │ SQLite (/data) │    │ chess.com API │
                                │ (subprocess   │     │ games table    │    │ (HTTPS fetch) │
                                │  pool, UCI)   │     │                │    │               │
                                └───────────────┘     └────────────────┘    └───────────────┘
```

Single multi-stage Docker image. Frontend built to static `dist/`, served by FastAPI `StaticFiles`. SQLite file lives on `/data` volume. Stockfish binary installed via apt.

## Backend Modules (`backend/app/`)

| File | Responsibility |
|------|---------------|
| `main.py` | FastAPI app. Mounts routes, static frontend, CORS. |
| `config.py` | Settings via `pydantic-settings`. Reads env: `DATA_DIR`, `STOCKFISH_PATH`, `ENGINE_THREADS`, `ENGINE_HASH_MB`. |
| `chesscom.py` | Parses chess.com URLs (live/daily/tournament formats). Fetches PGN via `api.chess.com/pub/game/{id}` or monthly archive lookup. |
| `pgn_parser.py` | Thin wrapper over `python-chess` that converts PGN string → `{headers, moves:[{san, uci, fen_before, fen_after}]}`. |
| `engine.py` | Async Stockfish pool. `analyze_position(fen, depth, multipv=3) -> [{score_cp, mate, pv_san, pv_uci, best_move}]`. One engine per pool slot, reused across positions. |
| `classifier.py` | Pure function: `(eval_before, eval_after, side_to_move, best_eval) -> classification`. Returns one of: `best, excellent, good, inaccuracy, mistake, blunder, book`. Uses centipawn-loss thresholds with mate-score handling. |
| `opening.py` | Loads bundled `eco.tsv` (Lichess opening book). Matches longest SAN prefix → `{eco, name}`. |
| `analyzer.py` | Orchestrates a full-game analysis. Async generator yielding events: `start`, `move_progress(ply, total)`, `move_done(ply, analysis)`, `complete(full_analysis)`, `error(msg)`. Caller consumes events and pushes to SSE. |
| `accuracy.py` | Per-side accuracy % from per-move CP-loss. Uses Lichess-style formula: `103.1668 * exp(-0.04354 * cpl) - 3.1669`, clamped 0–100, mean per side. |
| `storage.py` | SQLite via SQLModel. Schema and queries. |
| `jobs.py` | In-memory `dict[job_id, Job]`. `Job` holds `asyncio.Queue` of SSE events + status. Background task runs analyzer, pushes events, terminal event closes queue. |
| `routes.py` | All API handlers. |

## Data Model

```sql
CREATE TABLE games (
  id               TEXT PRIMARY KEY,        -- short random id (e.g. nanoid 10)
  pgn_hash         TEXT NOT NULL,           -- sha256(pgn + "|" + depth)
  source_url       TEXT,                    -- original chess.com URL if provided
  pgn              TEXT NOT NULL,
  white            TEXT,
  black            TEXT,
  white_rating     INTEGER,
  black_rating     INTEGER,
  result           TEXT,                    -- "1-0" / "0-1" / "1/2-1/2" / "*"
  time_control     TEXT,
  eco              TEXT,
  opening_name     TEXT,
  depth            INTEGER NOT NULL,
  accuracy_white   REAL,
  accuracy_black   REAL,
  analysis_json    TEXT NOT NULL,           -- full per-move analysis
  created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX idx_games_hash ON games(pgn_hash);
CREATE INDEX idx_games_created ON games(created_at DESC);
```

## Analysis JSON Shape

```json
{
  "headers": {"White":"...", "Black":"...", "Result":"1-0", ...},
  "opening": {"eco":"C50", "name":"Italian Game"},
  "accuracy": {"white": 91.2, "black": 84.5},
  "moves": [
    {
      "ply": 1,
      "san": "e4",
      "uci": "e2e4",
      "fen_before": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
      "fen_after":  "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1",
      "eval_before": {"cp": 20, "mate": null},
      "eval_after":  {"cp": 25, "mate": null},
      "best_move_san": "e4",
      "cp_loss": 0,
      "classification": "book",
      "pv": [
        {"line_san": ["e4","e5","Nf3"], "line_uci": ["e2e4","e7e5","g1f3"], "eval": {"cp":25,"mate":null}},
        {"line_san": ["d4","d5","c4"],  "line_uci": [...], "eval": {"cp":18,"mate":null}},
        {"line_san": ["c4","e5","Nc3"], "line_uci": [...], "eval": {"cp":15,"mate":null}}
      ]
    }
  ],
  "key_moments": [
    {"ply": 27, "reason": "blunder", "cp_swing": 450}
  ]
}
```

Evals are from White's perspective (positive = White better). UI flips to side-to-move for display if needed.

## Classification Thresholds

Applied to the side that just moved, using `cp_loss` (how much the position worsened for them vs. engine best):

| Classification | CP loss range | Extra rules |
|----------------|---------------|-------------|
| `book`         | —             | Ply ≤ last book move (via `opening.py` match) |
| `best`         | 0             | Equal to engine first choice |
| `excellent`    | 1–20          | |
| `good`         | 21–50         | |
| `inaccuracy`   | 51–100        | |
| `mistake`      | 101–250       | |
| `blunder`      | > 250         | Or flips sign from winning → losing |

Mate-score edge cases: losing forced mate = blunder; finding forced mate = best.

## Depth Presets

| Preset    | Depth | Approx per-move | Whole game (40 moves) |
|-----------|-------|-----------------|-----------------------|
| fast      | 14    | 0.5–1 s         | ~40 s                 |
| balanced  | 18    | 2–4 s           | ~2 min                |
| deep      | 22    | 8–15 s          | ~8 min                |

Default: `balanced`. MultiPV = 3 for all presets.

## API Routes

```
POST /api/analyze
  body: { source?: "url"|"pgn", url?: string, pgn?: string, depth: "fast"|"balanced"|"deep" }
  200:  { job_id: string, cached: false }
      | { job_id: null, cached: true, game_id: string }
  400:  invalid input
  502:  chess.com fetch failed

GET  /api/analyze/{job_id}/stream   (text/event-stream)
  events: progress, move_done, complete, error
  "progress" data: {ply, total}
  "move_done" data: { ...move analysis object... }
  "complete" data: {game_id}
  "error"    data: {message}
  keepalive: ":" comment every 20s

GET  /api/games
  query: limit=20, offset=0
  200:  [{ id, white, black, result, opening_name, accuracy_white, accuracy_black, created_at }]

GET  /api/games/{id}
  200:  full analysis JSON + headers + metadata
  404:  not found

GET  /api/health
  200:  { status: "ok", engine: "ok"|"down" }
```

Static frontend served from `/` (fallthrough to `index.html` for SPA routing).

## Frontend (`frontend/src/`)

**Stack:** Vite + React 18 + TypeScript + Tailwind + shadcn/ui + Zustand + react-chessboard + chess.js + recharts.

**Routes (react-router):**
- `/` — `Landing.tsx`
- `/game/:id` — `Game.tsx`

**Landing layout:**
- Hero title + one-liner description.
- Card: tabs `URL` / `Paste PGN`. URL input validates chess.com format. Depth radio group (fast/balanced/deep) with short descriptions.
- Submit button: on click, POST `/api/analyze`. If `cached` → navigate `/game/{id}`. Else open SSE, show progress modal, on `complete` navigate `/game/{id}`.
- Below: `Recent Analyses` list (from `/api/games`). Cards show players + ratings, result, opening, accuracy, relative date. Click → `/game/{id}`.

**Game layout (desktop ≥ lg):**
```
┌─────────────────────────────────────────────────────┐
│ Header: White vs Black • Result • Opening • Depth   │
├──────────────────┬──────────────────────────────────┤
│                  │  Move list (scrollable)           │
│    Board         │  1. e4 [book]  e5 [book]          │
│    + eval bar    │  2. Nf3 [best] Nc6 [best]         │
│    + best arrow  │  ...                              │
│                  │  ──────────────                   │
│                  │  Selected move panel:             │
│                  │  - classification pill            │
│                  │  - cp loss                        │
│                  │  - best move suggestion           │
│                  │  - top 3 PV lines (collapsible)   │
├──────────────────┴──────────────────────────────────┤
│  Eval graph (recharts LineChart, click = scrub ply) │
├─────────────────────────────────────────────────────┤
│  Key moments strip (horizontal cards, click jumps)  │
└─────────────────────────────────────────────────────┘
```

Mobile (< lg): stacked, board first, tabs for moves / graph / key moments.

**State (Zustand):**
```ts
{
  game: GameAnalysis | null,
  selectedPly: number,
  setSelectedPly(n): void,
  // keyboard: ←/→ navigate, Home/End jump
}
```

**Classification colors:**
- best: emerald
- excellent: teal
- good: sky
- book: slate
- inaccuracy: amber
- mistake: orange
- blunder: red

Dark theme default, toggle persisted to localStorage.

## Error Handling

| Situation | Handling |
|-----------|----------|
| Invalid chess.com URL | 400 w/ message, frontend highlights input |
| chess.com fetch 404 | 502 "game not found on chess.com" |
| chess.com fetch timeout | Retry 2× with 500ms backoff, then 502 |
| Invalid PGN | 400 "could not parse PGN" |
| Stockfish spawn fail | `/api/health` reports engine down; analyze endpoints 503 |
| Engine crash mid-game | SSE `error` event, job marked failed, no partial row in DB |
| SSE client disconnect | Cancel asyncio task, terminate engine job, free pool slot |
| DB write fail | Log, SSE `error` event, job failed |

## Concurrency

- Engine pool size = `min(ENGINE_POOL_SIZE, cpu_count())`. Default 2.
- Each job acquires a pool slot, analyzes all moves sequentially on one engine (reusing the UCI session for cache benefit).
- Multiple concurrent jobs run on separate slots.
- When pool saturated, jobs queue (FIFO) with `queued` status surfaced via SSE.

## Caching

Before enqueuing a job: compute `pgn_hash = sha256(normalized_pgn + "|" + depth)`. Query DB. If hit, response is `{cached: true, game_id}`, no job created.

`normalized_pgn` strips PGN headers irrelevant to position content (keep only the move text + result) to maximize cache hits across identical games pulled at different times.

## Docker

**Dockerfile (multi-stage):**

```dockerfile
# Stage 1: frontend build
FROM node:20-alpine AS fe
WORKDIR /fe
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: runtime
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends stockfish \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./backend/
COPY --from=fe /fe/dist ./frontend_dist/
ENV DATA_DIR=/data STOCKFISH_PATH=/usr/games/stockfish
VOLUME /data
EXPOSE 8000
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

**docker-compose.yml:**
```yaml
services:
  chess:
    build: .
    ports: ["8000:8000"]
    volumes: ["chess_data:/data"]
    environment:
      - ENGINE_POOL_SIZE=2
      - ENGINE_THREADS=2
      - ENGINE_HASH_MB=128
volumes:
  chess_data:
```

## Testing

**Backend (pytest):**
- `test_classifier.py` — boundary CP losses, mate handling, sign flips.
- `test_chesscom.py` — URL parsing for live/daily/tournament forms (mocked responses).
- `test_pgn_parser.py` — fixture PGNs (short draw, long tactical, game with promotion).
- `test_analyzer.py` — mocked engine returning canned evals, verify event sequence + final JSON shape.
- `test_accuracy.py` — known CP-loss sequences → expected accuracy.
- `test_opening.py` — sample positions resolve to correct ECO.
- `test_storage.py` — insert, fetch, hash-dedupe.

**Frontend (vitest + @testing-library/react):**
- `Landing.test.tsx` — URL validation, submit flow, cached redirect.
- `MoveList.test.tsx` — keyboard nav, classification pills.
- `EvalGraph.test.tsx` — click scrubs `selectedPly`.

No end-to-end tests in v1.

## Repo Layout

```
chess_analyses/
├─ backend/
│  ├─ app/
│  │  ├─ __init__.py
│  │  ├─ main.py
│  │  ├─ config.py
│  │  ├─ routes.py
│  │  ├─ chesscom.py
│  │  ├─ pgn_parser.py
│  │  ├─ engine.py
│  │  ├─ analyzer.py
│  │  ├─ classifier.py
│  │  ├─ accuracy.py
│  │  ├─ opening.py
│  │  ├─ storage.py
│  │  ├─ jobs.py
│  │  └─ data/eco.tsv
│  ├─ tests/
│  └─ requirements.txt
├─ frontend/
│  ├─ src/
│  │  ├─ main.tsx
│  │  ├─ App.tsx
│  │  ├─ routes/{Landing.tsx, Game.tsx}
│  │  ├─ components/
│  │  ├─ lib/api.ts
│  │  ├─ lib/sse.ts
│  │  └─ store.ts
│  ├─ index.html
│  ├─ package.json
│  ├─ vite.config.ts
│  ├─ tailwind.config.js
│  └─ tsconfig.json
├─ docs/superpowers/specs/
├─ Dockerfile
├─ docker-compose.yml
├─ .dockerignore
├─ .gitignore
└─ README.md
```

## Build Sequence

1. Write spec (this doc) + commit.
2. Backend scaffold: `requirements.txt`, `config.py`, `main.py`, stub routes + health.
3. `chesscom.py` with URL parsing + PGN fetcher (unit tested, mocked HTTP).
4. `pgn_parser.py`, `classifier.py`, `accuracy.py`, `opening.py` (pure, heavily unit tested).
5. `engine.py` Stockfish pool + `analyzer.py` orchestrator + `jobs.py` registry.
6. `storage.py` + routes wiring + SSE endpoint.
7. Frontend scaffold: Vite + Tailwind + routing + API client.
8. `Landing.tsx` with form + history list.
9. `Game.tsx` board + move list + eval graph + PV panel + key moments.
10. Dockerfile + compose + `.dockerignore`.
11. README with run / configure instructions.

## Open Questions

None at spec time. Deferred: auth, coach comments, brilliant-move heuristics, multi-platform support (beyond PGN paste).
