import pytest

from app.chesscom import ChessComError, parse_game_url


@pytest.mark.parametrize(
    "url,expected_type,expected_id",
    [
        ("https://www.chess.com/game/live/123456789", "live", "123456789"),
        ("https://chess.com/game/live/123", "live", "123"),
        ("https://www.chess.com/live/game/42", "live", "42"),
        ("https://www.chess.com/game/daily/987", "daily", "987"),
        ("https://www.chess.com/daily/game/1", "daily", "1"),
        ("http://www.Chess.com/game/LIVE/55", "live", "55"),
    ],
)
def test_parse_valid(url, expected_type, expected_id):
    ref = parse_game_url(url)
    assert ref.game_type == expected_type
    assert ref.game_id == expected_id


@pytest.mark.parametrize(
    "url",
    [
        "",
        "https://lichess.org/abc",
        "https://chess.com/member/foo",
        "not a url",
    ],
)
def test_parse_invalid(url):
    with pytest.raises(ChessComError):
        parse_game_url(url)


def test_callback_url_shape():
    ref = parse_game_url("https://www.chess.com/game/live/42")
    assert ref.callback_url == "https://www.chess.com/callback/live/game/42"
