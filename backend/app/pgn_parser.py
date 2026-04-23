"""Parse a PGN string into structured move data."""
from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass, field
from typing import Optional

import chess
import chess.pgn


@dataclass
class ParsedMove:
    ply: int            # 1-indexed ply number
    san: str
    uci: str
    fen_before: str
    fen_after: str
    white_moved: bool   # True if White made this move


@dataclass
class ParsedGame:
    headers: dict[str, str] = field(default_factory=dict)
    moves: list[ParsedMove] = field(default_factory=list)
    result: str = "*"

    @property
    def white(self) -> Optional[str]:
        return self.headers.get("White")

    @property
    def black(self) -> Optional[str]:
        return self.headers.get("Black")

    @property
    def white_rating(self) -> Optional[int]:
        v = self.headers.get("WhiteElo")
        return int(v) if v and v.isdigit() else None

    @property
    def black_rating(self) -> Optional[int]:
        v = self.headers.get("BlackElo")
        return int(v) if v and v.isdigit() else None

    @property
    def time_control(self) -> Optional[str]:
        return self.headers.get("TimeControl")


class PGNParseError(ValueError):
    """Raised when PGN cannot be parsed."""


def parse_pgn(pgn_text: str) -> ParsedGame:
    """Parse PGN text. Raises PGNParseError on invalid input."""
    if not pgn_text or not pgn_text.strip():
        raise PGNParseError("empty PGN")

    game = chess.pgn.read_game(io.StringIO(pgn_text))
    if game is None:
        raise PGNParseError("could not parse PGN")

    headers = dict(game.headers)
    parsed = ParsedGame(
        headers=headers,
        result=headers.get("Result", "*"),
    )

    board = game.board()
    ply = 0
    for move in game.mainline_moves():
        if move not in board.legal_moves:
            raise PGNParseError(f"illegal move at ply {ply + 1}")
        ply += 1
        white_moved = board.turn == chess.WHITE
        fen_before = board.fen()
        san = board.san(move)
        uci = move.uci()
        board.push(move)
        parsed.moves.append(
            ParsedMove(
                ply=ply,
                san=san,
                uci=uci,
                fen_before=fen_before,
                fen_after=board.fen(),
                white_moved=white_moved,
            )
        )

    if not parsed.moves:
        raise PGNParseError("PGN contains no moves")

    return parsed


def normalize_pgn_for_hash(pgn_text: str) -> str:
    """Normalize PGN so caching is robust to header differences.

    Keeps only the move text + result, strips comments and variations.
    """
    game = chess.pgn.read_game(io.StringIO(pgn_text))
    if game is None:
        return pgn_text.strip()
    exporter = chess.pgn.StringExporter(
        headers=False, variations=False, comments=False
    )
    body = game.accept(exporter).strip()
    return body


def pgn_hash(pgn_text: str, depth: int) -> str:
    normalized = normalize_pgn_for_hash(pgn_text)
    h = hashlib.sha256(f"{normalized}|{depth}".encode()).hexdigest()
    return h
