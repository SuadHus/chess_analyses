"""Async Stockfish pool using python-chess's UCI engine interface."""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Optional

import chess
import chess.engine

from .classifier import Score

log = logging.getLogger(__name__)


@dataclass
class PVLine:
    line_san: list[str]
    line_uci: list[str]
    score: Score


@dataclass
class PositionAnalysis:
    best_move_san: Optional[str]
    best_move_uci: Optional[str]
    score: Score
    pv: list[PVLine]


class EnginePool:
    """Fixed-size pool of Stockfish processes, acquired async.

    Each engine is started lazily on first acquire and reused. The pool enforces
    concurrency limits so we never spawn more engines than CPU allows.
    """

    def __init__(
        self,
        stockfish_path: str,
        size: int = 2,
        threads: int = 2,
        hash_mb: int = 128,
    ) -> None:
        self._stockfish_path = stockfish_path
        self._size = size
        self._threads = threads
        self._hash_mb = hash_mb
        self._sem = asyncio.Semaphore(size)
        self._engines: list[chess.engine.SimpleEngine] = []
        self._available: asyncio.Queue[chess.engine.SimpleEngine] = asyncio.Queue()
        self._started = False
        self._start_lock = asyncio.Lock()

    async def start(self) -> None:
        async with self._start_lock:
            if self._started:
                return
            for _ in range(self._size):
                eng = await asyncio.to_thread(
                    chess.engine.SimpleEngine.popen_uci, self._stockfish_path
                )
                await asyncio.to_thread(
                    eng.configure,
                    {"Threads": self._threads, "Hash": self._hash_mb},
                )
                self._engines.append(eng)
                self._available.put_nowait(eng)
            self._started = True
            log.info("engine pool started: size=%d", self._size)

    async def stop(self) -> None:
        for eng in self._engines:
            try:
                await asyncio.to_thread(eng.quit)
            except Exception:  # noqa: BLE001
                log.exception("error stopping engine")
        self._engines.clear()
        self._started = False

    async def acquire(self) -> chess.engine.SimpleEngine:
        if not self._started:
            await self.start()
        await self._sem.acquire()
        return await self._available.get()

    def release(self, engine: chess.engine.SimpleEngine) -> None:
        self._available.put_nowait(engine)
        self._sem.release()

    async def healthy(self) -> bool:
        if not self._started:
            try:
                await self.start()
            except Exception:  # noqa: BLE001
                return False
        return self._started and bool(self._engines)


def _to_score(pov: chess.engine.PovScore, white_perspective: bool = True) -> Score:
    """Convert python-chess PovScore to our Score (white perspective)."""
    score = pov.white() if white_perspective else pov.pov(chess.WHITE)
    if score.is_mate():
        return Score(mate=score.mate())
    return Score(cp=score.score(mate_score=10_000))


async def analyze_position(
    pool: EnginePool,
    fen: str,
    depth: int,
    multipv: int = 3,
) -> PositionAnalysis:
    """Analyze one position. Blocks pool slot for the duration."""
    engine = await pool.acquire()
    try:
        board = chess.Board(fen)
        infos = await asyncio.to_thread(
            engine.analyse,
            board,
            chess.engine.Limit(depth=depth),
            multipv=multipv,
        )
        # With multipv, analyse returns a list; without, a dict. Normalize.
        if isinstance(infos, dict):
            infos = [infos]

        pv_lines: list[PVLine] = []
        for info in infos:
            pv_moves = info.get("pv", [])
            line_uci = [m.uci() for m in pv_moves]
            line_san = _moves_to_san(board.copy(), pv_moves)
            pv_lines.append(
                PVLine(
                    line_san=line_san,
                    line_uci=line_uci,
                    score=_to_score(info["score"]),
                )
            )

        best = pv_lines[0] if pv_lines else None
        best_move_san = best.line_san[0] if best and best.line_san else None
        best_move_uci = best.line_uci[0] if best and best.line_uci else None
        top_score = best.score if best else Score(cp=0)

        return PositionAnalysis(
            best_move_san=best_move_san,
            best_move_uci=best_move_uci,
            score=top_score,
            pv=pv_lines,
        )
    finally:
        pool.release(engine)


def _moves_to_san(board: chess.Board, moves: list[chess.Move]) -> list[str]:
    out: list[str] = []
    for m in moves:
        if m not in board.legal_moves:
            break
        out.append(board.san(m))
        board.push(m)
    return out
