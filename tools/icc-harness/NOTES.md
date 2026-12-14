# Viewer internals — discovery notes

How the built ICC Plus Viewer (`Viewer/`) is driven from Playwright. Every constant in
`icc_harness/selectors.py` cites a finding here; every finding cites the probe output or
bundle source that established it.

Reproduce:

```bash
cd tools/icc-harness
uv run python -m icc_harness.probe          # dumps the evidence below
uv run python verify_selectors.py           # asserts selectors.py still works
```

The bundle quotes are from `Viewer/js/app.Dx0RMNpv.js` (minified, unmodified).

> **Version note (2026-09-08).** The working tree has since moved to **v2.10.4**
> (`Viewer/js/app.B09Jl0RV.js`, editor `js/app.C8S6d_lL.js`). Every finding below was
> re-verified against that build and all of them still hold; `verify_selectors.py`,
> `verify_roundtrip.py` and `verify_settle.py` all pass unchanged. The quoted code keeps
> the 2.9.26 minified identifiers, which 2.10.4 renames (`Ui`→`Li`, `Zo`→`Xo`, …), so
> re-check findings **by structure, never by literal string match** — an exact-match grep
> reports false losses. Two export behaviors did change; see Findings T5-9 and T5-10.
> Recorded probe output below is left as it was measured on 2.9.26.

> **Version note (2026-12-13, Make-Your-ICC T0.2).** The harness now lives in
> Make-Your-ICC at `tools/icc-harness` and runs against downloaded release bundles
> instead of an ICCPlus checkout (see "Layout and commands" below). It was re-verified
> against upstream **v2.11.4** (`Viewer/js/app.DDzuB6SX.js`, editor
> `js/app.h9pYPoPz.js`, from release `upstream-v2.11.4`). Findings 1 to 7 and T5-1 to
> T5-8 still hold: `verify_selectors.py` and `verify_settle.py` pass unchanged, and no
> constant in `selectors.py` or `roundtrip.py` had to change. Checked by structure in the
> v2.11.4 bundle: `window.debugApp=app` is still set in both the Viewer and the editor
> (Finding 3); the ready path still runs `o&&o.remove(),r&&r.remove()` on `#indicator`
> and `#projectSize` (Finding 4); `Failed to load data.` is still the rejection text
> (Finding 4b). What changed is the editor export: Finding T5-9 needed
> `EDITOR_VERSION = "2.11.4"`, and the new Finding T5-11 (a 2.11.0 requirement
> migration) made `verify_roundtrip.py` fail until `canon.py` allowed it. The identity
> round-trip of `demo-project.json` now has 30 raw diffs before normalization, up from 18
> on 2.10.4; the 12 new ones are T5-11.

## Layout and commands (Make-Your-ICC)

Paths are relative to `tools/icc-harness`. Every path is resolved from the package's own
location (`icc_harness/paths.py`), never from the working directory.

- `bundles/<tag>/` (gitignored): a built bundle with the ICCPlus checkout layout. The
  editor is at its root, the web viewer under `Viewer/`, the local viewer under
  `LocalViewer/`. Fill it with `./fetch_bundles.sh [tag]` (default `upstream-v2.11.4`;
  prefix `GH_TOKEN=$(gh auth token --user PDV-designer)` when that is not the active gh
  account).
- Bundle selection for every CLI: `--bundle DIR`, else `$ICC_BUNDLE`, else
  `bundles/upstream-v2.11.4`. The `verify_*.py` scripts read only `$ICC_BUNDLE`.
- `fixtures/`: the ICCPlus fixtures plus `demo-project.json`, `demo-project.fixed.json`
  and `demo-project.expr.json`, which lived at the ICCPlus repo root.
- `fixtures/engine/`: the moon-jump fixtures, case files and `build_*.py` generators.
  Regenerate with `cd fixtures/engine && python3 build_fixtures.py` (and the other
  builders); they read `fixtures/demo-project.json` and reproduce the committed
  fixtures byte for byte (checked 2026-12-13). `fixture-rowcap-1/2.json` have no case
  file. `cases-multi.json` and `cases-multitier.json` were written for T0.2 from the
  traces recorded in the moon-jump engine notes, because `run_multi.py` and
  `run_multitier.py` only printed traces.
- Drivers: `icc_harness.run` (stock; select/deselect of choices), `icc_harness.ms`
  (moon-jump `run_ms.py`: also addons, multi-select `+`/`-`, counter text, rendered text,
  point-bar text), `icc_harness.addon` (alias of `ms`; `run_addon.py` was a subset of
  `run_ms.py`), and the trace printers `icc_harness.multi` and `icc_harness.multitier`.
- `fixtures/suite.json` maps every case file to its project(s) and driver.

Run everything against a bundle (one command; never pipe it through `tail`/`head`):

```bash
uv run python -m icc_harness.suite --bundle bundles/upstream-v2.11.4 --out runs/report.json
```

It runs every case file in `fixtures/suite.json` and then the three `verify_*.py`
checks, prints one line per case file to stderr, and exits 0 only if everything passed.
Add `--compare baseline/upstream-v2.11.4.json` to check a different build against the
recorded upstream baseline instead: the exit code is then 0 iff every case has the same
status, mismatches and totals as in the baseline. `--only <substring>` and
`--no-checks` narrow the run.

The baseline report `baseline/upstream-v2.11.4.json` was recorded with that command on
2026-12-13. Its failures are baseline findings (see "Baseline findings on v2.11.4" at
the end), not regressions.

---

## Finding 1 (DEAD END) — the Viewer is **not** a Vue app; there is no Vuex store

The task brief stated the Viewer is a built Vue 2 app whose component instances are
reachable via `element.__vue__`, with `$store` (Vuex) on the root. **This is wrong for
the Viewer in this repo** and the whole `__vue__`/`$store` approach is unavailable.

`probe.py :: PROBE_VUE_JS`, which checks `#app` *and* scans every element in the
document:

```json
{
  "rootSelectorTried": "DIV#app",
  "hasVue": false,
  "hasStore": false,
  "elementsWithDunderVue": 0,
  "stateKeys": null
}
```

`probe.py :: PROBE_FRAMEWORK_JS`:

```json
{
  "globalsLookingLikeState": ["onappinstalled", "oncontextrestored", "cookieStore",
                              "__vite_is_modern_browser", "__svelte", "debugApp"],
  "svelteGlobal": ["v"],
  "frameworkMarkersOnElements": ["__className", "__style", "__attributes", "__keydown",
                                 "__focusin", "__focusout", "__click", "__contextmenu"]
}
```

