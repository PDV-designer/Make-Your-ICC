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
from icc_harness.paths import DEMO_PROJECT as DEMO
from icc_harness.paths import editor_dir
from icc_harness.roundtrip import roundtrip

# The editor is the root of the bundle from $ICC_BUNDLE, else bundles/upstream-v2.11.4.
REPO = editor_dir()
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


def check_211_requirement_migration_is_surgical() -> None:
    """The 2.11.0 requirement migration (Finding T5-11) is allowed only at its values."""
    def req(**kw):
        base = {"required": True, "requireds": [], "orRequired": [], "orRequireds": [],
                "id": "", "type": "selFromRows", "reqId": "", "reqPoints": 0,
                "operator": "", "selNum": 3, "selFromOperators": "1", "more": []}
        base.update(kw)
        return base

    def project(r, version="2.9.26"):
        return {"version": version,
                "rows": [{"objects": [{"id": "c1", "scores": [{"requireds": [r]}]}]}]}

    orig = project(req())
    migrated = project(req(reqPoints=3, operator="2", cmpType=0))
    assert diff_paths(orig, normalize_export(orig, migrated)) == [], \
        diff_paths(orig, normalize_export(orig, migrated))
    # a pointCompare requirement gets cmpType 1, and `more` entries get theirs
    orig_pc = project(req(type="pointCompare", more=[{"type": "id"}, {"type": "points"}]))
    mig_pc = project(req(type="pointCompare", cmpType=1,
                         more=[{"type": "id", "cmpType": 1}, {"type": "points", "cmpType": 0}]))
    assert diff_paths(orig_pc, normalize_export(orig_pc, mig_pc)) == [], \
        diff_paths(orig_pc, normalize_export(orig_pc, mig_pc))
    # a value other than the migration's still diffs
    wrong = project(req(reqPoints=4, operator="3", cmpType=1))
    path = "$.rows[0].objects[0].scores[0].requireds[0]"
    assert diff_paths(orig, normalize_export(orig, wrong)) == [
        f"{path}.cmpType: only in export",
        f"{path}.operator: '' != '3'",
        f"{path}.reqPoints: 0 != 4",
    ], diff_paths(orig, normalize_export(orig, wrong))
    # a project already at 2.11.0 or later is not migrated, so nothing is allowed
    orig_new = project(req(), version="2.11.0")
    mig_new = project(req(reqPoints=3, operator="2", cmpType=0), version="2.11.0")
    assert len(diff_paths(orig_new, normalize_export(orig_new, mig_new))) == 3
    print("E. 2.11.0 requirement migration allowance is surgical: reqPoints, operator, "
          "cmpType")


def main() -> int:
    original = check_identity()
    check_not_vacuous(original)
    check_normalization_is_surgical()
    check_new_allowances_are_surgical()
    check_211_requirement_migration_is_surgical()
    print("ALL ROUND-TRIP CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
