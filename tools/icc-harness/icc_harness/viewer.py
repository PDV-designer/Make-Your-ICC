"""Drive the real Viewer: apply select/deselect sequences, read engine state."""
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError

from . import selectors as S

# NOTES.md Finding 4b: an invalid project.json never removes #projectSize, so
# APP_READY_JS times out instead of resolving. The Viewer's own rejection path shows
# a "Failed to load data." dialog (oi.labelText="Failed to load data.", oi.isOpen=!0),
# so on timeout we check for that dialog to give a distinct, loud error instead of a
# generic Playwright timeout.
_REJECTION_DIALOG_JS = (
    "() => !!document.body && document.body.innerText.includes('Failed to load data.')"
)

_SET_CHOICE_POLL_ATTEMPTS = 50  # ~5s at 100ms/poll (brief's cap)
_SET_CHOICE_POLL_INTERVAL_MS = 100
_CLICK_TIMEOUT_MS = 5000  # match the poll cap; a choice that never renders should
# fail on the same ~5s budget as one that renders but never toggles, not on
# Playwright's 30s default.


def open_viewer(page: Page, base_url: str) -> None:
    """Navigate to the Viewer and wait for it to finish loading base_url's project.

    Raises a distinct, loud error if the Viewer rejects the project (schema
    validation failure -> "Failed to load data." dialog, NOTES.md Finding 4b)
    rather than letting the wait time out looking like an unrelated hang.
    """
    page.goto(base_url + "index.html")
    try:
        page.wait_for_function(S.APP_READY_JS)
    except PlaywrightTimeoutError:
        if page.evaluate(_REJECTION_DIALOG_JS):
            raise RuntimeError(
                "project rejected by Viewer (\"Failed to load data.\" dialog shown)"
            ) from None
        raise


def read_state(page: Page) -> dict:
    return page.evaluate(S.READ_STATE_JS)


def _set_choice(page: Page, choice_id: str, want_selected: bool) -> None:
    state = read_state(page)
    if choice_id not in state["choices"]:
        raise KeyError(f"choice {choice_id!r} not present in Viewer state")
    if state["choices"][choice_id]["selected"] == want_selected:
        return  # already in the desired state; clicking would toggle it wrong
    if S.CLICK_VIA_STORE_JS is not None:
        page.evaluate(S.CLICK_VIA_STORE_JS, choice_id)
    else:
        try:
            page.click(S.choice_css(choice_id), timeout=_CLICK_TIMEOUT_MS)
        except PlaywrightTimeoutError:
            raise TimeoutError(
                f"choice {choice_id!r} not clickable within "
                f"{_CLICK_TIMEOUT_MS // 1000}s (not rendered, or covered)"
            ) from None

    # READ_STATE_JS is cheap (a handful of property reads + DOM lookups), so a
    # short Python poll loop is clearer here than splicing it into a
    # wait_for_function expression string (brief's Step 1 note authorizes this).
    for _ in range(_SET_CHOICE_POLL_ATTEMPTS):
        state = read_state(page)
        if state["choices"][choice_id]["selected"] == want_selected:
            return
        page.wait_for_timeout(_SET_CHOICE_POLL_INTERVAL_MS)
    raise TimeoutError(
        f"choice {choice_id!r} did not reach selected={want_selected} "
        f"after {_SET_CHOICE_POLL_ATTEMPTS * _SET_CHOICE_POLL_INTERVAL_MS}ms"
    )


def run_case(page: Page, actions: list[dict]) -> dict:
    """Apply an ordered action sequence; return the final engine state.

    Each action: {"select": id} or {"deselect": id}. The whole sequence is
    validated (shape of every action dict, and existence of every referenced
    choice id) before any click happens, so a bad entry at position n cannot
    leave actions 1..n-1 applied while later ones are rejected. All bad
    entries are reported together. Once execution starts, a mid-sequence
    failure (e.g. a choice that refuses to reach its target state) can still
    leave partial state applied - that part is inherent to driving a live
    page and is not a validation gap.
    """
    parsed: list[tuple[str, str]] = []
    bad_actions = []
    for action in actions:
        if len(action) != 1:
            bad_actions.append(action)
            continue
        (verb, choice_id), = action.items()
        if verb not in ("select", "deselect"):
            bad_actions.append(action)
            continue
        parsed.append((verb, choice_id))
    if bad_actions:
        raise ValueError(f"malformed action(s), must be {{'select'|'deselect': id}}: {bad_actions!r}")

    state = read_state(page)
    unknown_ids = sorted({cid for _, cid in parsed if cid not in state["choices"]})
    if unknown_ids:
        raise KeyError(f"choice id(s) not present in Viewer state: {unknown_ids!r}")

    for verb, choice_id in parsed:
        _set_choice(page, choice_id, verb == "select")
    return read_state(page)
