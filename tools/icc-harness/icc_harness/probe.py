"""Dump the live Viewer's internals so selectors.py can be written from evidence.

Run: `cd tools/icc-harness && uv run python -m icc_harness.probe [project.json]`

Each PROBE_* below is a JS expression evaluated in the loaded Viewer page. They are
kept (including the ones that came back empty) because NOTES.md cites their output:
PROBE_VUE_JS and PROBE_FRAMEWORK_JS are the evidence that the Viewer is NOT a Vue app
and therefore has no reachable `__vue__` / Vuex `$store` to drive.
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from .serve import serve_project

# Dead-end probe (kept as evidence): the task brief assumed Vue 2 + Vuex.
PROBE_VUE_JS = """() => {
  const el = document.querySelector('#app') || document.querySelector('[data-app]')
    || document.body.firstElementChild;
  const vue = el && el.__vue__;
  const store = vue && vue.$store;
  const st = store && store.state;
  const sampleChoice = document.querySelector('[class*="choice"]');
  let anyVue = 0;
  for (const e of document.querySelectorAll('*')) if (e.__vue__) anyVue++;
  return {
    rootSelectorTried: el ? el.tagName + '#' + (el.id || '?') : null,
    hasVue: !!vue,
    hasStore: !!store,
    elementsWithDunderVue: anyVue,
    stateKeys: st ? Object.keys(st) : null,
    sampleChoiceHTML: sampleChoice ? sampleChoice.outerHTML.slice(0, 400) : null,
    choiceClassCounts: ['choice-selected','choice-unselected','choice-disabled',
      'choice-enabled'].map(c => [c, document.getElementsByClassName(c).length]),
  };
}"""

# Which framework is actually running, and is any app state reachable from the page?
PROBE_FRAMEWORK_JS = """() => ({
  globalsLookingLikeState: Object.keys(window).filter(
    k => /vue|Vue|store|svelte|app|__/i.test(k)),
  svelteGlobal: window.__svelte ? Object.keys(window.__svelte) : null,
  windowApp: typeof window.app,
  frameworkMarkersOnElements: (() => {
    const seen = new Set();
    for (const e of document.querySelectorAll('*'))
      for (const k of Object.keys(e)) if (k.startsWith('_')) seen.add(k);
    return [...seen];
  })(),
})"""

# The bootstrap in app.*.js removes #indicator and #projectSize once project.json
# has been fetched, validated and rendered -> the app's own "ready" signal.
PROBE_READY_JS = """() => ({
  indicatorPresent: !!document.getElementById('indicator'),
  projectSizePresent: !!document.getElementById('projectSize'),
  pointBarCenters: document.querySelectorAll('.pointbar-center--viewer').length,
  pointValueSpans: document.querySelectorAll(
    '.pointbar-center--viewer span[translate="no"]').length,
  choiceRoots: document.querySelectorAll('[class*="choice-choice-"]').length,
})"""

# The real state handle: app.B09Jl0RV.js does `window.debugApp=app` in a mount effect,
# exposing the live Svelte 5 state object (point totals live in pointType.startingSum).
PROBE_STATE_JS = """() => {
  const a = window.debugApp;
  if (!a) return {debugApp: null};
  return {
    debugApp: 'present',
    topLevelKeyCount: Object.keys(a).length,
    pointTypes: JSON.parse(JSON.stringify(a.pointTypes)),
    rowIds: a.rows.map(r => r.id),
    choiceIdsByRow: a.rows.map(r => r.objects.map(o => o.id)),
    // window.app is NOT the state object - it is the <div id="app"> element that
    // window named-access exposes. Reading state through it silently yields undefined.
    windowAppIsElement: window.app instanceof Element,
  };
}"""

# How choices and point totals are represented in the DOM.
PROBE_DOM_JS = """() => ({
  pointBarHTML: (document.querySelector('.pointbar-center--viewer') || {}).outerHTML,
  choiceElements: [...document.querySelectorAll('[class*="choice-choice-"]')].map(e => ({
    tag: e.tagName,
    className: e.className.toString(),
    attributes: [...e.attributes].map(a => a.name),
    textHead: e.innerText.slice(0, 40).replace(/\\n/g, ' | '),
  })),
})"""


def main() -> None:
    # Resolve the repo root from this file's location, as run.py and roundtrip.py do:
    # cwd heuristics break when the module is invoked from anywhere but tools/icc-harness.
    repo = Path(__file__).resolve().parents[3]
    project = Path(sys.argv[1]) if len(sys.argv) > 1 else repo / "demo-project.json"
    probes = {
        "vue_dead_end": PROBE_VUE_JS,
        "framework": PROBE_FRAMEWORK_JS,
        "ready": PROBE_READY_JS,
        "state": PROBE_STATE_JS,
        "dom": PROBE_DOM_JS,
    }
    with serve_project(repo / "Viewer", project) as base:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            errors: list[str] = []
            page.on(
                "console",
                lambda m: errors.append(m.text) if m.type == "error" else None,
            )
            page.goto(base + "index.html")
            page.wait_for_function(
                "() => !document.getElementById('projectSize')", timeout=30000
            )
            for name, js in probes.items():
                print(f"===== {name} =====")
                print(json.dumps(page.evaluate(js), indent=2))
            print("CONSOLE ERRORS:", json.dumps(errors, indent=2))
            browser.close()


if __name__ == "__main__":
    main()
