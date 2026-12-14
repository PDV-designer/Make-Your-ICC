"""Driver for multi-select ticks, addons and rendered text (from moon-jump run_ms.py).

Superset of the stock driver (`icc_harness.run`): it clicks choices and addons, presses
the `+` / `-` buttons of a multi-select counter, and asserts on the text a choice
renders. That last part is what a "price display" score (a score with `id: ""`) has to
be checked against, since such a score moves no point total. It also covers everything
the former `run_addon.py` driver did; `icc_harness.addon` is an alias for this module.

    uv run python -m icc_harness.ms <project.json> --cases <cases.json> [--bundle DIR]

Cases file:

    {"cases": [{"name": ...,
                "actions": [{"select": id} | {"deselect": id}
                            | {"plus": id} | {"minus": id}],
                "expect": {"totals": {pt: n},
                           "choices": {id: {"selected": bool, ...}},
                           "counter": {id: "3"},
                           "text_has": {id: ["fragment", ...]},
                           "text_lacks": {id: ["fragment", ...]},
                           "bar_has": [...], "bar_lacks": [...]}}]}

`id` in "select"/"deselect" may be a choice id or an addon id. Addons render as
`div.addon-<addonId>` carrying `addon-selected`/`addon-unselected` and
`addon-enabled`/`addon-disabled`, the same shape the choice selectors use. The point
bar is the app `<header>`; `bar` is its rendered text, which is how
`pointType.activatedId` / `isNotShownPointBar` visibility is observed.

Result statuses match `icc_harness.run`: "ok", "mismatch", "error". Exit code 0 iff
every case is "ok".
"""
import argparse
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from .paths import viewer_dir
from .serve import serve_project
from .viewer import open_viewer

READ_STATE_JS = r"""() => {
  const app = window.debugApp;
  if (!app) throw new Error('window.debugApp missing');
  const totals = {};
  for (const pt of app.pointTypes || []) totals[pt.id] = pt.startingSum;
  const choices = {};
  const counters = {};
  const texts = {};
  const note = (id, prefix) => {
    const els = document.querySelectorAll('.' + prefix + CSS.escape(id));
    if (els.length > 1) throw new Error('id ' + id + ' matches ' + els.length);
    const el = els[0];
    choices[id] = el ? {
      selected: el.classList.contains(prefix + 'selected'),
      enabled: el.classList.contains(prefix + 'enabled'),
      visible: el.getClientRects().length > 0,
    } : {selected: false, enabled: false, visible: false};
    if (el) {
      texts[id] = el.innerText;
      const c = el.querySelector('.multi-counter');
      if (c) counters[id] = c.innerText.trim();
    }
  };
  for (const row of app.rows || []) {
    for (const obj of row.objects || []) {
      note(obj.id, 'choice-');
      for (const ad of obj.addons || []) note(ad.id, 'addon-');
    }
  }
  const hdr = document.querySelector('header');
  return {totals, choices, counters, texts, bar: hdr ? hdr.innerText : ''};
}"""


def css_for(page, oid):
    kind = page.evaluate(
        "(id) => document.querySelector('.choice-' + CSS.escape(id)) ? 'choice'"
        " : (document.querySelector('.addon-' + CSS.escape(id)) ? 'addon' : null)",
        oid)
    if kind is None:
        raise KeyError(f"{oid!r} is not rendered")
    return f".{kind}-{oid}"


def set_obj(page, oid, want):
    st = page.evaluate(READ_STATE_JS)
    if oid not in st["choices"]:
        raise KeyError(f"{oid!r} not present in Viewer state")
    if st["choices"][oid]["selected"] == want:
        return
    sel = css_for(page, oid)
    # A choice element contains its addon elements, so a centre click can land on
    # an addon. Click the choice's top-left corner instead.
    if sel.startswith(".choice-"):
        page.click(sel, position={"x": 6, "y": 6}, timeout=5000)
    else:
        page.click(sel, timeout=5000)
    for _ in range(50):
        st = page.evaluate(READ_STATE_JS)
        if st["choices"][oid]["selected"] == want:
            return
        page.wait_for_timeout(100)
    raise TimeoutError(f"{oid!r} did not reach selected={want}")


