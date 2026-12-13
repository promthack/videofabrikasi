# -*- coding: utf-8 -*-
"""NVIDIA NIM chat client used by plan.py.

API key discovery order (the key value is never printed or logged):
  1. NVIDIA_API_KEY / NVIDIA_NIM_API_KEY environment variables
  2. NVIDIA_KEY_FILE pointing at a file that contains the key
  3. a .env file next to this module (NVIDIA_API_KEY=nvapi-...)
"""

import json
import os
import re
import urllib.request

BASE_URL = os.environ.get("NVIDIA_BASE_URL",
                          "https://integrate.api.nvidia.com/v1")
DEFAULT_MODEL = os.environ.get(
    "NVIDIA_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")
NO_THINK = {"enable_thinking": False}
HERE = os.path.dirname(os.path.abspath(__file__))

_KEY_RE = re.compile(r"nvapi-[A-Za-z0-9_-]{20,}")
_NAMED_RE = re.compile(
    r"(?i)NVIDIA(?:_NIM)?_API_KEY\s*[:=]\s*[\"']?([^\s\"',}]+)[\"']?")


def _scan_file(path):
    try:
        if not os.path.isfile(path) or os.path.getsize(path) > 2 * 1024 * 1024:
            return ""
        text = open(path, "r", encoding="utf-8", errors="replace").read()
    except Exception:
        return ""
    m = _NAMED_RE.search(text)
    if m and m.group(1).startswith("nvapi-"):
        return m.group(1)
    m = _KEY_RE.search(text)
    return m.group(0) if m else ""


def find_api_key():
    """Return (key, human-readable source)."""
    for name in ("NVIDIA_API_KEY", "NVIDIA_NIM_API_KEY"):
        val = os.environ.get(name, "").strip()
        if val:
            return val, "environment variable " + name
    key_file = os.environ.get("NVIDIA_KEY_FILE")
    if key_file:
        val = _scan_file(key_file)
        if val:
            return val, "NVIDIA_KEY_FILE"
    val = _scan_file(os.path.join(HERE, ".env"))
    if val:
        return val, ".env"
    return "", "not found"


def _request(path, key, payload=None, timeout=120, stream=False):
    headers = {"Accept": "text/event-stream" if stream else "application/json"}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(
        BASE_URL + path, data=data, headers=headers,
        method="POST" if payload is not None else "GET")
    return urllib.request.urlopen(req, timeout=timeout)


def _payload(messages, model, max_tokens, stream):
    return {
        "model": model or DEFAULT_MODEL,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0.2,
        "stream": stream,
        "chat_template_kwargs": NO_THINK,
    }


def complete(messages, key, model=None, max_tokens=1024, timeout=120):
    """Single-shot chat completion. Returns the assistant text."""
    payload = _payload(messages, model, max_tokens, False)
    with _request("/chat/completions", key, payload, timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return (data["choices"][0]["message"].get("content") or "").strip()
