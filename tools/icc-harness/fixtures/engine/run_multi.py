"""Drive a multi-select (+/-) choice in the real Viewer.

The stock harness (icc_harness.run) only clicks a choice root, which toggles a
plain choice. A `isSelectableMultiple` choice renders a counter
(`div.multi-counter` with an `i.mdi-plus` / `i.mdi-minus`), so ticking it needs
its own clicks. Run from tools/icc-harness:

    uv run python /path/to/run_multi.py <project.json> <choice-id> <n-plus> <n-minus>
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[3]
                      / "ICCPlus" / "tools" / "icc-harness"))
from icc_harness import selectors as S          # noqa: E402
from icc_harness.serve import serve_project     # noqa: E402
from icc_harness.viewer import open_viewer, read_state  # noqa: E402

COUNTER_JS = """(cid) => {
  const el = document.querySelector('.choice-' + CSS.escape(cid));
  if (!el) return null;
  const c = el.querySelector('.multi-counter');
  return c ? c.innerText.trim() : null;
}"""


def main() -> int:
    project = Path(sys.argv[1]).resolve()
    cid, n_plus, n_minus = sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    app_dir = Path(__file__).resolve().parents[3] / "ICCPlus" / "Viewer"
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
            for i in range(n_plus):
                page.click(f"{root} .multi-counter .mdi-plus", timeout=5000)
                page.wait_for_timeout(300)
                snap(f"plus#{i + 1}")
            for i in range(n_minus):
                page.click(f"{root} .multi-counter .mdi-minus", timeout=5000)
                page.wait_for_timeout(300)
                snap(f"minus#{i + 1}")
        browser.close()
    print(json.dumps({"project": str(project), "choice": cid, "trace": trace},
                     indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
