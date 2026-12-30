"""Minimal client for a loopback-only Ollama server."""
import json
import os
import urllib.error
import urllib.request
from urllib.parse import urlparse

MODEL = "gemma3:4b"
DEFAULT_HOST = "http://127.0.0.1:11434"


class ModelError(RuntimeError):
    """The model could not be reached or returned an unusable answer."""


def base_url():
    url = os.environ.get("DEFECTASSIST_OLLAMA_URL", DEFAULT_HOST).rstrip("/")
    parsed = urlparse(url)
    if parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ModelError("Ollama URL must be a loopback http address; notes never leave this machine.")
    return url


# An empty ProxyHandler stops system proxy settings from rerouting the notes.
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _call(path, payload=None, timeout=300):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        base_url() + path, data=data, headers={"Content-Type": "application/json"})
    try:
        with _opener.open(request, timeout=timeout) as response:
            result = json.loads(response.read())
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise ModelError(f"Ollama request failed: {exc}") from exc
    if not isinstance(result, dict):
        raise ModelError("Ollama returned an unexpected response.")
    return result


def model_available():
    try:
        return any(m.get("name") == MODEL for m in _call("/api/tags", timeout=3).get("models", []))
    except ModelError:
        return False


def chat_json(system, user, schema):
    """Return (parsed JSON object, metrics) for one schema-constrained generation."""
    result = _call("/api/chat", {
        "model": MODEL,
        "stream": False,
        "format": schema,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "options": {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 900},
    })
    if result.get("done_reason") == "length":
        raise ModelError("The model answer was cut off before it finished. Try shorter notes.")
    try:
        parsed = json.loads(result["message"]["content"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ModelError("The model did not return valid JSON.") from exc
    if not isinstance(parsed, dict):
        raise ModelError("The model did not return a JSON object.")
    return parsed, {
        "model": MODEL,
        "seconds": round(result.get("total_duration", 0) / 1e9, 2),
        "output_tokens": result.get("eval_count", 0),
    }
