"""Full-game analysis orchestrator.

Drives the engine across every ply of a parsed game and yields SSE-ready events:

  {"event": "start",        "total": <n>}
  {"event": "move_progress","ply": <p>, "total": <n>}
  {"event": "move_done",    "data": <move_analysis_dict>}
  {"event": "complete",     "data": <full_analysis_dict>}
  {"event": "error",        "message": <str>}

The generator is async; callers pump events into SSE as they arrive.
"""
from __future__ import annotations

import logging
from typing import AsyncIterator, Optional

import chess

from .accuracy import side_accuracy
from .classifier import Score, classify, cp_loss
from .engine import EnginePool, PositionAnalysis, analyze_position
from .opening import detect_opening
from .pgn_parser import ParsedGame

log = logging.getLogger(__name__)

DEPTH_PRESETS = {"fast": 14, "balanced": 18, "deep": 22}


def _score_to_json(s: Score) -> dict:
    return {"cp": s.cp, "mate": s.mate}


def _pv_to_json(pa: PositionAnalysis) -> list[dict]:
    return [
        {
            "line_san": line.line_san,
            "line_uci": line.line_uci,
            "eval": _score_to_json(line.score),
        }
        for line in pa.pv
    ]


def _select_key_moments(moves: list[dict], top_n: int = 5) -> list[dict]:
    """Pick the N biggest evaluation swings as key moments."""
    scored: list[tuple[int, dict]] = []
    for m in moves:
        if m["classification"] in ("blunder", "mistake"):
            scored.append((m["cp_loss"], m))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "ply": m["ply"],
            "reason": m["classification"],
            "cp_swing": m["cp_loss"],
            "san": m["san"],
        }
        for _, m in scored[:top_n]
    ]


async def analyze_game(
    pool: EnginePool,
    parsed: ParsedGame,
    depth_preset: str = "balanced",
    multipv: int = 3,
) -> AsyncIterator[dict]:
    depth = DEPTH_PRESETS.get(depth_preset, DEPTH_PRESETS["balanced"])
    total = len(parsed.moves)
    yield {"event": "start", "total": total, "depth": depth, "preset": depth_preset}

    # Opening detection uses SAN sequence only.
    san_seq = [m.san for m in parsed.moves]
    opening = detect_opening(san_seq)
    book_ply_limit = opening.book_ply if opening else 0

    # We need the engine's evaluation of every position *after* a move. To
    # compute CP loss for the move that was just played, we also need the
    # engine's evaluation of the position the player moved from (so we know
    # what the "best" eval would have been).
    #
    # Strategy: evaluate `fen_before` once, extract the best line's score
    # (that's the "best possible" post-move eval for the mover). Then
    # evaluate `fen_after` and compare.

    move_analyses: list[dict] = []
    cp_losses_white: list[int] = []
    cp_losses_black: list[int] = []

    try:
        for mv in parsed.moves:
            yield {"event": "move_progress", "ply": mv.ply, "total": total}

            before = await analyze_position(pool, mv.fen_before, depth, multipv)
            after = await analyze_position(pool, mv.fen_after, depth, multipv=1)

            is_book = mv.ply <= book_ply_limit
            is_engine_best = (
                before.best_move_uci is not None
                and before.best_move_uci == mv.uci
            )

            # The "best eval" is `before.score` (what the position would be if
            # the best move were played). The "played eval" is `after.score`.
            classification, loss = classify(
                best_score=before.score,
                played_score=after.score,
                white_just_moved=mv.white_moved,
                is_book=is_book,
                is_engine_best=is_engine_best,
            )

            if not is_book:
                if mv.white_moved:
                    cp_losses_white.append(loss)
                else:
                    cp_losses_black.append(loss)

            move_obj = {
                "ply": mv.ply,
                "san": mv.san,
                "uci": mv.uci,
                "fen_before": mv.fen_before,
                "fen_after": mv.fen_after,
                "white_moved": mv.white_moved,
                "eval_before": _score_to_json(before.score),
                "eval_after": _score_to_json(after.score),
                "best_move_san": before.best_move_san,
                "best_move_uci": before.best_move_uci,
                "cp_loss": loss,
                "classification": classification,
                "pv": _pv_to_json(before),
            }
            move_analyses.append(move_obj)
            yield {"event": "move_done", "data": move_obj}

    except Exception as e:  # noqa: BLE001
        log.exception("analyzer error")
        yield {"event": "error", "message": str(e)}
        return

    full = {
        "headers": parsed.headers,
        "result": parsed.result,
        "opening": (
            {"eco": opening.eco, "name": opening.name, "book_ply": opening.book_ply}
            if opening else None
        ),
        "accuracy": {
            "white": side_accuracy(cp_losses_white),
            "black": side_accuracy(cp_losses_black),
        },
        "moves": move_analyses,
        "key_moments": _select_key_moments(move_analyses),
        "depth": depth,
        "preset": depth_preset,
    }
    yield {"event": "complete", "data": full}
