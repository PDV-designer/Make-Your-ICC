"""Locations the harness resolves from its own install path, never from cwd.

A "bundle directory" is a built ICC Plus tree with the same layout as an ICCPlus
checkout: the creator (editor) at its root (`index.html`, `js/`, ...), the web viewer
under `Viewer/` and the local viewer under `LocalViewer/`. `fetch_bundles.sh` unpacks a
release into `bundles/<tag>/` in that layout.

Resolution order for the bundle directory: the `--bundle` CLI argument, then the
`ICC_BUNDLE` environment variable, then `DEFAULT_BUNDLE`.
"""
import os
from pathlib import Path

HARNESS_DIR = Path(__file__).resolve().parent.parent  # tools/icc-harness
FIXTURES = HARNESS_DIR / "fixtures"
ENGINE_FIXTURES = FIXTURES / "engine"
DEMO_PROJECT = FIXTURES / "demo-project.json"
DEFAULT_BUNDLE = HARNESS_DIR / "bundles" / "upstream-v2.11.4"


def bundle_dir(arg: "str | Path | None" = None) -> Path:
    """The bundle root from an explicit argument, $ICC_BUNDLE, or the default."""
    raw = arg or os.environ.get("ICC_BUNDLE") or DEFAULT_BUNDLE
    root = Path(raw).resolve()
    if not (root / "Viewer" / "index.html").is_file():
        raise FileNotFoundError(
            f"{root} is not a bundle directory (no Viewer/index.html). "
            "Run ./fetch_bundles.sh or pass --bundle."
        )
    return root


def viewer_dir(bundle: "str | Path | None" = None) -> Path:
    return bundle_dir(bundle) / "Viewer"


def editor_dir(bundle: "str | Path | None" = None) -> Path:
    root = bundle_dir(bundle)
    if not (root / "index.html").is_file():
        raise FileNotFoundError(f"{root} has no editor (no index.html at its root)")
    return root
