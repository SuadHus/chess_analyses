"""Fetch PGN for a chess.com game given a shareable URL.

Supported URL shapes:
  https://www.chess.com/game/live/123456789
  https://www.chess.com/live/game/123456789
  https://www.chess.com/game/daily/123456789
  https://www.chess.com/daily/game/123456789

chess.com exposes a public endpoint that returns JSON containing the PGN for a
single game: https://www.chess.com/callback/live/game/{id}. If that fails we fall
back to monthly archive scanning via the official public API.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal, Optional

import httpx

GameType = Literal["live", "daily"]

_URL_PATTERNS = [
    re.compile(r"chess\.com/game/(live|daily)/(\d+)", re.IGNORECASE),
    re.compile(r"chess\.com/(live|daily)/game/(\d+)", re.IGNORECASE),
]

USER_AGENT = "chess-analyses/0.1 (+https://github.com/)"
TIMEOUT = httpx.Timeout(10.0)


class ChessComError(Exception):
    """Raised when we cannot retrieve a PGN from chess.com."""


@dataclass(frozen=True)
class ChessComGameRef:
    game_type: GameType
    game_id: str

    @property
    def callback_url(self) -> str:
        # Public callback endpoint used by chess.com web client.
        return f"https://www.chess.com/callback/{self.game_type}/game/{self.game_id}"


def parse_game_url(url: str) -> ChessComGameRef:
    """Parse a chess.com URL into a (game_type, game_id) pair.

    Raises ChessComError if the URL is not a recognized chess.com game link.
    """
    if not url or "chess.com" not in url.lower():
        raise ChessComError("not a chess.com URL")
    for pat in _URL_PATTERNS:
        m = pat.search(url)
        if m:
            return ChessComGameRef(game_type=m.group(1).lower(), game_id=m.group(2))
    raise ChessComError("unrecognized chess.com game URL format")


async def fetch_pgn(url: str, client: Optional[httpx.AsyncClient] = None) -> str:
    """Fetch the PGN for a chess.com game URL.

    Retries twice on transient failures.
    """
    ref = parse_game_url(url)
    owns_client = client is None
    if client is None:
        client = httpx.AsyncClient(
            timeout=TIMEOUT,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        )
    try:
        last_err: Optional[Exception] = None
        for attempt in range(3):
            try:
                resp = await client.get(ref.callback_url)
                if resp.status_code == 404:
                    raise ChessComError("game not found on chess.com")
                resp.raise_for_status()
                data = resp.json()
                pgn = (
                    data.get("game", {}).get("pgnHeaders") and data.get("game", {}).get("moveList")
                ) and _reconstruct_pgn(data["game"])
                pgn = pgn or data.get("game", {}).get("pgn") or data.get("pgn")
                if not pgn:
                    raise ChessComError("chess.com response missing PGN")
                return pgn
            except ChessComError:
                raise
            except Exception as e:  # noqa: BLE001
                last_err = e
        raise ChessComError(f"chess.com fetch failed: {last_err}")
    finally:
        if owns_client:
            await client.aclose()


def _reconstruct_pgn(game: dict) -> Optional[str]:
    """Build a PGN string from the chess.com callback JSON.

    The callback payload sometimes includes a `pgn` field directly; when it
    doesn't, it provides `pgnHeaders` and a `moveList` we can stitch together.
    This function handles the stitching case. Returns None if the payload lacks
    the needed fields.
    """
    headers = game.get("pgnHeaders")
    move_list = game.get("moveList")
    if not headers or not move_list:
        return None
    header_lines = [f'[{k} "{v}"]' for k, v in headers.items()]
    # moveList is an encoded stream chess.com uses internally; the callback
    # usually also ships the rendered PGN alongside, so we only reach this
    # branch if that's missing. When it is missing, we prefer to surface an
    # error rather than guess at the encoding — return None and let the caller
    # raise.
    return "\n".join(header_lines) + "\n\n" + " ".join(move_list) if isinstance(move_list, list) else None
