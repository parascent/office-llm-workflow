# agents/base.py
"""Provider abstraction + shared agent helpers.

``call_model`` switches on ``config["provider"]`` (openai/anthropic/openrouter),
reads the key ONLY from the env var named in config, supports ``base_url`` for
corporate gateways/Azure, and retries transient errors with bounded backoff.

Agents are dumb proposers: they load a curated prompt, call ``call_model``, and
yield Proposals one at a time. They NEVER call gate() — only the orchestrator
gates, so the discipline stays in one place.
"""
import json
import os
import re
import time
from dataclasses import dataclass
from typing import Iterator

import requests

_MAX_RETRIES = 3


class _Http:
    """Thin wrapper so tests can monkeypatch ``_http``."""

    def post(self, *a, **kw):
        return requests.post(*a, **kw)


_http = _Http()


@dataclass
class Proposal:
    name: str
    artifact: object           # dict, str, etc. — agent-specific
    description: str = ""


def call_model(messages: list, config: dict) -> str:
    provider = config["provider"]
    model = config["model"]
    base = config.get("base_url")
    key = os.environ[config["api_key_env"]]

    url, headers, body = _build(provider, base, model, key, messages)

    last_err = None
    for attempt in range(_MAX_RETRIES):
        resp = None
        try:
            resp = _http.post(url, headers=headers, json=body, timeout=120)
            resp.raise_for_status()
            return _extract(provider, resp.json())
        except Exception as e:
            last_err = e
            if _is_retryable(resp, e):
                time.sleep(2 ** attempt)
                continue
            raise
    raise RuntimeError(f"call_model failed after {_MAX_RETRIES} attempts: {last_err}")


def _build(provider, base, model, key, messages):
    if provider == "anthropic":
        url = (base or "https://api.anthropic.com") + "/v1/messages"
        headers = {
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        body = {"model": model, "max_tokens": 4096, "messages": messages}
        return url, headers, body
    # openai-compatible (openai, openrouter)
    url = (base or "https://api.openai.com/v1") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
        "content-type": "application/json",
    }
    body = {"model": model, "messages": messages}
    return url, headers, body


def _extract(provider, payload):
    if provider == "anthropic":
        return "".join(b.get("text", "") for b in payload["content"])
    return payload["choices"][0]["message"]["content"]


def _is_retryable(resp, err):
    # transient: connection/timeout errors or 5xx responses
    if resp is not None and hasattr(resp, "status_code"):
        return resp.status_code >= 500
    return isinstance(err, (requests.ConnectionError, requests.Timeout))


# --- shared parsing helpers (Task 7) ---------------------------------------

def parse_json_block(text: str):
    """Extract the first JSON object embedded in prose or a fenced block."""
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if m:
        return json.loads(m.group(1))
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if m:
        return json.loads(m.group(0))
    raise ValueError("no JSON object found in LLM output")


def proposals_from_text(text: str) -> Iterator[Proposal]:
    """Yield one Proposal per JSON block in the text.

    Each JSON block may either be a Proposal-shaped object (``{name, artifact,
    description}``) or a self-contained object that we treat as the artifact
    itself (carrying its own ``name``).
    """
    for m in re.finditer(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL):
        obj = json.loads(m.group(1))
        artifact = obj.get("artifact", obj)
        yield Proposal(
            name=obj.get("name", "proposal"),
            artifact=artifact,
            description=obj.get("description", ""),
        )


class Agent:
    """Base agent: loads its curated prompt, exposes ``propose()``."""

    prompt_file: str = ""

    def __init__(self, prompts_dir: str, config: dict):
        self.config = config
        with open(os.path.join(prompts_dir, self.prompt_file)) as f:
            self.prompt = f.read()

    def propose(self, context: dict) -> Iterator[Proposal]:
        raise NotImplementedError
