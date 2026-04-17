"""CLI entry point for the Riichi Mahjong LLM evaluation framework.

Usage:
  python -m eval.cli run --models "model1,model2" --scenarios scenarios/
  python -m eval.cli run --models "model1" --scenario scenarios/01_near_tenpai.json -v
  python -m eval.cli generate --seed 42 --output scenarios/generated.json
  python -m eval.cli report --input results/eval_20260409_120000.json
"""

import argparse
import json
import sys
from pathlib import Path

from .llm_client import LLMClient, MockLLMClient
from .report import print_summary_table, write_results
from .scenario import load_all_scenarios, load_scenario
from .scenario_fixer import fix_scenario, is_winnable
from .scenario_gen import generate_scenario, save_scenario
from .simulator import Simulator


def cmd_run(args: argparse.Namespace) -> None:
    models = [m.strip() for m in args.models.split(",")]
    print("Models: %s" % ", ".join(models))

    # Load scenarios
    p = Path(args.scenarios)
    if p.is_file():
        scenarios = [load_scenario(str(p))]
    elif p.is_dir():
        scenarios = load_all_scenarios(str(p))
    else:
        print("Error: %s is not a file or directory" % args.scenarios)
        sys.exit(1)

    print("Loaded %d scenario(s)" % len(scenarios))

    # Validate scenarios
    for sc in scenarios:
        warnings = sc.validate_tile_counts()
        if warnings:
            print("WARNING [%s]: %s" % (sc.id, "; ".join(warnings)))

    # Init LLM client
    if "mock" in models:
        client = MockLLMClient()
        models = ["mock"]
    else:
        client = LLMClient(timeout=args.timeout)

    sim = Simulator(client, verbose=args.verbose, max_turns_override=args.max_turns)

    all_results = {}
    for model_id in models:
        print("\n=== %s ===" % model_id)
        results = []
        for sc in scenarios:
            if args.verbose:
                print("\n  Scenario: %s (%s)" % (sc.name, sc.id))
            result = sim.run(sc, model_id)
            results.append(result)

            # Summary per scenario
            if result.won:
                print(
                    "  [%s] WON turn %d | %s han %s fu | %s pts | yaku: %s"
                    % (
                        sc.id, result.win_turn, result.han, result.fu,
                        result.points,
                        ", ".join(result.yaku) if result.yaku else "-",
                    )
                )
            else:
                print("  [%s] DID NOT WIN in %d turns" % (sc.id, result.total_turns))

        all_results[model_id] = results

    # Print summary
    print_summary_table(all_results)

    # Write output files (one per model)
    paths = write_results(all_results, args.output)
    print("Output files:")
    for model_id, (csv_path, json_path) in paths.items():
        print("  [%s]" % model_id)
        print("    CSV:  %s" % csv_path)
        print("    JSON: %s" % json_path)


def cmd_generate(args: argparse.Namespace) -> None:
    scenario = generate_scenario(
        seed=args.seed,
        scenario_id="gen_%d" % args.seed,
        name="Generated (seed=%d)" % args.seed,
        description="Randomly generated scenario with seed %d" % args.seed,
        difficulty=args.difficulty,
    )
    save_scenario(scenario, args.output)
    print("Scenario saved to %s" % args.output)
    warnings = scenario.validate_tile_counts()
    if warnings:
        print("Warnings: %s" % "; ".join(warnings))
    else:
        print("Tile counts valid.")


def cmd_verify(args: argparse.Namespace) -> None:
    """Check which scenarios are winnable by optimal engine play."""
    p = Path(args.scenarios)
    if p.is_file():
        scenarios = [load_scenario(str(p))]
    else:
        scenarios = load_all_scenarios(str(p))

    print("Verifying %d scenario(s)...\n" % len(scenarios))
    winnable = 0
    broken = []
    for sc in scenarios:
        won, turn = is_winnable(sc)
        if won:
            print("  [OK]   %s -> wins on turn %d" % (sc.id, turn))
            winnable += 1
        else:
            print("  [FAIL] %s -> NOT winnable" % sc.id)
            broken.append(sc.id)

    print("\n%d/%d scenarios winnable." % (winnable, len(scenarios)))
    if broken:
        print("Broken: %s" % ", ".join(broken))
        print("Run: python -m eval.cli fix --scenarios %s" % args.scenarios)


