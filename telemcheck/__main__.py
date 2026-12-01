"""CLI entrypoint for telemcheck (calibrate, run, evaluate)."""

import argparse
import json
from pathlib import Path
import sys
from typing import List, Optional

from . import __version__
from .calibrate import calibrate_thresholds, save_calibrated_config
from .loader import load_segments
from .metrics import evaluate_results
from .report import generate_report
from .runner import load_config, run_segments


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="telemcheck",
        description="Explainable rule-based satellite telemetry checker.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # calibrate
    p_cal = subparsers.add_parser("calibrate", help="Calibrate thresholds on nominal train segments.")
    p_cal.add_argument("--data", required=True, help="Path to segments.csv")
    p_cal.add_argument("--out", required=True, help="Output YAML path (e.g. checks.yaml)")

    # run
    p_run = subparsers.add_parser("run", help="Run checks on segments and write Markdown report.")
    p_run.add_argument("--data", required=True, help="Path to segments.csv")
    p_run.add_argument("--config", required=True, help="Path to checks.yaml")
    p_run.add_argument("--split", default="all", choices=["all", "train", "test"], help="Dataset split")
    p_run.add_argument("--out", required=True, help="Output directory for report.md and plots")
    p_run.add_argument("--max-plots", type=int, default=20, help="Max flagged segments to plot")

    # evaluate
    p_eval = subparsers.add_parser("evaluate", help="Evaluate flagged predictions against ground-truth labels.")
    p_eval.add_argument("--data", required=True, help="Path to segments.csv")
    p_eval.add_argument("--config", required=True, help="Path to checks.yaml")
    p_eval.add_argument("--split", default="test", choices=["all", "train", "test"], help="Dataset split")
    p_eval.add_argument("--out", default="metrics.json", help="Path to save metrics JSON")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if exc.code is not None else 2

    try:
        if args.command == "calibrate":
            has_train_col = True
            try:
                segments = load_segments(args.data, split="train")
            except ValueError as exc:
                if "'train' column is missing" in str(exc):
                    has_train_col = False
                else:
                    raise
            if not has_train_col:
                segments = load_segments(args.data, split="all")

            cfg = calibrate_thresholds(segments)
            save_calibrated_config(cfg, args.out)
            print(f"Calibrated {len(cfg['channels'])} channel(s) -> {args.out}")
            return 0

        if args.command == "run":
            cfg, cfg_hash = load_config(args.config)
            segments = load_segments(args.data, split=args.split)
            results = run_segments(segments, cfg)
            report_path = generate_report(
                results=results,
                out_dir=args.out,
                data_filename=Path(args.data).name,
                config_hash=cfg_hash,
                max_plots=args.max_plots,
            )
            flagged_count = sum(1 for r in results if r.is_flagged)
            print(f"Checked {len(results)} segments ({flagged_count} flagged). Report: {report_path}")
            return 1 if flagged_count > 0 else 0

        if args.command == "evaluate":
            cfg, _ = load_config(args.config)
            segments = load_segments(args.data, split=args.split)
            results = run_segments(segments, cfg)
            metrics = evaluate_results(results)
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(metrics, indent=2, sort_keys=True), encoding="utf-8")
            p_lo, p_hi = metrics["precision_ci_95"]
            r_lo, r_hi = metrics["recall_ci_95"]
            print(
                f"F1: {metrics['f1']:.4f} | "
                f"Precision: {metrics['precision']:.4f} (95% CI {p_lo:.3f}-{p_hi:.3f}) | "
                f"Recall: {metrics['recall']:.4f} (95% CI {r_lo:.3f}-{r_hi:.3f}) | "
                f"MCC: {metrics['mcc']:.4f}"
            )
            return 0

    except (FileNotFoundError, ValueError, KeyError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"Unexpected error: {exc}", file=sys.stderr)
        return 2

    return 2


if __name__ == "__main__":
    sys.exit(main())
