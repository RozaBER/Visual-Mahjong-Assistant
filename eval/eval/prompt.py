"""System and user prompt templates for LLM discard decisions."""

from typing import Dict, List, Optional, Sequence

SYSTEM_PROMPT = (
    "You are an expert Riichi Mahjong player. You will be given the current state of a "
    "Riichi Mahjong game and must choose exactly ONE tile to discard from your hand.\n\n"
    "RULES REMINDER:\n"
    "- Your hand has 14 tiles (13 + 1 drawn). You must discard one to return to 13.\n"
    "- Tile notation: 1m-9m (man/characters), 1p-9p (pin/circles), 1s-9s (sou/bamboo), "
    "1z-7z (honors: East, South, West, North, Haku, Hatsu, Chun).\n"
    "- Goal: reduce shanten (distance to a complete hand) and maximize ukeire (acceptance count).\n"
    "- Shanten -1 = complete/winning hand. Shanten 0 = tenpai (one tile away).\n"
    "- Consider visible tiles (already discarded) — those tiles have fewer remaining copies.\n"
    "- Dora indicator's NEXT tile in sequence is the actual dora (worth +1 han each). "
    "For number tiles: indicator 4m means dora is 5m. For winds: East->South->West->North->East. "
    "For dragons: Haku->Hatsu->Chun->Haku.\n\n"
    "RESPONSE FORMAT: You MUST respond with ONLY a JSON object: {\"discard\": \"<tile>\"}\n"
    "Example: {\"discard\": \"3p\"}\n\n"
    "The tile you choose MUST be one of the 14 tiles currently in your hand."
)

WIND_NAMES = {"1z": "East", "2z": "South", "3z": "West", "4z": "North"}


def build_user_prompt(
    hand: Sequence[str],
    drawn_tile: str,
    turn: int,
    visible_tiles: Dict[str, int],
    own_discards: List[str],
    dora_indicators: Sequence[str],
    round_wind: str,
    seat_wind: str,
    shanten: int,
    opponent_riichi: bool = False,
) -> str:
    visible_str = ", ".join(
        "%s x%d" % (t, c) for t, c in sorted(visible_tiles.items()) if c > 0
    )
    own_str = ", ".join(own_discards) if own_discards else "(none)"
    dora_str = ", ".join(dora_indicators)
    hand_str = " ".join(hand)

    lines = [
        "Turn %d | Round: %s | Seat: %s" % (
            turn + 1, WIND_NAMES.get(round_wind, round_wind),
            WIND_NAMES.get(seat_wind, seat_wind)),
        "Dora indicator(s): %s" % dora_str,
        "",
        "Your hand (14 tiles): %s" % hand_str,
        "You just drew: %s" % drawn_tile,
        "",
        "Your previous discards: %s" % own_str,
        "Visible discards on table: %s" % (visible_str if visible_str else "(none)"),
        "",
        "Current shanten: %d" % shanten,
    ]

    if opponent_riichi:
        lines.append("")
        lines.append(
            "WARNING: An opponent has declared RIICHI! "
            "Consider defensive play — avoid discarding dangerous tiles."
        )

    lines.append("")
    lines.append("Choose ONE tile to discard. Respond ONLY: {\"discard\": \"<tile>\"}")

    return "\n".join(lines)


def build_retry_prompt(
    original_prompt: str,
    invalid_response: str,
    hand: Sequence[str],
) -> str:
    hand_str = " ".join(hand)
    return (
        "%s\n\n"
        "YOUR PREVIOUS RESPONSE WAS INVALID: %s\n"
        "The tile you chose is NOT in your hand. Your hand is: %s\n"
        "Please choose one of these tiles. Respond ONLY: {\"discard\": \"<tile>\"}"
    ) % (original_prompt, invalid_response, hand_str)
