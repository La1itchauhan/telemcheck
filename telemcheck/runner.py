"""YAML configuration validation and fail-closed segment evaluation runner."""

from dataclasses import dataclass
import hashlib
from pathlib import Path
from typing import Any, Dict, List, Tuple

import yaml

from .checks import Finding, run_all_checks
from .loader import Segment

REQUIRED_CHANNEL_KEYS = {
    "yellow_low",
    "yellow_high",
    "red_low",
    "red_high",
    "roc_max",
    "flat_min_points",
    "gap_factor",
    "spike_z",
}


@dataclass
class SegmentResult:
    """Verification verdict and findings for a single telemetry segment."""

    segment: Segment
    verdict: str  # "OK" or "FLAGGED"
    findings: List[Finding]

    @property
    def is_flagged(self) -> bool:
        return self.verdict == "FLAGGED"


def load_config(config_path: str | Path) -> Tuple[Dict[str, Any], str]:
    """Load and validate threshold configuration YAML alongside its SHA-256 digest."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    if path.is_dir():
        raise ValueError(f"Expected a YAML file path, got directory: {path}")

    raw_bytes = path.read_bytes()
    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()

    try:
        cfg = yaml.safe_load(raw_bytes.decode("utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML in {path}: {exc}") from exc

    if not isinstance(cfg, dict):
        raise ValueError(f"Config file {path} must contain a YAML mapping.")
    if "version" not in cfg:
        raise ValueError("Missing required key 'version' in config.")
    if "channels" not in cfg or not isinstance(cfg["channels"], dict):
        raise ValueError("Missing required key 'channels' mapping in config.")

    for ch_name, ch_cfg in cfg["channels"].items():
        if not isinstance(ch_cfg, dict):
            raise ValueError(f"Channel config for '{ch_name}' must be a mapping.")
        missing = REQUIRED_CHANNEL_KEYS - set(ch_cfg.keys())
        if missing:
            raise ValueError(
                f"Channel '{ch_name}' missing required key(s): {', '.join(sorted(missing))}"
            )

    return cfg, sha256_hash


def evaluate_segment(seg: Segment, config: Dict[str, Any]) -> SegmentResult:
    """Evaluate one segment fail-closed against configured channel thresholds."""
    channels_cfg = config.get("channels", {})
    if seg.channel not in channels_cfg:
        finding = Finding(
            check="unconfigured_channel",
            severity="ALARM",
            message=f"no checks configured (unverified) for channel '{seg.channel}'",
            start_index=0,
            end_index=max(0, len(seg.values) - 1),
            observed=0.0,
            threshold=0.0,
        )
        return SegmentResult(segment=seg, verdict="FLAGGED", findings=[finding])

    ch_cfg = channels_cfg[seg.channel]
    findings = run_all_checks(seg, ch_cfg)
    has_alarm = any(f.severity == "ALARM" for f in findings)
    verdict = "FLAGGED" if has_alarm else "OK"
    return SegmentResult(segment=seg, verdict=verdict, findings=findings)


def run_segments(segments: List[Segment], config: Dict[str, Any]) -> List[SegmentResult]:
    """Evaluate a sequence of telemetry segments."""
    return [evaluate_segment(seg, config) for seg in segments]
