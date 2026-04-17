"""Deterministic scenario generator using seeded RNG."""

import json
import random
from collections import Counter
from pathlib import Path
from typing import List, Optional, Sequence

from .scenario import Scenario, ScriptedDiscard
from .tiles import RIICHI_TILE_ORDER, RIICHI_TILE_SET, index_34_to_mpsz


class WallBuilder:
    """Build a valid 136-tile wall and deal deterministically from a seed."""

    def __init__(self, seed: int):
        self.rng = random.Random(seed)
        # 136 tiles: 4 copies of each of 34 tile types
        self.wall = []
        for i in range(34):
            tile = RIICHI_TILE_ORDER[i]
            for _ in range(4):
                self.wall.append(tile)
        self.rng.shuffle(self.wall)
        self.pointer = 0

    def deal(self, count: int) -> List[str]:
        tiles = self.wall[self.pointer : self.pointer + count]
        self.pointer += count
        return tiles

    def deal_hand(self, count: int = 13) -> List[str]:
        return self.deal(count)

    def deal_draws(self, count: int = 18) -> List[str]:
        return self.deal(count)

    def deal_dora(self, count: int = 1) -> List[str]:
        return self.deal(count)

    def deal_opponent_discards(
        self, num_turns: int, num_opponents: int = 3
    ) -> List[List[ScriptedDiscard]]:
        """Deal tiles for opponents, simulating their discards each turn."""
        # Give each opponent a hand
        opp_hands = [self.deal(13) for _ in range(num_opponents)]
        result = []
        for turn in range(num_turns):
            turn_discards = []
            for opp_idx in range(num_opponents):
                if opp_hands[opp_idx]:
                    # Draw one tile then discard one (just pop from their hand)
                    extra = self.deal(1)
                    opp_hands[opp_idx].extend(extra)
                    # Discard a random tile
                    discard_idx = self.rng.randint(0, len(opp_hands[opp_idx]) - 1)
                    discarded = opp_hands[opp_idx].pop(discard_idx)
                    turn_discards.append(
                        ScriptedDiscard(player=opp_idx + 1, tile=discarded)
                    )
            result.append(turn_discards)
        return result


def generate_scenario(
    seed: int,
    scenario_id: str,
    name: str,
    description: str,
    difficulty: str = "medium",
    round_wind: str = "1z",
    seat_wind: str = "1z",
    max_turns: int = 18,
) -> Scenario:
    """Generate a complete random scenario from a seed."""
    wb = WallBuilder(seed)
    dora = wb.deal_dora(1)
    hand = wb.deal_hand(13)
    draws = wb.deal_draws(max_turns)
    opp_discards = wb.deal_opponent_discards(max_turns)

    return Scenario(
        id=scenario_id,
        name=name,
        description=description,
        difficulty=difficulty,
        round_wind=round_wind,
        seat_wind=seat_wind,
        dora_indicators=dora,
        starting_hand=hand,
        wall_draws=draws,
        opponent_discards=opp_discards,
        max_turns=max_turns,
    )


def validate_crafted_tiles(
    starting_hand: Sequence[str],
    wall_draws: Sequence[str],
    dora_indicators: Sequence[str],
    opponent_discards: Sequence[Sequence[dict]],
) -> List[str]:
    """Validate that no tile type exceeds 4 copies across all fields."""
    counts: Counter = Counter()
    counts.update(starting_hand)
    counts.update(wall_draws)
    counts.update(dora_indicators)
    for turn in opponent_discards:
        for sd in turn:
            tile = sd["tile"] if isinstance(sd, dict) else sd.tile
            counts[tile] += 1
    errors = []
    for tile, count in counts.items():
        if tile not in RIICHI_TILE_SET:
            errors.append("Invalid tile: %s" % tile)
        elif count > 4:
            errors.append("%s appears %d times (max 4)" % (tile, count))
    return errors


def save_scenario(scenario: Scenario, path: str) -> None:
    """Save scenario to JSON file."""
    data = scenario.model_dump()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
