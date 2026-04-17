"""Verify and fix scenarios so they're winnable by optimal play."""

from collections import Counter
from typing import List, Optional

from mahjong.shanten import Shanten

from .engine_fallback import best_discard, get_shanten
from .scenario import Scenario, ScriptedDiscard
from .tiles import RIICHI_TILE_ORDER, hand_to_34_array

_shanten = Shanten()

# Tiles preferred for opponent discards (honors, terminals, near-terminals first)
OPP_DISCARD_ORDER = (
    ["1z", "2z", "3z", "4z", "5z", "6z", "7z"]
    + ["9m", "1m", "9p", "1p", "9s", "1s"]
    + ["8m", "2m", "8p", "2p", "8s", "2s"]
    + ["7m", "3m", "7p", "3p", "7s", "3s"]
    + ["6m", "4m", "6p", "4p", "6s", "4s"]
    + ["5m", "5p", "5s"]
)


def is_winnable(scenario: Scenario) -> tuple:
    """Run the engine through the scenario. Returns (won, win_turn_or_None)."""
    hand = list(scenario.starting_hand)
    visible: Counter = Counter()
    max_turns = min(scenario.max_turns, len(scenario.wall_draws))

    for turn in range(max_turns):
        drawn = scenario.wall_draws[turn]
        hand.append(drawn)

        if get_shanten(hand) == -1:
            return True, turn + 1

        discard = best_discard(hand, dict(visible))
        hand.remove(discard)
        visible[discard] = visible.get(discard, 0) + 1

        if turn < len(scenario.opponent_discards):
            for sd in scenario.opponent_discards[turn]:
                visible[sd.tile] = visible.get(sd.tile, 0) + 1

    return False, None


def _pick_useful_draw(hand_13: List[str], used: Counter) -> Optional[str]:
    """Pick a tile that maximally reduces shanten when added to hand."""
    hand_34 = hand_to_34_array(hand_13)
    current_sh = _shanten.calculate_shanten(hand_34)

    best_tile = None
    best_improvement = -1
    for idx in range(34):
        tile = RIICHI_TILE_ORDER[idx]
        if used.get(tile, 0) >= 4:
            continue
        if hand_34[idx] >= 4:
            continue
        hand_34[idx] += 1
        new_sh = _shanten.calculate_shanten(hand_34)
        hand_34[idx] -= 1
        improvement = current_sh - new_sh
        if improvement > best_improvement:
            best_improvement = improvement
            best_tile = tile

    return best_tile


def _pick_any_available(used: Counter) -> Optional[str]:
    """Pick any tile that hasn't been used 4 times yet (for padding)."""
    for tile in OPP_DISCARD_ORDER:
        if used.get(tile, 0) < 4:
            return tile
    return None


def _pick_neutral_tile(hand_13: List[str], used: Counter) -> Optional[str]:
    """Pick a tile for opponent discard. Prefer honors/terminals not needed by the hand."""
    hand_34 = hand_to_34_array(hand_13)
    current_sh = _shanten.calculate_shanten(hand_34)

    # First pass: tiles that don't reduce shanten (safe to give to opponent)
    for tile in OPP_DISCARD_ORDER:
        if used.get(tile, 0) >= 4:
            continue
        idx = RIICHI_TILE_ORDER.index(tile)
        hand_34[idx] += 1
        new_sh = _shanten.calculate_shanten(hand_34)
        hand_34[idx] -= 1
        if new_sh >= current_sh:
            return tile

    # Fallback: any available tile
    for tile in OPP_DISCARD_ORDER:
        if used.get(tile, 0) < 4:
            return tile

    return None


def fix_scenario(scenario: Scenario) -> Scenario:
    """Regenerate wall_draws and opponent_discards so the engine can win."""
    used: Counter = Counter()
    used.update(scenario.starting_hand)
    used.update(scenario.dora_indicators)

    hand = list(scenario.starting_hand)
    visible: Counter = Counter()
    wall: List[str] = []
    opp_discards: List[List[ScriptedDiscard]] = []
    won_at: Optional[int] = None

    for turn in range(scenario.max_turns):
        # Pick best draw for player
        drawn = _pick_useful_draw(hand, used)
        if drawn is None:
            break

        used[drawn] += 1
        wall.append(drawn)
        hand.append(drawn)

        # Check tsumo
        if get_shanten(hand) == -1:
            won_at = turn + 1
            break

        # Engine discards
        discard = best_discard(hand, dict(visible))
        hand.remove(discard)
        visible[discard] = visible.get(discard, 0) + 1

        # Generate opponent discards for this turn
        turn_d = []
        for player in [1, 2, 3]:
            opp_tile = _pick_neutral_tile(hand, used)
            if opp_tile is None:
                break
            turn_d.append(ScriptedDiscard(player=player, tile=opp_tile))
            used[opp_tile] = used.get(opp_tile, 0) + 1
            visible[opp_tile] = visible.get(opp_tile, 0) + 1
        opp_discards.append(turn_d)

    # Pad wall to max_turns with any available tile
    while len(wall) < scenario.max_turns:
        tile = _pick_any_available(used)
        if tile is None:
            break
        wall.append(tile)
        used[tile] = used.get(tile, 0) + 1

    # Pad opponent discards
    while len(opp_discards) < scenario.max_turns:
        turn_d = []
        for player in [1, 2, 3]:
            tile = _pick_any_available(used)
            if tile is None:
                break
            turn_d.append(ScriptedDiscard(player=player, tile=tile))
            used[tile] = used.get(tile, 0) + 1
        opp_discards.append(turn_d)

    return Scenario(
        id=scenario.id,
        name=scenario.name,
        description=scenario.description,
        difficulty=scenario.difficulty,
        round_wind=scenario.round_wind,
        seat_wind=scenario.seat_wind,
        dora_indicators=scenario.dora_indicators,
        starting_hand=scenario.starting_hand,
        wall_draws=wall,
        opponent_discards=opp_discards,
        max_turns=scenario.max_turns,
        opponent_riichi_turn=scenario.opponent_riichi_turn,
        optimal_win_turn=won_at,
        optimal_han=scenario.optimal_han,
    )
