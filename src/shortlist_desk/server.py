"""Local HTTP server: JSON API + the single-page app. Binds to 127.0.0.1 only."""
from __future__ import annotations

import json
import pathlib
import re
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources as ir
from urllib.parse import parse_qs, urlparse

from . import demo, resumes
from .ashby import Ashby, AshbyError
from .core import Workspace
from .llm import LLM, PRESETS, LLMError

SAFE_ID = re.compile(r"^[A-Za-z0-9-]{3,64}$")


def make_handler(ws: Workspace, dry: bool):
    static = ir.files("shortlist_desk") / "static"

    class H(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, code, body, ctype="application/json", cache=False):
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "private, max-age=3600" if cache else "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def body(self):
            n = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(n) or b"{}")

        def same_origin(self) -> bool:
            # block cross-site requests from other pages open in the browser (CSRF / DNS-rebinding)
            host = self.headers.get("Host", "")
            origin = self.headers.get("Origin")
            return host.split(":")[0] in ("127.0.0.1", "localhost") and (origin is None or urlparse(origin).netloc == host)

        def do_GET(self):
            try:
                self.route("GET")
            except Exception as e:
                self.fail(e)

        def do_POST(self):
            try:
                if not self.same_origin():
                    return self.send(403, {"error": "cross-origin request refused"})
                self.route("POST")
            except Exception as e:
                self.fail(e)

        def fail(self, e):
            if isinstance(e, KeyError):
                return self.send(404, {"error": f"not found: {e}"})
            from .ashby_mcp import MCPError
            if isinstance(e, MCPError):
                return self.send(502, {"error": str(e)})
            if not isinstance(e, (AshbyError, LLMError)):
                traceback.print_exc()
            self.send(500 if not isinstance(e, (AshbyError, LLMError)) else 502, {"error": str(e)})

        def route(self, method):
            u = urlparse(self.path)
            path, qs = u.path, parse_qs(u.query)
            if not self.same_origin() and path.startswith("/api"):
                return self.send(403, {"error": "refused"})
            if method == "GET" and path in ("/", "/index.html"):
                return self.send(200, (static / "index.html").read_bytes(), "text/html; charset=utf-8")

            # ---- Sign in with Ashby (OAuth to Ashby's MCP server, loopback redirect to this app)
            if method == "GET" and path == "/oauth/start":
                port = self.server.server_address[1]
                try:
                    url = ws.mcp.login_url(f"http://127.0.0.1:{port}/oauth/callback")
                except Exception as e:
                    return self.send(502, f"<p>Could not start Ashby sign-in: {e}</p>".encode(), "text/html; charset=utf-8")
                self.send_response(302)
                self.send_header("Location", url)
                self.end_headers()
                return
            if method == "GET" and path == "/oauth/callback":
                q = {k: v[0] for k, v in qs.items()}
                if q.get("error"):
                    msg = f"Ashby sign-in was not completed: {q.get('error_description') or q['error']}"
                else:
                    try:
                        ws.mcp.finish_login(q.get("code", ""), q.get("state", ""))
                        msg = ""
                    except Exception as e:
                        msg = str(e)
                html = (f"<!doctype html><meta charset=utf-8><title>Shortlist Desk</title><body style='font:16px -apple-system,sans-serif;padding:60px;text-align:center;background:#f4f3ef'>"
                        + (f"<h2>Couldn't sign in</h2><p>{msg}</p><p><a href='/#/settings'>Back to Settings</a></p>" if msg else
                           "<h2>Signed in to Ashby ✓</h2><p>Taking you back…</p><script>setTimeout(()=>location.href='/#/settings',900)</script>"))
                return self.send(200, html.encode(), "text/html; charset=utf-8")

            # ---- global
            if path == "/api/state":
                s, sec = ws.settings(), ws.secrets()
                return self.send(200, {"dry": dry, "workspace": str(ws.root), "projects": ws.projects(), "presets": PRESETS,
                                       "llm": s["llm"], "concurrency": s["concurrency"], "connection": ws.connection(),
                                       "has": {"ashby": bool(ws.connection()), "ashby_key": bool(sec.get("ashby")),
                                               "ashby_signin": ws.mcp.signed_in(), "llm": ws.llm_ready()}})
            if path == "/api/ashby/signout" and method == "POST":
                ws.mcp.logout()
                return self.send(200, {"ok": True})
            if path == "/api/ashby/remove-key" and method == "POST":
                ws.save_secret("ashby", None)
                return self.send(200, {"ok": True})
            if path == "/api/settings" and method == "POST":
                b = self.body()
                res = {}
                if b.get("ashby_key"):
                    ws.save_secret("ashby", b["ashby_key"].strip())
                if b.get("llm_key"):
                    ws.save_secret("llm", b["llm_key"].strip())
                if b.get("llm"):
                    s = ws.settings()
                    s["llm"] = {k: b["llm"].get(k) for k in ("preset", "base_url", "model", "key_header", "extra_body")}
                    if b.get("concurrency"):
                        s["concurrency"] = max(1, min(16, int(b["concurrency"])))
                    ws.save_settings(s)
                if b.get("test"):
                    sec = ws.secrets()
                    res["ashby"] = Ashby(sec["ashby"]).check() if sec.get("ashby") else None
                    try:
                        reply = ws.llm().chat("Reply with the single word OK.", "ping", max_tokens=400) if ws.llm_ready() else None
                        res["llm"] = {"ok": reply is not None, "detail": (reply or "no key")[:80]}
                    except LLMError as e:
                        res["llm"] = {"ok": False, "detail": str(e)[:300]}
                return self.send(200, res)
            if path == "/api/jobs":
                want = qs.get("status", ["Open"])[0]
                if ws.connection() == "mcp":
                    return self.send(200, ws.mcp.jobs(include_closed=want == "all"))
                jobs = ws.ashby().paged("job.list", {})
                return self.send(200, [{"id": j["id"], "title": j["title"], "status": j["status"]}
                                       for j in jobs if want == "all" or j["status"] == want])
            if path == "/api/projects" and method == "POST":
                b = self.body()
                p = ws.create_project(b["name"].strip() or "Untitled", b["jobs"])
                try:
                    p.fetch_job_description()
                except Exception:
                    pass
                return self.send(200, p.cfg)
            if path == "/api/demo" and method == "POST":
                return self.send(200, {"slug": demo.seed(ws)})

            # ---- files (resume pages / text)
            m = re.match(r"^/files/([A-Za-z0-9-]+)/(page-(\d+)\.jpg|text|raw)$", path)
            if m and SAFE_ID.match(m.group(1)):
                cid = m.group(1)
                files = ws.root / "files"
                if m.group(2) == "text":
                    t = files / f"{cid}.txt"
                    return self.send(200, t.read_bytes() if t.exists() else b"", "text/plain; charset=utf-8")
                src = next((p for p in files.glob(f"{cid}.*") if p.suffix.lower() in (".pdf", ".png", ".jpg", ".jpeg", ".docx")), None)
                if not src:
                    return self.send(404, {"error": "no resume file"})
                if m.group(2) == "raw":
                    ct = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}.get(src.suffix.lower(), "application/octet-stream")
                    return self.send(200, src.read_bytes(), ct, cache=True)
                img = resumes.render_page(src, int(m.group(3)), ws.root / "files" / "pages")
                return self.send(200, img, "image/jpeg", cache=True) if img else self.send(404, {"error": "no page"})

            # ---- project
            m = re.match(r"^/api/p/([a-z0-9-]+)/([a-z-.]+)$", path)
            if not m:
                return self.send(404, {"error": "not found"})
            p, action = ws.project(m.group(1)), m.group(2)
            is_demo = demo.is_demo(p)
            if action == "config":
                if method == "POST":
                    return self.send(200, p.update(**self.body()))
                return self.send(200, p.cfg)
            if action == "fetch-jd" and method == "POST":
                return self.send(200, {"job_description": p.fetch_job_description()})
            if action == "rubric" and method == "POST":
                return self.send(200, {"rubric": p.generate_rubric(self.body().get("criteria", ""))})
            if action == "sync" and method == "POST":
                if is_demo:
                    return self.send(400, {"error": "The demo project has no Ashby data to sync."})
                if p.cfg.get("writeback") == "claude" and not ws.connection():
                    return self.send(400, {"error": "Sign in with Ashby in Settings to refresh this project from the desk, or ask Claude to re-run /shortlist-desk:screen."})
                b = self.body()
                return self.send(200, p.start_sync(limit=b.get("limit"), re_extract=bool(b.get("re_extract"))))
            if action == "apply-queued" and method == "POST":
                r = p.apply_queued()
                return self.send(200, {**r, "pending": len(p.pending())})
            if action == "progress":
                return self.send(200, p.progress())
            if action == "board":
                cfg = p.cfg
                return self.send(200, {"candidates": p.board(), "decisions": p.decisions(), "rubric": cfg["rubric"],
                                       "jobs": cfg["jobs"], "name": cfg["name"], "advance_stage": cfg.get("advance_stage"),
                                       "criteria": cfg.get("criteria", ""), "demo": is_demo, "dry": dry or is_demo,
                                       "writeback": cfg.get("writeback", "api"), "pending": len(p.pending()), "connection": ws.connection()})
            if action == "filter" and method == "POST":
                return self.send(200, {"results": p.filter(self.body().get("spec") or {})})
            if action == "interpret" and method == "POST":
                q = (self.body().get("q") or "").strip()
                if not q:
                    return self.send(400, {"error": "empty query"})
                spec = p.interpret(q)
                return self.send(200, {"spec": spec, "results": p.filter(spec)})
            if action == "decide" and method == "POST":
                b = self.body()
                if b.get("decision") not in ("advance", "reject", "maybe", None):
                    return self.send(400, {"error": "bad decision"})
                d, log = p.decide(b["id"], b.get("decision"), b.get("note", ""), b.get("by", ""), dry=dry or is_demo)
                cand = next((c for c in p.board() if c["id"] == b["id"]), None)
                return self.send(200, {"decisions": d, "ashby": log, "apps": cand["apps"] if cand else [], "pending": len(p.pending())})
            if action == "export.csv":
                dec = p.decisions()
                esc = lambda s: '"' + str(s).replace('"', '""') + '"'
                rows = ["rank,tier,score,name,decision,note,by,at,role,years,education,ashby"]
                for c in p.board():
                    d = dec.get(c["id"]) or {}
                    rows.append(",".join(esc(x) for x in [c["rank"], c["tier"], c["score"], c["name"], d.get("decision", ""), d.get("note", ""),
                                                          d.get("by", ""), d.get("at", ""), c["role"], c["yoe"] or "", c["education"], c["profile_url"]]))
                return self.send(200, "\n".join(rows).encode(), "text/csv; charset=utf-8")
            self.send(404, {"error": "not found"})

    return H


def serve(ws: Workspace, port: int, dry: bool):
    """Bind to `port`; if it is taken, try the next 20 ports, then let the OS pick a free one."""
    handler = make_handler(ws, dry)
    for p in [*range(port, port + 21), 0]:
        try:
            return ThreadingHTTPServer(("127.0.0.1", p), handler)
        except OSError:
            continue
    raise OSError("no free port found")
