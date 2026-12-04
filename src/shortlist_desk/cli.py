"""shortlist-desk: run the local app.

  shortlist-desk                 start on http://127.0.0.1:8770 and open the browser
  shortlist-desk --demo          also seed a fictional demo project (no keys needed)
  shortlist-desk --dry-run       never write to Ashby (decisions stay local)
"""
from __future__ import annotations

import argparse
import os
import pathlib
import threading
import webbrowser

from . import __version__, demo
from .core import Workspace
from .server import serve


def main():
    ap = argparse.ArgumentParser(prog="shortlist-desk", description="Rank and review Ashby applicants against your own criteria.")
    ap.add_argument("--port", type=int, default=int(os.environ.get("SHORTLIST_DESK_PORT", 8770)))
    ap.add_argument("--workspace", default=os.environ.get("SHORTLIST_DESK_HOME", str(pathlib.Path.home() / ".shortlist-desk")),
                    help="folder for settings, keys, resumes and decisions (default ~/.shortlist-desk)")
    ap.add_argument("--demo", action="store_true", help="seed a fictional demo project")
    ap.add_argument("--dry-run", action="store_true", help="never write to Ashby")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--version", action="version", version=__version__)
    a = ap.parse_args()

    ws = Workspace(pathlib.Path(a.workspace).expanduser())
    path = ""
    if a.demo:
        path = f"#/p/{demo.seed(ws)}/review"
    httpd = serve(ws, a.port, a.dry_run)
    port = httpd.server_address[1]
    if port != a.port:
        print(f"Port {a.port} is busy, using {port} instead.")
    url = f"http://127.0.0.1:{port}/{path}"
    print(f"Shortlist Desk {__version__}{'  (dry run: Ashby is never written)' if a.dry_run else ''}\n"
          f"  workspace: {ws.root}\n  open:      {url}\n  stop:      Ctrl+C")
    if not a.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")


if __name__ == "__main__":
    main()
