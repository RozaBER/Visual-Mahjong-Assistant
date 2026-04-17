from app.tile_mapper import TileMapper


def test_tile_mapper_counts_are_ordered():
    mapper = TileMapper()
    counts = mapper.count_tiles(["3p", "1m", "1m", "7z", "2s", "3p"])
    assert list(counts.keys()) == ["1m", "3p", "2s", "7z"]
    assert counts["1m"] == 2
    assert counts["3p"] == 2


def test_tile_mapper_signature_is_stable():
    mapper = TileMapper()
    signature_a = mapper.state_signature(
        ["1m", "2m", "3m"],
        {"5p": 2, "1z": 1},
        {"7s": 1},
    )
    signature_b = mapper.state_signature(
        ["3m", "2m", "1m"],
        {"1z": 1, "5p": 2},
        {"7s": 1},
    )
    assert signature_a == signature_b
