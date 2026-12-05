"""Talk to Ashby through its official MCP server (https://docs.ashbyhq.com/mcp), signed in as the user.

No API key: the desk signs in with OAuth 2.1 like any MCP client (dynamic client registration, PKCE, loopback
redirect to this app), keeps the tokens in the workspace's secrets.json, and refreshes them. It sees exactly what the
signed-in user can see in Ashby.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets as _secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

MCP_URL = "https://mcp.ashbyhq.com/mcp/v1"
SCOPE = "openid mcp offline_access"
UA = "shortlist-desk/0.3"


class MCPError(RuntimeError):
    pass


def _http(url, data=None, headers=None, method=None, timeout=90):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, **(headers or {})}, method=method)
    return urllib.request.urlopen(req, timeout=timeout)


def _json_get(url):
    with _http(url, headers={"Accept": "application/json"}) as r:
        return json.load(r)


class AshbyMCP:
    def __init__(self, ws):
        self.ws = ws
        self._pending: dict[str, dict] = {}   # state -> {verifier, redirect_uri, client_id}
        self._session: str | None = None
        self._lock = threading.Lock()
        self._rpc_id = 0

    # ---------------------------------------------------------------- OAuth
    def _stored(self) -> dict:
        return self.ws.secrets().get("ashby_mcp") or {}

    def _store(self, d: dict):
        self.ws.save_secret("ashby_mcp", d)

    def _auth_meta(self) -> dict:
        res = _json_get("https://mcp.ashbyhq.com/.well-known/oauth-protected-resource")
        issuer = res["authorization_servers"][0]
        return _json_get(issuer.rstrip("/") + "/.well-known/openid-configuration")

    def signed_in(self) -> bool:
        return bool(self._stored().get("refresh_token") or self._stored().get("access_token"))

    def login_url(self, redirect_uri: str) -> str:
        meta = self._auth_meta()
        st = self._stored()
        clients = st.get("clients") or {}
        client_id = clients.get(redirect_uri)
        if not client_id:
            reg = json.dumps({"client_name": "Shortlist Desk (local)", "redirect_uris": [redirect_uri],
                              "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"],
                              "token_endpoint_auth_method": "none", "scope": SCOPE,
                              "client_uri": "https://github.com/Prince-sharma/shortlist-desk"}).encode()
            try:
                with _http(meta["registration_endpoint"], reg, {"Content-Type": "application/json"}) as r:
                    client_id = json.load(r)["client_id"]
            except urllib.error.HTTPError as e:
                raise MCPError(f"Ashby refused client registration: HTTP {e.code} {e.read()[:200]!r}") from None
            clients[redirect_uri] = client_id
            st["clients"] = clients
            self._store(st)
        verifier = base64.urlsafe_b64encode(_secrets.token_bytes(48)).rstrip(b"=").decode()
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        state = _secrets.token_urlsafe(24)
        self._pending[state] = {"verifier": verifier, "redirect_uri": redirect_uri, "client_id": client_id, "token_endpoint": meta["token_endpoint"]}
        q = {"response_type": "code", "client_id": client_id, "redirect_uri": redirect_uri, "scope": SCOPE, "state": state,
             "code_challenge": challenge, "code_challenge_method": "S256", "resource": MCP_URL, "prompt": "consent"}
        return meta["authorization_endpoint"] + "?" + urllib.parse.urlencode(q)

    def finish_login(self, code: str, state: str):
        p = self._pending.pop(state, None)
        if not p:
            raise MCPError("Sign-in expired or was started elsewhere. Please try again.")
        tok = self._token_request(p["token_endpoint"], {"grant_type": "authorization_code", "code": code, "redirect_uri": p["redirect_uri"],
                                                        "client_id": p["client_id"], "code_verifier": p["verifier"], "resource": MCP_URL})
        st = self._stored()
        st.update(client_id=p["client_id"], token_endpoint=p["token_endpoint"], **tok)
        self._store(st)
        self._session = None
        try:
            st["user"] = self.whoami()
            self._store(st)
        except Exception:
            pass

    def _token_request(self, endpoint: str, form: dict) -> dict:
        try:
            with _http(endpoint, urllib.parse.urlencode(form).encode(), {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"}) as r:
                d = json.load(r)
        except urllib.error.HTTPError as e:
            raise MCPError(f"Ashby sign-in failed: HTTP {e.code} {e.read()[:300].decode(errors='ignore')}") from None
        out = {"access_token": d["access_token"], "expires_at": time.time() + int(d.get("expires_in") or 3600) - 60}
        if d.get("refresh_token"):
            out["refresh_token"] = d["refresh_token"]
        return out

    def _access_token(self) -> str:
        st = self._stored()
        if not st.get("access_token") and not st.get("refresh_token"):
            raise MCPError("Not signed in to Ashby. Use “Sign in with Ashby” in Settings.")
        if st.get("access_token") and time.time() < st.get("expires_at", 0):
            return st["access_token"]
        if not st.get("refresh_token"):
            raise MCPError("Your Ashby sign-in expired. Please sign in again in Settings.")
        st.update(self._token_request(st["token_endpoint"], {"grant_type": "refresh_token", "refresh_token": st["refresh_token"],
                                                             "client_id": st["client_id"], "resource": MCP_URL}))
        self._store(st)
        return st["access_token"]

    def logout(self):
        st = self._stored()
        self._store({"clients": st.get("clients") or {}})
        self._session = None

    # ---------------------------------------------------------------- JSON-RPC over streamable HTTP
    def _rpc(self, method: str, params: dict | None = None, notify: bool = False, _retry: bool = True):
        self._rpc_id += 1
        msg = {"jsonrpc": "2.0", "method": method, **({"params": params} if params is not None else {})}
        if not notify:
            msg["id"] = self._rpc_id
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                   "Authorization": f"Bearer {self._access_token()}", "MCP-Protocol-Version": "2025-06-18"}
        if self._session:
            headers["Mcp-Session-Id"] = self._session
        try:
            with _http(MCP_URL, json.dumps(msg).encode(), headers) as r:
                sid = r.headers.get("Mcp-Session-Id")
                if sid:
                    self._session = sid
                body = r.read().decode("utf-8", "replace")
                ctype = r.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            if e.code in (401, 404) and _retry:
                if e.code == 401:   # token rejected: force a refresh
                    st = self._stored()
                    st["expires_at"] = 0
                    self._store(st)
                self._session = None
                if method != "initialize":
                    self._initialize()
                return self._rpc(method, params, notify, _retry=False)
            if e.code == 429 and _retry:
                time.sleep(float(e.headers.get("Retry-After") or 5))
                return self._rpc(method, params, notify, _retry=False)
            raise MCPError(f"Ashby MCP HTTP {e.code}: {e.read()[:300].decode(errors='ignore')}") from None
        if notify:
            return None
        if "text/event-stream" in ctype:
            data = [json.loads(line[5:].strip()) for line in body.splitlines() if line.startswith("data:") and line[5:].strip()]
            resp = next((d for d in data if d.get("id") == msg["id"]), data[-1] if data else {})
        else:
            resp = json.loads(body) if body.strip() else {}
        if "error" in resp:
            raise MCPError(f"Ashby MCP: {resp['error'].get('message')}")
        return resp.get("result")

    def _initialize(self):
        self._session = None
        self._rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "shortlist-desk", "version": "0.3"}}, _retry=False)
        self._rpc("notifications/initialized", notify=True, _retry=False)

    def tool(self, name: str, args: dict) -> str:
        with self._lock:
            if not self._session:
                self._initialize()
            res = self._rpc("tools/call", {"name": name, "arguments": {"reason": "Shortlist Desk: screening and reviewing applicants", **args}})
        text = "\n".join(c.get("text", "") for c in (res or {}).get("content", []) if c.get("type") == "text")
        if (res or {}).get("isError"):
            raise MCPError(f"Ashby MCP {name}: {text[:300]}")
        return text

    def tool_json(self, name: str, args: dict) -> dict:
        t = self.tool(name, args)
        try:
            return json.loads(t)
        except json.JSONDecodeError:
            raise MCPError(f"Ashby MCP {name}: unexpected reply {t[:200]!r}") from None

    # ---------------------------------------------------------------- typed helpers
    def whoami(self) -> str:
        return ""  # the MCP has no profile tool; the sign-in itself is the check

    def _filter_all(self, object_type: str, flt: dict) -> list[dict]:
        out, cursor = [], None
        while True:
            args = {"objectType": object_type, "filter": json.dumps(flt), "resultMode": "summary"}
            if cursor:
                args["cursor"] = cursor
            d = self.tool_json("filter_records", args)
            out += (d.get("data") or {}).get("summaries") or []
            if not d.get("hasMore") or not d.get("nextCursor"):
                return out
            cursor = d["nextCursor"]

    def jobs(self, include_closed: bool = False) -> list[dict]:
        flt = {"operator": "or", "filters": [{"operator": "equals", "field": "status", "value": s} for s in ("Open", "Closed")]} \
            if include_closed else {"operator": "equals", "field": "status", "value": "Open"}
        return [{"id": j["id"], "title": j.get("title", ""), "status": (j.get("status") or "").capitalize()} for j in self._filter_all("job", flt)]

    def applications(self, job_id: str, status: str = "Active") -> list[dict]:
        return self._filter_all("application", {"operator": "and", "filters": [
            {"operator": "equals", "field": "job_id", "value": job_id}, {"operator": "equals", "field": "status", "value": status}]})

    def stages(self, job_id: str) -> tuple[str, list[dict]]:
        d = self.tool_json("get_interview_plan", {"jobId": job_id}).get("data") or {}
        return d.get("interviewPlanId", ""), [{"id": s["id"], "title": s["title"], "order": s.get("order"), "type": s.get("type")} for s in d.get("stages") or []]

    def job_description(self, job_id: str) -> str:
        ids = (self.tool_json("filter_records", {"objectType": "job_posting", "resultMode": "ids",
                                                 "filter": json.dumps({"operator": "equals", "field": "job.job_id", "value": job_id})})
               .get("data") or {}).get("matchingIds") or []
        if not ids:
            return ""
        ents = (self.tool_json("get_record_details", {"entityType": "job_posting", "entityIds": ids[:1]}).get("data") or {}).get("entities") or []
        return (ents[0]["entity"].get("description") or "") if ents else ""

    def resumes(self, candidate_ids: list[str]) -> dict[str, dict]:
        """{candidate_id: {"text": resume text exactly as Ashby returns it, "profile_url": ...}} in batches of 10."""
        out = {}
        for i in range(0, len(candidate_ids), 10):
            batch = candidate_ids[i:i + 10]
            t = self.tool("get_candidate", {"candidateIds": batch, "sections": ["resume"]})
            blocks = re.split(r"<CANDIDATE_RESULT[^>]*>", t) if "<CANDIDATE_RESULT" in t else [t]
            for b in blocks:
                m = re.search(r"<CANDIDATE_PROFILE_URL>\s*(\S+?)\s*</CANDIDATE_PROFILE_URL>", b)
                if not m:
                    continue
                url = m.group(1)
                cid = url.rstrip("/").rsplit("/", 1)[-1]
                r = re.search(r"<CANDIDATE_RESUME>\s*<DATA>(.*?)</DATA>", b, re.S)
                text = _dedent(r.group(1)) if r else ""
                out[cid] = {"text": text, "profile_url": url}
        return out

    def application(self, app_id: str) -> dict:
        ents = (self.tool_json("get_record_details", {"entityType": "application", "entityIds": [app_id]}).get("data") or {}).get("entities") or []
        if not ents:
            raise MCPError("application not found")
        e = ents[0]["entity"]
        st = e.get("currentStage") or {}
        status = {"Archived": "Archived", "Hired": "Hired"}.get(st.get("type"), "Active")
        return {"status": status, "currentInterviewStage": {"id": st.get("id"), "title": st.get("title"), "orderInInterviewPlan": st.get("orderInInterviewPlan")}}

    def change_stage(self, app_id: str, stage_id: str):
        self.tool("change_application_stage", {"applicationId": app_id, "stageId": stage_id})

    def add_note(self, candidate_id: str, text: str):
        self.tool("add_note_to_candidate", {"candidateId": candidate_id, "noteText": text})


def _dedent(s: str) -> str:
    lines = s.strip("\n").splitlines()
    ind = min((len(l) - len(l.lstrip(" ")) for l in lines if l.strip()), default=0)
    return "\n".join(l[ind:] for l in lines).strip() + "\n"


class MCPAdapter:
    """Lets the existing decide/advance/undo logic (written against the REST API) run over the MCP."""

    def __init__(self, mcp: AshbyMCP):
        self.m = mcp

    def call(self, ep: str, body: dict) -> dict:
        try:
            if ep == "application.info":
                return {"success": True, "results": self.m.application(body["applicationId"])}
            if ep == "application.changeStage":
                self.m.change_stage(body["applicationId"], body["interviewStageId"])
                return {"success": True, "results": {}}
            if ep == "candidate.createNote":
                self.m.add_note(body["candidateId"], body["note"])
                return {"success": True, "results": {}}
        except MCPError as e:
            return {"success": False, "errors": [str(e)]}
        return {"success": False, "errors": [f"{ep} is not available over the MCP"]}
