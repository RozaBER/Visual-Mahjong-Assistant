"""Tile conversion utilities for MPSZ notation <-> 34-array <-> 136-array."""

from typing import Dict, List, Sequence, Tuple

from mahjong.tile import TilesConverter

# Canonical order: 1m..9m, 1p..9p, 1s..9s, 1z..7z (34 tiles)
RIICHI_TILE_ORDER = [
    "%d%s" % (digit, suit)
    for suit in ("m", "p", "s")
    for digit in range(1, 10)
] + ["1z", "2z", "3z", "4z", "5z", "6z", "7z"]

RIICHI_TILE_SET = set(RIICHI_TILE_ORDER)

MPSZ_TO_34: Dict[str, int] = {tile: idx for idx, tile in enumerate(RIICHI_TILE_ORDER)}

TILE_NAMES = {
    "1z": "East", "2z": "South", "3z": "West", "4z": "North",
    "5z": "Haku", "6z": "Hatsu", "7z": "Chun",
}


def validate_tile(tile: str) -> bool:
    return tile in RIICHI_TILE_SET


def mpsz_to_34(tile: str) -> int:
    return MPSZ_TO_34[tile]


def index_34_to_mpsz(index: int) -> str:
    return RIICHI_TILE_ORDER[index]


def hand_to_34_array(tiles: Sequence[str]) -> List[int]:
    arr = [0] * 34
    for t in tiles:
        arr[MPSZ_TO_34[t]] += 1
    return arr


def tiles_to_one_line_string(tiles: Sequence[str]) -> str:
    grouped: Dict[str, List[str]] = {"m": [], "p": [], "s": [], "z": []}
    for tile in tiles:
        if tile in RIICHI_TILE_SET:
            grouped[tile[-1]].append(tile[:-1])
    parts = []
    for suit in ("m", "p", "s", "z"):
        if grouped[suit]:
            digits = "".join(sorted(grouped[suit], key=int))
            parts.append("%s%s" % (digits, suit))
    return "".join(parts)


def one_line_to_tiles(s: str) -> List[str]:
    """Parse one-line string like '123m456p' into ['1m','2m','3m','4p','5p','6p']."""
    tiles = []
    buf = []
    for ch in s:
        if ch.isdigit():
            buf.append(ch)
        elif ch in ("m", "p", "s", "z"):
            for d in buf:
                tiles.append(d + ch)
            buf = []
    return tiles


def tiles_to_136_array(tiles: Sequence[str]) -> List[int]:
    return TilesConverter.one_line_string_to_136_array(
        tiles_to_one_line_string(tiles)
    )


def tile_sort_key(tile: str) -> Tuple[int, int]:
    suit_order = {"m": 0, "p": 1, "s": 2, "z": 3}
    return suit_order[tile[-1]], int(tile[:-1])
