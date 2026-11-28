from pathlib import Path
from typing import Any, Dict

from telemcheck.report import generate_report
from telemcheck.runner import run_segments
from conftest import inject_spike, make_segment


def test_P01_report_has_required_sections(tmp_path: Path, default_config: Dict[str, Any]) -> None:
    segs = [make_segment(40, seg_id="S1"), inject_spike(make_segment(40, seg_id="S2"), 10, 20.0)]
    results = run_segments(segs, default_config)
    report_path = generate_report(results, tmp_path / "out", "segments.csv", "abc123hash")
    content = report_path.read_text(encoding="utf-8")
    assert "## Summary" in content
    assert "## Findings by check" in content
    assert "## Flagged segments" in content
    assert "abc123hash" in content


def test_P02_summary_counts_equal_runner_counts(tmp_path: Path, default_config: Dict[str, Any]) -> None:
    segs = [
        make_segment(40, seg_id="S1"),
        make_segment(40, seg_id="S2"),
        inject_spike(make_segment(40, seg_id="S3"), 10, 20.0),
    ]
    results = run_segments(segs, default_config)
    report_path = generate_report(results, tmp_path / "out", "segments.csv", "hash1")
    content = report_path.read_text(encoding="utf-8")
    assert "**Segments checked**: 3" in content
    assert "**Segments flagged (ALARM)**: 1" in content
    assert "**Segments OK**: 2" in content


def test_P03_max_plots_caps_png_count(tmp_path: Path, default_config: Dict[str, Any]) -> None:
    segs = [
        inject_spike(make_segment(40, seed=i, seg_id=f"FLAG_{i}"), 15, 25.0)
        for i in range(10)
    ]
    results = run_segments(segs, default_config)
    out_dir = tmp_path / "out_plots"
    generate_report(results, out_dir, "segments.csv", "hash2", max_plots=3)
    pngs = list((out_dir / "plots").glob("*.png"))
    assert len(pngs) == 3
    for p in pngs:
        assert p.stat().st_size > 0


def test_D01_same_input_run_twice_byte_identical_report(
    tmp_path: Path, default_config: Dict[str, Any]
) -> None:
    segs = [make_segment(40, seg_id="S1"), inject_spike(make_segment(40, seg_id="S2"), 10, 20.0)]
    results = run_segments(segs, default_config)
    r1 = generate_report(results, tmp_path / "run1", "segments.csv", "fixed_hash")
    r2 = generate_report(results, tmp_path / "run2", "segments.csv", "fixed_hash")
    assert r1.read_bytes() == r2.read_bytes()
