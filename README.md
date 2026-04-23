# Chess Analyses

Self-hosted web app that gives a chess.com-style deep analysis for any chess.com
game. Paste a shareable URL (or a PGN), pick a depth, and get:

- Move-by-move classification (best / excellent / good / inaccuracy / mistake / blunder / book)
- Stockfish evaluation bar + live eval graph
- Best move arrow on the board
- Top 3 engine lines for every move
- Per-side accuracy (Lichess formula)
- ECO opening detection
- Key moments list (biggest swings)
- Analyses persisted so re-opening the same game is instant

Runs as a single Docker container. SQLite lives on a mounted volume.

## Quick start (Docker)

```bash
docker compose up --build
# then visit http://localhost:8000
```

Data persists in the `chess_data` volume:

```bash
docker volume inspect chess_analyses_chess_data
```

### Networking note

The shipped `docker-compose.yml` uses `network_mode: host` by default.

Reason: on some Linux setups (VPN active, strict nftables/iptables, or
Docker bridge forwarding disabled) TCP egress from the default docker
bridge to external hosts is silently dropped. chess.com fetches time
out. Host network mode sidesteps the docker bridge entirely — the app
listens on port 8000 on the host directly.

If you need isolated container networking, drop `network_mode: host` and
restore the `ports: ["8000:8000"]` mapping. If chess.com fetches then
time out, hit `GET /api/debug/network` from inside the container to see
whether DNS or TCP egress is the failure.

## Configuration

All settings are env vars; defaults shown.

| Env                | Default                    | Description                                  |
|--------------------|----------------------------|----------------------------------------------|
| `DATA_DIR`         | `/data`                    | Where `chess.db` is written                  |
| `STOCKFISH_PATH`   | `/usr/games/stockfish`     | Path to the Stockfish binary                 |
| `ENGINE_POOL_SIZE` | `2`                        | Concurrent analysis jobs                     |
| `ENGINE_THREADS`   | `2`                        | UCI `Threads` per engine                     |
| `ENGINE_HASH_MB`   | `128`                      | UCI `Hash` (MiB) per engine                  |
| `FRONTEND_DIST`    | `/app/frontend_dist`       | Built SPA location                           |
| `CORS_ORIGINS`     | `[]`                       | JSON array of allowed dev origins            |

### Depth presets

| Preset    | Stockfish depth | Approx time per 40-move game |
|-----------|-----------------|------------------------------|
| fast      | 14              | ~40 s                        |
| balanced  | 18              | ~2 min                       |
| deep      | 22              | ~8 min                       |

## Running without Docker

```bash
# Backend
cd backend
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload

# Frontend (separate terminal)
cd frontend
npm install
npm run dev   # proxies /api → localhost:8000
```

Stockfish must be on your `PATH` (or set `STOCKFISH_PATH`). On Debian/Ubuntu:

```bash
sudo apt install stockfish
```

## Tests

```bash
cd backend
.venv/bin/pytest
```

## Architecture

```
┌────────────────────┐   HTTP + SSE   ┌──────────────────────┐
│ React SPA (Vite)   │ ─────────────▶ │ FastAPI (Python)     │
│  /          landing│                │  chess.com fetch     │
│  /game/:id  view   │                │  python-chess / PGN  │
└────────────────────┘                │  Stockfish UCI pool  │
                                      │  SQLite storage      │
                                      └──────────────────────┘
```

- Backend: FastAPI, `python-chess`, Stockfish subprocess pool, SQLModel on SQLite.
- Frontend: React 18 + Vite + TypeScript + Tailwind + Zustand + react-chessboard + recharts.
- Analysis progress streams to the browser over Server-Sent Events.

See `docs/superpowers/specs/2026-04-23-chess-analyses-design.md` for the full spec.

## API

| Method | Path                          | Description                          |
|--------|-------------------------------|--------------------------------------|
| POST   | `/api/analyze`                | Start analysis (returns job_id or cached game_id) |
| GET    | `/api/analyze/{job}/stream`   | SSE progress + completion            |
| GET    | `/api/games`                  | Recent analyses                      |
| GET    | `/api/games/{id}`             | Full analysis JSON                   |
| GET    | `/api/health`                 | Health (including engine status)     |

## Roadmap

- Lichess + OTB import (PGN paste covers most cases today)
- Accounts + private libraries
- Coach-style annotations
- Brilliant / great move heuristics

## License

MIT
