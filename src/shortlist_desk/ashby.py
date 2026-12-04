"""Minimal Ashby API client (https://developers.ashbyhq.com). Auth: HTTP Basic, API key as username."""
from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.request

BASE = "https://api.ashbyhq.com"


class AshbyError(RuntimeError):
    pass


class Ashby:
    def __init__(self, api_key: str):
        self.auth = "Basic " + base64.b64encode(f"{api_key}:".encode()).decode()

    def call(self, endpoint: str, body: dict | None = None) -> dict:
        """POST an endpoint. Retries on rate limits; returns the JSON body (success or error) and never raises on API errors."""
        req = urllib.request.Request(
            f"{BASE}/{endpoint}", data=json.dumps(body or {}).encode(),
            headers={"Content-Type": "application/json", "Accept": "application/json",
                     "User-Agent": "shortlist-desk/0.1", "Authorization": self.auth})
        err = None
        for attempt in range(8):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    return json.load(r)
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt < 7:
                    time.sleep(float(e.headers.get("Retry-After") or 2 ** attempt))
                    continue
                err = e
                break
            except urllib.error.URLError as e:
                if attempt < 3:
                    time.sleep(2 ** attempt)
                    continue
                return {"success": False, "errors": [f"network: {e.reason}"]}
        try:
            return json.loads(err.read())
        except Exception:
            return {"success": False, "errors": [f"HTTP {err.code}"]}

    def ok(self, endpoint: str, body: dict | None = None):
        d = self.call(endpoint, body)
        if not d.get("success"):
            raise AshbyError(f"{endpoint}: {', '.join(map(str, d.get('errors') or [d]))}")
        return d["results"]

    def paged(self, endpoint: str, body: dict | None = None) -> list:
        body = dict(body or {})
        out: list = []
        while True:
            d = self.call(endpoint, body)
            if not d.get("success"):
                raise AshbyError(f"{endpoint}: {', '.join(map(str, d.get('errors') or [d]))}")
            out += d["results"]
            if not d.get("moreDataAvailable"):
                return out
            body["cursor"] = d["nextCursor"]

    def download(self, url: str) -> bytes:
        req = urllib.request.Request(url, headers={"User-Agent": "shortlist-desk/0.1"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read()

    # ---- capability check: which features will work with this key -------------------------------------------
    PROBES = {
        # feature -> (endpoint, body, permission name shown in Ashby's API key settings)
        "Read jobs": ("job.list", {"limit": 1}, "Jobs: Read"),
        "Read candidates & resumes": ("candidate.list", {"limit": 1}, "Candidates: Read"),
        "Read applications": ("application.list", {"limit": 1}, "Candidates: Read"),
        "List interview stages": ("interviewStage.list", {"interviewPlanId": "00000000-0000-0000-0000-000000000000"}, "Interviews: Read"),
    }

    def check(self) -> list[dict]:
        out = []
        for feature, (ep, body, perm) in self.PROBES.items():
            d = self.call(ep, body)
            errs = [str(e) for e in (d.get("errors") or [])]
            denied = any("permission" in e or "unauthorized" in e.lower() for e in errs) or "HTTP 401" in errs
            out.append({"feature": feature, "ok": not denied, "permission": perm,
                        "detail": "" if not denied else ", ".join(errs)})
        return out
