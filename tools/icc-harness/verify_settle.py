"""Reproduce the 500ms-settle confirmation cited in scoring.md's reflow verdict.

Re-runs the toggle-churn/overshoot-retreat/full-set cases from
fixtures/cases-expr-reflow.json with a 500ms wait before every read_state, and asserts
the resulting totals match the committed fixtures/expr-reflow-settle-results.json
byte-for-byte -- so the "reflow is not eventually-consistent" claim stays reproducible
rather than a one-off manual run (Task 7 Step 2).

Run: cd tools/icc-harness && uv run python verify_settle.py
Exit 0 on success; any mismatch raises.
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from icc_harness.serve import serve_project
from icc_harness.viewer import open_viewer, read_state, run_case

REPO = Path(__file__).resolve().parents[2]
PROJECT = REPO / "fixtures" / "demo-project.expr-signfix.json"
CASES_PATH = REPO / "fixtures" / "cases-expr-reflow.json"
EXPECTED_PATH = REPO / "fixtures" / "expr-reflow-settle-results.json"
SETTLE_MS = 500
CASE_NAMES = {"toggle-churn", "overshoot-retreat", "full-set"}


def run_settled(project: Path, cases: list[dict]) -> list[dict]:
    out = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for case in cases:
            if case["name"] not in CASE_NAMES:
                continue
            page = browser.new_page()
            with serve_project(REPO / "Viewer", project) as base_url:
                open_viewer(page, base_url)
                page.wait_for_timeout(SETTLE_MS)
                trace = [{"after": None, "totals": read_state(page)["totals"]}]
                for action in case["actions"]:
                    run_case(page, [action])
                    page.wait_for_timeout(SETTLE_MS)
                    trace.append({"after": action, "totals": read_state(page)["totals"]})
            page.close()
            out.append({"case": case["name"], "settle_ms": SETTLE_MS, "trace": trace})
        browser.close()
    return out


def main() -> int:
    cases = json.loads(CASES_PATH.read_text())["cases"]
    expected = json.loads(EXPECTED_PATH.read_text())["results"]
    got = run_settled(PROJECT, cases)
    assert got == expected, json.dumps({"got": got, "expected": expected}, indent=2)
    print(f"SETTLE CHECK PASSED: {len(got)} cases match "
          f"{EXPECTED_PATH.relative_to(REPO)} with a {SETTLE_MS}ms settle before each read")
    return 0


if __name__ == "__main__":
    sys.exit(main())