def tick(page, oid, sign):
    sel = css_for(page, oid)
    icon = "mdi-plus" if sign > 0 else "mdi-minus"
    page.click(f"{sel} .multi-counter .{icon}", timeout=5000)
    page.wait_for_timeout(250)


def check(state, expect):
    bad = []
    for pt, want in expect.get("totals", {}).items():
        got = state["totals"].get(pt)
        if got != want:
            bad.append(f"totals[{pt}]: got {got}, want {want}")
    for frag in expect.get("bar_has", []):
        if frag not in state["bar"]:
            bad.append(f"bar: {frag!r} missing from {state['bar']!r}")
    for frag in expect.get("bar_lacks", []):
        if frag in state["bar"]:
            bad.append(f"bar: {frag!r} unexpectedly present")
    for cid, props in expect.get("choices", {}).items():
        got_c = state["choices"].get(cid)
        for k, want in props.items():
            got = None if got_c is None else got_c.get(k)
            if got != want:
                bad.append(f"choices[{cid}].{k}: got {got}, want {want}")
    for cid, want in expect.get("counter", {}).items():
        got = state["counters"].get(cid)
        if got != want:
            bad.append(f"counter[{cid}]: got {got!r}, want {want!r}")
    for cid, frags in expect.get("text_has", {}).items():
        txt = state["texts"].get(cid)
        for frag in frags:
            if txt is None or frag not in txt:
                bad.append(f"text[{cid}]: {frag!r} missing from {txt!r}")
    for cid, frags in expect.get("text_lacks", {}).items():
        txt = state["texts"].get(cid)
        for frag in frags:
            if txt is not None and frag in txt:
                bad.append(f"text[{cid}]: {frag!r} unexpectedly present in {txt!r}")
    return bad


def run_cases(browser, app_dir: Path, project: Path, cases: list[dict],
              dump_text: "list[str] | tuple[str, ...]" = ()) -> list[dict]:
    """Run `cases` against `project` in the Viewer at `app_dir`; one result per case."""
    results = []
    with serve_project(app_dir, project) as base_url:
        for case in cases:
            page = browser.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.on("console",
                    lambda m: errs.append(f"[console.{m.type}] {m.text}")
                    if m.type == "error" else None)
            try:
                open_viewer(page, base_url)
                for action in case["actions"]:
                    (verb, oid), = action.items()
                    if verb == "plus":
                        tick(page, oid, +1)
                    elif verb == "minus":
                        tick(page, oid, -1)
                    elif verb in ("select", "deselect"):
                        set_obj(page, oid, verb == "select")
                    else:
                        raise ValueError(f"unknown action verb {verb!r}")
                state = page.evaluate(READ_STATE_JS)
                bad = check(state, case.get("expect", {}))
                status = "error" if errs else ("mismatch" if bad else "ok")
                r = {"case": case["name"], "status": status,
                     "mismatches": bad, "errors": errs}
                for oid in dump_text:
                    r.setdefault("text", {})[oid] = state["texts"].get(oid)
                if bad or errs:
                    r["totals"] = state["totals"]
                    r["counters"] = state["counters"]
                    r["bar"] = state["bar"]
            except Exception as exc:
                r = {"case": case["name"], "status": "error", "error": repr(exc),
                     "errors": errs}
            finally:
                page.close()
            results.append(r)
    return results


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("project", type=Path)
    ap.add_argument("--cases", type=Path, required=True)
    ap.add_argument("--dump-text", action="append", default=[],
                    help="print this object's rendered text per case")
    ap.add_argument("--only", help="run only cases whose name contains this")
    ap.add_argument("--bundle", type=Path, default=None,
                    help="bundle directory (see paths.py)")
    ap.add_argument("--app-dir", type=Path, default=None,
                    help="Viewer directory; overrides --bundle")
    args = ap.parse_args()
    cases = json.loads(args.cases.read_text())["cases"]
    if args.only:
        cases = [c for c in cases if args.only in c["name"]]
    app_dir = args.app_dir or viewer_dir(args.bundle)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        results = run_cases(browser, app_dir, args.project, cases, args.dump_text)
        browser.close()
    print(json.dumps(results, indent=1))
    for r in results:
        print(f"{r['case']:62s} {r['status']}", file=sys.stderr)
    return 0 if all(r["status"] == "ok" for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
