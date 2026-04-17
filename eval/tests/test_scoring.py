"""Tests for hand scoring."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eval.scoring import composite_score, score_hand


def test_score_winning_hand():
    """Test scoring a simple tsumo hand."""
    # 123m 456p 789s 11z + draw 9s -> complete hand with menzen tsumo
    hand = ["1m", "2m", "3m", "4p", "5p", "6p", "7s", "8s", "9s", "1z", "1z", "2s", "3s", "4s"]
    result = score_hand(
        hand, win_tile="4s", is_tsumo=True,
        dora_indicators=["3m"], round_wind="1z", seat_wind="1z",
    )
    assert result["error"] is None
    assert result["han"] is not None
    assert result["han"] >= 1
    assert result["fu"] is not None
    assert result["points"] is not None


def test_score_invalid_hand():
    """A non-winning hand should return error."""
    hand = ["1m", "2m", "3m", "4p", "5p", "6p", "7s", "8s", "9s", "1z", "2z", "3z", "4z", "5z"]
    result = score_hand(
        hand, win_tile="5z", is_tsumo=True,
        dora_indicators=["1m"], round_wind="1z", seat_wind="1z",
    )
    # Either error is set or han is None
    assert result["error"] is not None or result["han"] is None


def test_composite_score_win():
    score = composite_score(
        won=True, win_turn=5, han=3, points=8000,
        fallback_count=0, total_turns=5, max_turns=18,
    )
    assert 0.0 < score <= 1.0


def test_composite_score_no_win():
    score = composite_score(
        won=False, win_turn=None, han=None, points=None,
        fallback_count=0, total_turns=18, max_turns=18,
    )
    assert score == 0.0


def test_composite_score_fast_win_better():
    fast = composite_score(
        won=True, win_turn=1, han=2, points=2000,
        fallback_count=0, total_turns=1, max_turns=18,
    )
    slow = composite_score(
        won=True, win_turn=15, han=2, points=2000,
        fallback_count=0, total_turns=15, max_turns=18,
    )
    assert fast > slow
