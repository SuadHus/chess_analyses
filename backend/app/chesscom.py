"""Fetch PGN for a chess.com game given a shareable URL.

Supported URL shapes:
  https://www.chess.com/game/live/123456789
  https://www.chess.com/live/game/123456789
  https://www.chess.com/game/daily/123456789
  https://www.chess.com/daily/game/123456789

chess.com's web client uses an internal callback endpoint that returns a JSON
payload containing either a ready-made `pgn` string (sometimes) or a
TCN-encoded `moveList` string alongside `pgnHeaders`. We decode the TCN move
list into UCI moves, replay them on a python-chess board to get SAN, then
compose a standard PGN string.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Literal, Optional

import chess
import httpx

log = logging.getLogger(__name__)

GameType = Literal["live", "daily"]

_URL_PATTERNS = [
    re.compile(r"chess\.com/game/(live|daily)/(\d+)", re.IGNORECASE),
    re.compile(r"chess\.com/(live|daily)/game/(\d+)", re.IGNORECASE),
]

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) chess-analyses/0.1"
)
# Short connect timeout so failed SYNs don't stall the request; longer overall
# budget for the actual read.
TIMEOUT = httpx.Timeout(15.0, connect=5.0)


def _build_client() -> httpx.AsyncClient:
    """Async HTTP client forced to IPv4.

    Many Docker setups have no IPv6 egress. If chess.com's AAAA record resolves
    first, httpx' happy-eyeballs will try IPv6, sit on a ConnectTimeout, and
    only then fall back. Binding the socket to 0.0.0.0 makes IPv6 addresses
    unreachable so they're skipped outright.
    """
    transport = httpx.AsyncHTTPTransport(local_address="0.0.0.0", retries=0)
    return httpx.AsyncClient(
        timeout=TIMEOUT,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        transport=transport,
        follow_redirects=True,
    )

# TCN encoding: 64 chars for squares 0..63 + 12 chars for promotion codes 64..75.
_TCN_ALPHABET = (
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!?"
    "{~}(^)[_]@#$"
)
# Promotion piece order used by chess.com TCN (4 pieces × 3 file deltas = 12 slots).
_TCN_PROMO_PIECES = "qnrb"


class ChessComError(Exception):
    """Raised when we cannot retrieve a PGN from chess.com."""


@dataclass(frozen=True)
class ChessComGameRef:
    game_type: GameType
    game_id: str

    @property
    def callback_url(self) -> str:
        return f"https://www.chess.com/callback/{self.game_type}/game/{self.game_id}"


def parse_game_url(url: str) -> ChessComGameRef:
    if not url or "chess.com" not in url.lower():
        raise ChessComError("not a chess.com URL")
    for pat in _URL_PATTERNS:
        m = pat.search(url)
        if m:
            return ChessComGameRef(game_type=m.group(1).lower(), game_id=m.group(2))
    raise ChessComError("unrecognized chess.com game URL format")


async def fetch_pgn(url: str, client: Optional[httpx.AsyncClient] = None) -> str:
    """Fetch + decode PGN for a chess.com game URL."""
    ref = parse_game_url(url)
    owns_client = client is None
    if client is None:
        client = _build_client()
    try:
        last_err: Optional[Exception] = None
        for attempt in range(3):
            try:
                log.info("GET %s (attempt %d)", ref.callback_url, attempt + 1)
                resp = await client.get(ref.callback_url)
                log.info("chess.com responded: %d (%d bytes)", resp.status_code, len(resp.content))
                if resp.status_code == 404:
                    raise ChessComError("game not found on chess.com")
                resp.raise_for_status()
                data = resp.json()
                game = data.get("game") or {}
                # Prefer ready PGN when provided.
                pgn = game.get("pgn") or data.get("pgn")
                if pgn:
                    log.info("using ready PGN from response")
                    return pgn
                pgn = reconstruct_pgn_from_callback(game)
                if pgn:
                    log.info("reconstructed PGN via TCN decoder")
                    return pgn
                # Surface what fields were present to help diagnose future shapes.
                log.warning(
                    "chesscom response missing playable moves; top keys=%s game keys=%s",
                    list(data.keys()),
                    list(game.keys()),
                )
                raise ChessComError("chess.com response missing playable moves")
            except ChessComError:
                raise
            except Exception as e:  # noqa: BLE001
                log.warning("chesscom fetch attempt %d failed: %r", attempt + 1, e)
                last_err = e
        raise ChessComError(f"chess.com fetch failed: {last_err}")
    finally:
        if owns_client:
            await client.aclose()


# --- TCN decoding -----------------------------------------------------------


def tcn_to_uci_moves(movelist: str) -> list[str]:
    """Decode a chess.com TCN-encoded move list to a list of UCI strings.

    Each move is two characters in the TCN alphabet. Characters with index 0-63
    map directly to board squares (0 = a1, 63 = h8). Characters 64-75 encode a
    promotion: piece = (code - 64) // 3 into [q, n, r, b], file delta =
    (code - 64) % 3 - 1 in {-1, 0, +1}, rank direction depends on from-square.
    """
    if len(movelist) % 2 != 0:
        raise ValueError("odd-length TCN string")
    out: list[str] = []
    for i in range(0, len(movelist), 2):
        fc, tc = movelist[i], movelist[i + 1]
        try:
            f = _TCN_ALPHABET.index(fc)
            t = _TCN_ALPHABET.index(tc)
        except ValueError as exc:
            raise ValueError(f"invalid TCN char at position {i}") from exc
        promo = ""
        if t > 63:
            code = t - 64
            promo = _TCN_PROMO_PIECES[code // 3]
            file_delta = (code % 3) - 1
            # f < 16 indicates black-side promotion (pawn on rank 2 → rank 1).
            # Otherwise white promotion (pawn on rank 7 → rank 8).
            t = f + (-8 if f < 16 else 8) + file_delta
        out.append(chess.square_name(f) + chess.square_name(t) + promo)
    return out


def reconstruct_pgn_from_callback(game: dict) -> Optional[str]:
    """Given a chess.com callback `game` dict, build a standard PGN string.

    Returns None if move data is missing or undecodable.
    """
    movelist = game.get("moveList")
    headers = dict(game.get("pgnHeaders") or {})
    if not movelist or not isinstance(movelist, str):
        return None
    try:
        ucis = tcn_to_uci_moves(movelist)
    except ValueError:
        return None

    # If the game didn't start from a non-standard position, drop chess.com's
    # default SetUp=1 + starting-position FEN headers so parsers don't balk.
    start_fen = chess.STARTING_FEN
    if headers.get("FEN") == start_fen or headers.get("SetUp") == "0":
        headers.pop("FEN", None)
        headers.pop("SetUp", None)

    board = (
        chess.Board(headers["FEN"])
        if headers.get("FEN")
        else chess.Board()
    )
    sans: list[str] = []
    for uci in ucis:
        try:
            move = chess.Move.from_uci(uci)
        except ValueError:
            return None
        if move not in board.legal_moves:
            return None
        sans.append(board.san(move))
        board.push(move)

    # Build PGN text.
    header_lines = [f'[{k} "{v}"]' for k, v in headers.items()]
    body_tokens: list[str] = []
    for idx, san in enumerate(sans):
        if idx % 2 == 0:
            body_tokens.append(f"{idx // 2 + 1}.")
        body_tokens.append(san)
    body_tokens.append(headers.get("Result", "*"))
    return "\n".join(header_lines) + "\n\n" + " ".join(body_tokens) + "\n"
