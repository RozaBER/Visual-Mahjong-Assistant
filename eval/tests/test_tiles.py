"""Tests for tile conversion utilities."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eval.tiles import (
    MPSZ_TO_34,
    RIICHI_TILE_ORDER,
    hand_to_34_array,
    index_34_to_mpsz,
    mpsz_to_34,
    one_line_to_tiles,
    tile_sort_key,
    tiles_to_136_array,
    tiles_to_one_line_string,
    validate_tile,
)


def test_tile_order_length():
    assert len(RIICHI_TILE_ORDER) == 34


def test_mpsz_to_34_roundtrip():
    for idx, tile in enumerate(RIICHI_TILE_ORDER):
        assert mpsz_to_34(tile) == idx
        assert index_34_to_mpsz(idx) == tile


def test_validate_tile():
    assert validate_tile("1m")
    assert validate_tile("9s")
    assert validate_tile("7z")
    assert not validate_tile("0m")
    assert not validate_tile("8z")
    assert not validate_tile("hello")


def test_tiles_to_one_line_string():
    tiles = ["1m", "2m", "3m", "1p", "2p", "3p"]
    result = tiles_to_one_line_string(tiles)
    assert result == "123m123p"


def test_tiles_to_one_line_string_with_honors():
    tiles = ["1z", "2z", "7z", "5s"]
    result = tiles_to_one_line_string(tiles)
    assert result == "5s127z"


def test_one_line_to_tiles():
    assert one_line_to_tiles("123m456p") == ["1m", "2m", "3m", "4p", "5p", "6p"]
    assert one_line_to_tiles("19m19p19s1234567z") == [
        "1m", "9m", "1p", "9p", "1s", "9s",
        "1z", "2z", "3z", "4z", "5z", "6z", "7z",
    ]


def test_hand_to_34_array():
    hand = ["1m", "1m", "1m", "2m"]
    arr = hand_to_34_array(hand)
    assert arr[0] == 3  # 1m
    assert arr[1] == 1  # 2m
    assert sum(arr) == 4


def test_tiles_to_136_array():
    tiles = ["1m", "2m", "3m"]
    result = tiles_to_136_array(tiles)
    assert len(result) == 3


def test_tile_sort_key():
    tiles = ["7z", "1s", "5m", "3p"]
    sorted_tiles = sorted(tiles, key=tile_sort_key)
    assert sorted_tiles == ["5m", "3p", "1s", "7z"]
