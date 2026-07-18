from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any


DEF_REQ_TIMEOUT_S = 1800
DEF_MAX_TOK = 4096
DEF_MAX_TOK_FRAC = 0.125
DEF_MAX_TOK_RES = 2048
CHARS_PER_TOK = 4
BOOL_REASON_TAGS = ("qwen", "ornith")
BOOL_REASON_MAP = {
    "none": "off",
    "off": "off",
    "low": "on",
    "medium": "on",
    "high": "on",
    "on": "on",
}
SCALE_REASON_MAP = {
    "off": "none",
    "on": "medium",
}


def req_timeout_s() -> int:
    raw = os.environ.get("LOCAL_SUBAGENT_REQUEST_TIMEOUT_SECONDS")
    if raw is None:
        return DEF_REQ_TIMEOUT_S
    try:
        return max(int(raw), 60)
    except ValueError:
        return DEF_REQ_TIMEOUT_S


def req_json(method: str, url: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=req_timeout_s()) as res:
            return json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Request failed for {url}: HTTP {err.code} {err.reason}: {detail}") from err
    except urllib.error.URLError as err:
        raise RuntimeError(f"Request failed for {url}: {err}") from err


def stream_chat(url: str, payload: dict[str, Any], log_reason: bool) -> dict[str, Any]:
    payload = dict(payload)
    payload["stream"] = True
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    parts: list[str] = []
    reason_parts: list[str] = []
    finish = None
    usage = None
    try:
        with urllib.request.urlopen(req, timeout=req_timeout_s()) as res:
            for raw in res:
                line = raw.decode("utf-8", errors="replace").strip()
                if not line or not line.startswith("data:"):
                    continue
                data = line.removeprefix("data:").strip()
                if data == "[DONE]":
                    break
                chunk = json.loads(data)
                usage = chunk.get("usage") or usage
                choices = chunk.get("choices") or []
                if not choices:
                    continue
                choice = choices[0]
                finish = choice.get("finish_reason") or finish
                delta = choice.get("delta") or {}
                if delta.get("content"):
                    tok = delta["content"]
                    parts.append(tok)
                    print(tok, end="", flush=True)
                if delta.get("reasoning_content"):
                    tok = delta["reasoning_content"]
                    reason_parts.append(tok)
                    if log_reason:
                        print(tok, end="", flush=True)
    except urllib.error.URLError as err:
        raise RuntimeError(f"Request failed for {url}: {err}") from err
    if parts or (log_reason and reason_parts):
        print("", flush=True)
    return {
        "content": "".join(parts),
        "reasoning_content": "".join(reason_parts),
        "finish_reason": finish,
        "usage": usage,
    }


def add_usage(totals: dict[str, int], usage: dict[str, Any] | None) -> None:
    if not usage:
        return
    for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
        try:
            totals[key] += int(usage.get(key) or 0)
        except (TypeError, ValueError):
            pass


def model_ids(base_url: str) -> list[str]:
    res = req_json("GET", f"{base_url.rstrip('/')}/models")
    return [item["id"] for item in res.get("data", []) if "id" in item]


def pick_model(base_url: str, req_model: str | None) -> str:
    if req_model:
        return req_model
    env_model = os.environ.get("LMSTUDIO_MODEL")
    if env_model:
        return env_model
    ids = model_ids(base_url)
    if not ids:
        raise RuntimeError("No LM Studio models are listed by /v1/models.")
    return ids[0]


def bool_reason_model(model: str) -> bool:
    model = model.lower()
    return any(tag in model for tag in BOOL_REASON_TAGS)


def norm_reason(model: str, val: str | None) -> str | None:
    if not val or val == "omit":
        return val
    if bool_reason_model(model):
        return BOOL_REASON_MAP.get(val.lower(), val)
    return val


def reason_err(err: RuntimeError) -> bool:
    text = str(err).lower()
    return "reasoning" in text and (
        "invalid" in text
        or "unsupported" in text
        or "supported settings" in text
        or "supported values" in text
    )


