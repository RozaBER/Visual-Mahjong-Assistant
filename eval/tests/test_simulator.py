"""Tests for the simulation loop using MockLLMClient."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eval.llm_client import MockLLMClient
from eval.scenario import load_scenario
from eval.simulator import Simulator

SCENARIOS_DIR = str(Path(__file__).resolve().parents[1] / "scenarios")


def test_simulator_runs_with_mock():
    """Simulator should complete without errors using mock (engine fallback)."""
    client = MockLLMClient()
    sim = Simulator(client, verbose=False)
    sc = load_scenario(SCENARIOS_DIR + "/02_medium_2shanten.json")
    result = sim.run(sc, "mock")

    assert result.scenario_id == "02_medium_2shanten"
    assert result.model_id == "mock"
    assert result.total_turns >= 0
    assert result.fallback_count >= 0
    assert isinstance(result.discard_log, list)


def test_simulator_all_scenarios_with_mock():
    """Run all scenarios with mock to ensure none crash."""
    from eval.scenario import load_all_scenarios

    client = MockLLMClient()
    sim = Simulator(client, verbose=False)
    scenarios = load_all_scenarios(SCENARIOS_DIR)

    for sc in scenarios:
        result = sim.run(sc, "mock")
        assert result.scenario_id == sc.id
        assert result.total_turns >= 0


def test_simulator_result_serialization():
    """Result.to_dict() should produce valid dict."""
    client = MockLLMClient()
    sim = Simulator(client, verbose=False)
    sc = load_scenario(SCENARIOS_DIR + "/02_medium_2shanten.json")
    result = sim.run(sc, "mock")
    d = result.to_dict()

    assert "scenario_id" in d
    assert "won" in d
    assert "discard_log" in d
    assert isinstance(d["discard_log"], list)


def test_simulator_mock_always_fallback():
    """Mock client always returns None, so fallback_count == total turns played."""
    client = MockLLMClient()
    sim = Simulator(client, verbose=False)
    sc = load_scenario(SCENARIOS_DIR + "/02_medium_2shanten.json")
    result = sim.run(sc, "mock")

    # Every turn should use fallback since mock returns None
    assert result.fallback_count == len(result.discard_log)
