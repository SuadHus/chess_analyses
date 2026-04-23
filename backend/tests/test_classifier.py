from app.classifier import Score, classify, cp_loss


def test_book_move_overrides_everything():
    cls, loss = classify(Score(cp=30), Score(cp=-500), white_just_moved=True, is_book=True)
    assert cls == "book"
    assert loss == 0


def test_engine_best_is_best_even_with_tiny_loss():
    cls, _ = classify(Score(cp=50), Score(cp=40), white_just_moved=True, is_engine_best=True)
    assert cls == "best"


def test_zero_loss_is_best():
    cls, loss = classify(Score(cp=50), Score(cp=50), white_just_moved=True)
    assert cls == "best"
    assert loss == 0


def test_small_loss_excellent():
    # White best=+50, actual=+40 => loss 10 (from white's perspective)
    cls, loss = classify(Score(cp=50), Score(cp=40), white_just_moved=True)
    assert cls == "excellent"
    assert loss == 10


def test_good_range():
    # loss 40
    cls, _ = classify(Score(cp=100), Score(cp=60), white_just_moved=True)
    assert cls == "good"


def test_inaccuracy_range():
    # loss 80
    cls, _ = classify(Score(cp=100), Score(cp=20), white_just_moved=True)
    assert cls == "inaccuracy"


def test_mistake_range():
    # loss 200
    cls, _ = classify(Score(cp=100), Score(cp=-100), white_just_moved=True)
    assert cls == "mistake"


def test_blunder_range():
    # loss 400
    cls, _ = classify(Score(cp=100), Score(cp=-300), white_just_moved=True)
    assert cls == "blunder"


def test_sign_flip_is_blunder():
    # white was winning +200, now losing -200 => loss 400 => blunder
    cls, _ = classify(Score(cp=200), Score(cp=-200), white_just_moved=True)
    assert cls == "blunder"


def test_black_perspective():
    # Black just moved. Best eval +30 from White, actual +500.
    # For black: best=-30, actual=-500, loss=470 => blunder.
    cls, loss = classify(Score(cp=30), Score(cp=500), white_just_moved=False)
    assert cls == "blunder"
    assert loss == 470


def test_losing_forced_mate_is_blunder():
    # White was fine (+20), now faces mate.
    cls, loss = classify(Score(cp=20), Score(mate=-3), white_just_moved=True)
    assert cls == "blunder"
    assert loss > 1000


def test_finding_forced_mate_is_best():
    # White best move gives mate in 3; actual play also mate in 3.
    cls, _ = classify(Score(mate=3), Score(mate=3), white_just_moved=True, is_engine_best=True)
    assert cls == "best"


def test_cp_loss_never_negative():
    # "played" was somehow better than "best" — shouldn't happen, but clamp.
    loss = cp_loss(Score(cp=20), Score(cp=50), white_just_moved=True)
    assert loss == 0
