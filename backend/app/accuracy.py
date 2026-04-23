"""Per-side accuracy calculation from per-move centipawn losses.

Uses Lichess's formula: accuracy = 103.1668 * exp(-0.04354 * cpl) - 3.1669,
clamped to [0, 100], then averaged over all moves by the same side.
"""
from __future__ import annotations

import math
from typing import Iterable


def _move_accuracy(cpl: float) -> float:
    acc = 103.1668 * math.exp(-0.04354 * cpl) - 3.1669
    return max(0.0, min(100.0, acc))


def side_accuracy(cp_losses: Iterable[float]) -> float:
    """Average move accuracy for a side across a full game.

    Returns 100.0 for an empty sequence (no moves = perfect-by-default).
    """
    values = [_move_accuracy(max(0.0, float(cpl))) for cpl in cp_losses]
    if not values:
        return 100.0
    return round(sum(values) / len(values), 2)
