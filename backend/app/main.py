"""FastAPI application entrypoint."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from .config import get_settings
from .engine import EnginePool
from .jobs import JobRegistry
from .routes import create_router
from .storage import Storage

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)


def _build_app() -> FastAPI:
    settings = get_settings()
    storage = Storage(settings.db_path)
    jobs = JobRegistry()
    engine_pool = EnginePool(
        stockfish_path=settings.stockfish_path,
        size=settings.engine_pool_size,
        threads=settings.engine_threads,
        hash_mb=settings.engine_hash_mb,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        log.info("chess-analyses starting: build=tcn-decoder data_dir=%s stockfish=%s",
                 settings.data_dir, settings.stockfish_path)
        try:
            await engine_pool.start()
        except Exception:  # noqa: BLE001
            log.exception("engine pool failed to start — /api/health will report down")
        yield
        log.info("shutting down")
        await engine_pool.stop()

    app = FastAPI(title="chess-analyses", version="0.1.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(create_router(storage=storage, jobs=jobs, engine_pool=engine_pool))

    # Serve frontend SPA if the dist directory exists.
    if settings.frontend_dist.exists():
        dist = settings.frontend_dist

        app.mount(
            "/assets",
            StaticFiles(directory=dist / "assets"),
            name="assets",
        )

        @app.get("/{path:path}", include_in_schema=False)
        async def spa_fallback(path: str):
            # Let API routes through (already matched above).
            candidate = dist / path
            if path and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(dist / "index.html")

    return app


app = _build_app()
