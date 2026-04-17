"""Core simulation loop: run one scenario for one model."""

from collections import Counter
from typing import Any, Dict, List, Optional, Sequence

from .engine_fallback import best_discard, get_shanten
from .prompt import SYSTEM_PROMPT, build_retry_prompt, build_user_prompt
from .scenario import Scenario
from .scoring import composite_score, score_hand
from .tiles import validate_tile


class DiscardLogEntry:
    __slots__ = (
        "turn", "drawn_tile", "hand_before", "llm_discard",
        "engine_discard", "actual_discard", "used_fallback",
        "shanten_after",
    )

    def __init__(self, **kwargs: Any):
        for k, v in kwargs.items():
            setattr(self, k, v)

    def to_dict(self) -> Dict[str, Any]:
        return {s: getattr(self, s) for s in self.__slots__}


class SimulationResult:
    def __init__(
        self,
        scenario_id: str,
        model_id: str,
        won: bool,
        win_turn: Optional[int],
        win_type: Optional[str],
        total_turns: int,
        han: Optional[int],
        fu: Optional[int],
        points: Optional[int],
        yaku: Optional[List[str]],
        yaku_level: Optional[str],
        discard_log: List[DiscardLogEntry],
        errors: List[str],
        llm_latency_ms: List[int],
        fallback_count: int,
        composite_score_val: float,
    ):
        self.scenario_id = scenario_id
        self.model_id = model_id
        self.won = won
        self.win_turn = win_turn
        self.win_type = win_type
        self.total_turns = total_turns
        self.han = han
        self.fu = fu
        self.points = points
        self.yaku = yaku
        self.yaku_level = yaku_level
        self.discard_log = discard_log
        self.errors = errors
        self.llm_latency_ms = llm_latency_ms
        self.fallback_count = fallback_count
        self.composite_score_val = composite_score_val

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "model_id": self.model_id,
            "won": self.won,
            "win_turn": self.win_turn,
            "win_type": self.win_type,
            "total_turns": self.total_turns,
            "han": self.han,
            "fu": self.fu,
            "points": self.points,
            "yaku": self.yaku,
            "yaku_level": self.yaku_level,
            "discard_log": [e.to_dict() for e in self.discard_log],
            "errors": self.errors,
            "llm_latency_ms": self.llm_latency_ms,
            "fallback_count": self.fallback_count,
            "composite_score": self.composite_score_val,
        }


class Simulator:
    def __init__(self, llm_client: Any, verbose: bool = False, max_turns_override: Optional[int] = None):
        self.llm = llm_client
        self.verbose = verbose
        self.max_turns_override = max_turns_override

    def run(self, scenario: Scenario, model_id: str) -> SimulationResult:
        hand = list(scenario.starting_hand)
        visible: Dict[str, int] = Counter()
        own_discards: List[str] = []
        discard_log: List[DiscardLogEntry] = []
        errors: List[str] = []
        latencies: List[int] = []
        fallback_count = 0

        won = False
        win_turn = None
        win_type = None
        win_tile = None
        score_info: Dict[str, Any] = {}

        effective_max = scenario.max_turns
        if self.max_turns_override is not None:
            effective_max = min(effective_max, self.max_turns_override)
        max_turns = min(effective_max, len(scenario.wall_draws))

        for turn in range(max_turns):
            drawn = scenario.wall_draws[turn]
            hand.append(drawn)

            # Check tsumo
            sh = get_shanten(hand)
            if sh == -1:
                won = True
                win_turn = turn + 1
                win_type = "tsumo"
                win_tile = drawn
                score_info = score_hand(
                    hand, drawn, True,
                    scenario.dora_indicators,
                    scenario.round_wind, scenario.seat_wind,
                )
                if self.verbose:
                    print("  [%s] Turn %d: drew %s -> TSUMO WIN!" % (
                        scenario.id, turn + 1, drawn))
                break

            # Ask LLM for discard
            opponent_riichi = (
                scenario.opponent_riichi_turn is not None
                and turn >= scenario.opponent_riichi_turn
            )
            user_prompt = build_user_prompt(
                hand, drawn, turn, dict(visible), own_discards,
                scenario.dora_indicators, scenario.round_wind,
                scenario.seat_wind, sh, opponent_riichi,
            )

            llm_tile, latency = self.llm.request_discard(
                SYSTEM_PROMPT, user_prompt, model_id,
            )
            latencies.append(latency)

            # Validate
            used_fallback = False
            actual = llm_tile

            if actual is None or actual not in hand:
                # Retry once
                retry_prompt = build_retry_prompt(
                    user_prompt,
                    str(llm_tile) if llm_tile else "(no response)",
                    hand,
                )
                retry_tile, retry_lat = self.llm.request_discard(
                    SYSTEM_PROMPT, retry_prompt, model_id,
                )
                latencies.append(retry_lat)

                if retry_tile and retry_tile in hand:
                    actual = retry_tile
                else:
                    # Fallback to engine
                    actual = best_discard(hand, dict(visible))
                    used_fallback = True
                    fallback_count += 1
                    errors.append(
                        "Turn %d: LLM gave invalid discard '%s', used engine fallback '%s'"
                        % (turn + 1, llm_tile, actual)
                    )

            engine_rec = best_discard(hand, dict(visible))

            # Execute discard
            hand.remove(actual)
            own_discards.append(actual)
            visible[actual] = visible.get(actual, 0) + 1

            shanten_after = get_shanten(hand)

            discard_log.append(DiscardLogEntry(
                turn=turn + 1,
                drawn_tile=drawn,
                hand_before=list(hand) + [actual],  # 14 tiles before discard
                llm_discard=llm_tile,
                engine_discard=engine_rec,
                actual_discard=actual,
                used_fallback=used_fallback,
                shanten_after=shanten_after,
            ))

            if self.verbose:
                fb = " [FALLBACK]" if used_fallback else ""
                print("  [%s] Turn %d: drew %s, discard %s%s, shanten=%d" % (
                    scenario.id, turn + 1, drawn, actual, fb, shanten_after))

            # Opponent discards
            if turn < len(scenario.opponent_discards):
                for sd in scenario.opponent_discards[turn]:
                    visible[sd.tile] = visible.get(sd.tile, 0) + 1

        total_turns = len(discard_log) + (1 if won else 0)

        cs = composite_score(
            won, win_turn,
            score_info.get("han"), score_info.get("points"),
            fallback_count, total_turns, scenario.max_turns,
        )

        return SimulationResult(
            scenario_id=scenario.id,
            model_id=model_id,
            won=won,
            win_turn=win_turn,
            win_type=win_type,
            total_turns=total_turns,
            han=score_info.get("han"),
            fu=score_info.get("fu"),
            points=score_info.get("points"),
            yaku=score_info.get("yaku"),
            yaku_level=score_info.get("yaku_level"),
            discard_log=discard_log,
            errors=errors,
            llm_latency_ms=latencies,
            fallback_count=fallback_count,
            composite_score_val=cs,
        )
