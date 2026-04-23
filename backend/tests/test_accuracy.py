from app.accuracy import side_accuracy


def test_empty_is_perfect():
    assert side_accuracy([]) == 100.0


def test_all_zero_is_100():
    assert side_accuracy([0, 0, 0, 0]) == 100.0


def test_big_losses_drop_score():
    assert side_accuracy([500, 500, 500]) < 20.0


def test_monotonic_decrease():
    a = side_accuracy([0] * 20)
    b = side_accuracy([0] * 19 + [100])
    c = side_accuracy([100] * 20)
    assert a > b > c


def test_clamped_to_bounds():
    result = side_accuracy([-10, -20])   # negatives clamped to 0
    assert result == 100.0