`window.__svelte`, the `__className`/`__click` delegated-event properties and the SMUI
(Svelte Material UI) stylesheets (`css/smui.css`, `css/smui-dark.css` loaded by
`js/core.js`) identify this as a **Svelte 5** app. Corroborating greps over the bundles:

```
$ cd Viewer/js && for t in __vue__ __vue_app__ __vueParentComponent _isVue createApp Vuex; do
      echo -n "$t: "; grep -l -F "$t" *.js | tr '\n' ' '; echo; done
__vue__:              (no files)
__vue_app__:          (no files)
__vueParentComponent: (no files)
_isVue:               (no files)
createApp:            (no files)
Vuex:                 (no files)
```

Consequence for the contract: there is no store to dispatch through, so
`CLICK_VIA_STORE_JS` is `None` and clicking must go through the DOM (Finding 5).

### Finding 1b (DEAD END) — `window.app` is a red herring

The bundle's source refers to a module-level `app` object (e.g. `app.pointTypes`,
`app.styling`). `typeof window.app === "object"` in the page, which looks like the state
is exposed — it is not. `app.Dx0RMNpv.js` is loaded as `type="module"`, so its top-level
`app` binding is module-scoped. `window.app` is the `<div id="app">` element that HTML
named access puts on `window`:

```json
"windowAppIsElement": true          // probe.py :: PROBE_STATE_JS
```

Reading state through it fails *silently* (`window.app.pointTypes` is `undefined`), which
is exactly the kind of thing that produces a fake-passing harness. Use `window.debugApp`
(Finding 3), never `window.app`.

---

## Finding 2 — every choice's project id is embedded in its root element's class list

`probe.py :: PROBE_DOM_JS` on `demo-project.json`:

```json
"choiceElements": [
  {"tag": "DIV",
   "className": "d-column row-dummy-row choice-choice-u5e2 choice-unselected choice-enabled w-100",
   "attributes": ["class", "style"],
   "textHead": "Choice A |  | Cost: +1 points |  | This is a Cho"},
  {"tag": "DIV",
   "className": "d-column row-target row choice-choice-fkr5 choice-unselected choice-enabled w-100",
   "attributes": ["class", "style"],
   "textHead": "Choice 1 |  | Cost: +1 points |  | This is a Cho"},
  ...
]
```

Note `attributes: ["class", "style"]` — there are **no** `data-*` or `id` attributes on
choices, so the class list is the only id-bearing hook. It is not a coincidence of this
project; the class string is built from the ids in the component:

```js
L(p,1,"d-column row-".concat(null!=(n=t.row.id)?n:""," choice-").concat(null!=(l=t.choice.id)?l:"")," ")
  .concat(w(O)?"choice-selected":"choice-unselected"," ")
  .concat(w(b)?"choice-enabled":"choice-disabled"," ")...
```

i.e. `"row-" + row.id`, `"choice-" + choice.id`, then the selected and enabled state
classes. Because ICC choice ids already start with `choice-`, choice `choice-fkr5`
renders the class `choice-choice-fkr5` and the selector is `.choice-choice-fkr5`.
`choice_css()` therefore returns `f".choice-{choice_id}"` — the doubling is correct.

The text/order-correlation fallback the brief anticipated was **not needed**.

### Finding 2b — ids may contain whitespace, so `choice_css` validates

`demo-project.json`'s second row has `"id": "target row"`, which renders as *two*
classes (`row-target` + `row`) and cannot be addressed as one class:

```json
"rowIds": ["dummy-row", "target row"]          // probe.py :: PROBE_STATE_JS
```

Choice ids are generated slugs in practice, but `choice_css()` raises `ValueError`
rather than silently returning a selector that would match the wrong element.

---

## Finding 3 — `window.debugApp` is the live app state object

The bundle assigns the Svelte state object to `window` inside a mount effect:

```js
H(()=>{window.debugApp=app, ...
```

`probe.py :: PROBE_STATE_JS` on `demo-project.json`:

```json
{
  "debugApp": "present",
  "topLevelKeyCount": 98,
  "pointTypes": [
    {"startingSum": 0, "initValue": 0, "id": "point-kaz2", "name": "Point",
     "activatedId": "", "beforeText": "Point:", "afterText": "", "category": -1,
     "plussOrMinusAdded": true}
  ],
  "rowIds": ["dummy-row", "target row"],
  "choiceIdsByRow": [["choice-u5e2", "choice-iuk8", "choice-gxr5", "choice-awuk"],
                     ["choice-fkr5", "choice-rkmj", "choice-z2xm", "choice-d3kr"]]
}
```

This is the whole project state keyed by id, which is what `READ_STATE_JS` reads totals
and the choice-id roster from. It is plain state: no actions, mutations or dispatch API,
so it is a read handle only — writing to it would drive the renderer but not the
selection engine, and is not used.

---

## Finding 4 — deterministic ready signal: `#projectSize` is removed on successful load

The Viewer's bootstrap (in `app.Dx0RMNpv.js`) streams `project.json`, validates it, and
only then removes the two loader elements that `Viewer/index.html` ships:

```js
i=document.getElementById("lm"), r=document.getElementById("projectSize"),
o=document.getElementById("indicator");
...
const m=Ar(JSON.parse(g)), p=Or.safeParse(m);
p.success ? (Br(p.data), ..., setTimeout(()=>{ ...
     setTimeout(()=>{ i&&(i.style.height="", i.style.opacity="1", ...),
                      o&&o.remove(), r&&r.remove(), ... }, 1e3) }, 1e3), await c())
   : (oi.labelText="Failed to load data.", oi.isOpen=!0, console.error(p.error))
```

So `!document.getElementById('projectSize')` is the app's own "loaded and rendered"
flag. Combined with `!!window.debugApp` (Finding 3) it guarantees `READ_STATE_JS` can
run. Confirmed by `probe.py :: PROBE_READY_JS` after `wait_for_function`:

```json
{"indicatorPresent": false, "projectSizePresent": false,
 "pointBarCenters": 1, "pointValueSpans": 1, "choiceRoots": 8}
```

* **4a (rejected alternative).** `#indicator` alone is a worse signal: its `innerHTML`
  is rewritten during download and `#lm`'s `style.height` is set to `0` *before* render,
  so neither means "ready". `#projectSize` is only ever touched at the end.
* **4b (deliberate).** On a project that fails schema validation the removal never
  happens — `wait_for_function(APP_READY_JS)` then times out loudly instead of a caller
  reading a half-loaded page. Task 3 should treat that timeout as "project rejected by
  the Viewer", not retry it away.
