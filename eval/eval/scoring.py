"""Hand scoring via mahjong library HandCalculator + metric aggregation."""

from typing import Any, Dict, List, Optional, Sequence

from mahjong.constants import EAST, NORTH, SOUTH, WEST
from mahjong.hand_calculating.hand import HandCalculator
from mahjong.hand_calculating.hand_config import HandConfig
from mahjong.tile import TilesConverter

from .tiles import tiles_to_one_line_string

WIND_MAP = {"1z": EAST, "2z": SOUTH, "3z": WEST, "4z": NORTH}

_calculator = HandCalculator()


def score_hand(
    hand_tiles: Sequence[str],
    win_tile: str,
    is_tsumo: bool,
    dora_indicators: Sequence[str],
    round_wind: str,
    seat_wind: str,
) -> Dict[str, Any]:
    """Score a winning hand. hand_tiles should be 14 tiles including win_tile."""
    try:
        tiles_136 = TilesConverter.one_line_string_to_136_array(
            tiles_to_one_line_string(hand_tiles)
        )
        win_136 = TilesConverter.one_line_string_to_136_array(
            tiles_to_one_line_string([win_tile])
        )[0]
        dora_136 = [
            TilesConverter.one_line_string_to_136_array(
                tiles_to_one_line_string([d])
            )[0]
            for d in dora_indicators
        ]

        config = HandConfig(
            is_tsumo=is_tsumo,
            player_wind=WIND_MAP.get(seat_wind),
            round_wind=WIND_MAP.get(round_wind),
        )

        result = _calculator.estimate_hand_value(
            tiles_136, win_136, dora_indicators=dora_136, config=config
        )

        if result.error:
            return {
                "han": None, "fu": None, "points": None,
                "yaku": None, "yaku_level": None, "error": str(result.error),
            }

        yaku_level = ""
        cost = result.cost or {}
        if cost.get("yaku_level"):
            yaku_level = cost["yaku_level"]

        return {
            "han": result.han,
            "fu": result.fu,
            "points": cost.get("total", 0),
            "yaku": [str(y) for y in result.yaku] if result.yaku else [],
            "yaku_level": yaku_level,
            "error": None,
        }
    except Exception as exc:
        return {
            "han": None, "fu": None, "points": None,
            "yaku": None, "yaku_level": None, "error": str(exc),
        }


def composite_score(
    won: bool,
    win_turn: Optional[int],
    han: Optional[int],
    points: Optional[int],
    fallback_count: int,
    total_turns: int,
    max_turns: int = 18,
) -> float:
    """Single numeric score for a scenario result (0.0 ~ 1.0)."""
    if not won or win_turn is None:
        return 0.0

    speed_score = max(0.0, (max_turns - win_turn + 1) / max_turns)
    han_score = min((han or 0) / 13.0, 1.0)
    points_score = min((points or 0) / 32000.0, 1.0)
    independence = 1.0 - (fallback_count / max(total_turns, 1))

    return 0.4 * speed_score + 0.3 * han_score + 0.2 * points_score + 0.1 * independence


def compute_aggregate_metrics(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregate metrics across all scenario results for one model."""
    total = len(results)
    if total == 0:
        return {"win_rate": 0, "avg_win_turn": None, "avg_points": None,
                "avg_han": None, "composite": 0, "fallback_rate": 0}

    wins = [r for r in results if r["won"]]
    win_count = len(wins)

    avg_turn = None
    avg_pts = None
    avg_han = None
    if win_count > 0:
        avg_turn = sum(r["win_turn"] for r in wins) / win_count
        avg_pts = sum(r.get("points") or 0 for r in wins) / win_count
        avg_han = sum(r.get("han") or 0 for r in wins) / win_count

    total_fallbacks = sum(r.get("fallback_count", 0) for r in results)
    total_turns = sum(r.get("total_turns", 0) for r in results)
    fallback_rate = total_fallbacks / max(total_turns, 1)

    composites = [r.get("composite_score", 0) for r in results]
    avg_composite = sum(composites) / total

    return {
        "win_rate": win_count / total,
        "avg_win_turn": round(avg_turn, 1) if avg_turn else None,
        "avg_points": int(avg_pts) if avg_pts else None,
        "avg_han": round(avg_han, 1) if avg_han else None,
        "composite": round(avg_composite, 3),
        "fallback_rate": round(fallback_rate, 3),
    }
