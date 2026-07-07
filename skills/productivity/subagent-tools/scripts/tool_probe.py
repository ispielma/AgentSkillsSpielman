#!/usr/bin/env python3
"""Run a compact local-agent tool probe and emit short-key JSON."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


PROMPT = """You are a local tool wrapper for Codex. Use tools to answer the request.
Return field lines only. No markdown. No prose.
Lines: a:<answer>; e:<path>:<line> <snippet>; u:<uncertainty>; n:<next>; c:<tool>.
Rules: a<=280 chars. e<=lim lines. snippet<=160 chars. Omit empty u/n.
Good e: e:path.py:12 specific line claim. Bad e: path.py:12 claim.
Good c: c:read_file path.py. Bad c: read_file path.py.
Request:"""


MAX_A = 280
MAX_U = 220
MAX_N = 160
MAX_C = 6
MAX_E = 8
MAX_SNIP = 160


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


def fail(message: str) -> None:
    print(minjson({"a": "fail: args", "u": message, "c": []}))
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


def request_from_args(args: argparse.Namespace) -> dict[str, Any]:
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


def build_message(request: dict[str, Any]) -> str:
    request.setdefault("lim", 3)
    lines = [f"q:{request['q']}"]
    if request.get("c"):
        lines.append(f"c:{request['c']}")
    for path in request.get("p") or []:
        lines.append(f"p:{path}")
    lines.append(f"o:{request.get('o', 'ro')}")
    lines.append(f"lim:{request['lim']}")
    return f"{PROMPT}\n" + "\n".join(lines)


def one_line(value: Any, limit: int) -> str:
    text = "" if value is None else str(value)
    return " ".join(text.split())[:limit]


def tail_line(value: Any, limit: int) -> str:
    text = "" if value is None else str(value)
    return " ".join(text[-limit:].split())


def as_string_list(value: Any, limit: int) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        items = value
    else:
        items = [value]
    return [one_line(item, 160) for item in items[:limit] if one_line(item, 160)]


def normalize_evidence(value: Any, limit: int) -> list[list[Any]]:
    if not isinstance(value, list):
        return []
    evidence: list[list[Any]] = []
    for item in value[:limit]:
        if isinstance(item, dict):
            path = item.get("path") or item.get("p") or ""
            line = item.get("line") or item.get("l") or 0
            snippet = item.get("snippet") or item.get("s") or ""
        elif isinstance(item, (list, tuple)) and len(item) >= 3:
            path, line, snippet = item[0], item[1], item[2]
        else:
            continue
        try:
            line_value = int(line or 0)
        except (TypeError, ValueError):
            line_value = 0
        evidence.append([one_line(path, 220), line_value, one_line(snippet, MAX_SNIP)])
    return evidence


def parse_evidence_line(value: str) -> list[Any] | None:
    path_part, sep, rest = value.partition(":")
    if not sep:
        return None
    line_part, _, snippet = rest.partition(" ")
    match = re.match(r"\d+", line_part)
    if not match:
        return None
    line_value = int(match.group(0))
    return [one_line(path_part, 220), line_value, one_line(snippet, MAX_SNIP)]


def normalize_answer(value: dict[str, Any], limit: int) -> dict[str, Any]:
    out: dict[str, Any] = {
        "a": one_line(value.get("a") or value.get("answer") or "", MAX_A),
        "e": normalize_evidence(value.get("e"), limit),
        "c": as_string_list(value.get("c"), MAX_C),
    }
    uncertainty = one_line(value.get("u"), MAX_U)
    next_probe = one_line(value.get("n"), MAX_N)
    if uncertainty:
        out["u"] = uncertainty
    if next_probe:
        out["n"] = next_probe
    if not out["a"]:
        out["a"] = "fail: empty answer"
        out["u"] = out.get("u") or "local output lacked a"
    return out


def parse_line_protocol(text: str, limit: int) -> dict[str, Any] | None:
    fields: dict[str, Any] = {"e": [], "c": []}
    normalized = re.sub(r"(?<=[.;!?])([aeunc]):", r"\n\1:", text)
    normalized = re.sub(r"\s([aeunc]):(?=\S)", r"\n\1:", normalized)
    for raw_line in normalized.splitlines():
        line = raw_line.strip().strip("`")
        if len(line) < 2 or line[1] != ":" or line[0] not in {"a", "e", "u", "n", "c"}:
            continue
        key = line[0]
        value = line[2:].strip()
        if key in {"a", "u", "n"}:
            fields[key] = value
            continue
        if key == "e":
            parsed_line = parse_evidence_line(value)
            if parsed_line:
                fields["e"].append(parsed_line)
                continue
            if value and value.lower() != "none":
                fields.setdefault("u", f"unparsed evidence: {one_line(value, 120)}")
        elif key == "c":
            if value and value.lower() != "none":
                fields["c"].append(value)
    if not any(key in fields for key in ("a", "u", "n")) and not fields["e"] and not fields["c"]:
        return None
    return normalize_answer(fields, limit)


def extract_answer(text: str, limit: int) -> dict[str, Any]:
    text = text.strip()
    if not text:
        return {"a": "fail: empty local-agent output", "u": "empty output"}
    parsed = parse_line_protocol(text, limit)
    if parsed:
        return parsed
    return {"a": text[:280], "u": "unparsed output"}


def compact_result(run: dict[str, Any], limit: int) -> dict[str, Any]:
    if run.get("status") != "completed":
        return {
            "a": f"fail: {run.get('status')}",
            "u": run.get("error") or "local runner failed",
            "c": [],
        }
    answer = extract_answer(str(run.get("output") or ""), limit)
    return answer


def run_probe(args: argparse.Namespace) -> int:
    root = repo_root(args.workspace)
    runner = tool_agent_script()
    if not runner.exists():
        fail(f"missing bundled runner: {runner}")
    request = request_from_args(args)
    mode = request.get("o", "ro")
    tool_mode = "workspace-write" if mode == "ww" else "read-only"
    cmd = [
        sys.executable,
        str(runner),
        "run-task",
        "--workspace",
        str(root),
        "--agent-type",
        "explorer",
        "--tool-mode",
        tool_mode,
        "--reasoning-effort",
        args.reasoning_effort,
        "--max-tool-rounds",
        str(args.max_tool_rounds),
        "--json",
    ]
    if args.max_tokens is not None:
        cmd.extend(["--max-tokens", str(args.max_tokens)])
    message = build_message(request)
    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        delete=False,
        dir=str(root / ".subagent-tools") if (root / ".subagent-tools").exists() else None,
    ) as handle:
        handle.write(message)
        msg_path = handle.name
    try:
        cmd.extend(["--message-file", msg_path])
        proc = subprocess.run(cmd, cwd=root, text=True, capture_output=True, timeout=args.timeout)
    finally:
        Path(msg_path).unlink(missing_ok=True)
    if proc.returncode:
        out = {"a": "fail: runner error", "u": tail_line(proc.stderr or proc.stdout, 500), "c": []}
        if args.meta:
            out["_"] = {
                "rc": proc.returncode,
                "stderr": tail_line(proc.stderr, 300),
                "stdout": tail_line(proc.stdout, 300),
            }
        print(minjson(out))
        return proc.returncode
    try:
        run = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        out = {"a": "fail: runner emitted non-json", "u": str(exc), "c": []}
        if args.meta:
            out["_"] = {"stdout": tail_line(proc.stdout, 500), "stderr": tail_line(proc.stderr, 300)}
        print(minjson(out))
        return 1
    out = compact_result(run, request["lim"])
    if args.meta:
        out["_"] = {
            "id": run.get("id"),
            "tt": run.get("total_tokens", 0),
            "sec": run.get("wall_time_seconds", 0),
            "tc": run.get("tool_calls", 0),
            "log": run.get("log_path"),
            "state": run.get("state_path"),
        }
    print(minjson(out))
    return 0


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
    return run_probe(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
