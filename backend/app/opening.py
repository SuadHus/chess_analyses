"""ECO opening detection via bundled dataset.

Data file format (TSV): eco<TAB>name<TAB>pgn_moves
"pgn_moves" is space-separated SAN moves from the starting position.

We match by longest prefix of the game's SAN sequence. The last matched ply is
treated as "still in book" for classification purposes.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional

import chess
import chess.pgn


@dataclass(frozen=True)
class OpeningMatch:
    eco: str
    name: str
    book_ply: int  # last ply considered book


def _data_path() -> Path:
    return Path(__file__).parent / "data" / "eco.tsv"


@lru_cache(maxsize=1)
def _load_book() -> list[tuple[str, str, tuple[str, ...]]]:
    p = _data_path()
    if not p.exists():
        return []
    out: list[tuple[str, str, tuple[str, ...]]] = []
    for raw in p.read_text().splitlines():
        if not raw or raw.startswith("#"):
            continue
        parts = raw.split("\t")
        if len(parts) < 3:
            continue
        eco, name, moves_str = parts[0].strip(), parts[1].strip(), parts[2].strip()
        # Normalize move text: strip move numbers, commas, periods.
        tokens = [
            t for t in moves_str.replace(".", " ").split()
            if t and not t[0].isdigit()
        ]
        out.append((eco, name, tuple(tokens)))
    # Sort by descending prefix length so longest matches come first.
    out.sort(key=lambda row: len(row[2]), reverse=True)
    return out


def detect_opening(san_moves: list[str]) -> Optional[OpeningMatch]:
    """Return longest-prefix opening match, or None if dataset missing/empty."""
    book = _load_book()
    if not book:
        return None
    for eco, name, tokens in book:
        n = len(tokens)
        if n == 0 or n > len(san_moves):
            continue
        if tuple(san_moves[:n]) == tokens:
            return OpeningMatch(eco=eco, name=name, book_ply=n)
    return None
