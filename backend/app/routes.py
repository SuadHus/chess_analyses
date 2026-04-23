"""HTTP routes for the chess-analyses API."""
from __future__ import annotations

import asyncio
import json
import logging
import socket
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from nanoid import generate as nano_generate
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from . import chesscom as chesscom_mod
from .analyzer import DEPTH_PRESETS, analyze_game
from .jobs import Job, JobRegistry
from .pgn_parser import PGNParseError, parse_pgn, pgn_hash
from .storage import Game, Storage, deserialize_analysis, serialize_analysis

log = logging.getLogger(__name__)


class AnalyzeRequest(BaseModel):
    url: Optional[str] = None
    pgn: Optional[str] = None
    depth: str = Field(default="balanced", pattern="^(fast|balanced|deep)$")


class AnalyzeResponse(BaseModel):
    job_id: Optional[str] = None
    cached: bool = False
    game_id: Optional[str] = None


def create_router(
    storage: Storage,
    jobs: JobRegistry,
    engine_pool,
) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.get("/health")
    async def health() -> dict:
        ok = await engine_pool.healthy()
        return {"status": "ok", "engine": "ok" if ok else "down"}

    @router.get("/debug/network")
    async def debug_network() -> dict:
        """Probe DNS and TCP connect to chess.com from inside the container.

        Returns the IP list from getaddrinfo and per-address TCP connect results
        so we can tell whether DNS, routing, or firewall is the culprit.
        """
        host = "www.chess.com"
        port = 443
        out: dict = {"host": host, "port": port, "dns": [], "connects": []}
        # DNS
        try:
            infos = await asyncio.to_thread(
                socket.getaddrinfo, host, port, socket.AF_UNSPEC, socket.SOCK_STREAM
            )
            seen = set()
            for family, _, _, _, sockaddr in infos:
                ip = sockaddr[0]
                if ip in seen:
                    continue
                seen.add(ip)
                out["dns"].append({
                    "family": "v4" if family == socket.AF_INET else "v6",
                    "ip": ip,
                })
        except Exception as e:  # noqa: BLE001
            out["dns_error"] = repr(e)
            return out
        # TCP connect per-IP
        for entry in out["dns"]:
            ip = entry["ip"]
            fam = socket.AF_INET if entry["family"] == "v4" else socket.AF_INET6
            res = {"ip": ip, "family": entry["family"]}
            sock = socket.socket(fam, socket.SOCK_STREAM)
            sock.settimeout(5.0)
            try:
                await asyncio.to_thread(sock.connect, (ip, port))
                res["ok"] = True
            except Exception as e:  # noqa: BLE001
                res["ok"] = False
                res["error"] = repr(e)
            finally:
                sock.close()
            out["connects"].append(res)
        return out

    @router.post("/analyze", response_model=AnalyzeResponse)
    async def analyze(req: AnalyzeRequest) -> AnalyzeResponse:
        if not req.url and not req.pgn:
            raise HTTPException(400, "must supply url or pgn")

        # Resolve PGN.
        pgn_text: str
        source_url: Optional[str] = None
        if req.pgn:
            pgn_text = req.pgn
        else:
            source_url = req.url
            log.info("fetching chess.com game: %s", req.url)
            try:
                pgn_text = await chesscom_mod.fetch_pgn(req.url or "")
                log.info("fetched PGN ok: %d bytes", len(pgn_text))
            except chesscom_mod.ChessComError as e:
                log.warning("chesscom fetch failed for %s: %s", req.url, e)
                raise HTTPException(502, f"chess.com fetch failed: {e}") from e
            except Exception as e:  # noqa: BLE001
                log.exception("unexpected error fetching chess.com game")
                raise HTTPException(502, f"fetch error: {e}") from e

        try:
            parsed = parse_pgn(pgn_text)
        except PGNParseError as e:
            raise HTTPException(400, str(e)) from e

        depth_val = DEPTH_PRESETS[req.depth]
        h = pgn_hash(pgn_text, depth_val)

        existing = storage.find_by_hash(h)
        if existing:
            return AnalyzeResponse(cached=True, game_id=existing.id)

        # Spawn analysis job.
        job = jobs.create()
        job.status = "running"
        job.task = asyncio.create_task(
            _run_job(
                job=job,
                storage=storage,
                engine_pool=engine_pool,
                parsed=parsed,
                pgn_text=pgn_text,
                source_url=source_url,
                depth_preset=req.depth,
                depth_val=depth_val,
                pgn_hash_value=h,
            )
        )
        return AnalyzeResponse(job_id=job.id, cached=False)

    @router.get("/analyze/{job_id}/stream")
    async def stream(job_id: str, request: Request):
        job = jobs.get(job_id)
        if job is None:
            raise HTTPException(404, "job not found")

        async def event_gen():
            try:
                while True:
                    if await request.is_disconnected():
                        if job.task and not job.task.done():
                            job.task.cancel()
                        break
                    try:
                        item = await asyncio.wait_for(job.events.get(), timeout=20.0)
                    except asyncio.TimeoutError:
                        # Keepalive comment.
                        yield {"event": "ping", "data": ""}
                        continue
                    if item is None:
                        break
                    yield {
                        "event": item.get("event", "message"),
                        "data": json.dumps(
                            {k: v for k, v in item.items() if k != "event"},
                            separators=(",", ":"),
                        ),
                    }
            finally:
                # Keep job for a moment in case client reconnects; then evict.
                await asyncio.sleep(1)
                jobs.remove(job.id)

        return EventSourceResponse(event_gen())

    @router.get("/games")
    async def list_games(limit: int = 20, offset: int = 0) -> list[dict]:
        rows = storage.recent(limit=limit, offset=offset)
        return [
            {
                "id": g.id,
                "white": g.white,
                "black": g.black,
                "white_rating": g.white_rating,
                "black_rating": g.black_rating,
                "result": g.result,
                "opening_name": g.opening_name,
                "eco": g.eco,
                "accuracy_white": g.accuracy_white,
                "accuracy_black": g.accuracy_black,
                "depth": g.depth,
                "created_at": g.created_at.isoformat(),
            }
            for g in rows
        ]

    @router.get("/games/{game_id}")
    async def get_game(game_id: str) -> dict:
        g = storage.get(game_id)
        if g is None:
            raise HTTPException(404, "game not found")
        return {
            "id": g.id,
            "source_url": g.source_url,
            "pgn": g.pgn,
            "white": g.white,
            "black": g.black,
            "white_rating": g.white_rating,
            "black_rating": g.black_rating,
            "result": g.result,
            "time_control": g.time_control,
            "eco": g.eco,
            "opening_name": g.opening_name,
            "depth": g.depth,
            "accuracy_white": g.accuracy_white,
            "accuracy_black": g.accuracy_black,
            "created_at": g.created_at.isoformat(),
            "analysis": deserialize_analysis(g.analysis_json),
        }

    return router


