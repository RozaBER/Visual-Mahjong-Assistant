"""Results reporting: CSV, JSON, and console summary table."""

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .scoring import compute_aggregate_metrics
from .simulator import SimulationResult


def sanitize_model_name(name: str) -> str:
    """Make a model name safe for use in filenames."""
    result = name
    for ch in ["/", "\\", ":", "*", "?", '"', "<", ">", "|", " "]:
        result = result.replace(ch, "-")
    return result


def _results_to_agg_input(results: List[SimulationResult]) -> List[Dict[str, Any]]:
    return [
        {
            "won": r.won, "win_turn": r.win_turn,
            "points": r.points, "han": r.han,
            "fallback_count": r.fallback_count,
            "total_turns": r.total_turns,
            "composite_score": r.composite_score_val,
        }
        for r in results
    ]


def write_results(
    all_results: Dict[str, List[SimulationResult]],
    output_dir: str = "results",
) -> Dict[str, Tuple[str, str]]:
    """Write per-model CSV + JSON files.

    Returns a dict mapping model_id to (csv_path, json_path).
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    paths: Dict[str, Tuple[str, str]] = {}

    for model_id, results in all_results.items():
        safe_name = sanitize_model_name(model_id)
        csv_path = out / ("eval_%s_%s.csv" % (timestamp, safe_name))
        json_path = out / ("eval_%s_%s.json" % (timestamp, safe_name))

        agg = compute_aggregate_metrics(_results_to_agg_input(results))

        # CSV: aggregate summary at top, then per-scenario rows
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)

            # Section 1: aggregate summary
            writer.writerow(["# AGGREGATE SUMMARY", model_id])
            writer.writerow(["metric", "value"])
            writer.writerow(["win_rate", "%.1f%%" % (agg["win_rate"] * 100)])
            writer.writerow(["avg_win_turn", agg["avg_win_turn"] if agg["avg_win_turn"] is not None else "-"])
            writer.writerow(["avg_han", agg["avg_han"] if agg["avg_han"] is not None else "-"])
            writer.writerow(["avg_points", agg["avg_points"] if agg["avg_points"] is not None else "-"])
            writer.writerow(["composite", agg["composite"]])
            writer.writerow(["fallback_rate", "%.1f%%" % (agg["fallback_rate"] * 100)])
            writer.writerow([])  # blank separator

            # Section 2: per-scenario detail
            writer.writerow(["# PER-SCENARIO DETAIL"])
            writer.writerow([
                "scenario_id", "won", "win_turn", "han", "fu",
                "points", "yaku", "composite_score", "fallback_count",
                "avg_latency_ms",
            ])
            for r in results:
                avg_lat = (
                    int(sum(r.llm_latency_ms) / len(r.llm_latency_ms))
                    if r.llm_latency_ms else 0
                )
                writer.writerow([
                    r.scenario_id, r.won, r.win_turn,
                    r.han, r.fu, r.points,
                    "|".join(r.yaku) if r.yaku else "",
                    round(r.composite_score_val, 3),
                    r.fallback_count, avg_lat,
                ])

        # JSON: detailed per-model (aggregate already computed above)
        json_data: Dict[str, Any] = {
            "metadata": {
                "timestamp": timestamp,
                "model_id": model_id,
                "scenario_count": len(results),
            },
            "aggregate": agg,
            "scenarios": [r.to_dict() for r in results],
        }
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(json_data, f, ensure_ascii=False, indent=2)

        paths[model_id] = (str(csv_path), str(json_path))

    return paths


def print_summary_table(all_results: Dict[str, List[SimulationResult]]) -> None:
    """Print an ASCII comparison table to stdout."""
    cols = ["Model", "Win Rate", "Avg Turn", "Avg Han", "Avg Pts", "Composite", "Fallback%"]
    widths = [35, 10, 10, 10, 10, 10, 10]

    def fmt_row(vals: List[str]) -> str:
        return "| " + " | ".join(
            v.ljust(w) for v, w in zip(vals, widths)
        ) + " |"

    sep = "+" + "+".join("-" * (w + 2) for w in widths) + "+"

    print()
    print(sep)
    print(fmt_row(cols))
    print(sep)

    for model_id, results in all_results.items():
        agg = compute_aggregate_metrics(_results_to_agg_input(results))
        row = [
            model_id[:35],
            "%.1f%%" % (agg["win_rate"] * 100),
            str(agg["avg_win_turn"] or "-"),
            str(agg["avg_han"] or "-"),
            str(agg["avg_points"] or "-"),
            str(agg["composite"]),
            "%.1f%%" % (agg["fallback_rate"] * 100),
        ]
        print(fmt_row(row))

    print(sep)
    print()