def cmd_fix(args: argparse.Namespace) -> None:
    """Regenerate wall_draws and opponent_discards for unwinnable scenarios."""
    p = Path(args.scenarios)
    if p.is_file():
        scenario_paths = [p]
    else:
        scenario_paths = sorted(p.glob("*.json"))

    fixed_count = 0
    for path in scenario_paths:
        sc = load_scenario(str(path))
        won, turn = is_winnable(sc)
        if won and not args.force:
            print("  [SKIP] %s already winnable (turn %d)" % (sc.id, turn))
            continue

        new_sc = fix_scenario(sc)
        new_won, new_turn = is_winnable(new_sc)
        if not new_won:
            print("  [FAIL] %s could not be fixed" % sc.id)
            continue

        # Validate tile counts
        warnings = new_sc.validate_tile_counts()
        if warnings:
            print("  [WARN] %s has tile count issues: %s" % (sc.id, "; ".join(warnings)))
            continue

        # Save back
        save_scenario(new_sc, str(path))
        print("  [FIX]  %s -> now wins on turn %d" % (sc.id, new_turn))
        fixed_count += 1

    print("\nFixed %d scenario(s)." % fixed_count)


def cmd_report(args: argparse.Namespace) -> None:
    with open(args.input, "r", encoding="utf-8") as f:
        data = json.load(f)

    meta = data["metadata"]
    agg = data["aggregate"]
    model_id = meta.get("model_id", "unknown")

    print("Timestamp: %s" % meta["timestamp"])
    print("Model:     %s" % model_id)
    print("Scenarios: %d" % meta.get("scenario_count", 0))
    print()
    print("=== Aggregate ===")
    print("  Win rate:     %.1f%%" % (agg["win_rate"] * 100))
    print("  Avg turn:     %s" % (agg["avg_win_turn"] or "-"))
    print("  Avg han:      %s" % (agg["avg_han"] or "-"))
    print("  Avg points:   %s" % (agg["avg_points"] or "-"))
    print("  Composite:    %s" % agg["composite"])
    print("  Fallback%%:    %.1f%%" % (agg["fallback_rate"] * 100))
    print()
    print("=== Per-scenario ===")
    for sc in data.get("scenarios", []):
        status = "WON turn %d" % sc["win_turn"] if sc["won"] else "LOST"
        yaku = ", ".join(sc["yaku"]) if sc.get("yaku") else "-"
        print("  [%s] %s | %s han %s fu | %s pts | %s" % (
            sc["scenario_id"], status,
            sc.get("han") or "-", sc.get("fu") or "-",
            sc.get("points") or "-", yaku,
        ))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Riichi Mahjong LLM Evaluation Framework"
    )
    sub = parser.add_subparsers(dest="command")

    # run
    run_p = sub.add_parser("run", help="Run evaluation")
    run_p.add_argument(
        "--models", required=True,
        help="Comma-separated OpenRouter model IDs (or 'mock' for engine-only)",
    )
    run_p.add_argument(
        "--scenarios", default="scenarios/",
        help="Path to scenario directory or single JSON file",
    )
    run_p.add_argument("--output", default="results/", help="Output directory")
    run_p.add_argument(
        "--timeout", type=float, default=60.0,
        help="LLM request timeout in seconds",
    )
    run_p.add_argument(
        "--max-turns", type=int, default=None,
        help="Cap turns per scenario (saves API cost). Overrides scenario max_turns.",
    )
    run_p.add_argument("-v", "--verbose", action="store_true")

    # generate
    gen_p = sub.add_parser("generate", help="Generate a random scenario")
    gen_p.add_argument("--seed", type=int, required=True)
    gen_p.add_argument("--output", required=True, help="Output JSON path")
    gen_p.add_argument(
        "--difficulty", default="medium",
        choices=["easy", "medium", "hard"],
    )

    # report
    rep_p = sub.add_parser("report", help="Re-render report from JSON")
    rep_p.add_argument("--input", required=True, help="Path to eval JSON")

    # verify
    ver_p = sub.add_parser("verify", help="Check which scenarios are winnable")
    ver_p.add_argument("--scenarios", default="scenarios/")

    # fix
    fix_p = sub.add_parser("fix", help="Regenerate broken scenarios in place")
    fix_p.add_argument("--scenarios", default="scenarios/")
    fix_p.add_argument("--force", action="store_true", help="Re-fix even winnable scenarios")

    args = parser.parse_args()
    if args.command == "run":
        cmd_run(args)
    elif args.command == "generate":
        cmd_generate(args)
    elif args.command == "report":
        cmd_report(args)
    elif args.command == "verify":
        cmd_verify(args)
    elif args.command == "fix":
        cmd_fix(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
