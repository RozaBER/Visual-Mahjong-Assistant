"""Tests for scenario loading and validation."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eval.scenario import Scenario, ScriptedDiscard, load_all_scenarios, load_scenario

SCENARIOS_DIR = str(Path(__file__).resolve().parents[1] / "scenarios")


def test_load_single_scenario():
    sc = load_scenario(SCENARIOS_DIR + "/02_medium_2shanten.json")
    assert sc.id == "02_medium_2shanten"
    assert len(sc.starting_hand) == 13
    assert len(sc.wall_draws) == 18
    assert len(sc.dora_indicators) >= 1


def test_load_all_scenarios():
    scenarios = load_all_scenarios(SCENARIOS_DIR)
    assert len(scenarios) == 4
    ids = [s.id for s in scenarios]
    assert "02_medium_2shanten" in ids
    assert "04_honor_heavy" in ids
    assert "05_flush_potential" in ids
    assert "08_defensive" in ids


def test_scenario_tile_validation():
    """All built-in scenarios should have valid tile names."""
    scenarios = load_all_scenarios(SCENARIOS_DIR)
    for sc in scenarios:
        # If validation passes without exception, tiles are valid
        assert sc.starting_hand is not None


def test_scenario_model_validation():
    """Test that invalid hand size is rejected."""
    import pytest
    with pytest.raises(Exception):
        Scenario(
            id="bad", name="bad", description="bad", difficulty="easy",
            round_wind="1z", seat_wind="1z", dora_indicators=["1m"],
            starting_hand=["1m", "2m"],  # only 2 tiles, should fail
            wall_draws=[], opponent_discards=[], max_turns=18,
        )


def test_defensive_scenario_has_riichi():
    sc = load_scenario(SCENARIOS_DIR + "/08_defensive.json")
    assert sc.opponent_riichi_turn == 2
