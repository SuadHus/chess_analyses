import pytest

from app.pgn_parser import PGNParseError, normalize_pgn_for_hash, parse_pgn, pgn_hash


SCHOLARS_MATE = """[Event "Test"]
[Site "?"]
[Date "2024.01.01"]
[Round "?"]
[White "Alice"]
[Black "Bob"]
[Result "1-0"]
[WhiteElo "1800"]
[BlackElo "1700"]
[TimeControl "180+0"]

1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0
"""


def test_parse_basic():
    g = parse_pgn(SCHOLARS_MATE)
    assert g.white == "Alice"
    assert g.black == "Bob"
    assert g.result == "1-0"
    assert g.white_rating == 1800
    assert g.black_rating == 1700
    assert len(g.moves) == 7
    assert g.moves[0].san == "e4"
    assert g.moves[0].white_moved is True
    assert g.moves[-1].san == "Qxf7#"


def test_empty_pgn_raises():
    with pytest.raises(PGNParseError):
        parse_pgn("")


def test_no_moves_raises():
    with pytest.raises(PGNParseError):
        parse_pgn('[Event "x"]\n[Result "*"]\n\n*\n')


def test_normalize_strips_headers():
    norm = normalize_pgn_for_hash(SCHOLARS_MATE)
    assert "Alice" not in norm
    assert "e4" in norm
    assert "Qxf7" in norm


def test_hash_is_depth_dependent():
    h1 = pgn_hash(SCHOLARS_MATE, 14)
    h2 = pgn_hash(SCHOLARS_MATE, 18)
    assert h1 != h2


def test_hash_stable_across_header_diffs():
    other = SCHOLARS_MATE.replace("Alice", "Alicia")
    assert pgn_hash(SCHOLARS_MATE, 18) == pgn_hash(other, 18)
