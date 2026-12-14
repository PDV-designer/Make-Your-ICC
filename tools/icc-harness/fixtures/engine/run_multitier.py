"""Tick a multi-select choice and print the total and its score line per tick.

    uv run python run_multitier.py <project.json> <choiceId> <nplus> [preselect...]
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[3]
                       / "ICCPlus" / "tools" / "icc-harness"))
from icc_harness.serve import serve_project      # noqa: E402
from icc_harness.viewer import open_viewer       # noqa: E402

READ = """(cid) => {
  const t = {};
  for (const pt of window.debugApp.pointTypes) t[pt.id] = pt.startingSum;
  const el = document.querySelector('.choice-' + CSS.escape(cid));
  const c = el && el.querySelector('.multi-counter');
  return {totals: t, counter: c ? c.innerText.trim() : null,
          text: el ? el.innerText.replace(/\\n+/g, ' | ') : null};
}"""

project = Path(sys.argv[1]).resolve()
cid, nplus = sys.argv[2], int(sys.argv[3])
pre = sys.argv[4:]
app_dir = Path(__file__).resolve().parents[3] / "ICCPlus" / "Viewer"
trace = []
with sync_playwright() as p:
    b = p.chromium.launch(); page = b.new_page()
    with serve_project(app_dir, project) as url:
        open_viewer(page, url)
        for c in pre:
            page.click(f".choice-{c}", position={"x": 6, "y": 6}, timeout=5000)
            page.wait_for_timeout(300)
        trace.append({"after": "initial", **page.evaluate(READ, cid)})
        for i in range(nplus):
            page.click(f".choice-{cid} .multi-counter .mdi-plus", timeout=5000)
            page.wait_for_timeout(300)
            trace.append({"after": f"plus#{i+1}", **page.evaluate(READ, cid)})
        for i in range(2):
            page.click(f".choice-{cid} .multi-counter .mdi-minus", timeout=5000)
            page.wait_for_timeout(300)
            trace.append({"after": f"minus#{i+1}", **page.evaluate(READ, cid)})
    b.close()
for t in trace:
    print(f"{t['after']:9s} counter={t['counter']!s:6s} totals={t['totals']}  {t['text']}")
