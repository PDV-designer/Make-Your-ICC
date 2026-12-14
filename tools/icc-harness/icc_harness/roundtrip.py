"""CLI: import a project into the real ICC Plus editor, export it, canonical-diff the two.

Every selector/click-path constant below cites a finding in NOTES.md ("Task 5"), which
records the probe output or bundle source that established it.
"""
import argparse
import json
import sys
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

from .artifacts import new_run_dir, write_failure_artifacts
from .canon import canonicalize, diff_paths, normalize_export
from .paths import editor_dir
from .serve import serve_project

# Finding T5-1: the editor's entry screen is a menu; the creator must be opened first.
OPEN_CREATOR_SELECTOR = "button:has-text('Open Cyoa Creator')"

# Finding T5-2: the left sidebar is icon-only, so the label span is display:none while its
# `span.mdc-deprecated-list-item` ancestor is the visible, clickable row.
SAVELOAD_SELECTOR = "span.mdc-deprecated-list-item:has-text('Save/Load Project')"

# Finding T5-3: the import <input type=file> only exists once the Save/Load dialog is open,
# and is hidden (driven by the "Load from Disk" button). accept=".json, .zip".
IMPORT_INPUT_SELECTOR = "input[type=file][accept='.json, .zip']"

# Finding T5-4: the editor's own load status, shown in the SMUI snackbar.
IMPORT_OK_TEXT = "Data loaded successfully."
IMPORT_FAIL_TEXT = "Failed to load data."

# Finding T5-5: "Save to Disk" is bound to the bundle's project-export function, which
# builds a Blob and clicks a synthetic <a download="project_<ts>.json">.
EXPORT_SELECTOR = "button:has-text('Save to Disk')"

_SNACKBAR_EXPR = (
    "Array.from(document.querySelectorAll('.mdc-snackbar__label'))"
    ".map(e => e.textContent || '').join(' | ')"
)
SNACKBAR_TEXT_JS = f"() => {_SNACKBAR_EXPR}"


def _wait_for_import(page) -> None:
    """Block until the editor reports the project loaded; raise loudly if it rejects it."""
    try:
        page.wait_for_function(
            f"() => {{ const t = {_SNACKBAR_EXPR};"
            f" return t.includes({IMPORT_OK_TEXT!r}) || t.includes({IMPORT_FAIL_TEXT!r}); }}"
        )
    except PlaywrightTimeoutError as exc:
        raise RuntimeError(
            "editor never reported a load result; snackbar text: "
            + repr(page.evaluate(SNACKBAR_TEXT_JS))
        ) from exc
    if IMPORT_FAIL_TEXT in page.evaluate(SNACKBAR_TEXT_JS):
        raise RuntimeError(f"editor rejected the project ({IMPORT_FAIL_TEXT})")


def roundtrip(project: Path, repo: Path, headless: bool = True) -> dict:
    """Import `project` into the editor served from `repo`, return the exported object.

    On any exception during the browser phase, writes a screenshot + console log under
    runs/<timestamp>/ (same conventions as run.py's error path) before re-raising, so a
    roundtrip failure leaves evidence behind instead of just a traceback.
    """
    run_dir = new_run_dir()
    with serve_project(repo, project) as base:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless)
            page = browser.new_page(viewport={"width": 1600, "height": 1000})
            console_lines: list[str] = []
            page.on("console", lambda m: console_lines.append(f"[{m.type}] {m.text}"))
            page.on("pageerror", lambda exc: console_lines.append(f"[pageerror] {exc}"))
            try:
                page.goto(base + "index.html")
                page.click(OPEN_CREATOR_SELECTOR)
                page.click(SAVELOAD_SELECTOR)
                page.set_input_files(IMPORT_INPUT_SELECTOR, str(project))
                _wait_for_import(page)
                with page.expect_download() as dl:
                    page.click(EXPORT_SELECTOR)
                download = dl.value
                return json.loads(Path(download.path()).read_text(encoding="utf-8"))
            except Exception:
                write_failure_artifacts(page, run_dir, project.stem, console_lines)
                raise
            finally:
                browser.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("project", type=Path)
    ap.add_argument("--raw", action="store_true",
                    help="skip documented editor-normalization allowances in canon.py")
    ap.add_argument("--bundle", type=Path, default=None,
                    help="bundle directory whose root holds the editor (see paths.py)")
    args = ap.parse_args()
    # Paths resolve from the harness's own location (paths.py), never from cwd.
    repo = editor_dir(args.bundle)

    original = json.loads(args.project.read_text(encoding="utf-8"))
    exported = roundtrip(args.project, repo)
    compared = exported if args.raw else normalize_export(original, exported)

    if canonicalize(compared) == canonicalize(original):
        print("ROUND-TRIP CLEAN")
        return 0
    diffs = diff_paths(original, compared)
    print(f"ROUND-TRIP DIRTY: {len(diffs)} differences")
    print("\n".join(diffs[:200]))
    return 1


if __name__ == "__main__":
    sys.exit(main())