async def _run_job(
    *,
    job: Job,
    storage: Storage,
    engine_pool,
    parsed,
    pgn_text: str,
    source_url: Optional[str],
    depth_preset: str,
    depth_val: int,
    pgn_hash_value: str,
) -> None:
    try:
        final_analysis: Optional[dict] = None
        async for event in analyze_game(engine_pool, parsed, depth_preset=depth_preset):
            ev = dict(event)
            if ev["event"] == "complete":
                final_analysis = ev["data"]
                # Persist before publishing so the game_id is final.
                game_id = nano_generate(size=10)
                g = Game(
                    id=game_id,
                    pgn_hash=pgn_hash_value,
                    source_url=source_url,
                    pgn=pgn_text,
                    white=parsed.white,
                    black=parsed.black,
                    white_rating=parsed.white_rating,
                    black_rating=parsed.black_rating,
                    result=parsed.result,
                    time_control=parsed.time_control,
                    eco=(final_analysis.get("opening") or {}).get("eco"),
                    opening_name=(final_analysis.get("opening") or {}).get("name"),
                    depth=depth_val,
                    accuracy_white=final_analysis["accuracy"]["white"],
                    accuracy_black=final_analysis["accuracy"]["black"],
                    analysis_json=serialize_analysis(final_analysis),
                )
                storage.save(g)
                job.result_game_id = game_id
                job.status = "done"
                await job.publish(
                    {"event": "complete", "game_id": game_id}
                )
            else:
                await job.publish(ev)
        if final_analysis is None and job.status == "running":
            job.status = "error"
            job.error = "analysis ended without completion"
            await job.publish({"event": "error", "message": job.error})
    except asyncio.CancelledError:
        job.status = "cancelled"
        await job.publish({"event": "error", "message": "cancelled"})
        raise
    except Exception as e:  # noqa: BLE001
        log.exception("job failed")
        job.status = "error"
        job.error = str(e)
        await job.publish({"event": "error", "message": str(e)})
    finally:
        await job.close()
