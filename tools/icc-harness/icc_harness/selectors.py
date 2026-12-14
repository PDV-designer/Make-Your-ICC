"""App-specific selectors/JS for the built Viewer. Every value cites NOTES.md.

Findings referenced below live in `tools/icc-harness/NOTES.md`, which also carries the
probe output that supports each one. Nothing in this module is guessed.
"""

# NOTES.md Finding 4 ("Ready signal"): the bootstrap in Viewer/js/app.B09Jl0RV.js does
# `o&&o.remove(),r&&r.remove()` on #indicator and #projectSize, but only after
# project.json has been fetched, schema-validated and handed to the renderer. Finding 3
# ("window.debugApp") adds the state handle every read below depends on, so require it
# too rather than letting a read blow up on `undefined`.
# NOTE: when a project fails schema validation the bootstrap keeps #projectSize and
# shows a "Failed to load data." dialog, so waiting on this expression times out loudly
# (Finding 4b). That is intended: an unloadable project must not look "ready".
# NOTE: this signal lands ~2.1s after `goto` because the bootstrap nests two 1000ms
# timeouts before the removal (Finding 4c). It is deterministic, not a sleep.
APP_READY_JS = (
    "() => !document.getElementById('projectSize') && !!window.debugApp"
)

# NOTES.md Finding 3: plain Playwright clicks on the choice root element toggle
# selection and move the totals, so no store-level fallback is needed. (There is also
# no store to dispatch to - Finding 1: this is a Svelte 5 app, not the Vue 2 + Vuex app
# the brief assumed; `window.debugApp` is plain state with no action/mutation API.)
CLICK_VIA_STORE_JS = None


def choice_css(choice_id: str) -> str:
    """CSS selector for a choice's clickable root element.

    NOTES.md Finding 2 ("Choice id in the class list"): the choice component renders
    `"d-column row-".concat(row.id," choice-").concat(choice.id, ...)`, i.e. the literal
    project id is embedded as a class. Project ids already start with "choice-", so
    `choice-fkr5` becomes the class `choice-choice-fkr5`. Finding 5 confirms clicking
    this element toggles `choice-selected`/`choice-unselected` and moves the total.
    """
    if not choice_id or any(c.isspace() for c in choice_id):
        # Loud failure: a class-based selector cannot address an id containing
        # whitespace, and demo-project.json proves ids like that exist (row id
        # "target row" - Finding 2b). Choice ids in practice are generated slugs.
        raise ValueError(f"choice id is not addressable as a CSS class: {choice_id!r}")
    return f".choice-{choice_id}"


# Totals: NOTES.md Finding 3 + Finding 6. `window.debugApp` is the live Svelte 5 state
# object (`H(()=>{window.debugApp=app,...})` in app.B09Jl0RV.js), and Finding 6 shows
# each pointType's `startingSum` is mutated in place to hold the running total - it was
# observed changing 0 -> 1 -> 0 across a select/deselect while `initValue` stayed 0.
# Reading it keyed by `pointType.id` needs no DOM/point-bar alignment at all.
#
# Choices: `selected`/`enabled` come from the DOM classes of Finding 2, because those
# are render-time computed (`Ui(choice.requireds)`) and are not stored on the state
# object. `visible` is DOM presence plus a layout box, which is correct both when the
# app omits a choice entirely (styling.reqFilterVisibleIsOn - Finding 7) and if it were
# merely hidden by CSS. Choice ids are enumerated from the live state so choices the
# app did not render still appear in the result.
READ_STATE_JS = r"""() => {
  const app = window.debugApp;
  if (!app) throw new Error('window.debugApp missing: app not ready');

  const totals = {};
  for (const pt of app.pointTypes || []) {
    if (typeof pt.startingSum !== 'number' || !Number.isFinite(pt.startingSum))
      throw new Error('non-numeric startingSum for point type ' + pt.id);
    totals[pt.id] = pt.startingSum;
  }

  const choices = {};
  for (const row of app.rows || []) {
    for (const obj of row.objects || []) {
      const els = document.querySelectorAll('.choice-' + CSS.escape(obj.id));
      if (els.length > 1)
        throw new Error('choice id ' + obj.id + ' matches ' + els.length + ' elements');
      const el = els[0];
      choices[obj.id] = el ? {
        selected: el.classList.contains('choice-selected'),
        enabled: el.classList.contains('choice-enabled'),
        visible: el.getClientRects().length > 0,
      } : {selected: false, enabled: false, visible: false};
    }
  }

  return {totals, choices};
}"""
