"""Rule-engine fallback: shanten + ukeire ranking for best discard."""

from typing import Dict, List, Sequence

from mahjong.shanten import Shanten
from mahjong.tile import TilesConverter

from .tiles import (
    MPSZ_TO_34,
    hand_to_34_array,
    index_34_to_mpsz,
    tiles_to_one_line_string,
)

_shanten = Shanten()


def best_discard(hand_14: Sequence[str], visible_tiles: Dict[str, int]) -> str:
    """Return the best discard tile from a 14-tile hand using shanten + ukeire."""
    hand_34 = hand_to_34_array(hand_14)

    visible_34 = [0] * 34
    for tile, count in visible_tiles.items():
        idx = MPSZ_TO_34.get(tile)
        if idx is not None:
            visible_34[idx] = count

    best = None  # (shanten, -ukeire, tile_index)
    for idx in range(34):
        if hand_34[idx] == 0:
            continue
        hand_34[idx] -= 1
        sh = _shanten.calculate_shanten(hand_34)
        uk = _get_ukeire(hand_34, visible_34, sh)
        candidate = (sh, -uk, idx)
        if best is None or candidate < best:
            best = candidate
        hand_34[idx] += 1

    if best is None:
        return hand_14[0]
    return index_34_to_mpsz(best[2])


def get_shanten(hand: Sequence[str]) -> int:
    """Calculate shanten for a hand (13 or 14 tiles)."""
    hand_34 = hand_to_34_array(hand)
    return _shanten.calculate_shanten(hand_34)


def _get_ukeire(hand_34: List[int], visible_34: List[int], current_shanten: int) -> int:
    count = 0
    for idx in range(34):
        if hand_34[idx] >= 4:
            continue
        hand_34[idx] += 1
        if _shanten.calculate_shanten(hand_34) < current_shanten:
            remaining = 4 - hand_34[idx] - visible_34[idx]
            count += max(remaining, 0)
        hand_34[idx] -= 1
    return count
