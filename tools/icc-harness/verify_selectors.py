"""Acceptance check for icc_harness.selectors against the real built Viewer.

Run: `cd tools/icc-harness && uv run python verify_selectors.py` (bundle from $ICC_BUNDLE)

Exercises every value selectors.py exports, on three projects derived from
demo-project.json (derived copies are written to a temp dir; nothing in the repo or in
Viewer/ is touched). Loud failures only: every check is an assert, and the script exits
non-zero on the first one that fails. Its output is quoted in NOTES.md.
"""
import copy
import json
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from icc_harness import selectors as S
from icc_harness.paths import DEMO_PROJECT as DEMO
from icc_harness.paths import viewer_dir
from icc_harness.serve import serve_project

# The bundle comes from $ICC_BUNDLE, else bundles/upstream-v2.11.4 (paths.py).
VIEWER = viewer_dir()

BAR_JS = """() => [...document.querySelectorAll(
  '.pointbar-center--viewer span[translate="no"]')].map(s => s.textContent.trim())"""
INIT_JS = "() => window.debugApp.pointTypes.map(p => [p.id, p.initValue, p.startingSum])"


def selected_wait(sel: str, want: bool) -> str:
    return "() => %sdocument.querySelector('%s').classList.contains('choice-selected')" % (
        "" if want else "!", sel
    )


def run(project: Path, label: str, body) -> None:
    print(f"\n########## {label}  ({project.name}) ##########")
    with serve_project(VIEWER, project) as base:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            t0 = time.time()
            page.goto(base + "index.html")
            page.wait_for_function(S.APP_READY_JS)
            print("APP_READY_JS satisfied after %.2fs" % (time.time() - t0))
            body(page)
            browser.close()


def check_demo(page) -> None:
    # The brief's Step 5 acceptance gate.
    state = page.evaluate(S.READ_STATE_JS)
    assert state["totals"], state
    assert any(c["visible"] for c in state["choices"].values()), state
    print("selectors OK:", state["totals"])
    print("choices:", json.dumps(state["choices"]))

    # Cross-check the debugApp totals against what the point bar shows the user.
    bar = page.evaluate(BAR_JS)
    print("point bar DOM text:", bar, "vs totals", state["totals"])
    assert [str(v) for v in state["totals"].values()] == bar, (state["totals"], bar)

    sel = S.choice_css("choice-fkr5")
    print("choice_css('choice-fkr5') =", sel)
    assert sel == ".choice-choice-fkr5", sel

    page.click(sel)
    page.wait_for_function(selected_wait(sel, True))
    mid = page.evaluate(S.READ_STATE_JS)
    print("AFTER SELECT  : totals=%s fkr5=%s barDOM=%s"
          % (mid["totals"], mid["choices"]["choice-fkr5"], page.evaluate(BAR_JS)))
    print("initValue vs startingSum:", page.evaluate(INIT_JS))

    page.click(sel)
    page.wait_for_function(selected_wait(sel, False))
    after = page.evaluate(S.READ_STATE_JS)
    print("AFTER DESELECT: totals=%s fkr5=%s barDOM=%s"
          % (after["totals"], after["choices"]["choice-fkr5"], page.evaluate(BAR_JS)))

    assert state["choices"]["choice-fkr5"]["selected"] is False
    assert mid["choices"]["choice-fkr5"]["selected"] is True
    assert after["choices"]["choice-fkr5"]["selected"] is False
    assert mid["totals"] != state["totals"], (state["totals"], mid["totals"])
    assert after["totals"] == state["totals"]
    print("TOGGLE OK: %s -> %s -> %s"
          % (state["totals"], mid["totals"], after["totals"]))


def check_enabled(page) -> None:
    st = page.evaluate(S.READ_STATE_JS)
    print("BEFORE rkmj:", st["choices"]["choice-rkmj"])
    assert st["choices"]["choice-rkmj"]["enabled"] is False, st["choices"]
    sel = S.choice_css("choice-fkr5")
    page.click(sel)
    page.wait_for_function(selected_wait(sel, True))
    st2 = page.evaluate(S.READ_STATE_JS)
    print("AFTER  rkmj:", st2["choices"]["choice-rkmj"])
    assert st2["choices"]["choice-rkmj"]["enabled"] is True, st2["choices"]
    print("ENABLED/DISABLED DETECTION OK")


def check_visible(page) -> None:
    st = page.evaluate(S.READ_STATE_JS)
    matches = page.eval_on_selector_all(S.choice_css("choice-rkmj"), "els => els.length")
    print("BEFORE rkmj:", st["choices"]["choice-rkmj"], "DOM matches:", matches)
    assert st["choices"]["choice-rkmj"]["visible"] is False, st["choices"]
    sel = S.choice_css("choice-fkr5")
    page.click(sel)
    page.wait_for_function(selected_wait(sel, True))
    st2 = page.evaluate(S.READ_STATE_JS)
    print("AFTER  rkmj:", st2["choices"]["choice-rkmj"])
    assert st2["choices"]["choice-rkmj"]["visible"] is True, st2["choices"]
    print("VISIBLE DETECTION OK")


def check_multi_point_type(page) -> None:
    """A point type hidden from the bar must still be read, keyed by its own id."""
    totals = page.evaluate(S.READ_STATE_JS)["totals"]
    bar = page.evaluate(BAR_JS)
    print("totals:", totals, " bar spans:", bar)
    assert set(totals) == {"point-kaz2", "point-zzz9"}, totals
    assert len(bar) == 1, bar  # point-zzz9 has isNotShownPointBar
    print("MULTI POINT TYPE OK")


def derive(tmp: Path) -> tuple[Path, Path, Path]:
    """demo-project.json + a gated variant, a hidden variant and a 2-point-type one."""
    demo = json.loads(DEMO.read_text())

    multi = json.loads(DEMO.read_text())
    second = copy.deepcopy(multi["pointTypes"][0])
    second.update({"id": "point-zzz9", "name": "Second", "beforeText": "Second:",
                   "isNotShownPointBar": True})
    multi["pointTypes"].append(second)
    multi_path = tmp / "multi-point-type.json"
    multi_path.write_text(json.dumps(multi))

    req = copy.deepcopy(demo["tmpRequired"][0])
    req.update({"type": "id", "reqId": "choice-fkr5", "showRequired": True})
    for row in demo["rows"]:
        for obj in row["objects"]:
            if obj["id"] == "choice-rkmj":
                obj["requireds"] = [req]
                break
    gated = tmp / "gated.json"
    gated.write_text(json.dumps(demo))
    demo["styling"]["reqFilterVisibleIsOn"] = True
    hidden = tmp / "gated-hidden.json"
    hidden.write_text(json.dumps(demo))
    return gated, hidden, multi_path


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="icc-verify-") as td:
        gated, hidden, multi = derive(Path(td))
        run(DEMO, "A. demo-project.json: acceptance gate + click toggle", check_demo)
        run(gated, "B. choice-rkmj gated on choice-fkr5", check_enabled)
        run(hidden, "C. same, plus styling.reqFilterVisibleIsOn", check_visible)
        run(multi, "D. second point type with isNotShownPointBar",
            check_multi_point_type)
    print("\nALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
