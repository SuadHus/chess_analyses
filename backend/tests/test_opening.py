from app.opening import detect_opening


def test_italian_game():
    m = detect_opening(["e4", "e5", "Nf3", "Nc6", "Bc4"])
    assert m is not None
    assert m.eco == "C50"
    assert "Italian" in m.name


def test_sicilian_najdorf():
    m = detect_opening(
        ["e4", "c5", "Nf3", "d6", "d4", "cxd4", "Nxd4", "Nf6", "Nc3", "a6"]
    )
    assert m is not None
    assert m.eco == "B90"


def test_longest_prefix_wins():
    # 1. e4 = B00; adding 1...c5 = B20; adding Nf3 = B27 etc.
    a = detect_opening(["e4"])
    b = detect_opening(["e4", "c5"])
    assert a.eco == "B00"
    assert b.eco == "B20"


def test_unknown_sequence_returns_none_or_short_prefix():
    # Novel move order should still match at least the first ply.
    m = detect_opening(["e4", "Nh6"])
    assert m is not None
    assert m.eco == "B00"
