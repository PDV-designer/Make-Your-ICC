"""Run every case file in fixtures/suite.json (and the verify_*.py checks) against a bundle.

    uv run python -m icc_harness.suite --bundle bundles/upstream-v2.11.4 \
        --out results.json [--compare baseline/upstream-v2.11.4.json]

The bundle directory defaults to $ICC_BUNDLE, then bundles/upstream-v2.11.4 (see
paths.py). The JSON report goes to --out (or stdout); a one-line-per-case-file summary
goes to stderr. Exit code 0 iff every case is "ok" and every check passed. With
--compare, the exit code is instead 0 iff the run matches the given earlier report
case by case (status, mismatches and totals), which is how a later build is checked
against the recorded upstream baseline whose failures are known findings.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from . import ms, run
from .paths import FIXTURES, HARNESS_DIR, bundle_dir

MANIFEST = FIXTURES / "suite.json"
DRIVERS = {"run": run.run_cases, "ms": ms.run_cases}


def _compact(result: dict) -> dict:
    """Keep the fields that are stable across machines and runs."""
    out = {"case": result["case"], "status": result["status"]}
    for key in ("mismatches", "totals", "error"):
        if result.get(key):
            out[key] = result[key]
    errs = (result.get("errors") or []) + (result.get("console_errors") or []) \
        + (result.get("pageerrors") or [])
    if errs:
        out["page_errors"] = errs
    return out


def _bundle_info(bundle: Path) -> dict:
    def app_js(d: Path) -> "str | None":
        hits = sorted(p.name for p in (d / "js").glob("app.*.js")) if d.is_dir() else []
        return hits[0] if hits else None
    return {"name": bundle.name, "viewer_app_js": app_js(bundle / "Viewer"),
            "editor_app_js": app_js(bundle)}


def run_checks(bundle: Path, names: list[str]) -> list[dict]:
    out = []
    env = {**os.environ, "ICC_BUNDLE": str(bundle)}
    for name in names:
        proc = subprocess.run([sys.executable, str(HARNESS_DIR / name)], cwd=HARNESS_DIR,
                              env=env, capture_output=True, text=True)
        tail = (proc.stdout + proc.stderr).strip().splitlines()[-6:]
        out.append({"check": name, "status": "ok" if proc.returncode == 0 else "fail",
                    "exit": proc.returncode, "output_tail": tail})
    return out


def _key_results(report: dict) -> dict:
    keyed = {}
    for entry in report["case_files"]:
        for r in entry["results"]:
            keyed[(entry["cases"], entry["project"], r["case"])] = r
    for c in report.get("checks", []):
        keyed[("check", c["check"], "")] = {"status": c["status"]}
    return keyed


def compare(report: dict, baseline: dict, partial: bool = False) -> list[str]:
    """Differences between two reports, case by case. Empty when they agree.

    With `partial` (a run narrowed by --only or --no-checks), entries the run did not
    attempt are not reported as missing.
    """
    fields = ("status", "mismatches", "totals")
    got, want = _key_results(report), _key_results(baseline)
    if partial:
        ran = {k[:2] for k in got}
        want = {k: v for k, v in want.items() if k[:2] in ran}
    diffs = []
    for key in sorted(set(got) | set(want)):
        g, w = got.get(key), want.get(key)
        if g is None or w is None:
            diffs.append(f"{key}: only in {'baseline' if g is None else 'this run'}")
            continue
        for f in fields:
            if g.get(f) != w.get(f):
                diffs.append(f"{key}: {f} {w.get(f)!r} -> {g.get(f)!r}")
    return diffs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--only", help="run only case files whose path contains this")
    ap.add_argument("--no-checks", action="store_true", help="skip the verify_*.py checks")
    ap.add_argument("--compare", type=Path, default=None,
                    help="earlier report to compare against; sets the exit code")
    args = ap.parse_args()
    bundle = bundle_dir(args.bundle)
    if args.out:
        # Created before the run, so a bad --out fails at once rather than after it.
        # The default place for reports, runs/, is gitignored and absent in a clean checkout.
        args.out.parent.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text())
    entries = [e for e in manifest["entries"] if not args.only or args.only in e["cases"]]

    report = {"bundle": _bundle_info(bundle), "case_files": [], "checks": []}
    started = time.monotonic()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for entry in entries:
            cases = json.loads((FIXTURES / entry["cases"]).read_text())["cases"]
            for project in entry["projects"]:
                results = DRIVERS[entry["driver"]](
                    browser, bundle / "Viewer", FIXTURES / project, cases)
                compact = [_compact(r) for r in results]
                n_ok = sum(r["status"] == "ok" for r in compact)
                report["case_files"].append({
                    "cases": entry["cases"], "project": project, "driver": entry["driver"],
                    "passed": n_ok, "failed": len(compact) - n_ok, "results": compact})
                print(f"{n_ok:3d}/{len(compact):<3d} {entry['driver']:3s} "
                      f"{entry['cases']}  [{project}]", file=sys.stderr, flush=True)
        browser.close()
    if not args.no_checks and not args.only:
        report["checks"] = run_checks(bundle, manifest["checks"])
        for c in report["checks"]:
            print(f"check {c['check']}: {c['status']}", file=sys.stderr)

    total = sum(len(e["results"]) for e in report["case_files"])
    passed = sum(e["passed"] for e in report["case_files"])
    report["summary"] = {
        "case_files": len({e["cases"] for e in report["case_files"]}),
        "runs": len(report["case_files"]), "cases": total, "passed": passed,
        "failed": total - passed,
        "checks_passed": sum(c["status"] == "ok" for c in report["checks"]),
        "checks_failed": sum(c["status"] != "ok" for c in report["checks"]),
    }
    print(f"summary: {json.dumps(report['summary'])} "
          f"({time.monotonic() - started:.0f}s)", file=sys.stderr)

    text = json.dumps(report, indent=1) + "\n"
    if args.out:
        args.out.write_text(text)
    else:
        sys.stdout.write(text)

    if args.compare:
        diffs = compare(report, json.loads(args.compare.read_text()),
                        partial=bool(args.only or args.no_checks))
        for d in diffs:
            print("DIFF " + d, file=sys.stderr)
        print(f"compare: {len(diffs)} difference(s) from {args.compare}", file=sys.stderr)
        return 0 if not diffs else 1
    s = report["summary"]
    return 0 if s["failed"] == 0 and s["checks_failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
