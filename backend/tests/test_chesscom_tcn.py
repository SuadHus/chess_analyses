"""Tests for chess.com TCN decoder + PGN reconstruction.

The fixture movelist is from https://www.chess.com/game/live/167701297720
(verified working against chess.com's callback endpoint). 47 plies, standard
opening (d4 d5 Bf4 ...).
"""
import chess
import pytest

from app import chesscom
from app.pgn_parser import parse_pgn


FIXTURE_MOVELIST = (
    "lBZJcD5Qmu6LgvQzftztkt0Sbs9ziqzsjs!0dl8!em0QpxQGabXPoELUxF"
    "3NDM1TvKU3ENTMFM7MbgM0NVGrlj9nmn0Tnm"
)
FIXTURE_HEADERS = {
    "Event": "Live Chess",
    "Site": "Chess.com",
    "Date": "2026.04.23",
    "White": "pejuang-subuh97",
    "Black": "Opeth1",
    "Result": "1-0",
    "SetUp": "1",
    "FEN": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
}


def test_tcn_decodes_first_moves_correctly():
    ucis = chesscom.tcn_to_uci_moves(FIXTURE_MOVELIST)
    assert len(ucis) == 47
    assert ucis[:6] == ["d2d4", "d7d5", "c1f4", "b8c6", "e2e3", "c8f5"]


def test_tcn_produces_legal_full_game():
    ucis = chesscom.tcn_to_uci_moves(FIXTURE_MOVELIST)
    board = chess.Board()
    for uci in ucis:
        mv = chess.Move.from_uci(uci)
        assert mv in board.legal_moves, f"illegal move {uci} at {board.fen()}"
        board.push(mv)


def test_tcn_odd_length_raises():
    with pytest.raises(ValueError):
        chesscom.tcn_to_uci_moves("lBZ")


def test_tcn_bad_char_raises():
    with pytest.raises(ValueError):
        chesscom.tcn_to_uci_moves("l%")


def test_reconstruct_full_pgn_parses():
    game_dict = {"moveList": FIXTURE_MOVELIST, "pgnHeaders": FIXTURE_HEADERS}
    pgn = chesscom.reconstruct_pgn_from_callback(game_dict)
    assert pgn is not None
    assert "[White \"pejuang-subuh97\"]" in pgn
    # Standard start → SetUp/FEN stripped.
    assert "[SetUp" not in pgn
    assert "[FEN" not in pgn
    parsed = parse_pgn(pgn)
    assert len(parsed.moves) == 47
    assert parsed.result == "1-0"
    assert parsed.moves[0].san == "d4"


def test_reconstruct_returns_none_without_movelist():
    assert chesscom.reconstruct_pgn_from_callback({"pgnHeaders": FIXTURE_HEADERS}) is None


def test_reconstruct_returns_none_on_non_string_movelist():
    bad = {"moveList": ["e4", "e5"], "pgnHeaders": FIXTURE_HEADERS}
    assert chesscom.reconstruct_pgn_from_callback(bad) is None


def test_reconstruct_returns_none_on_garbled_movelist():
    bad = {"moveList": "%%%%", "pgnHeaders": FIXTURE_HEADERS}
    assert chesscom.reconstruct_pgn_from_callback(bad) is None


def test_promotion_white_queen():
    """A contrived single-move test: white pawn h7→h8=Q.

    Setup: start from a position with white pawn on h7 and only kings.
    The TCN for h7→h8 promoting to queen: from-square h7 = 55.
    For promotion, to-idx in [64..75]; code (t-64) == piece_idx*3 + (file_delta+1).
    For queen (idx 0), straight push (delta 0), code = 0*3 + 1 = 1 → t = 65.
    `t=65` is index 65 in the alphabet; char 65 → the 66th char.
    """
    # Build a custom FEN where h7→h8=Q is legal.
    fen = "4k3/7P/8/8/8/8/8/4K3 w - - 0 1"
    f_idx = 55   # h7
    t_idx = 65   # promotion encoding: queen, straight
    movelist = chesscom._TCN_ALPHABET[f_idx] + chesscom._TCN_ALPHABET[t_idx]
    ucis = chesscom.tcn_to_uci_moves(movelist)
    assert ucis == ["h7h8q"]
    board = chess.Board(fen)
    mv = chess.Move.from_uci(ucis[0])
    assert mv in board.legal_moves


def test_promotion_black_knight_diagonal():
    """Black pawn on b2 captures on a1, promoting to knight.

    from-square b2 = 9 (file=1, rank=1). f < 16 → black direction (-8).
    Knight = promo piece idx 1, capture-left file_delta = -1.
    code = 1*3 + (-1 + 1) = 3 → t = 67.
    Expected UCI: b2a1n (capture on a1, promote to knight).
    """
    f_idx = 9
    t_idx = 67
    movelist = chesscom._TCN_ALPHABET[f_idx] + chesscom._TCN_ALPHABET[t_idx]
    ucis = chesscom.tcn_to_uci_moves(movelist)
    assert ucis == ["b2a1n"]