def reason_fallback(val: str | None, err: RuntimeError) -> str | None:
    if not val:
        return None
    low = val.lower()
    text = str(err).lower()
    if "'on'" in text and "'off'" in text:
        return BOOL_REASON_MAP.get(low)
    if "'none'" in text or "'low'" in text or "'medium'" in text or "'high'" in text:
        return SCALE_REASON_MAP.get(low)
    return SCALE_REASON_MAP.get(low)


def chat_with_reason_fallback(base_url: str, payload: dict[str, Any]) -> dict[str, Any]:
    try:
        return req_json("POST", f"{base_url}/chat/completions", payload)
    except RuntimeError as err:
        fallback = reason_fallback(payload.get("reasoning_effort"), err)
        if not fallback or not reason_err(err):
            raise
        payload["reasoning_effort"] = fallback
        return req_json("POST", f"{base_url}/chat/completions", payload)


def disable_reason(model: str, val: str | None) -> str:
    if bool_reason_model(model) or (val and val.lower() in {"on", "off"}):
        return "off"
    return "none"


def lm_root(base_url: str) -> str:
    stripped = base_url.rstrip("/")
    if stripped.endswith("/v1"):
        return stripped[:-3]
    return stripped


def approx_toks(payload: dict[str, Any]) -> int:
    slim = {
        "messages": payload.get("messages", []),
        "tools": payload.get("tools"),
        "tool_choice": payload.get("tool_choice"),
    }
    try:
        text = json.dumps(slim, ensure_ascii=False, sort_keys=True)
    except (TypeError, ValueError):
        text = str(slim)
    return max(len(text) // CHARS_PER_TOK, 1)


def ctx_len(base_url: str, model: str) -> int | None:
    try:
        res = req_json("GET", f"{lm_root(base_url)}/api/v0/models")
    except RuntimeError:
        return None
    for item in res.get("data", []):
        if item.get("id") != model:
            continue
        for key in ("loaded_context_length", "max_context_length"):
            raw = item.get(key)
            try:
                val = int(raw)
            except (TypeError, ValueError):
                continue
            if val > 0:
                return val
        return None
    return None


def tok_frac() -> float:
    raw = os.environ.get("LOCAL_SUBAGENT_MAX_TOKENS_FRACTION")
    if raw is None:
        return DEF_MAX_TOK_FRAC
    try:
        return min(max(float(raw), 0.01), 0.9)
    except ValueError:
        return DEF_MAX_TOK_FRAC


def tok_res() -> int:
    raw = os.environ.get("LOCAL_SUBAGENT_MAX_TOKENS_RESERVE")
    if raw is None:
        return DEF_MAX_TOK_RES
    try:
        return max(int(raw), 0)
    except ValueError:
        return DEF_MAX_TOK_RES


def resolve_max_toks(
    val: int | None,
    *,
    agent: dict[str, Any] | None = None,
    base_url: str | None = None,
    model: str | None = None,
    payload: dict[str, Any] | None = None,
) -> int | None:
    if val is not None:
        return max(val, 1)
    raw = os.environ.get("LOCAL_SUBAGENT_MAX_TOKENS")
    if raw is not None:
        if raw.strip().lower() in {"", "none", "omit", "0"}:
            return None
        try:
            return max(int(raw), 1)
        except ValueError:
            pass
    ctx = None
    if agent is not None:
        cached = agent.get("context_length")
        if isinstance(cached, int) and cached > 0:
            ctx = cached
    if ctx is None and base_url and model:
        ctx = ctx_len(base_url, model)
        if agent is not None:
            agent["context_length"] = ctx
    if ctx and payload is not None:
        frac = max(int(ctx * tok_frac()), 1)
        room = max(ctx - approx_toks(payload) - tok_res(), 1)
        return max(min(frac, room), 1)
    return DEF_MAX_TOK


def done_err(finish: str | None, content: str, has_reason: bool) -> str | None:
    if finish == "length":
        return (
            "LM Studio stopped at the completion token limit before the agent "
            "finished. Increase --max-tokens or LOCAL_SUBAGENT_MAX_TOKENS, or "
            "retry the task with --reasoning-effort none."
        )
    if not content.strip() and has_reason:
        return (
            "LM Studio returned reasoning_content but no final assistant content. "
            "A follow-up final-answer request also produced no content."
        )
    return None
