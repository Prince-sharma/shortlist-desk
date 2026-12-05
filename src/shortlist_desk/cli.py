"""shortlist-desk: run the local app.

  shortlist-desk                 start on http://127.0.0.1:8770 and open the browser
  shortlist-desk --demo          also seed a fictional demo project (no keys needed)
  shortlist-desk --dry-run       never write to Ashby (decisions stay local)

  shortlist-desk import DIR      load a project that Claude screened through the Ashby MCP (see plugin/)
  shortlist-desk sync SLUG [--limit N] [--rescore]   fetch + score in the foreground (resumable)
  shortlist-desk ingest SLUG DIR load screener output (<candidate id>.json files) written by Claude subagents
  shortlist-desk pending SLUG    list Ashby updates queued for Claude to apply
  shortlist-desk applied SLUG ID...  mark queued updates as applied
  shortlist-desk status | projects | workspace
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


def tool(argv):
    """Sub-commands used by the Claude plugin (and handy for scripting)."""
    import json
    ws = Workspace(pathlib.Path(os.environ.get("SHORTLIST_DESK_HOME", str(pathlib.Path.home() / ".shortlist-desk"))).expanduser())
    cmd, args = argv[0], argv[1:]
    if cmd == "import":
        slug, stats = ws.import_dir(pathlib.Path(args[0]).expanduser())
        print(json.dumps({"project": slug, **stats}, indent=1))
    elif cmd == "sync":
        # blocking sync + scoring with a progress line every few seconds (one tool call for Claude instead of polling)
        import threading, time
        proj = ws.project(args[0])
        limit = int(args[args.index("--limit") + 1]) if "--limit" in args else None
        st = {"phase": "starting", "done": 0, "total": 0, "errors": [], "message": ""}
        t = threading.Thread(target=proj._sync, args=(st, limit, "--rescore" in args), daemon=True)
        t.start()
        last = None
        while t.is_alive():
            line = f"{st['phase']}: {st['done']}/{st['total']}"
            if line != last:
                print(line, flush=True)
                last = line
            time.sleep(5)
        print(json.dumps({"phase": st["phase"], "message": st["message"], "errors": st["errors"][:20],
                          "candidates": len(proj.board()), "unscored": sum(1 for c in proj.board() if not c["scored"])}, indent=1))
    elif cmd == "ingest":
        print(json.dumps(ws.project(args[0]).ingest(pathlib.Path(args[1]).expanduser()), indent=1))
    elif cmd == "pending":
        print(json.dumps(ws.project(args[0]).pending(), indent=1))
    elif cmd == "applied":
        print(json.dumps({"marked_applied": ws.project(args[0]).mark_applied(args[1:])}))
    elif cmd == "projects":
        print(json.dumps(ws.projects(), indent=1))
    elif cmd == "workspace":
        print(ws.root)
    elif cmd == "status":
        print(json.dumps({"workspace": str(ws.root), "ashby": ws.connection() or "not connected",
                          "llm": ws.settings()["llm"]["preset"], "llm_ready": ws.llm_ready(), "projects": len(ws.projects())}, indent=1))


def main():
    import sys
    if len(sys.argv) > 1 and sys.argv[1] in ("import", "sync", "ingest", "pending", "applied", "projects", "workspace", "status"):
        return tool(sys.argv[1:])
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
