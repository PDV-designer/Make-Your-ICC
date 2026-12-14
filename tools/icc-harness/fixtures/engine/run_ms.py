"""Harness driver for multi-select ticks, addons, groups and rendered text.

Superset of `run_addon.py`: it can click choices and addons, and it can also
press the `+` / `-` buttons of a multi-select counter and assert on the text a
choice renders. That last part is what a "price display" score (a score with
`id: ""`) has to be checked against, since such a score moves no point total.

Run from ICCPlus/tools/icc-harness:

    uv run python <engine>/run_ms.py <project.json> --cases <cases.json>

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

Exit code 0 iff every case matched.
"""
import argparse
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[3]
                       / "ICCPlus" / "tools" / "icc-harness"))
from icc_harness.serve import serve_project      # noqa: E402
from icc_harness.viewer import open_viewer       # noqa: E402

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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project", type=Path)
    ap.add_argument("--cases", type=Path, required=True)
    ap.add_argument("--dump-text", action="append", default=[],
                    help="print this object's rendered text per case")
    ap.add_argument("--only", help="run only cases whose name contains this")
    args = ap.parse_args()
    cases = json.loads(args.cases.read_text())["cases"]
    if args.only:
        cases = [c for c in cases if args.only in c["name"]]
    app_dir = Path(__file__).resolve().parents[3] / "ICCPlus" / "Viewer"
    results, failed = [], False
    with sync_playwright() as p:
        browser = p.chromium.launch()
        with serve_project(app_dir, args.project) as base_url:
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
                        else:
                            set_obj(page, oid, verb == "select")
                    state = page.evaluate(READ_STATE_JS)
                    bad = check(state, case.get("expect", {}))
                    r = {"case": case["name"],
                         "status": "ok" if not bad and not errs else "FAIL",
                         "mismatches": bad, "errors": errs}
                    for oid in args.dump_text:
                        r.setdefault("text", {})[oid] = state["texts"].get(oid)
                    if bad or errs:
                        r["totals"] = state["totals"]
                        r["counters"] = state["counters"]
                    failed |= bool(bad or errs)
                except Exception as exc:
                    r = {"case": case["name"], "status": "ERROR",
                         "error": repr(exc)}
                    failed = True
                finally:
                    page.close()
                results.append(r)
        browser.close()
    print(json.dumps(results, indent=1))
    for r in results:
        print(f"{r['case']:62s} {r['status']}", file=sys.stderr)
    return 1 if failed else 0


sys.exit(main())