* **4c (cost).** Two nested 1000 ms timeouts precede the removal, so ready lands ~2.15 s
  after `goto` (see `verify_selectors.py` output below). This is deterministic waiting,
  not a sleep, but it does floor per-page-load cost at ~2.2 s.

---

## Finding 5 — plain DOM clicks on the choice root toggle selection

`page.click(choice_css("choice-fkr5"))` flips `choice-unselected` → `choice-selected`
and back, and moves the total. From `verify_selectors.py`:

```
choice_css('choice-fkr5') = .choice-choice-fkr5
AFTER SELECT  : totals={'point-kaz2': 1} fkr5={'selected': True, 'enabled': True, 'visible': True} barDOM=['1']
AFTER DESELECT: totals={'point-kaz2': 0} fkr5={'selected': False, 'enabled': True, 'visible': True} barDOM=['0']
TOGGLE OK: {'point-kaz2': 0} -> {'point-kaz2': 1} -> {'point-kaz2': 0}
```

The click handler is a delegated `__click` on the root div (Finding 1's marker list), so
clicking the element `choice_css` returns is the supported route. Hence
`CLICK_VIA_STORE_JS = None`.

**Waiting after a click:** there is no global "settled" flag; wait on the observable
consequence, e.g.
`page.wait_for_function("() => document.querySelector('.choice-choice-fkr5').classList.contains('choice-selected')")`.
`verify_selectors.py` uses this and never sleeps.

---

## Finding 6 — point totals live in `pointType.startingSum`, mutated in place

Confirmed empirically, as required: with `initValue` staying at its project value while
`startingSum` moved after a click.

```
initValue vs startingSum: [['point-kaz2', 0, 1]]     # [id, initValue, startingSum] after selecting choice-fkr5
```

Matching the bundle, which normalises `initValue` from the file's `startingSum` at load
time and then treats `startingSum` as the running total everywhere (requirements,
comparisons, text interpolation):

```js
void 0===e.initValue&&(e.initValue=e.startingSum) ...
case"points": const i=qt.get(e.reqId); ... return i.startingSum>e.reqPoints;
```

`READ_STATE_JS` therefore returns `{pointTypeId: startingSum}` straight from
`window.debugApp.pointTypes` — keyed by id, no positional guessing.

### Finding 6b (rejected alternative) — reading totals out of the point bar DOM

Before Finding 3 the plan was to scrape the point bar. Each point type renders one
`span.d-flex.text-prewrap.align-items-center` inside the single
`.pointbar-center--viewer` section, with the number in `span[translate="no"]`:

```html
<section class="mdc-top-app-bar__section ... pointbar-center--viewer">...
  <span class="d-flex text-prewrap align-items-center">
    <!----> Point: <!----> <span translate="no" style="color: rgb(255, 0, 0);">0</span> <!---->  <!---->
  </span>...
</section>
```

This works but has no id anywhere in the markup — the each-block is keyed over
`app.pointTypes` in order (`$e(o,17,()=>app.pointTypes,Le,...)`) and filtered by

```js
oe(o,e=>{(function(e){ if(e.isNotShownPointBar){ if(void 0!==e.activatedId&&""!==e.activatedId){...}
                       return !1 } return !0 })(w(t)) && e(r)})
```

so mapping span → point type requires replicating that predicate (including its
`void 0===e.isNotShownPointBar&&""!==e.activatedId&&(e.isNotShownPointBar=!0)` default)
and hoping no entry is conditionally activated. Rejected as fragile. It is retained only
as a **cross-check**: `verify_selectors.py` asserts the scraped bar text equals the
`debugApp` totals (`point bar DOM text: ['0'] vs totals {'point-kaz2': 0}`, and `['1']`
vs `1` after the click), which is what proves the state we read is the state the user
sees.

---

## Finding 7 — `selected` / `enabled` / `visible` semantics, each verified

Taken from the DOM classes of Finding 2, with the choice-id roster from `debugApp`
(Finding 3) so unrendered choices still appear in the result:

| field | source | verified by |
|---|---|---|
| `selected` | `choice-selected` class | Finding 5 toggle |
| `enabled` | `choice-enabled` class (else `choice-disabled`) | case B below |
| `visible` | element present **and** `getClientRects().length > 0` | case C below |

**Case B — requirement gating flips `enabled`.** `demo-project.json` with
`choice-rkmj.requireds = [{type: "id", reqId: "choice-fkr5", ...}]`:

```
BEFORE rkmj: {'selected': False, 'enabled': False, 'visible': True}
AFTER  rkmj: {'selected': False, 'enabled': True, 'visible': True}
```

**Case C — `styling.reqFilterVisibleIsOn` removes the element entirely.** Same project
plus that flag; the Viewer's render predicate is
`t.choice.isActive?!w(g).selFilterVisibleIsOn:w(b)?!w(g).unselFilterVisibleIsOn:!w(g).reqFilterVisibleIsOn`:

```
BEFORE rkmj: {'selected': False, 'enabled': False, 'visible': False} DOM matches: 0
AFTER  rkmj: {'selected': False, 'enabled': True, 'visible': True}
```

`DOM matches: 0` is why `visible` cannot be a CSS-only check: the app *omits* the
element rather than hiding it. The `getClientRects()` half covers the hidden-by-CSS
case as well, so the field is right either way. Note the fallback branch reports
`enabled: false` for an absent element, which matched reality here (absent because
requirements were unmet) but is a fallback, not an independent measurement.

Guard: `READ_STATE_JS` throws if a choice id matches more than one element, so an id
collision cannot be read as valid state.

---

## Full acceptance output

`cd tools/icc-harness && uv run python verify_selectors.py` (exit 0):

```
########## A. demo-project.json: acceptance gate + click toggle  (demo-project.json) ##########
APP_READY_JS satisfied after 2.15s
selectors OK: {'point-kaz2': 0}
choices: {"choice-u5e2": {"selected": false, "enabled": true, "visible": true}, "choice-iuk8": {"selected": false, "enabled": true, "visible": true}, "choice-gxr5": {"selected": false, "enabled": true, "visible": true}, "choice-awuk": {"selected": false, "enabled": true, "visible": true}, "choice-fkr5": {"selected": false, "enabled": true, "visible": true}, "choice-rkmj": {"selected": false, "enabled": true, "visible": true}, "choice-z2xm": {"selected": false, "enabled": true, "visible": true}, "choice-d3kr": {"selected": false, "enabled": true, "visible": true}}
point bar DOM text: ['0'] vs totals {'point-kaz2': 0}
choice_css('choice-fkr5') = .choice-choice-fkr5
AFTER SELECT  : totals={'point-kaz2': 1} fkr5={'selected': True, 'enabled': True, 'visible': True} barDOM=['1']
initValue vs startingSum: [['point-kaz2', 0, 1]]
AFTER DESELECT: totals={'point-kaz2': 0} fkr5={'selected': False, 'enabled': True, 'visible': True} barDOM=['0']
TOGGLE OK: {'point-kaz2': 0} -> {'point-kaz2': 1} -> {'point-kaz2': 0}

########## B. choice-rkmj gated on choice-fkr5  (gated.json) ##########
APP_READY_JS satisfied after 2.16s
BEFORE rkmj: {'selected': False, 'enabled': False, 'visible': True}
AFTER  rkmj: {'selected': False, 'enabled': True, 'visible': True}
ENABLED/DISABLED DETECTION OK

########## C. same, plus styling.reqFilterVisibleIsOn  (gated-hidden.json) ##########
APP_READY_JS satisfied after 2.15s
BEFORE rkmj: {'selected': False, 'enabled': False, 'visible': False} DOM matches: 0
AFTER  rkmj: {'selected': False, 'enabled': True, 'visible': True}
VISIBLE DETECTION OK

########## D. second point type with isNotShownPointBar  (multi-point-type.json) ##########
APP_READY_JS satisfied after 2.15s
totals: {'point-kaz2': 0, 'point-zzz9': 0}  bar spans: ['0']
MULTI POINT TYPE OK

ALL CHECKS PASSED
```

No console errors were reported at any point (`probe.py` prints
`CONSOLE ERRORS: []` for `demo-project.json`).

---

## Open risks for Task 3

1. **`window.debugApp` is a debug hook.** It is present in the built bundle shipped in
   this repo, but a future Viewer rebuild could drop it. `APP_READY_JS` asserts on it, so
   its disappearance fails loudly rather than silently; Finding 6b is the fallback route.
2. **~2.2 s floor per page load** (Finding 4c). If Task 3 runs many projects, reuse one
   browser and consider one page load per project rather than per assertion.
3. **Invalid projects hang until timeout** (Finding 4b) rather than reporting a clean
   "rejected" status. Task 3 may want to race `APP_READY_JS` against the
   "Failed to load data." dialog if it needs to distinguish the two.
4. ~~Only one point type exercised~~ — checked. A demo variant with a second point type
   marked `isNotShownPointBar: true` reads correctly, and is the sharpest evidence for
   preferring Finding 3 over Finding 6b (the hidden type has no point-bar span at all,
   so the DOM route would have had to reconstruct the mapping):

   ```
   totals: {'point-kaz2': 0, 'point-zzz9': 0}  bar spans: ['0']
   ```

   This is case D in `verify_selectors.py`.
5. **Addon / `mdObjects` choices are not covered.** `READ_STATE_JS` enumerates
   `rows[].objects[]` only.

---

## Task 3 — ViewerPage driver (`icc_harness/viewer.py`) and anchor verification

`viewer.py` implements the brief's Step 1 contract essentially as written, with two
resolved open questions:

### Sign convention (brief Step 3 note)

No inversion needed. Selecting the demo's drawback choices *increases*
`totals[PT]` directly — `startingSum` moves the same direction the user sees on the
point bar. The anchor run below used `got = state["totals"][PT] - BASE` with no
`abs()`, and it matched the signed expected deltas exactly (all positive), so the
brief's fallback ("pin to exact signed values if inverted") was not triggered.

### `_set_choice` wait strategy

Per the brief's own authorization, replaced the spliced `wait_for_function` string
with a plain Python poll loop (`read_state` in a `for` loop, `page.wait_for_timeout`
between attempts, 50 attempts x 100ms = 5s cap, then raises `TimeoutError`).
`READ_STATE_JS` is a handful of property reads plus one `querySelectorAll` per choice,
i.e. cheap enough that a poll loop's overhead is irrelevant.

### `open_viewer` rejection-signal check (brief / Finding 4b)

`window.wait_for_function(APP_READY_JS)` is left at Playwright's default 30s timeout
(generous vs. the ~2.15s bootstrap floor). On a `PlaywrightTimeoutError`, `open_viewer`
checks `document.body.innerText` for the literal string `"Failed to load data."` (the
Viewer's own rejection dialog text, per Finding 4) and raises a distinct
`RuntimeError("project rejected by Viewer (...)")` instead of re-raising the generic
timeout, so callers can tell "the Viewer rejected this project" from "something else is
wrong/slow."

Verified this path manually against two invalid `project.json` variants (not part of
the committed test suite — ad hoc probes only):
- `{"not": "a valid project"}` — the Viewer's zod schema treats every field as
  optional/defaulted, so this loads successfully (`debugApp` present, empty
  rows/pointTypes, no dialog). It is *not* a rejection case, contrary to the brief's
  implicit assumption that any malformed object triggers 4b.
- `{"rows": "not-an-array", "pointTypes": "nope"}` — a genuine type-shape violation.
  This reproduces Finding 4b exactly: `#projectSize` stays, the "Failed to load data."
  dialog appears, and `open_viewer` raises the expected `RuntimeError`.

### Anchor verification (brief Steps 3-4, run for real)

Choice ids and point-type id extracted per brief Step 2:
`C1=choice-fkr5` (Choice 1), `C2=choice-rkmj` (Choice 2), `C3=choice-z2xm` (Choice 3),
`C4=choice-d3kr` (Choice 4); `PT=point-kaz2`; `BASE=0` (`pointTypes[0].startingSum`).

Step 3 (`demo-project.json`, reproduces the original bug) — all passed:

```
('choice-fkr5', 'choice-z2xm') -> raw got = 1 expected_delta(abs) = 1
('choice-fkr5', 'choice-rkmj') -> raw got = 2 expected_delta(abs) = 2
('choice-fkr5', 'choice-rkmj', 'choice-z2xm') -> raw got = 5 expected_delta(abs) = 5
ANCHOR OK (original bug reproduced)
```

Step 4 (`demo-project.fixed.json`, gated-scores fix) — all passed:

```
('choice-fkr5', 'choice-z2xm') -> got = 1 expected = 1
('choice-fkr5', 'choice-rkmj') -> got = 2 expected = 2
('choice-fkr5', 'choice-z2xm', 'choice-d3kr') -> got = 2 expected = 2
('choice-fkr5', 'choice-rkmj', 'choice-z2xm') -> got = 3 expected = 3
ANCHOR OK (fixed project)
```

---

## Task 5 — Editor import/export round-trip (`icc_harness/roundtrip.py`)

The **editor** (repo root: `index.html` + `js/app.BPYWNxft.js`) is a different build from the
Viewer but the same family (Svelte 5 + SMUI). Bundle quotes below are from
`js/app.BPYWNxft.js` (minified, unmodified). Probe output was produced with throwaway
scripts against `serve_project(repo_root, demo-project.json)`; screenshots went to
`tools/icc-harness/runs/` (gitignored).

Reproduce the whole thing:

```bash
cd tools/icc-harness
uv run python -m icc_harness.roundtrip ../../demo-project.json   # acceptance gate
uv run python verify_roundtrip.py                                # + anti-vacuity checks
```

### Finding T5-1 — the app boots to a menu; the creator must be opened first

`index.html` at the repo root is not the creator: it is a chooser. Probe of the initial DOM
(4 s after `goto`):

```
title: ICC Plus 2
file inputs: []
buttons: ['Open Cyoa Creator (Alt + 1)', 'Open Cyoa Viewer (Alt + 2)', 'Download Viewer']
```

There is **no** file input in the DOM at this point — the brief's assumed
`input[accept='application/json']` does not exist yet (and, per T5-3, never exists with that
accept value for *project* import). Hence `OPEN_CREATOR_SELECTOR =
"button:has-text('Open Cyoa Creator')"`.

### Finding T5-2 — the sidebar is icon-only, so the label span is invisible

After clicking "Open Cyoa Creator" the creator's left sidebar renders collapsed
(`runs/probe2-creator.png`: an icon rail, no text). `page.click("text=Save/Load Project")`
therefore **fails**:

```
locator resolved to <span class="mdc-deprecated-list-item__text w-100 list-text text-center">…</span>
  - element is not visible   (x62, then timeout)
```

The clickable, visible element is the *ancestor* list item. Probe of
`.mdc-deprecated-list-item`:

```
{'tag': 'SPAN', 'cls': 'mdc-deprecated-list-item mdc-ripple-upgraded my-0',
 'txt': 'Save/Load Project', 'vis': True}
```

matching the bundle's sidebar menu definition:

```js
{action:()=>{F(c,"appSaveLoad")},text:"Save/Load Project",icon:"mdi mdi-content-save"}
```

Hence `SAVELOAD_SELECTOR = "span.mdc-deprecated-list-item:has-text('Save/Load Project')"`.
(Clicking `.mdi-content-save` works too; the text form was preferred as it survives an icon
change and reads as the user-visible affordance.)

### Finding T5-3 — the project import input exists only inside the Save/Load dialog

Before the dialog opens there is exactly one file input in the document, and it is **not**
the project importer:

```
after open creator -> file inputs: [{'accept': '.', 'id': '', 'cls': '', 'vis': False}]
```

After clicking Save/Load Project:

```
file inputs: [{'accept': '.json, .zip', 'cls': '', 'vis': False, 'par': 'col-sm-6 col-12'},
              {'accept': '.',           'cls': '', 'vis': False, 'par': 'mdc-deprecated-list-item ...'}]
dialog buttons: ['Project Stats', 'Save to Disk', 'Load from Disk',
                 'Export Project with Separate Images', 'Export Playable Web Package', 'Close']
```

`accept=".json, .zip"` (note the space) is the project importer; the `"Load from Disk"`
button merely forwards a click to it:

```js
var P=re(A,2),L=q(P);L.__change=[Sx,u],k(L,e=>i=e,()=>i);
Ie(re(L,2),{onclickcapture:()=>i.click(), ... "Load from Disk" ...})
```

`page.set_input_files` on the hidden input fires the same `__change` handler directly, so the
"Load from Disk" button is never clicked (clicking it would open a native file chooser
Playwright cannot fill). Hence
`IMPORT_INPUT_SELECTOR = "input[type=file][accept='.json, .zip']"`.

The handler is `fa(files)`, which reads the file and runs the migration + schema validation:

```js
async function fa(e){ ... if("json"===o){const e=pa(JSON.parse(l.result)),t=va.safeParse(e);
  t.success ? (ya(t.data), ll.labelText="Data loaded successfully.", ll.isOpen=!0)
            : (ll.labelText="Failed to load data.", ll.isOpen=!0, console.error(t.error))} ...
```

`pa` is the version-migration/defaulting pass (source of Finding T5-6); `ya` installs the
project into `app`.

### Finding T5-4 — deterministic import-ready signal: the editor's own snackbar

From the source above, the editor writes exactly one of two labels into the SMUI snackbar.
`roundtrip.py` waits on `.mdc-snackbar__label` text containing either, then raises loudly on
the failure text instead of proceeding with a half-loaded app. Observed:

```
snackbar: ['Data loaded successfully.']
```

(No fixed sleep is used after the import; the earlier probes' `wait_for_timeout` calls were
replaced by this.)

### Finding T5-5 — "Save to Disk" is the project export; it is a blob-anchor download

The dialog's "Save to Disk" button is bound `onclickcapture:T`, where `T` is:

```js
function T(){app.activated=li().split(",");
  const e=JSON.parse(JSON.stringify(app)); e.version=po;
  const t=JSON.stringify(e), o=new Blob([t],{type:"application/json"}),
        l=URL.createObjectURL(o), i=document.createElement("a"),
        r="project_".concat(ii(),".json");
  i.href=l, i.download=r, i.click(), setTimeout(()=>URL.revokeObjectURL(l),1e3),
  ll.labelText="The latest viewer version is ".concat(po,"."), ll.isOpen=!0}
```

Chromium + `page.expect_download()` captures this synthetic-anchor blob download fine:

```
download name: project_2026-08-08_20-10-46.json
```

Two structural consequences, both visible in `T`:
* the export **restamps** `version = po` (`po="2.9.26"` in this bundle). `demo-project.json`
  already carries `"version": "2.9.26"`, so no diff appears here — but a project saved by an
  older editor will show a `$.version` diff, and that is a true report, not noise.
* the export **rewrites** `app.activated` from the live selection state. Again no diff on the
  demo (nothing is selected, `activated: [""]`), but see Finding T5-7.

The neighbouring buttons were deliberately not used: "Export Project with Separate Images"
and "Export Playable Web Package" produce `.zip` bundles (`l.generateAsync({type:"blob"})`),
not a bare project JSON.

### Finding T5-6 — the only unconditional editor mutation: `addonJustify` is filled in

Raw (un-normalized) identity round-trip of `demo-project.json`, i.e.
`uv run python -m icc_harness.roundtrip --raw ../../demo-project.json` (exit 1):

```
ROUND-TRIP DIRTY: 8 differences
$.rows[0].objects[0].addonJustify: only in export
$.rows[0].objects[1].addonJustify: only in export
$.rows[0].objects[2].addonJustify: only in export
$.rows[0].objects[3].addonJustify: only in export
$.rows[1].objects[0].addonJustify: only in export
$.rows[1].objects[1].addonJustify: only in export
$.rows[1].objects[2].addonJustify: only in export
$.rows[1].objects[3].addonJustify: only in export
```

Exactly one field, on every choice, and the migration `pa` is the cause:

```js
o.addonJustify||(o.addonJustify = void 0!==e.defaultAddonJustify
                                  ? e.defaultAddonJustify
                                  : Bo.defaultAddonJustify)
```

with `Bo` the compiled-in project defaults (`defaultAddonJustify:"start"`).
`demo-project.json` has `"defaultAddonJustify": "start"` and the exported value is `"start"`,
matching the rule.

`canon.normalize_export(original, exported)` implements exactly this and nothing more:
for `$.rows[i].objects[j].addonJustify` only, only when the key is **absent from the input**,
and only when the exported value equals `original["defaultAddonJustify"]` (falling back to
`"start"`). A value the author actually set, or any other fill value, still diffs —
asserted by check C of `verify_roundtrip.py`. `--raw` disables the allowance entirely.

With the allowance, the acceptance gate passes:

```
$ cd tools/icc-harness && uv run python -m icc_harness.roundtrip ../../demo-project.json
ROUND-TRIP CLEAN                      # exit 0
```

### Finding T5-7 (documented, deliberately NOT normalized) — `isAutoActive` choices bake in live selection state

`demo-project.fixed.json` and `demo-project.expr.json` do **not** round-trip clean, and the
differences are real:

```
== demo-project.fixed.json  (exit 1)
ROUND-TRIP DIRTY: 4 differences
$.activated[0]: '' != 'choice-bTLY'
$.rows[2].currentChoices: 0 != 1
$.rows[2].objects[0].forcedActivated: only in export
$.rows[2].objects[0].isActive: False != True

== demo-project.expr.json  (exit 1)
ROUND-TRIP DIRTY: 6 differences
$.activated[0]: '' != 'choice-eXPR'
$.rows[2].currentChoices: 0 != 1
$.rows[2].objects[0].forcedActivated: only in export
$.rows[2].objects[0].isActive: False != True
$.rows[2].objects[0].scores[0].isActive: only in export
$.rows[2].objects[0].scores[0].setValue: only in export
```

Both projects' `rows[2].objects[0]` carries `"isAutoActive": true`, so loading the project
selects it, and the export (per Finding T5-5, `app.activated=li().split(",")` over a live
deep-copy of `app`) writes that selection back out. This is *not* a fixed normalization —
which choice activates depends on the project — and normalizing selection state would blind
the harness to the very thing Tasks 3-4 measure. So it is left as a genuine DIRTY report,
and callers should read it as "this project's on-disk form is not a fixed point of the
editor", not as a harness bug.

### Anti-vacuity check (`verify_roundtrip.py`)

Corrupting a copy and then diffing that copy against *itself* passes trivially: the editor
preserves the corruption faithfully. The meaningful check corrupts the input and diffs the
export against the **pristine** original:

```
$ cd tools/icc-harness && uv run python verify_roundtrip.py            # exit 0
A. identity round-trip of demo-project.json: CLEAN (raw diffs before normalization: 8)
B. corrupted title vs pristine original: DIRTY as required -> $.rows[0].objects[0].title: '<p>Choice A</p>' != '<p>CORRUPTED TITLE</p>'
C. normalize_export is surgical: user-set and unexpected addonJustify still diff
```

Check B also asserts the diff list has length 1 — the corruption is detected *and* nothing
else drifts.

### Open risks for later tasks

1. **No `debugApp` equivalent was needed or sought in the editor.** The round-trip is
   file-in/file-out; it never reads editor internals. If a later task needs editor state,
   that is fresh discovery work.
2. **Version restamping is latent** (Finding T5-5). Every project in this repo happens to be
   at `2.9.26`. An older corpus file will report a `$.version` diff on its first round trip;
   that is correct behaviour, not a normalization candidate — the editor really did upgrade
   the file.
3. **`pa()` is a full version-migration pass.** Only the `addonJustify` branch fires on
   `demo-project.json`; older corpus projects will trip other branches (`sfxId` splitting,
   `defaultWidth` removal, `isPrivateStyling` styling promotion are all visible in the same
   function). Each of those is a real migration, so DIRTY is again the right report.
4. **Cost:** ~10 s per round trip (app boot + creator mount + import), single browser launch.

## Task 6 — Batman-scale smoke test (`fixtures/cases-batman-smoke.json`)

### Navigation gating discovered while picking a smoke choice

This project's rows are not all visible/enabled at load. `read_state` shows only 9 of
140 choices `visible && enabled` at start — the 9 objects of `rows[0]` (`row-zwbj`, the
"Menu": Open All / Location / Origin / Perks / Powers-Items / Companions / Drawbacks /
Scenarios / Notes). Every other row carries a `requireds` entry pointing at one of these
menu choices (e.g. `rows[2]` "Location" requires `choice-yurq`; `rows[6]` "Perks: General"
requires `choice-es4a`, itself gated by `rows[?]` requiring `choice-cvsx` "Perks"). A raw
`page.click` on an id from a not-yet-unlocked row times out as "not clickable" —
correctly, since the element genuinely isn't rendered — not a harness bug. The smoke
cases file drives the real unlock chain (`choice-cvsx` -> `choice-es4a` -> `choice-ea8c`)
rather than picking an arbitrary row-2 choice as the brief's Step 1 snippet suggested,
because that row turned out to be gated.

### Observed score direction

`choice-ea8c` ("Pulled Punches", `rows[6]`/`row-6p7a`) carries one unconditional score
(`requireds: []`) of `{"id": "point-l97o", "value": 50}`. Selecting it moves
`point-l97o.startingSum` from 1000 to 950 — confirming the brief's note: these
"Cost:"-labeled positive score values are **subtracted** from the pool, not added.

### Finding T6-1 — new systematic export dirt beyond the Task-5-documented paths

Round-trip of `fixtures/batman-arkham-jump-upgrade-choices-project.json` (a May-2025,
schema-`2.9.1` file) is DIRTY under the existing `normalize_export` (which only strips
`$.rows[i].objects[j].addonJustify`):

```
$ cd tools/icc-harness && uv run python -m icc_harness.roundtrip ../../fixtures/batman-arkham-jump-upgrade-choices-project.json
ROUND-TRIP DIRTY: 15 differences
$.backpack[0].objects[0].addonJustify: only in export
$.backpack[0].objects[1].addonJustify: only in export
$.customCSS: only in export
$.enableHalfRow: only in export
$.minimizeTemplate: only in export
$.rows[8].objects[0].addons[0].isActive: only in export
$.rows[14].objects[3].addons[0].multipleUseVariable: only in export
$.rows[14].objects[3].addons[1].scores[0].isActive: only in input
$.rows[14].objects[3].addons[2].multipleUseVariable: only in export
$.rows[14].objects[6].addons[0].isActive: only in export
$.rows[14].objects[6].addons[0].multipleUseVariable: only in export
$.rows[14].objects[7].addons[0].multipleUseVariable: only in export
$.rows[14].objects[8].addons[0].multipleUseVariable: only in export
$.rows[14].objects[9].addons[0].multipleUseVariable: only in export
$.version: '2.9.1' != '2.9.26'
```

`--raw` (normalization fully off) shows the same 15 plus the already-known 133
`$.rows[i].objects[j].addonJustify` diffs (148 total) — so the addonJustify allowance is
still doing exactly what Finding T5-6 says, just only for `rows`, not `backpack`.

Three distinct new categories, none matching an existing allowance and none touched here
per the brief (normalization is a controller decision):

1. **`backpack[i].objects[j].addonJustify`** — the same `pa()` fill-in as Finding T5-6,
   but `normalize_export` only walks `rows`, not `backpack`. Structurally identical fix,
   different path — a real gap in the Task 5 allowance's coverage, not a new migration
   behavior.
2. **New top-level fields** (`customCSS`, `enableHalfRow`, `minimizeTemplate`) — absent
   from this 2.9.1-era file, present (with defaults) after the editor's `2.9.1 -> 2.9.26`
   migration. Consistent with Open-risk item 3 above ("`pa()` is a full version-migration
   pass... older corpus projects will trip other branches") — this is that prediction
   materializing on a real older file.
3. **Addon-level fields** (`addons[k].isActive`, `addons[k].multipleUseVariable`,
   `addons[k].scores[0].isActive`) on `rows[8].objects[0]` and several `rows[14]`
   objects — another `pa()` branch not exercised by `demo-project.json` (which has no
   addons carrying these fields at all). Whether this is a fixed default-fill (like
   `addonJustify`) or something value-dependent has not been characterized here.

`$.version` itself is expected DIRT per Open-risk item 2 above, not new.

**Not normalized.** Per the Task 6 brief, none of the above was added to
`canon.normalize_export` — that's a controller decision given the scope of what a
"backpack addonJustify" or "addon defaults" allowance should cover project-wide. This is
reported as an open finding/concern for the controller, with the exact diff paths above.

## Task 7 — the reflow experiment (expression reading another point type's live total)

Reproduce:

```bash
cd tools/icc-harness && uv run python -m icc_harness.run \
  ../../fixtures/demo-project.expr-signfix.json \
  --cases ../../fixtures/cases-expr-reflow.json --trace \
  > ../../fixtures/expr-reflow-results.json; echo "exit=$?"     # exit=0
```

### Finding T7-1 — `demo-project.expr.json` is mis-authored: the count scores have the wrong sign

The file's four counted choices carry `{"id": "point-cnt0", "value": 1}`. Because score
values are **subtracted** (Finding T6-1's observation, and the demo's own `value: -1`
"Cost:" scores that move the total `+1`), the count total runs *negative*:

```
--select choice-fkr5,choice-rkmj,choice-z2xm,choice-d3kr --trace on demo-project.expr.json
  INITIAL                 {'point-kaz2': 0, 'point-cnt0': 0}
  select choice-fkr5      {'point-kaz2': 1, 'point-cnt0': -1}
  select choice-rkmj      {'point-kaz2': 2, 'point-cnt0': -2}
  select choice-z2xm      {'point-kaz2': 2, 'point-cnt0': -3}
  select choice-d3kr      {'point-kaz2': 2, 'point-cnt0': -4}
```

With `{point-cnt0} = -N`, the host's `0 - @max(0, {point-cnt0} - 2)` is identically 0, so
the bonus never fires — `point-kaz2` sticks at 2 (the two base "Cost: -1" scores) instead
of reaching 4. Running the reflow experiment against this file would have been **vacuous**:
an expression that always evaluates to 0 cannot exhibit a lag.

Per the task's instruction not to touch root demo files, the run uses a corrected **copy**,
`fixtures/demo-project.expr-signfix.json`. The only change from `demo-project.expr.json` is
the four `point-cnt0` score values `1 -> -1` (`rows[1].objects[0..3].scores[*]` where
`id == "point-cnt0"`). Nothing else differs — no host, expression, id or point-type change.

### Finding T7-2 — the cross-type expression read **reflows correctly**; no lag observed

All 7 order-varied cases in `fixtures/cases-expr-reflow.json` pass (`exit=0`, zero
mismatches), and — the part that actually settles the question — **every intermediate**
state in the trace satisfies `bonus == @max(0, current point-cnt0 - 2)`, never the
previous action's count. `point-cnt0` itself equals `N` at every step, which double-checks
the +1-per-choice wiring. `choice-eXPR` (the `isAutoActive` host) reads `selected: true`
from the initial state onward, as expected.

The two cases that would expose a one-pass lag most sharply:

```
toggle-churn        cnt kaz2  base  bonus  @max(0,cnt-2)
  INITIAL            0    0     0     0        0
  select choice-fkr5 1    1     1     0        0
  select choice-rkmj 2    2     2     0        0
  select choice-z2xm 3    3     2     1        1
  deselect choice-rkmj 2  1     1     0        0     <- drops back immediately
  select choice-rkmj 3    3     2     1        1

overshoot-retreat
  INITIAL            0    0     0     0        0
  select choice-fkr5 1    1     1     0        0
  select choice-rkmj 2    2     2     0        0
  select choice-z2xm 3    3     2     1        1
  select choice-d3kr 4    4     2     2        2
  deselect choice-d3kr 3  3     2     1        1     <- drops back immediately
```

(`base` = number of {choice-fkr5, choice-rkmj} selected, the two unconditional
`point-kaz2` scores; `bonus` = `kaz2 - base`.)

**Same-pass, not eventually-consistent.** `_set_choice` polls only until the clicked
choice's `selected` flag flips and then reads, so a genuinely lagging total *would* be
visible. As the brief required, `toggle-churn`, `overshoot-retreat` and `full-set` were
re-run with `page.wait_for_timeout(500)` before every `read_state`; the traces are
**identical** to the no-settle run (`fixtures/expr-reflow-settle-results.json` vs
`fixtures/expr-reflow-results.json`). So the values read without a settle were already
final, not a half-updated pass that later converged.

Verdict recorded in `.claude/skills/editing-icc-projects/references/scoring.md`:
Approach A (one expression score reading a materialized count) is viable and preferred.

---

## Finding T5-9 — the export restamps `$.version`, so the diff moves every release

Recorded above (2.9.26): the export writes `version = po`, where `po` was `"2.9.26"`.
On 2.10.4 the same constant is `ho="2.10.4"` in `js/app.C8S6d_lL.js`, and
`demo-project.json` still carries `"version": "2.9.26"`, so the identity round-trip now
shows `$.version: '2.9.26' != '2.10.4'` where it previously showed nothing.

This is the editor behaving correctly, not corruption, so `canon.py` allows it — but only
a restamp to `EDITOR_VERSION`, the one value this build writes. Any other rewrite of the
field still diffs. **`EDITOR_VERSION` must be bumped whenever the checked-out editor build
changes**; leaving it stale fails loudly rather than hiding a real diff.

## Finding T5-10 — 2.10.x adds two fields on import that 2.9.26 did not

The identity round-trip of `demo-project.json` gained 18 raw pre-normalization diffs on
2.10.4, up from the 2.9.26 count. The new ones are:

```
$.hideRowMenu: only in export                              -> False
$.rows[i].objects[j].numMultipleTimesMinus: only in export  -> 0
```

`hideRowMenu` is a new project-level setting (`hideRowMenu:!1` in the editor's compiled-in
app defaults; its UI label is "Hide Row Menu When Requirements Are Not Met").
`numMultipleTimesMinus` is the multi-select lower bound, now defaulted onto every object
at import — see `.claude/skills/editing-icc-projects/references/multi-select.md` for what
it bounds on each of the two multi-select paths.

Both are allowed by `canon.py` at exactly their migration values (`False` and `0`), for
objects and for addons. A value the project actually set, or any other value, still
diffs; `verify_roundtrip.py` check D asserts this.

## Finding T5-11: the 2.11.0 editor migrates requirements of pre-2.11.0 projects

Measured 2026-12-13 on upstream v2.11.4. `verify_roundtrip.py` check A failed with 13
diffs on `demo-project.json` (`"version": "2.9.26"`): the `$.version` restamp (T5-9,
fixed by bumping `EDITOR_VERSION`) and three per requirement on the four `selFromRows`
score requirements in row 1:

```
$.rows[1].objects[0].scores[1].requireds[0].cmpType: only in export
$.rows[1].objects[0].scores[1].requireds[0].operator: '' != '2'
$.rows[1].objects[0].scores[1].requireds[0].reqPoints: 0 != 3
```

Source: the editor's import (function `bn` in `js/app.h9pYPoPz.js`) runs a migration
when the project's version is below 2.11.0 (absent counts as "1.18.9"). For `selFromRows`,
`selFromGroups` and `selFromWhole` it sets `reqPoints = selNum` and
`operator = {"1":"2","2":"3","3":"4","4":"6"}[selFromOperators]` (or "1" when
`selFromOperators` is absent). For those types and `points` / `pointCompare` it fills a
missing `cmpType` (1 for `pointCompare`, else 0), and it sets `cmpType` on each `more`
entry (1 for type "id", 0 for type "points"). It recurses into `orRequireds` and nested
`requireds`. So 2.11 moved the selection count and comparison from `selNum` /
`selFromOperators` to `reqPoints` / `operator`.

`canon.py` now undoes exactly these values for projects below 2.11.0, and only where the
export holds the migrated value. `verify_roundtrip.py` check E asserts that other values
still diff and that a 2.11.0 project gets no allowance.

## Baseline findings on v2.11.4

Recorded in `baseline/upstream-v2.11.4.json` (244 cases in 24 case files, 27 project
runs, plus the three checks). Two cases fail. Both are recorded as baseline findings and
neither case file was changed.

**`engine/cases-free100.json` `v5-row-gated-companion-off`: got 1000, want 900.** This
is an expectation that records the desired behavior, not the measured one. The moon-jump
generator report already records variant 5 ("companion in a row gated on the partner")
as not working, because the discount applies while the row is not rendered. The same
case also fails against the v2.10.4 Viewer (ICCPlus commit 1dfcbca, `Viewer/` checked
out to a scratch directory), so it is not a v2.11 change.

**`engine/cases-msprice.json` `J-addon-freed-parent-halved`: got 2850, want 2900.** This
is a behavior change between v2.10.4 and v2.11.4: the case passes against the v2.10.4
Viewer (same scratch check) and fails on v2.11.4 on every run. The fixture is at version
2.9.26. The failing piece is the addon's refund score `s-j-addonr` on `addon-j1`, whose
requirement is `selFromGroups` on `group-jd` with `selNum: 1`, `reqPoints: 0`,
`operator: ""`. The same requirement shape on choice scores (`J-100-freed-*`, `J-50-freed`)
still passes. Cause: the Viewer's load
migration (function `ll` in `Viewer/js/app.DDzuB6SX.js`, the same 2.11.0 migration as
T5-11) is called for row, object and addon `requireds`, but the loop over an addon's
`scores` only handles `isNotRecalculatable` and does not migrate the score requirements.
The addon's refund requirement then keeps `reqPoints: 0` / `operator: ""`, which the
2.11 evaluator does not treat as "at least 1 selected from group-jd". Confirmed
2026-12-13: a scratch copy of `fixture-msprice.json` with that one requirement
hand-migrated (`reqPoints: 1`, `operator: "2"`, `cmpType: 0`) passes both `J-addon-*`
cases on v2.11.4. So this is an upstream v2.11 bug that affects any pre-2.11.0 project
with a `selFrom*` (and probably `points` / `pointCompare`) requirement on an addon score.
The call-site reading is from minified code; the hand-migration result is measured.
