"""Serve an ICC app directory plus a candidate project.json for Playwright runs."""
import contextlib
import http.server
import shutil
import tempfile
import threading
from pathlib import Path


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    """Static handler that does not print a line per request to stderr."""

    def log_message(self, format, *args):  # noqa: A002 (stdlib signature)
        pass


@contextlib.contextmanager
def serve_project(app_dir: Path, project_json: Path):
    """Yield a base URL serving app_dir's contents with project_json as /project.json.

    app_dir is never modified: its entries are symlinked into a temp root.
    Any project.json already in app_dir is shadowed by a real copy of ours
    (copy, not symlink, so we can never write through to the original).
    """
    app_dir = Path(app_dir).resolve()
    project_json = Path(project_json).resolve()
    with tempfile.TemporaryDirectory(prefix="icc-serve-") as td:
        root = Path(td)
        for entry in app_dir.iterdir():
            if entry.name == "project.json":
                continue
            (root / entry.name).symlink_to(
                entry.resolve(), target_is_directory=entry.is_dir()
            )
        shutil.copyfile(project_json, root / "project.json")

        def handler(*args, **kwargs):
            return _QuietHandler(*args, directory=str(root), **kwargs)

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_address[1]}/"
        finally:
            server.shutdown()
            server.server_close()
