"""Verification for icc-roundtrip: proves the round-trip is clean AND not vacuously clean.

Run: cd tools/icc-harness && uv run python verify_roundtrip.py
Exit 0 on success; any failure raises.
"""
import json
import sys
import tempfile
from pathlib import Path

from icc_harness.canon import (EDITOR_VERSION, canonicalize, diff_paths,
                               normalize_export)
from icc_harness.roundtrip import roundtrip

REPO = Path(__file__).resolve().parents[2]
DEMO = REPO / "demo-project.json"
TITLE_PATH = "$.rows[0].objects[0].title"


def check_identity() -> dict:
    original = json.loads(DEMO.read_text())
    exported = roundtrip(DEMO, REPO)
    compared = normalize_export(original, exported)
    diffs = diff_paths(original, compared)
    assert canonicalize(compared) == canonicalize(original), diffs[:20]
    print(f"A. identity round-trip of demo-project.json: CLEAN (raw diffs before "
          f"normalization: {len(diff_paths(original, exported))})")
    return original


def check_not_vacuous(original: dict) -> None:
    """Export a corrupted copy, diff against the *pristine* original: must show the change.

    Feeding a corrupted file in and diffing it against itself would pass trivially — the
    editor faithfully preserves the corruption. Diffing against the pristine original is
    what proves the pipeline actually observes choice-level content.
    """
    corrupt = json.loads(json.dumps(original))
    corrupt["rows"][0]["objects"][0]["title"] = "<p>CORRUPTED TITLE</p>"
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "corrupt.json"
        path.write_text(json.dumps(corrupt))
        exported = roundtrip(path, REPO)
    compared = normalize_export(original, exported)
    diffs = diff_paths(original, compared)
    assert canonicalize(compared) != canonicalize(original), "corruption survived undetected"
    assert any(d.startswith(TITLE_PATH) for d in diffs), diffs[:20]
    assert len(diffs) == 1, f"expected exactly the title diff, got: {diffs}"
    print(f"B. corrupted title vs pristine original: DIRTY as required -> {diffs[0]}")


def check_normalization_is_surgical() -> None:
    """normalize_export must not hide an addonJustify the project actually specified."""
    orig = {"defaultAddonJustify": "start",
            "rows": [{"objects": [{"id": "c1", "addonJustify": "center"}]}]}
    exported = {"defaultAddonJustify": "start",
                "rows": [{"objects": [{"id": "c1", "addonJustify": "start"}]}]}
    diffs = diff_paths(orig, normalize_export(orig, exported))
    assert diffs == ["$.rows[0].objects[0].addonJustify: 'center' != 'start'"], diffs
    # ...and it must not hide an unexpected fill value either.
    orig2 = {"defaultAddonJustify": "start", "rows": [{"objects": [{"id": "c1"}]}]}
    exported2 = {"defaultAddonJustify": "start",
                 "rows": [{"objects": [{"id": "c1", "addonJustify": "end"}]}]}
    assert diff_paths(orig2, normalize_export(orig2, exported2)) == [
        "$.rows[0].objects[0].addonJustify: only in export"], "unexpected fill was swallowed"
    print("C. normalize_export is surgical: user-set and unexpected addonJustify still diff")


def check_new_allowances_are_surgical() -> None:
    """The 2.10.x allowances must fire only for the exact migration values."""
    # $.version: a restamp to the editor's own build is allowed...
    orig = {"version": "2.9.1"}
    assert diff_paths(orig, normalize_export(orig, {"version": EDITOR_VERSION})) == []
    # ...but any other rewrite of the field is still a diff.
    assert diff_paths(orig, normalize_export(orig, {"version": "9.9.9"})) == [
        "$.version: '2.9.1' != '9.9.9'"], "an unexpected version rewrite was swallowed"

    # $.hideRowMenu / numMultipleTimesMinus: dropped only at the migration value...
    orig2 = {"rows": [{"objects": [{"id": "c1", "addons": [{"id": "a1"}]}]}]}
    clean = {"hideRowMenu": False,
             "rows": [{"objects": [{"id": "c1", "numMultipleTimesMinus": 0,
                                    "addons": [{"id": "a1", "numMultipleTimesMinus": 0}]}]}]}
    assert diff_paths(orig2, normalize_export(orig2, clean)) == [], \
        diff_paths(orig2, normalize_export(orig2, clean))
    # ...and a non-default value the user actually set survives as a diff.
    dirty = {"hideRowMenu": True,
             "rows": [{"objects": [{"id": "c1", "numMultipleTimesMinus": 3,
                                    "addons": [{"id": "a1"}]}]}]}
    assert diff_paths(orig2, normalize_export(orig2, dirty)) == [
        "$.hideRowMenu: only in export",
        "$.rows[0].objects[0].numMultipleTimesMinus: only in export",
    ], diff_paths(orig2, normalize_export(orig2, dirty))
    # ...and a field the original already carried is never touched.
    orig3 = {"hideRowMenu": True}
    assert diff_paths(orig3, normalize_export(orig3, {"hideRowMenu": False})) == [
        "$.hideRowMenu: True != False"], "a user-set hideRowMenu was swallowed"
    print("D. 2.10.x allowances are surgical: version restamp, hideRowMenu, "
          "numMultipleTimesMinus")


def main() -> int:
    original = check_identity()
    check_not_vacuous(original)
    check_normalization_is_surgical()
    check_new_allowances_are_surgical()
    print("ALL ROUND-TRIP CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
