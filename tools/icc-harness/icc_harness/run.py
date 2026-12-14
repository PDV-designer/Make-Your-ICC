"""CLI: run selection cases against the real Viewer, emit JSON verdicts."""
import argparse
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from .artifacts import new_run_dir, write_failure_artifacts
from .serve import serve_project
from .viewer import open_viewer, read_state, run_case


_EXPECT_KEYS = {"totals", "choices"}


def _check_expect(state: dict, expect: dict) -> list[str]:
    mismatches = []
    for k in expect:
        if k not in _EXPECT_KEYS:
            mismatches.append(f"unknown expect key {k!r}")
    for pt, want in expect.get("totals", {}).items():
        got = state["totals"].get(pt)
        if got != want:
            mismatches.append(f"totals[{pt}]: got {got}, want {want}")
    for cid, props in expect.get("choices", {}).items():
        got_choice = state["choices"].get(cid)
        for key, want in props.items():
            got = None if got_choice is None else got_choice.get(key)
            if got != want:
                mismatches.append(f"choices[{cid}].{key}: got {got}, want {want}")
    return mismatches


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("project", type=Path)
    ap.add_argument("--cases", type=Path)
    ap.add_argument("--select", help="comma-separated choice ids (one ad-hoc case)")
    ap.add_argument("--trace", action="store_true",
                    help="record state after every action, not just at the end")
    ap.add_argument("--app-dir", type=Path, default=None,
                    help="defaults to <repo>/Viewer")
    args = ap.parse_args()
    # Resolve the repo root from this file's location (tools/icc-harness/icc_harness/run.py
    # -> repo root is three parents up), not cwd: the brief's cwd-name heuristic
    # (`Path.cwd().name == "icc-harness"`) breaks when invoked via `uv run python -m
    # icc_harness.run` from anywhere else (e.g. the repo root itself, or a script that
    # cds elsewhere first). File-location resolution is robust regardless of invocation cwd.
    repo = Path(__file__).resolve().parents[3]
    app_dir = args.app_dir or repo / "Viewer"

    if args.cases:
        cases = json.loads(args.cases.read_text())["cases"]
    elif args.select:
        cases = [{"name": "adhoc",
                  "actions": [{"select": s} for s in args.select.split(",")]}]
    else:
        ap.error("need --cases or --select")

    run_dir = new_run_dir()
    results, failed = [], False

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for case in cases:
            name = case.get("name", "unnamed")
            console_lines: list[str] = []
            page_errors: list[str] = []
            page = browser.new_page()
            page.on("console", lambda m: console_lines.append(f"[{m.type}] {m.text}"))
            page.on("pageerror", lambda exc: page_errors.append(str(exc)))
            try:
                with serve_project(app_dir, args.project) as base_url:
                    open_viewer(page, base_url)
                    trace = []
                    if args.trace:
                        trace.append({"after": None, "state": read_state(page)})
                        for action in case["actions"]:
                            run_case(page, [action])
                            trace.append({"after": action, "state": read_state(page)})
                        state = trace[-1]["state"]
                    else:
                        state = run_case(page, case["actions"])
                    mismatches = _check_expect(state, case.get("expect", {}))
                    console_errors = [c for c in console_lines if c.startswith("[error]")]
                    if console_errors or page_errors:
                        artifacts = write_failure_artifacts(page, run_dir, name, console_lines)
                        result = {"case": name, "status": "error",
                                  "error": "page emitted console error(s) and/or pageerror(s) "
                                           "during the case",
                                  "console_errors": console_errors, "pageerrors": page_errors,
                                  "totals": state["totals"], "choices": state["choices"],
                                  "mismatches": mismatches, **artifacts}
                    else:
                        result = {"case": name, "status": "ok" if not mismatches else "mismatch",
                                  "totals": state["totals"], "choices": state["choices"],
                                  "mismatches": mismatches}
                    if args.trace:
                        result["trace"] = trace
                    failed |= bool(mismatches) or bool(console_errors or page_errors)
            except Exception as exc:  # loud failure: artifacts, never a silent pass
                artifacts = write_failure_artifacts(page, run_dir, name, console_lines)
                result = {"case": name, "status": "error", "error": repr(exc), **artifacts}
                failed = True
            finally:
                page.close()
            results.append(result)
        browser.close()

    print(json.dumps({"project": str(args.project), "results": results}, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
