"""Deterministic Markdown report and diagnostic PNG plot generator."""

from pathlib import Path
from typing import Dict, List

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from . import __version__
from .metrics import CHECK_NAMES
from .runner import SegmentResult


def _plot_flagged_segment(res: SegmentResult, out_png: Path) -> None:
    seg = res.segment
    ts = seg.timestamps
    vals = seg.values

    if len(ts) == len(vals) and len(ts) > 0 and np.all(np.isfinite(ts)):
        x = ts - ts[0]
        xlabel = "Time from segment start (s)"
    else:
        x = np.arange(len(vals), dtype=float)
        xlabel = "Sample index"

    fig, ax = plt.subplots(figsize=(8, 3.5), dpi=100)
    has_legend = False

    if len(vals) > 0 and np.any(np.isfinite(vals)):
        ax.plot(x, vals, color="#1f77b4", linewidth=1.1, label=seg.channel)
        has_legend = True

        offending_idx: set[int] = set()
        for f in res.findings:
            if f.severity == "ALARM":
                start = max(0, min(len(vals) - 1, f.start_index))
                end = max(0, min(len(vals) - 1, f.end_index))
                for idx in range(start, end + 1):
                    if np.isfinite(vals[idx]):
                        offending_idx.add(idx)

        if offending_idx:
            idx_arr = np.array(sorted(offending_idx), dtype=int)
            ax.scatter(
                x[idx_arr],
                vals[idx_arr],
                color="#d62728",
                s=28,
                zorder=5,
                label="Offending samples",
            )

    first_alarm = next((f for f in res.findings if f.severity == "ALARM"), res.findings[0])
    ax.set_title(f"Segment {seg.id} ({seg.channel}) — {first_alarm.check}: {first_alarm.severity}")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Value")
    ax.grid(True, linestyle="--", alpha=0.4)
    if has_legend:
        ax.legend(loc="upper right", fontsize=8)

    fig.tight_layout()
    fig.savefig(out_png)
    plt.close(fig)


def generate_report(
    results: List[SegmentResult],
    out_dir: str | Path,
    data_filename: str,
    config_hash: str,
    max_plots: int = 20,
) -> Path:
    """Write deterministic report.md and PNG charts for flagged segments."""
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    plots_dir = out_path / "plots"

    total = len(results)
    flagged = [r for r in results if r.is_flagged]
    ok_count = total - len(flagged)

    check_alarm_counts: Dict[str, int] = {c: 0 for c in CHECK_NAMES}
    check_warn_counts: Dict[str, int] = {c: 0 for c in CHECK_NAMES}
    for r in results:
        seen_alarms = {f.check for f in r.findings if f.severity == "ALARM"}
        seen_warns = {f.check for f in r.findings if f.severity == "WARN"}
        for c in seen_alarms:
            check_alarm_counts[c] = check_alarm_counts.get(c, 0) + 1
        for c in seen_warns:
            check_warn_counts[c] = check_warn_counts.get(c, 0) + 1

    plotted_files: Dict[str, str] = {}
    if max_plots > 0 and flagged:
        plots_dir.mkdir(parents=True, exist_ok=True)
        for r in flagged[:max_plots]:
            safe_id = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in r.segment.id)
            png_name = f"segment_{safe_id}.png"
            png_path = plots_dir / png_name
            _plot_flagged_segment(r, png_path)
            plotted_files[r.segment.id] = f"plots/{png_name}"

    lines: List[str] = [
        "# Telemetry Check Report",
        "",
        "## Summary",
        "",
        f"- **Segments checked**: {total}",
        f"- **Segments flagged (ALARM)**: {len(flagged)}",
        f"- **Segments OK**: {ok_count}",
        "",
        "## Findings by check",
        "",
        "| Check | Segments with ALARM | Segments with WARN |",
        "| :--- | ---: | ---: |",
    ]
    for c in CHECK_NAMES:
        if c == "unconfigured_channel" and check_alarm_counts.get(c, 0) == 0:
            continue
        lines.append(f"| `{c}` | {check_alarm_counts.get(c, 0)} | {check_warn_counts.get(c, 0)} |")

    lines.extend(["", "## Flagged segments", ""])
    if not flagged:
        lines.append("No segments were flagged.")
    else:
        lines.extend(
            [
                "| Segment | Channel | First ALARM Check | Index | Observed | Threshold | Reason |",
                "| :--- | :--- | :--- | ---: | ---: | ---: | :--- |",
            ]
        )
        for r in flagged:
            first_alarm = next((f for f in r.findings if f.severity == "ALARM"), r.findings[0])
            lines.append(
                f"| `{r.segment.id}` | `{r.segment.channel}` | `{first_alarm.check}` | "
                f"{first_alarm.start_index} | {first_alarm.observed:.6g} | "
                f"{first_alarm.threshold:.6g} | {first_alarm.message} |"
            )

    if plotted_files:
        lines.extend(["", "## Flagged segment plots", ""])
        for seg_id, rel_png in plotted_files.items():
            lines.append(f"### Segment `{seg_id}`")
            lines.append(f"![Segment {seg_id}]({rel_png})")
            lines.append("")

    lines.extend(
        [
            "---",
            f"*Data file*: `{data_filename}` | *Config SHA-256*: `{config_hash}` | *telemcheck*: `v{__version__}`",
            "",
        ]
    )

    report_md = out_path / "report.md"
    report_md.write_text("\n".join(lines), encoding="utf-8")
    return report_md
