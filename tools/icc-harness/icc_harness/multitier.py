"""Tick a multi-select choice and print the total and its score line per tick.

From moon-jump run_multitier.py. Optional `preselect` ids are clicked first (at the
choice's top-left corner, so a click never lands on an addon). After `n_plus` ticks it
always presses minus twice. It asserts nothing; `fixtures/engine/cases-multitier.json`
holds the assertions for the suite (driver `ms`).

    uv run python -m icc_harness.multitier <project.json> <choice-id> <n-plus> \
        [preselect ...] [--bundle DIR]
"""
import argparse
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from .paths import viewer_dir
from .serve import serve_project
from .viewer import open_viewer

READ = """(cid) => {
  const t = {};
  for (const pt of window.debugApp.pointTypes) t[pt.id] = pt.startingSum;
  const el = document.querySelector('.choice-' + CSS.escape(cid));
  const c = el && el.querySelector('.multi-counter');
  return {totals: t, counter: c ? c.innerText.trim() : null,
          text: el ? el.innerText.replace(/\\n+/g, ' | ') : null};
}"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("project", type=Path)
    ap.add_argument("choice")
    ap.add_argument("n_plus", type=int)
    ap.add_argument("preselect", nargs="*")
    ap.add_argument("--bundle", type=Path, default=None)
    args = ap.parse_args()
    project = args.project.resolve()
    cid = args.choice
    app_dir = viewer_dir(args.bundle)
    trace = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        with serve_project(app_dir, project) as url:
            open_viewer(page, url)
            for c in args.preselect:
                page.click(f".choice-{c}", position={"x": 6, "y": 6}, timeout=5000)
                page.wait_for_timeout(300)
            trace.append({"after": "initial", **page.evaluate(READ, cid)})
            for i in range(args.n_plus):
                page.click(f".choice-{cid} .multi-counter .mdi-plus", timeout=5000)
                page.wait_for_timeout(300)
                trace.append({"after": f"plus#{i + 1}", **page.evaluate(READ, cid)})
            for i in range(2):
                page.click(f".choice-{cid} .multi-counter .mdi-minus", timeout=5000)
                page.wait_for_timeout(300)
                trace.append({"after": f"minus#{i + 1}", **page.evaluate(READ, cid)})
        b.close()
    for t in trace:
        print(f"{t['after']:9s} counter={t['counter']!s:6s} totals={t['totals']}  {t['text']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
