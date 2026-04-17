"""Scenario data model and loader."""

import json
from collections import Counter
from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel, field_validator

from .tiles import RIICHI_TILE_SET


class ScriptedDiscard(BaseModel):
    player: int  # 1, 2, or 3
    tile: str


class Scenario(BaseModel):
    id: str
    name: str
    description: str
    difficulty: str  # easy / medium / hard

    round_wind: str  # 1z=East, 2z=South
    seat_wind: str
    dora_indicators: List[str]

    starting_hand: List[str]  # exactly 13 tiles
    wall_draws: List[str]  # ordered draw sequence
    opponent_discards: List[List[ScriptedDiscard]]  # per-turn opponent discards

    max_turns: int = 18
    optimal_win_turn: Optional[int] = None
    optimal_han: Optional[int] = None

    # Optional: opponent riichi event for defensive scenarios
    opponent_riichi_turn: Optional[int] = None  # turn number when opponent declares riichi

    @field_validator("starting_hand")
    @classmethod
    def validate_hand_size(cls, v: List[str]) -> List[str]:
        if len(v) != 13:
            raise ValueError("Starting hand must be exactly 13 tiles, got %d" % len(v))
        return v

    @field_validator("starting_hand", "wall_draws", "dora_indicators")
    @classmethod
    def validate_tiles(cls, v: List[str]) -> List[str]:
        for t in v:
            if t not in RIICHI_TILE_SET:
                raise ValueError("Invalid tile: %s" % t)
        return v

    def validate_tile_counts(self) -> List[str]:
        """Check no tile type exceeds 4 copies across all fields."""
        counts: Counter = Counter()
        counts.update(self.starting_hand)
        counts.update(self.wall_draws)
        counts.update(self.dora_indicators)
        for turn_discards in self.opponent_discards:
            for sd in turn_discards:
                counts[sd.tile] += 1
        warnings = []
        for tile, count in counts.items():
            if count > 4:
                warnings.append("%s appears %d times (max 4)" % (tile, count))
        return warnings


def load_scenario(path: str) -> Scenario:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return Scenario(**data)


def load_all_scenarios(directory: str) -> List[Scenario]:
    d = Path(directory)
    files = sorted(d.glob("*.json"))
    return [load_scenario(str(f)) for f in files]
