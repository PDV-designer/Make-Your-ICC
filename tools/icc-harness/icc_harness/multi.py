"""Trace a multi-select (+/-) choice in the Viewer (from moon-jump run_multi.py).

The stock driver (`icc_harness.run`) only clicks a choice root, which toggles a plain
choice. An `isSelectableMultiple` choice renders a counter (`div.multi-counter` with an
`i.mdi-plus` / `i.mdi-minus`), so ticking it needs its own clicks. This prints the
totals, the counter text and the choice state after every tick. It asserts nothing;
`fixtures/engine/cases-multi.json` holds the assertions for the suite (driver `ms`).

    uv run python -m icc_harness.multi <project.json> <choice-id> <n-plus> <n-minus> \
        [--bundle DIR]
"""
import argparse
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from . import selectors as S
from .paths import viewer_dir
from .serve import serve_project
from .viewer import open_viewer, read_state

COUNTER_JS = """(cid) => {
  const el = document.querySelector('.choice-' + CSS.escape(cid));
  if (!el) return null;
  const c = el.querySelector('.multi-counter');
  return c ? c.innerText.trim() : null;
}"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("project", type=Path)
    ap.add_argument("choice")
    ap.add_argument("n_plus", type=int)
    ap.add_argument("n_minus", type=int)
    ap.add_argument("--bundle", type=Path, default=None)
    args = ap.parse_args()
    project = args.project.resolve()
    cid = args.choice
    app_dir = viewer_dir(args.bundle)
    trace = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        with serve_project(app_dir, project) as base_url:
            open_viewer(page, base_url)
            root = S.choice_css(cid)

            def snap(label):
                st = read_state(page)
                trace.append({"after": label, "totals": st["totals"],
                              "counter": page.evaluate(COUNTER_JS, cid),
                              "choice": st["choices"][cid]})

            snap("initial")
            for i in range(args.n_plus):
                page.click(f"{root} .multi-counter .mdi-plus", timeout=5000)
                page.wait_for_timeout(300)
                snap(f"plus#{i + 1}")
            for i in range(args.n_minus):
                page.click(f"{root} .multi-counter .mdi-minus", timeout=5000)
                page.wait_for_timeout(300)
                snap(f"minus#{i + 1}")
        browser.close()
    print(json.dumps({"project": str(project), "choice": cid, "trace": trace},
                     indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
