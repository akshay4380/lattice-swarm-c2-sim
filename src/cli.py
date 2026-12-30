"""Command-line interface for lattice C2 simulations."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.audit import DecisionLog
from src.plots import generate_assets, run_scenario


def build_parser() -> argparse.ArgumentParser:
    """Create the command-line parser."""
    parser = argparse.ArgumentParser(
        prog="lattice-c2",
        description="Synthetic edge-sensor fusion and C2 replay",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    simulate = subparsers.add_parser("simulate", help="Run one scenario")
    simulate.add_argument("--seed", type=int, default=42)
    simulate.add_argument("--frames", type=int, default=60)
    simulate.add_argument("--jam", dest="jam_duty_cycle", type=float, default=0.35)
    simulate.add_argument("--json", action="store_true")

    sweep = subparsers.add_parser("sweep", help="Sweep jammer duty cycles")
    sweep.add_argument("--seed", type=int, default=42)
    sweep.add_argument("--output", default="assets/sweep.json")

    demo = subparsers.add_parser("export-demo", help="Export browser demo assets")
    demo.add_argument("--seed", type=int, default=42)
    demo.add_argument("--assets-dir", default="assets")
    demo.add_argument("--data-dir", default="demo/data")

    report = subparsers.add_parser("report", help="Create a JSON scenario report")
    report.add_argument("--seed", type=int, default=42)
    report.add_argument("--output", default="assets/report.json")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run a lattice-c2 subcommand."""
    args = build_parser().parse_args(argv)
    if args.command == "simulate":
        scenario = run_scenario(
            seed=args.seed,
            frames=args.frames,
            jam_duty_cycle=args.jam_duty_cycle,
        )
        log = DecisionLog("assets/decision_log.jsonl")
        for decision in scenario["engagement"]:
            log.append(decision)
        if args.json:
            print(json.dumps(scenario, sort_keys=True))
        else:
            print(
                f"seed={args.seed} frames={args.frames} track_purity={scenario['track_purity']:.3f}"
            )
        return 0
    if args.command == "sweep":
        sweep = [
            {
                "jam_duty_cycle": duty,
                "result": run_scenario(seed=args.seed, jam_duty_cycle=duty),
            }
            for duty in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)
        ]
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(sweep, sort_keys=True), encoding="utf-8")
        print(output)
        return 0
    if args.command == "export-demo":
        scenario = generate_assets(args.assets_dir, args.data_dir, args.seed)
        print(f"exported {len(scenario['frames'])} frames to {args.data_dir}/scenario_summary.json")
        return 0
    if args.command == "report":
        scenario = run_scenario(seed=args.seed)
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(scenario, sort_keys=True), encoding="utf-8")
        print(output)
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
