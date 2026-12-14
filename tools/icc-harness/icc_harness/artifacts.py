"""Shared conventions for writing failure artifacts (screenshot + console log).

The runs/ directory is anchored to this package's own location (tools/icc-harness/runs/),
not the invoking process's cwd, so a run from the repo root (or anywhere else) never drops
an untracked runs/ dir elsewhere. It is also created lazily -- only when an artifact is
actually written -- so a fully green run leaves no empty directory behind.
"""
import datetime
from pathlib import Path

RUNS_BASE = Path(__file__).resolve().parent.parent / "runs"  # tools/icc-harness/runs


def new_run_dir() -> Path:
    """A timestamped run directory under the package's runs/. Not created on disk yet."""
    return RUNS_BASE / datetime.datetime.now().strftime("%Y%m%d-%H%M%S")


def write_failure_artifacts(page, run_dir: Path, name: str, console_lines: list[str]) -> dict:
    """Write a screenshot and console log for `name` under run_dir, creating it lazily.

    Returns {"screenshot": path-or-None, "console": path}.
    """
    run_dir.mkdir(parents=True, exist_ok=True)
    shot = run_dir / f"{name}.png"
    try:
        page.screenshot(path=str(shot))
    except Exception:
        shot = None
    console_path = run_dir / f"{name}.console.log"
    console_path.write_text("\n".join(console_lines))
    return {"screenshot": str(shot) if shot else None, "console": str(console_path)}
