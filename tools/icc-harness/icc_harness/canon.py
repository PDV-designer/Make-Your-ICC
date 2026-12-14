"""Canonical JSON comparison: key-order/whitespace-insensitive, path-level diffs.

Plus `normalize_export`: the small, *documented* set of differences the ICC Plus editor
introduces into every project it loads. Each allowance names the NOTES.md finding that
established it, is scoped to an exact path, and only fires when the export matches the
value the editor's migration would have written — anything else stays a real diff.
"""
import copy
import json
from typing import Any

# Finding T5-6: the editor's import migration fills a missing choice-level `addonJustify`
# from the project's own `defaultAddonJustify`, falling back to this compiled-in default
# (`defaultAddonJustify:"start"` in js/app.C8S6d_lL.js).
EDITOR_DEFAULT_ADDON_JUSTIFY = "start"

# Finding T5-9: the export restamps `$.version` with the editor's compiled-in build
# version (`ho="2.10.4"` in js/app.C8S6d_lL.js; it was `po="2.9.26"` in the 2.9.26
# bundle). Bump this when the checked-out editor build changes — the allowance only
# fires for this exact value, so a stale constant fails loudly rather than hiding a diff.
EDITOR_VERSION = "2.10.4"

# Finding T5-10: fields the 2.10.x editor's import migration adds that the 2.9.26 editor
# did not. Each maps a path to the single value the migration writes; an export carrying
# any other value is left alone so it still shows up as a diff.
EDITOR_ADDED_PROJECT_DEFAULTS = {"hideRowMenu": False}
EDITOR_ADDED_OBJECT_DEFAULTS = {"numMultipleTimesMinus": 0}


def _drop_added_defaults(original: dict, out: dict, defaults: dict) -> None:
    """Delete keys from `out` that are absent in `original` and hold the migration value."""
    for key, fill in defaults.items():
        if key in original:
            continue
        if key in out and out[key] == fill and type(out[key]) is type(fill):
            del out[key]


def normalize_export(original: Any, exported: Any) -> Any:
    """Return a copy of `exported` with known editor-added defaults dropped.

    Only fields absent from `original` are touched, and only when the exported value is
    exactly what the editor's migration would have supplied; a value the user actually
    set, or an unexpected one, is left in place so it shows up in the diff.
    """
    if not (isinstance(original, dict) and isinstance(exported, dict)):
        return exported
    out = copy.deepcopy(exported)

    # Finding T5-9 — path: $.version. Only a restamp to this build's own version is
    # allowed; any other change to the field stays a diff.
    if "version" in original and out.get("version") == EDITOR_VERSION:
        out["version"] = original["version"]

    # Finding T5-10 — path: $.<project-level key>
    _drop_added_defaults(original, out, EDITOR_ADDED_PROJECT_DEFAULTS)

    # Finding T5-6 — path: $.rows[i].objects[j].addonJustify
    fill = original.get("defaultAddonJustify", EDITOR_DEFAULT_ADDON_JUSTIFY)
    orig_rows = original.get("rows")
    out_rows = out.get("rows")
    if isinstance(orig_rows, list) and isinstance(out_rows, list):
        for orig_row, out_row in zip(orig_rows, out_rows):
            if not (isinstance(orig_row, dict) and isinstance(out_row, dict)):
                continue
            orig_objs = orig_row.get("objects")
            out_objs = out_row.get("objects")
            if not (isinstance(orig_objs, list) and isinstance(out_objs, list)):
                continue
            for orig_obj, out_obj in zip(orig_objs, out_objs):
                if not (isinstance(orig_obj, dict) and isinstance(out_obj, dict)):
                    continue

                # Finding T5-10 — path: $.rows[i].objects[j][.addons[k]]
                _drop_added_defaults(orig_obj, out_obj, EDITOR_ADDED_OBJECT_DEFAULTS)
                orig_addons = orig_obj.get("addons")
                out_addons = out_obj.get("addons")
                if isinstance(orig_addons, list) and isinstance(out_addons, list):
                    for orig_addon, out_addon in zip(orig_addons, out_addons):
                        if isinstance(orig_addon, dict) and isinstance(out_addon, dict):
                            _drop_added_defaults(
                                orig_addon, out_addon, EDITOR_ADDED_OBJECT_DEFAULTS)

                # Finding T5-6 — path: $.rows[i].objects[j].addonJustify
                if "addonJustify" in orig_obj:
                    continue
                if out_obj.get("addonJustify") == fill:
                    del out_obj["addonJustify"]
    return out


def canonicalize(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def diff_paths(a: Any, b: Any, path: str = "$") -> list[str]:
    if type(a) is not type(b):
        return [f"{path}: type {type(a).__name__} != {type(b).__name__}"]
    if isinstance(a, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append(f"{path}.{k}: only in export")
            elif k not in b:
                out.append(f"{path}.{k}: only in input")
            else:
                out.extend(diff_paths(a[k], b[k], f"{path}.{k}"))
        return out
    if isinstance(a, list):
        out = []
        if len(a) != len(b):
            out.append(f"{path}: length {len(a)} != {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            out.extend(diff_paths(x, y, f"{path}[{i}]"))
        return out
    return [] if a == b else [f"{path}: {a!r} != {b!r}"]
