"""Classify a move given engine evaluations before and after.

Classification is based on centipawn loss — the difference between the
engine's best move evaluation and the actual move's evaluation, always
from the perspective of the side that just moved.

Mate scores are converted to a large centipawn equivalent so thresholds
still apply. Going from "winning" to "losing" (sign flip) forces a blunder
classification even if CP loss alone would have been smaller.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional

Classification = Literal[
    "book",
    "best",
    "excellent",
    "good",
    "inaccuracy",
    "mistake",
    "blunder",
]

# Large but finite value used to represent mate scores for CP-loss math.
MATE_SCORE_CP = 10_000


@dataclass(frozen=True)
class Score:
    """Engine evaluation from White's perspective.

    `cp` is centipawns (positive = White better). `mate` is signed plies to mate
    (positive = White mates, negative = Black mates). Exactly one is set.
    """

    cp: Optional[int] = None
    mate: Optional[int] = None

    def to_cp_white(self) -> int:
        """Collapse to a single centipawn value from White's perspective."""
        if self.mate is not None:
            return MATE_SCORE_CP if self.mate > 0 else -MATE_SCORE_CP
        return int(self.cp or 0)

    def to_cp_for(self, white_to_move: bool) -> int:
        v = self.to_cp_white()
        return v if white_to_move else -v


def cp_loss(
    best_score: Score,
    played_score: Score,
    white_just_moved: bool,
) -> int:
    """Centipawn loss for the side that just moved.

    `best_score` is the engine's evaluation AFTER its best move (i.e. what the
    position would be if the best move had been played).
    `played_score` is the evaluation AFTER the move actually played.
    Both scores are in absolute White-perspective.

    Because both are "after a move by the same side", we can compare them from
    the mover's perspective: if mover played white and best eval was +50 but
    actual eval was +10, loss is 40.
    """
    best = best_score.to_cp_for(white_just_moved)
    played = played_score.to_cp_for(white_just_moved)
    loss = best - played
    return max(0, loss)


def classify(
    best_score: Score,
    played_score: Score,
    white_just_moved: bool,
    is_book: bool = False,
    is_engine_best: bool = False,
) -> tuple[Classification, int]:
    """Return (classification, cp_loss).

    - `is_book`: True if this ply is still within the opening book.
    - `is_engine_best`: True if the move played equals the engine's first choice.
    """
    if is_book:
        return "book", 0

    loss = cp_loss(best_score, played_score, white_just_moved)

    if is_engine_best or loss == 0:
        return "best", loss

    # Sign flip from winning → losing is always a blunder.
    best_for_mover = best_score.to_cp_for(white_just_moved)
    played_for_mover = played_score.to_cp_for(white_just_moved)
    # "Winning" threshold: 150 cp or a mate in favor.
    was_winning = best_for_mover >= 150
    now_losing = played_for_mover <= -150
    if was_winning and now_losing:
        return "blunder", loss

    if loss <= 20:
        return "excellent", loss
    if loss <= 50:
        return "good", loss
    if loss <= 100:
        return "inaccuracy", loss
    if loss <= 250:
        return "mistake", loss
    return "blunder", loss
