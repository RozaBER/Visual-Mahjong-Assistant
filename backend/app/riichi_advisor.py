from typing import Any, Dict, List, Optional, Sequence, Tuple

from mahjong.meld import Meld
from mahjong.shanten import Shanten
from mahjong.tile import TilesConverter

from .tile_mapper import RIICHI_TILE_ORDER, TileMapper


class RiichiAdvisor:
    def __init__(self):
        self.shanten_calculator = Shanten()
        self.index_to_mpsz = list(RIICHI_TILE_ORDER)
        self.tile_mapper = TileMapper()
        self.visible_tiles = [0] * 34

    def analyze(self, hand_tiles: Sequence[str], visible_counts: Dict[str, int]) -> Dict[str, Any]:
        if len(hand_tiles) not in (13, 14):
            return {
                "mode": "unavailable",
                "summary": "The hand tile count is invalid, so no rule-based advice can be generated.",
                "top_discards": [],
                "waits": [],
                "watch_list": [],
                "keep_list": [],
            }

        hand_136 = TilesConverter.one_line_string_to_136_array(
            self.tile_mapper.tiles_to_one_line_string(hand_tiles)
        )
        self.reset_visible_tiles()
        self.load_visible_counts(visible_counts)

        if len(hand_tiles) == 14:
            candidates = self.rank_discards(hand_136)
            if not candidates:
                return {
                    "mode": "unavailable",
                    "summary": "No discard recommendation could be generated.",
                    "top_discards": [],
                    "waits": [],
                    "watch_list": [],
                    "keep_list": [],
                }

            best = candidates[0]
            hand_13 = self._remove_tile_from_hand(hand_136, best["discard_id"])
            opportunities = self.analyze_opportunities(hand_13)
            summary = self.format_suggestions(
                dict(best, opportunities=opportunities), result_type="discard"
            )
            return {
                "mode": "discard",
                "summary": summary,
                "shanten": best["shanten"],
                "ukeire": best["ukeire"],
                "best_discard": best["discard_tile"],
                "top_discards": candidates[:5],
                "waits": opportunities.get("win_list", []),
                "watch_list": opportunities.get("watch_list", []),
                "keep_list": opportunities.get("keep_list", []),
            }

        opportunities = self.analyze_opportunities(hand_136)
        current_shanten = opportunities.get("current_shanten")
        current_ukeire = opportunities.get("current_ukeire")
        summary = self.format_suggestions(opportunities, result_type="opportunity")
        return {
            "mode": "wait",
            "summary": summary,
            "shanten": current_shanten,
            "ukeire": current_ukeire,
            "best_discard": None,
            "top_discards": [],
            "waits": opportunities.get("win_list", []),
            "watch_list": opportunities.get("watch_list", []),
            "keep_list": opportunities.get("keep_list", []),
        }

    def reset_visible_tiles(self) -> None:
        self.visible_tiles = [0] * 34

    def load_visible_counts(self, counts: Dict[str, int]) -> None:
        index_map = {tile: idx for idx, tile in enumerate(self.index_to_mpsz)}
        for tile, count in counts.items():
            tile_index = index_map.get(tile)
            if tile_index is not None:
                self.visible_tiles[tile_index] = count

    def _to_34_array(self, hand_136: List[int]) -> List[int]:
        hand_34 = [0] * 34
        for tile in hand_136:
            hand_34[tile // 4] += 1
        return hand_34

    def _get_full_hand_34(self, hidden_hand_136: List[int], melds: Optional[List[Meld]] = None) -> List[int]:
        hand_34 = self._to_34_array(hidden_hand_136)
        if melds:
            for meld in melds:
                for tile in meld.tiles:
                    hand_34[tile // 4] += 1
        return hand_34

    def _get_ukeire(self, hand_34: List[int], current_shanten: int) -> Tuple[int, List[str]]:
        ukeire_count = 0
        ukeire_tiles = []
        for index in range(34):
            if hand_34[index] >= 4:
                continue
            hand_34[index] += 1
            new_shanten = self.shanten_calculator.calculate_shanten(hand_34)
            hand_34[index] -= 1
            if new_shanten < current_shanten:
                remaining = 4 - (hand_34[index] + self.visible_tiles[index])
                ukeire_count += max(remaining, 0)
                ukeire_tiles.append(self.index_to_mpsz[index])
        return ukeire_count, ukeire_tiles

    def rank_discards(self, hand_14: List[int], melds: Optional[List[Meld]] = None) -> List[Dict[str, Any]]:
        hidden_hand_34 = self._to_34_array(hand_14)
        full_hand_34 = self._get_full_hand_34(hand_14, melds)
        candidates = []

        unique_tiles = [index for index, count in enumerate(hidden_hand_34) if count > 0]
        for tile_index in unique_tiles:
            full_hand_34[tile_index] -= 1
            self.visible_tiles[tile_index] += 1
            shanten = self.shanten_calculator.calculate_shanten(full_hand_34)
            ukeire, ukeire_tiles = self._get_ukeire(full_hand_34, shanten)
            candidates.append(
                {
                    "tile": self.index_to_mpsz[tile_index],
                    "discard_tile": self.index_to_mpsz[tile_index],
                    "discard_id": tile_index,
                    "shanten": shanten,
                    "ukeire": ukeire,
                    "ukeire_tiles": ukeire_tiles,
                }
            )
            self.visible_tiles[tile_index] -= 1
            full_hand_34[tile_index] += 1

        candidates.sort(key=lambda item: (item["shanten"], -item["ukeire"], self._tile_index(item["discard_tile"])))
        return candidates

    def _remove_tile_from_hand(self, hand_136: List[int], tile_index: int) -> List[int]:
        hand_copy = list(hand_136)
        for tile in hand_copy:
            if tile // 4 == tile_index:
                hand_copy.remove(tile)
                break
        return hand_copy

    def generate_lookup_table(self, hand_13: List[int], melds: Optional[List[Meld]] = None) -> Dict[str, Any]:
        lookup_table = {}
        full_hand_34 = self._get_full_hand_34(hand_13, melds)

        for draw_index in range(34):
            if full_hand_34[draw_index] >= 4:
                continue
            draw_str = self.index_to_mpsz[draw_index]
            full_hand_34[draw_index] += 1

            locked_34 = [0] * 34
            if melds:
                for meld in melds:
                    for tile in meld.tiles:
                        locked_34[tile // 4] += 1

            candidate_list = []
            unique_tiles = [index for index, count in enumerate(full_hand_34) if count > 0]
            for discard_index in unique_tiles:
                if full_hand_34[discard_index] <= locked_34[discard_index]:
                    continue
                full_hand_34[discard_index] -= 1
                self.visible_tiles[discard_index] += 1
                shanten = self.shanten_calculator.calculate_shanten(full_hand_34)
                ukeire, _ = self._get_ukeire(full_hand_34, shanten)
                self.visible_tiles[discard_index] -= 1
                full_hand_34[discard_index] += 1
                candidate_list.append((shanten, -ukeire, discard_index))

            if candidate_list:
                candidate_list.sort()
                best_shanten, best_negative_ukeire, best_discard_index = candidate_list[0]
                lookup_table[draw_str] = {
                    "discard": self.index_to_mpsz[best_discard_index],
                    "ukeire": -best_negative_ukeire,
                    "shanten": best_shanten,
                }

            full_hand_34[draw_index] -= 1

        return lookup_table

    def _simulate_meld_and_discard(
        self,
        full_hand_34: List[int],
        locked_34: List[int],
        incoming_tile_idx: int,
        meld_indices: List[int],
    ) -> Tuple[int, int, int]:
        full_hand_34[incoming_tile_idx] += 1
        for index in meld_indices:
            locked_34[index] += 1

        best_shanten = 99
        best_ukeire = -1
        best_discard_idx = -1
        unique_tiles = [index for index, count in enumerate(full_hand_34) if count > 0]

        for discard_index in unique_tiles:
            if full_hand_34[discard_index] <= locked_34[discard_index]:
                continue

            full_hand_34[discard_index] -= 1
            self.visible_tiles[discard_index] += 1
            shanten = self.shanten_calculator.calculate_shanten(full_hand_34)
            ukeire, _ = self._get_ukeire(full_hand_34, shanten)
            if shanten < best_shanten or (shanten == best_shanten and ukeire > best_ukeire):
                best_shanten = shanten
                best_ukeire = ukeire
                best_discard_idx = discard_index
            self.visible_tiles[discard_index] -= 1
            full_hand_34[discard_index] += 1

        for index in meld_indices:
            locked_34[index] -= 1
        full_hand_34[incoming_tile_idx] -= 1
        return best_shanten, best_ukeire, best_discard_idx

    def analyze_opportunities(self, hand_13: List[int], melds: Optional[List[Meld]] = None) -> Dict[str, Any]:
        full_hand_34 = self._get_full_hand_34(hand_13, melds)
        current_shanten = self.shanten_calculator.calculate_shanten(full_hand_34)
        current_ukeire, _ = self._get_ukeire(full_hand_34, current_shanten)

        result = {
            "current_shanten": current_shanten,
            "current_ukeire": current_ukeire,
            "win_list": [],
            "watch_list": [],
            "keep_list": [],
        }

        if current_shanten == 0:
            _, winning_tiles = self._get_ukeire(full_hand_34, current_shanten)
            result["win_list"] = winning_tiles

        hidden_hand_34 = self._to_34_array(hand_13)
        locked_34 = [0] * 34
        if melds:
            for meld in melds:
                for tile in meld.tiles:
                    locked_34[tile // 4] += 1

        for index in range(34):
            tile_str = self.index_to_mpsz[index]

            if hidden_hand_34[index] >= 2:
                best_pon_shanten, best_pon_ukeire, best_pon_discard = self._simulate_meld_and_discard(
                    full_hand_34, locked_34, index, [index, index, index]
                )
                if best_pon_shanten < current_shanten or (
                    best_pon_shanten == current_shanten and best_pon_ukeire > current_ukeire
                ):
                    result["watch_list"].append(
                        {
                            "tile": tile_str,
                            "action": "PON",
                            "shanten_after": best_pon_shanten,
                            "ukeire_after": best_pon_ukeire,
                            "discard_suggestion": self.index_to_mpsz[best_pon_discard] if best_pon_discard != -1 else "",
                            "used_tiles": [],
                        }
                    )

            if hidden_hand_34[index] == 3:
                full_hand_34[index] += 1
                kan_shanten = self.shanten_calculator.calculate_shanten(full_hand_34)
                full_hand_34[index] -= 1
                if kan_shanten <= current_shanten:
                    result["watch_list"].append(
                        {
                            "tile": tile_str,
                            "action": "KAN",
                            "shanten_after": kan_shanten,
                            "ukeire_after": -1,
                            "discard_suggestion": "",
                            "used_tiles": [],
                        }
                    )

            if index < 27:
                combinations = []

                def has_hidden(candidate: int) -> bool:
                    return 0 <= candidate < 34 and hidden_hand_34[candidate] > 0

                if index % 9 >= 2 and has_hidden(index - 2) and has_hidden(index - 1):
                    combinations.append([index - 2, index - 1, index])
                if index % 9 >= 1 and index % 9 <= 7 and has_hidden(index - 1) and has_hidden(index + 1):
                    combinations.append([index - 1, index, index + 1])
                if index % 9 <= 6 and has_hidden(index + 1) and has_hidden(index + 2):
                    combinations.append([index, index + 1, index + 2])

                for combination in combinations:
                    best_chi_shanten, best_chi_ukeire, best_chi_discard = self._simulate_meld_and_discard(
                        full_hand_34, locked_34, index, combination
                    )
                    if best_chi_shanten < current_shanten or (
                        best_chi_shanten == current_shanten and best_chi_ukeire > current_ukeire
                    ):
                        used_indices = [value for value in combination if value != index]
                        result["watch_list"].append(
                            {
                                "tile": tile_str,
                                "action": "CHI",
                                "shanten_after": best_chi_shanten,
                                "ukeire_after": best_chi_ukeire,
                                "discard_suggestion": self.index_to_mpsz[best_chi_discard] if best_chi_discard != -1 else "",
                                "used_tiles": [self.index_to_mpsz[value] for value in used_indices],
                            }
                        )

        lookup = self.generate_lookup_table(hand_13, melds)
        for draw_tile, data in lookup.items():
            if data["discard"] != draw_tile:
                result["keep_list"].append(
                    {
                        "draw": draw_tile,
                        "discard": data["discard"],
                        "shanten": data["shanten"],
                        "ukeire": data["ukeire"],
                    }
                )

        result["keep_list"].sort(
            key=lambda item: (item["shanten"], -item["ukeire"], self._tile_index(item["draw"]))
        )
        return result

    def format_suggestions(self, engine_result: Dict[str, Any], result_type: str = "opportunity") -> str:
        if not engine_result:
            return "No rule-based advice was generated."

        lines = []
        if result_type == "discard":
            tile = engine_result.get("discard_tile", "?")
            shanten = engine_result.get("shanten", -1)
            ukeire = engine_result.get("ukeire", -1)
            lines.append("Discard %s (Shanten: %s, Ukeire: %s)" % (tile, shanten, ukeire))
            opportunities = engine_result.get("opportunities")
            if opportunities:
                lines.append(self.format_suggestions(opportunities, result_type="opportunity"))
            return "  ".join(lines)

        if engine_result.get("win_list"):
            lines.append("Winning tiles: %s" % ", ".join(engine_result["win_list"]))

        keep_list = engine_result.get("keep_list", [])
        if keep_list:
            for item in keep_list[:5]:
                lines.append(
                    "Draw %s -> Discard %s (Shanten: %s, Ukeire: %s)"
                    % (item["draw"], item["discard"], item["shanten"], item["ukeire"])
                )

        watch_list = engine_result.get("watch_list", [])
        for item in watch_list[:5]:
            action_names = {"CHI": "Call CHI", "PON": "Call PON", "KAN": "Call KAN"}
            action_name = action_names.get(item["action"], item["action"])
            discard_part = ""
            if item.get("discard_suggestion"):
                discard_part = ", then discard %s" % item["discard_suggestion"]
            lines.append(
                "%s %s%s" % (action_name, item["tile"], discard_part)
            )

        return "  ".join(lines) if lines else "Wait for a more stable table state before analyzing again."

    def _tile_index(self, tile: str) -> int:
        return self.index_to_mpsz.index(tile)
