#!/usr/bin/env python3
"""Run a compact local-agent tool probe and emit short-key JSON."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from lm import CHARS_PER_TOK, DEF_MAX_TOK


PROMPT = """You are a local tool wrapper for Codex.
Use tools to investigate the request.
Do not explain your work while investigating.
When you have gathered the needed information from tools, reply with exactly:
ok
Request:"""

ASK_PREFIX = (
    "Do not call any tools. Answer only from tool results already visible in this conversation. "
    "Reply in plain text only. No markdown. No bullets. No code fences."
)
ASK_REASON = "none"

MIN_A = 280
MIN_U = 220
MIN_N = 160
MAX_C = 6
MAX_E = 8
MIN_SNIP = 160


def repo_root(arg: str | None) -> Path:
    if arg:
        return Path(arg).expanduser().resolve()
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            text=True,
            capture_output=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return Path.cwd()
    if proc.returncode == 0 and proc.stdout.strip():
        return Path(proc.stdout.strip()).resolve()
    return Path.cwd()


def skill_root() -> Path:
    return Path(__file__).resolve().parents[1]


def tool_agent_script() -> Path:
    return skill_root() / "scripts" / "tool_agent.py"


def state_root(root: Path) -> Path:
    return root / ".subagent-tools"


def agent_path(root: Path, aid: str) -> Path:
    return state_root(root) / "agents" / f"{aid}.json"


def log_path(root: Path, aid: str) -> Path:
    return state_root(root) / "logs" / f"{aid}.log"


def fail(msg: str) -> None:
    print(minjson({"a": "fail: args", "u": msg, "c": []}))
    raise SystemExit(2)


def parse_paths(values: list[str] | None) -> list[str]:
    paths: list[str] = []
    for value in values or []:
        stripped = value.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            try:
                parsed = json.loads(stripped)
            except json.JSONDecodeError:
                fail("p list could not be parsed")
            if not isinstance(parsed, list) or not all(isinstance(path, str) for path in parsed):
                fail("p list must contain strings")
            paths.extend(parsed)
        else:
            paths.append(value)
    return paths


def req_from_args(args: argparse.Namespace) -> dict[str, Any]:
    if not str(args.question or "").strip():
        fail("missing q")
    if args.mode not in {"ro", "ww"}:
        fail("o must be ro or ww")
    return {
        "q": args.question,
        "c": args.command,
        "p": parse_paths(args.path),
        "o": args.mode,
        "lim": max(0, min(args.limit, MAX_E)),
    }


def minjson(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"))


def one_line(value: Any, lim: int) -> str:
    text = "" if value is None else str(value)
    return " ".join(text.split())[:lim]


def tail_line(value: Any, lim: int) -> str:
    text = "" if value is None else str(value)
    return " ".join(text[-lim:].split())


def text_list(value: Any, lim: int) -> list[str]:
    if value is None:
        return []
    items = value if isinstance(value, list) else [value]
    out: list[str] = []
    for item in items[:lim]:
        text = one_line(item, 160)
        if text:
            out.append(text)
    return out


def tok_budget(state: dict[str, Any]) -> int:
    meta = state.get("response_metadata") or {}
    for raw in (
        meta.get("effective_max_tokens"),
        state.get("effective_max_tokens"),
        state.get("max_tokens"),
    ):
        try:
            val = int(raw)
        except (TypeError, ValueError):
            continue
        if val > 0:
            return val
    return DEF_MAX_TOK


def out_caps(state: dict[str, Any]) -> dict[str, int]:
    chars = max(tok_budget(state), 1) * CHARS_PER_TOK
    return {
        "a": max(MIN_A, min(chars // 2, 8000)),
        "u": max(MIN_U, min(chars // 4, 4000)),
        "n": max(MIN_N, min(chars // 6, 2000)),
        "snip": max(MIN_SNIP, min(chars // 6, 2000)),
        "path": 400,
        "tool": max(160, min(chars // 8, 1200)),
    }


def build_task_msg(req: dict[str, Any]) -> str:
    req.setdefault("lim", 3)
    lines = [f"question: {req['q']}"]
    if req.get("c"):
        lines.append(f"suggested_probe: {req['c']}")
    for path in req.get("p") or []:
        lines.append(f"path: {path}")
    lines.append(f"mode: {req.get('o', 'ro')}")
    lines.append(f"evidence_limit: {req['lim']}")
    return f"{PROMPT}\n" + "\n".join(lines)


def write_tmp(root: Path, text: str) -> Path:
    base = state_root(root)
    tmp_dir = str(base) if base.exists() else None
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False, dir=tmp_dir) as handle:
        handle.write(text)
        return Path(handle.name)


def run_proc(cmd: list[str], cwd: Path, timeout: int) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, timeout=timeout)


def run_json(cmd: list[str], cwd: Path, timeout: int) -> tuple[int, dict[str, Any] | None, str]:
    proc = run_proc(cmd, cwd, timeout)
    if proc.returncode:
        return proc.returncode, None, tail_line(proc.stderr or proc.stdout, 500)
    try:
        return 0, json.loads(proc.stdout), ""
    except json.JSONDecodeError as exc:
        return 1, None, f"runner emitted non-json: {exc}"


def read_state(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def unlink_if_exists(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        return


def start_probe(
    runner: Path,
    root: Path,
    req: dict[str, Any],
    args: argparse.Namespace,
) -> tuple[dict[str, Any] | None, str]:
    cmd = [
        sys.executable,
        str(runner),
        "spawn-agent",
        "--workspace",
        str(root),
        "--agent-type",
        "explorer",
        "--tool-mode",
        "workspace-write" if req.get("o") == "ww" else "read-only",
        "--reasoning-effort",
        args.reasoning_effort,
        "--max-tool-rounds",
        str(args.max_tool_rounds),
        "--json",
    ]
    if args.max_tokens is not None:
        cmd.extend(["--max-tokens", str(args.max_tokens)])
    msg_path = write_tmp(root, build_task_msg(req))
    try:
        cmd.extend(["--message-file", str(msg_path)])
        _, out, err = run_json(cmd, root, args.timeout)
        return out, err
    finally:
        unlink_if_exists(msg_path)


def progress_enabled(args: argparse.Namespace) -> bool:
    mode = str(args.progress or "auto").lower()
    if mode == "always":
        return True
    if mode == "never":
        return False
    return sys.stderr.isatty()


def emit_progress(args: argparse.Namespace, text: str) -> None:
    if progress_enabled(args):
        print(text, file=sys.stderr, flush=True)


def read_status(
    runner: Path,
    root: Path,
    aid: str,
    timeout: int,
    *,
    include_output: bool,
) -> tuple[dict[str, Any] | None, str]:
    cmd = [sys.executable, str(runner), "status", "--workspace", str(root), aid]
    if include_output:
        cmd.append("--output")
    cmd.append("--json")
    _, out, err = run_json(cmd, root, min(timeout, 30))
    return out, err


def progress_line(aid: str, turn: dict[str, Any]) -> str:
    status = one_line(turn.get("status") or "unknown", 40)
    phase = one_line(turn.get("activity_phase") or "unknown", 80)
    parts = [f"agent={aid}", f"status={status}", f"phase={phase}"]
    active = turn.get("active_request_seconds")
    if active is not None:
        parts.append(f"active_request_seconds={active}")
    since = turn.get("seconds_since_activity")
    if since is not None:
        parts.append(f"seconds_since_activity={since}")
    if turn.get("likely_waiting_for_lmstudio"):
        parts.append("waiting_for=lmstudio")
    return "[tool_probe] " + " ".join(parts)


def wait_turn(
    runner: Path,
    root: Path,
    aid: str,
    timeout: int,
    args: argparse.Namespace,
    *,
    include_output: bool,
) -> tuple[dict[str, Any] | None, str]:
    deadline = time.monotonic() + timeout
    poll_interval = max(1.0, min(float(args.progress_interval), 5.0))
    report_interval = max(1.0, float(args.progress_interval))
    last_marker: tuple[Any, ...] | None = None
    next_report = 0.0
    while True:
        turn, err = read_status(
            runner,
            root,
            aid,
            timeout,
            include_output=include_output,
        )
        if err:
            return None, err
        if not turn:
            return None, "missing turn result"
        status = str(turn.get("status") or "")
        if status in {"completed", "failed", "closed"}:
            return turn, ""
        now = time.monotonic()
        marker = (
            status,
            turn.get("activity_phase"),
            turn.get("likely_waiting_for_lmstudio"),
        )
        if marker != last_marker or now >= next_report:
            emit_progress(args, progress_line(aid, turn))
            last_marker = marker
            next_report = now + report_interval
        if now >= deadline:
            return None, f"agent timeout after {timeout}s"
        time.sleep(min(poll_interval, max(deadline - now, 0.0)))


def ask(
    runner: Path,
    root: Path,
    aid: str,
    msg: str,
    timeout: int,
    args: argparse.Namespace,
) -> tuple[dict[str, Any] | None, str]:
    msg_path = write_tmp(root, msg)
    try:
        proc = run_proc(
            [
                sys.executable,
                str(runner),
                "send-input",
                "--workspace",
                str(root),
                aid,
                "--message-file",
                str(msg_path),
                "--reasoning-effort",
                ASK_REASON,
                "--json",
            ],
            root,
            timeout,
        )
        if proc.returncode:
            return None, tail_line(proc.stderr or proc.stdout, 500)
        return wait_turn(runner, root, aid, timeout, args, include_output=True)
    finally:
        unlink_if_exists(msg_path)


def check_turn(turn: dict[str, Any] | None) -> str | None:
    if not turn:
        return "missing turn result"
    if turn.get("status") != "completed":
        return turn.get("error") or f"agent {turn.get('status')}"
    return None


def ask_text(
    runner: Path,
    root: Path,
    aid: str,
    q: str,
    timeout: int,
    args: argparse.Namespace,
) -> tuple[str, str | None]:
    msg = f"{ASK_PREFIX}\n{q}"
    turn, err = ask(runner, root, aid, msg, timeout, args)
    if err:
        return "", err
    bad = check_turn(turn)
    if bad:
        return "", bad
    return str(turn.get("output") or "").strip(), None


def ask_int(
    runner: Path,
    root: Path,
    aid: str,
    q: str,
    timeout: int,
    lo: int,
    hi: int,
    args: argparse.Namespace,
) -> tuple[int, str | None]:
    text, err = ask_text(runner, root, aid, q, timeout, args)
    if err:
        return 0, err
    match = re.search(r"-?\d+", text)
    if not match:
        return 0, None
    return max(lo, min(int(match.group(0)), hi)), None


def tool_summaries(state: dict[str, Any], caps: dict[str, int]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for msg in state.get("messages", []):
        if msg.get("role") != "assistant":
            continue
        for call in msg.get("tool_calls") or []:
            fn = (call.get("function") or {}).get("name") or ""
            args = (call.get("function") or {}).get("arguments") or ""
            text = one_line(f"{fn} {args}".strip(), caps["tool"])
            if text and text not in seen:
                seen.add(text)
                out.append(text)
            if len(out) >= MAX_C:
                return out
    return out


def gather_evidence(
    runner: Path,
    root: Path,
    aid: str,
    lim: int,
    timeout: int,
    caps: dict[str, int],
    args: argparse.Namespace,
) -> tuple[list[list[Any]], str | None]:
    if lim <= 0:
        return [], None
    count, err = ask_int(
        runner,
        root,
        aid,
        f"How many evidence items best support your answer? Reply with one integer from 0 to {lim}.",
        timeout,
        0,
        lim,
        args,
    )
    if err:
        return [], err
    items: list[list[Any]] = []
    for idx in range(1, count + 1):
        path, err = ask_text(
            runner,
            root,
            aid,
            f"For evidence item {idx} of {count}, what file path best supports the answer? Reply with just the path, or NONE if there is no valid item.",
            timeout,
            args,
        )
        if err:
            return items, err
        if not path or path.upper() == "NONE":
            continue
        line, err = ask_int(
            runner,
            root,
            aid,
            f"For evidence item {idx} in {path}, what 1-based line number best supports the answer? Reply with just the integer line number, or 0 if unknown.",
            timeout,
            0,
            10**9,
            args,
        )
        if err:
            return items, err
        snip, err = ask_text(
            runner,
            root,
            aid,
            f"For evidence item {idx} in {path}:{line}, what snippet best supports the answer? Reply with just the snippet text, or NONE if unknown.",
            timeout,
            args,
        )
        if err:
            return items, err
        items.append([one_line(path, caps["path"]), line, "" if snip.upper() == "NONE" else one_line(snip, caps["snip"])])
    return items, None


def compact_fail(msg: str) -> dict[str, Any]:
    return {"a": "fail: runner error", "u": one_line(msg or "local runner failed", 220), "c": []}


def compact_ok(
    state: dict[str, Any],
    caps: dict[str, int],
    answer: str,
    ev: list[list[Any]],
    unc: str,
    nxt: str,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "a": one_line(answer, caps["a"]) or "fail: empty answer",
        "e": ev[:MAX_E],
        "c": tool_summaries(state, caps),
    }
    if unc and unc.upper() != "NONE":
        out["u"] = one_line(unc, caps["u"])
    if nxt and nxt.upper() != "NONE":
        out["n"] = one_line(nxt, caps["n"])
    if out["a"] == "fail: empty answer" and "u" not in out:
        out["u"] = "empty answer"
    return out


def run_probe(args: argparse.Namespace) -> int:
    root = repo_root(args.workspace)
    runner = tool_agent_script()
    if not runner.exists():
        fail(f"missing bundled runner: {runner}")
    req = req_from_args(args)
    start, err = start_probe(runner, root, req, args)
    if err or not start:
        print(minjson(compact_fail(err)))
        return 1
    aid = str(start.get("id") or "")
    if not aid:
        print(minjson(compact_fail("runner did not return agent id")))
        return 1
    path = agent_path(root, aid)
    log = log_path(root, aid)
    meta: dict[str, Any] | None = None
    out: dict[str, Any]
    rc = 0
    try:
        emit_progress(args, f"[tool_probe] started agent={aid}")
        turn, err = wait_turn(runner, root, aid, args.timeout, args, include_output=False)
        if err:
            out = compact_fail(err)
            rc = 1
        else:
            bad = check_turn(turn)
            if bad:
                out = compact_fail(bad)
                rc = 1
            else:
                answer, err = ask_text(
                    runner,
                    root,
                    aid,
                    "Answer the original question directly. Reply with just the answer text.",
                    args.timeout,
                    args,
                )
                if err:
                    out = compact_fail(err)
                    rc = 1
                else:
                    state = read_state(path)
                    caps = out_caps(state)
                    ev, err = gather_evidence(runner, root, aid, req["lim"], args.timeout, caps, args)
                    if err:
                        out = compact_fail(err)
                        rc = 1
                    else:
                        unc, err = ask_text(
                            runner,
                            root,
                            aid,
                            "If there is a material remaining uncertainty, state it in one short sentence. Otherwise reply exactly NONE.",
                            args.timeout,
                            args,
                        )
                        if err:
                            out = compact_fail(err)
                            rc = 1
                        else:
                            nxt, err = ask_text(
                                runner,
                                root,
                                aid,
                                "If one narrow next probe would reduce uncertainty, state it in one short sentence. Otherwise reply exactly NONE.",
                                args.timeout,
                                args,
                            )
                            if err:
                                out = compact_fail(err)
                                rc = 1
                            else:
                                out = compact_ok(state, caps, answer, ev, unc, nxt)
                                if args.meta:
                                    md = state.get("response_metadata") or {}
                                    use = md.get("usage") or {}
                                    meta = {
                                        "id": aid,
                                        "tt": use.get("total_tokens", 0),
                                        "sec": None,
                                        "tc": md.get("tool_call_count", 0),
                                        "log": str(log),
                                        "state": str(path),
                                    }
        if args.meta:
            out["_"] = meta or {"id": aid, "log": None, "state": None}
        print(minjson(out))
        return rc
    finally:
        unlink_if_exists(path)
        unlink_if_exists(log)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-q", "--question", help="Information wanted.")
    parser.add_argument("-c", "--command", help="Suggested command or probe.")
    parser.add_argument("-p", "--path", action="append", help="Path hint. Repeat as needed.")
    parser.add_argument("-o", "--mode", default="ro")
    parser.add_argument("-lim", "--limit", type=int, default=3, help="Max evidence items, 0-8.")
    parser.add_argument("--workspace", help="Workspace root. Defaults to git root or cwd.")
    parser.add_argument("--reasoning-effort", default="omit")
    parser.add_argument("--max-tool-rounds", type=int, default=6)
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=None,
        help="Completion token budget passed to the bundled runner. Omit to use the runner's smart default.",
    )
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--meta", action="store_true", help="Append _ run metadata.")
    parser.add_argument(
        "--progress",
        choices=["auto", "never", "always"],
        default="auto",
        help="Emit stderr progress heartbeats while waiting. Default: auto (TTY only).",
    )
    parser.add_argument(
        "--progress-interval",
        type=int,
        default=20,
        help="Seconds between stderr progress heartbeats while a turn is still running. Default: 20.",
    )
    return run_probe(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
