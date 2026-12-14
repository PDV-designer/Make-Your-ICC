"""Alias for `icc_harness.ms`, kept for the former moon-jump `run_addon.py` driver.

`run_addon.py` clicked choices and addons and read totals, selection state and the
point bar. `run_ms.py` was written later as a superset with the same selectors, the
same choice-corner click and the same `check` rules, plus `+`/`-` ticks and text
assertions, so the two were merged into `ms.py`.

    uv run python -m icc_harness.addon <project.json> --cases <cases.json>
"""
import sys

from .ms import main

if __name__ == "__main__":
    sys.exit(main())
