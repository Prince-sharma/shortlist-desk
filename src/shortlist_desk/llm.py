"""Any OpenAI-compatible chat-completions endpoint: OpenAI, Anthropic, OpenRouter, Sarvam, Groq, Together, Ollama, vLLM..."""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request

PRESETS = [
    {"id": "openai", "label": "OpenAI", "base_url": "https://api.openai.com/v1", "model": "gpt-4.1-mini", "key_header": "Authorization"},
    {"id": "anthropic", "label": "Anthropic", "base_url": "https://api.anthropic.com/v1", "model": "claude-haiku-5-5", "key_header": "Authorization"},
    {"id": "openrouter", "label": "OpenRouter", "base_url": "https://openrouter.ai/api/v1", "model": "deepseek/deepseek-chat", "key_header": "Authorization"},
    {"id": "sarvam", "label": "Sarvam", "base_url": "https://api.sarvam.ai/v1", "model": "sarvam-105b", "key_header": "api-subscription-key",
     "extra_body": {"reasoning_effort": None}},
    {"id": "ollama", "label": "Ollama (local)", "base_url": "http://localhost:11434/v1", "model": "llama3.1", "key_header": "Authorization"},
]


class LLMError(RuntimeError):
    pass


class LLM:
    def __init__(self, base_url: str, model: str, api_key: str = "", key_header: str = "Authorization", extra_body: dict | None = None):
        self.base_url, self.model, self.key, self.key_header = base_url.rstrip("/"), model, api_key, key_header
        self.extra_body = extra_body or {}

    def chat(self, system: str, user: str, max_tokens: int = 1500, temperature: float = 0) -> str:
        body = {"model": self.model, "temperature": temperature, "max_tokens": max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], **self.extra_body}
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers[self.key_header] = f"Bearer {self.key}" if self.key_header == "Authorization" else self.key
        req = urllib.request.Request(f"{self.base_url}/chat/completions", data=json.dumps(body).encode(), headers=headers)
        for attempt in range(5):
            try:
                with urllib.request.urlopen(req, timeout=180) as r:
                    d = json.load(r)
                return (d["choices"][0]["message"].get("content") or "").strip()
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503, 529) and attempt < 4:
                    time.sleep(float(e.headers.get("Retry-After") or 2 ** (attempt + 1)))
                    continue
                raise LLMError(f"HTTP {e.code}: {e.read()[:300].decode(errors='ignore')}") from None
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt < 2:
                    time.sleep(2)
                    continue
                raise LLMError(f"cannot reach {self.base_url}: {e}") from None
        raise LLMError("gave up after retries")

    def json(self, system: str, user: str, max_tokens: int = 1500) -> dict:
        """Chat and parse the first JSON object in the reply; one corrective retry."""
        last = ""
        for attempt in range(2):
            msg = self.chat(system, user if attempt == 0 else user + "\n\nReturn ONLY one valid JSON object.", max_tokens)
            last = msg
            m = re.search(r"\{.*\}", msg, re.S)
            if m:
                try:
                    return json.loads(m.group(0))
                except json.JSONDecodeError:
                    pass
        raise LLMError(f"model did not return JSON: {last[:200]!r}")
