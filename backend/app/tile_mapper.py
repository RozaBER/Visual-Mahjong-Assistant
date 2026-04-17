from collections import Counter
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


YOLO_TO_MPSZ = {
    "1B": "1s",
    "2B": "2s",
    "3B": "3s",
    "4B": "4s",
    "5B": "5s",
    "6B": "6s",
    "7B": "7s",
    "8B": "8s",
    "9B": "9s",
    "1C": "1m",
    "2C": "2m",
    "3C": "3m",
    "4C": "4m",
    "5C": "5m",
    "6C": "6m",
    "7C": "7m",
    "8C": "8m",
    "9C": "9m",
    "1D": "1p",
    "2D": "2p",
    "3D": "3p",
    "4D": "4p",
    "5D": "5p",
    "6D": "6p",
    "7D": "7p",
    "8D": "8p",
    "9D": "9p",
    "EW": "1z",
    "SW": "2z",
    "WW": "3z",
    "NW": "4z",
    "WD": "5z",
    "GD": "6z",
    "RD": "7z",
}

RIICHI_TILE_ORDER = [
    "%d%s" % (digit, suit)
    for suit in ("m", "p", "s")
    for digit in range(1, 10)
] + ["1z", "2z", "3z", "4z", "5z", "6z", "7z"]

RIICHI_TILE_SET = set(RIICHI_TILE_ORDER)


class TileMapper:
    def map_class_name(self, class_name: str) -> Optional[str]:
        return YOLO_TO_MPSZ.get(class_name)

    def detections_to_hand(self, detections: Sequence[dict]) -> Tuple[List[str], List[str]]:
        warnings = []
        valid = []
        for detection in sorted(detections, key=lambda item: item["x"]):
            tile = self.map_class_name(detection["class"])
            if tile is None:
                warnings.append("Unsupported tile class detected in the hand ROI: %s" % detection["class"])
                continue
            valid.append(tile)
        return valid, warnings

    def detections_to_counts(self, detections: Sequence[dict], label: str) -> Tuple[Dict[str, int], List[str]]:
        warnings = []
        tiles = []
        for detection in detections:
            tile = self.map_class_name(detection["class"])
            if tile is None:
                warnings.append("Unsupported tile class detected in the %s ROI: %s" % (label, detection["class"]))
                continue
            tiles.append(tile)
        return self.count_tiles(tiles), warnings

    def count_tiles(self, tiles: Iterable[str]) -> Dict[str, int]:
        counts = Counter(tile for tile in tiles if tile in RIICHI_TILE_SET)
        ordered = {}
        for tile in RIICHI_TILE_ORDER:
            if counts.get(tile):
                ordered[tile] = counts[tile]
        return ordered

    def combined_counts(self, *count_maps: Dict[str, int]) -> Dict[str, int]:
        counts = Counter()
        for count_map in count_maps:
            counts.update(count_map)
        ordered = {}
        for tile in RIICHI_TILE_ORDER:
            if counts.get(tile):
                ordered[tile] = counts[tile]
        return ordered

    def validate_total_counts(
        self, hand_tiles: Sequence[str], river_counts: Dict[str, int], meld_counts: Dict[str, int]
    ) -> List[str]:
        warnings = []
        totals = Counter(hand_tiles)
        totals.update(river_counts)
        totals.update(meld_counts)
        for tile, count in totals.items():
            if count > 4:
                warnings.append("%s appears %d times, which exceeds the four-tile limit." % (tile, count))
        return warnings

    def state_signature(
        self, hand_tiles: Sequence[str], river_counts: Dict[str, int], meld_counts: Dict[str, int]
    ) -> str:
        hand_signature = ",".join(sorted(hand_tiles, key=self.tile_sort_key))
        river_signature = ",".join("%s:%d" % (tile, river_counts[tile]) for tile in sorted(river_counts, key=self.tile_sort_key))
        meld_signature = ",".join("%s:%d" % (tile, meld_counts[tile]) for tile in sorted(meld_counts, key=self.tile_sort_key))
        return "|".join([hand_signature, river_signature, meld_signature])

    def tile_sort_key(self, tile: str) -> Tuple[int, int]:
        suit_order = {"m": 0, "p": 1, "s": 2, "z": 3}
        return suit_order[tile[-1]], int(tile[:-1])

    def tiles_to_one_line_string(self, tiles: Sequence[str]) -> str:
        grouped = {"m": [], "p": [], "s": [], "z": []}
        for tile in tiles:
            if tile in RIICHI_TILE_SET:
                grouped[tile[-1]].append(tile[:-1])
        parts = []
        for suit in ("m", "p", "s", "z"):
            if grouped[suit]:
                digits = "".join(sorted(grouped[suit], key=int))
                parts.append("%s%s" % (digits, suit))
        return "".join(parts)
