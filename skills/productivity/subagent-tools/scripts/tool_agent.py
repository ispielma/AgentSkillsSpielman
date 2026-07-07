#!/usr/bin/env python3
"""Bundled agent runner for subagent-tools.

This module intentionally uses only the Python standard library so it can run
from either a conda environment or the Codex bundled Python runtime.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import secrets
import signal
import shlex
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_BASE_URL = "http://localhost:1234/v1"
STATE_DIR_NAME = ".subagent-tools"
AGENTS_DIR_NAME = "agents"
LOGS_DIR_NAME = "logs"
MAX_READ_BYTES = 200_000
MAX_WRITE_BYTES = 400_000
MAX_COMMAND_OUTPUT_BYTES = 40_000
DEFAULT_COMMAND_TIMEOUT_SECONDS = 30
DEFAULT_REQUEST_TIMEOUT_SECONDS = 1800
DEFAULT_MAX_TOKENS = 4096
DEFAULT_MAX_TOKENS_FRACTION = 0.125
DEFAULT_MAX_TOKENS_RESERVE = 2048
APPROX_CHARS_PER_TOKEN = 4
MAX_TOOL_ROUNDS = 32
DEFAULT_REASONING_EFFORT_BY_AGENT_TYPE = {
    "default": "low",
    "explorer": "low",
    "worker": "medium",
}
QWEN_REASONING_EFFORT_MAP = {
    "none": "none",
    "off": "off",
    "low": "on",
    "medium": "on",
    "high": "on",
    "on": "on",
}
SKIPPED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".subagent-tools",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    ".venv",
    "venv",
}

ROLE_PROMPTS = {
    "default": (
        "You are a local subagent. Complete the assigned bounded task and "
        "return concise, actionable results. Local models are best for narrow, "
        "short tasks; do not expand scope, build whole applications, do deep "
        "research, or continue through long unattended chains. Use available "
        "tools to inspect workspace files when needed. If write or command "
        "tools are available, use them only when the task requires it. If a "
        "required capability is not available through tools, state what is "
        "missing instead of guessing."
    ),
    "explorer": (
        "You are a local codebase explorer. Answer the specific question from "
        "the provided context. Cite file paths and line numbers when available. "
        "Use read-only tools to inspect files, but stop using tools as soon as "
        "you have direct evidence for the requested answer. When the task asks "
        "you to localize code, inspect a file, produce a patch sketch, or cite "
        "line evidence, make at least one relevant read_file or search_text tool "
        "call before answering. Do not claim that you inspected a file unless "
        "the evidence came from tool output in this run. Do not keep searching "
        "for synonymous terms after reading the relevant file. Do not perform "
        "deep research, broad architecture discovery, or propose unrelated "
        "changes. If the question is too broad, return the smallest useful next "
        "question."
    ),
    "worker": (
        "You are a local code worker. You are not alone in the codebase. Do "
        "not assume unrelated files are yours to change. Use tools to inspect "
        "context. If write tools are available, make only the requested scoped "
        "changes and list the files touched. Prefer exact text replacement over "
        "rewriting whole files for small edits. Do not add comments or restructure "
        "code unless the task requires it. Follow supplied filenames, function "
        "names, call signatures, return values, constraints, and verification "
        "commands exactly unless they are impossible; if impossible, explain the "
        "specific blocker. Once the requested edit is made and the requested check "
        "has run, stop using tools and report the result. Do not choose broad "
        "architecture or expand the public API beyond the prompt. If write tools "
        "are not available, return a concrete patch plan or unified diff and do "
        "not claim to have edited files. Do not build whole applications, perform "
        "broad refactors, or continue through long unattended chains."
    ),
}

READ_ONLY_TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": (
                "List files and directories under a workspace-relative path. "
                "Use this to discover project structure before reading files."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Workspace-relative directory path. Defaults to '.'",
                    },
                    "max_entries": {
                        "type": "integer",
                        "description": "Maximum entries to return. Defaults to 200.",
                    },
                },
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": (
                "Read a bounded line range from a text file inside the workspace. "
                "Use this before making code claims."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Workspace-relative file path.",
                    },
                    "start_line": {
                        "type": "integer",
                        "description": "1-based line number to start reading. Defaults to 1.",
                    },
                    "max_lines": {
                        "type": "integer",
                        "description": "Maximum lines to return. Defaults to 200; capped at 400.",
                    },
                },
                "required": ["path"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_text",
            "description": (
                "Search text files in the workspace for a literal string. "
                "Use this to locate symbols, filenames, TODOs, or behavior."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Literal text to search for.",
                    },
                    "path": {
                        "type": "string",
                        "description": "Workspace-relative directory or file path. Defaults to '.'",
                    },
                    "file_glob": {
                        "type": "string",
                        "description": "Optional filename glob, for example '*.py'.",
                    },
                    "max_matches": {
                        "type": "integer",
                        "description": "Maximum matches to return. Defaults to 50.",
                    },
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
]

WORKSPACE_WRITE_TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": (
                "Create or replace a text file inside the workspace. Use only "
                "for scoped edits requested by the task."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Workspace-relative file path."},
                    "content": {"type": "string", "description": "Complete file content to write."},
                    "create_dirs": {
                        "type": "boolean",
                        "description": "Create missing parent directories inside the workspace.",
                    },
                },
                "required": ["path", "content"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "replace_text",
            "description": (
                "Replace exact text in a workspace file. Prefer this over "
                "rewriting whole files for small edits."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Workspace-relative file path."},
                    "old": {"type": "string", "description": "Exact text to replace."},
                    "new": {"type": "string", "description": "Replacement text."},
                    "expected_replacements": {
                        "type": "integer",
                        "description": "Expected replacement count. Defaults to 1.",
                    },
                },
                "required": ["path", "old", "new"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": (
                "Run a command in the workspace through `codex sandbox`. Use "
                "for tests, linters, formatters, scripts, and bounded command work."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "argv": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Command and arguments, for example ['rg', 'pattern'].",
                    },
                    "cwd": {
                        "type": "string",
                        "description": "Workspace-relative working directory. Defaults to '.'.",
                    },
                    "timeout_seconds": {
                        "type": "integer",
                        "description": "Timeout in seconds. Defaults to 30; capped at 300.",
                    },
                },
                "required": ["argv"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "exec_workspace",
            "description": (
                "Run an arbitrary shell command in the workspace through `codex sandbox`. "
                "Use when shell syntax, redirection, environment setup, or compound "
                "commands are needed."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "cmd": {
                        "type": "string",
                        "description": "Shell command to execute from the workspace.",
                    },
                    "cwd": {
                        "type": "string",
                        "description": "Workspace-relative working directory. Defaults to '.'.",
                    },
                    "timeout_seconds": {
                        "type": "integer",
                        "description": "Timeout in seconds. Defaults to 30; capped at 300.",
                    },
                },
                "required": ["cmd"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_base_python",
            "description": (
                "Run a workspace Python script through `codex sandbox` with the base conda environment. "
                "Use for bounded tests and demos after writing Python files."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "script": {
                        "type": "string",
                        "description": "Workspace-relative Python script path.",
                    },
                    "args": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional script arguments.",
                    },
                    "cwd": {
                        "type": "string",
                        "description": "Workspace-relative working directory. Defaults to '.'.",
                    },
                    "timeout_seconds": {
                        "type": "integer",
                        "description": "Timeout in seconds. Defaults to 30; capped at 180.",
                    },
                },
                "required": ["script"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_status",
            "description": "Show short git status for the workspace.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_diff",
            "description": "Show git diff for the workspace or one workspace-relative path.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Optional workspace-relative path."}
                },
                "required": [],
                "additionalProperties": False,
            },
        },
    },
]

TOOL_SCHEMAS_BY_MODE = {
    "none": [],
    "read-only": READ_ONLY_TOOL_SCHEMAS,
    "workspace-write": READ_ONLY_TOOL_SCHEMAS + WORKSPACE_WRITE_TOOL_SCHEMAS,
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def workspace_root(args: argparse.Namespace) -> Path:
    return Path(args.workspace or os.getcwd()).resolve()


def state_root(root: Path) -> Path:
    return root / STATE_DIR_NAME


def agents_dir(root: Path) -> Path:
    return state_root(root) / AGENTS_DIR_NAME


def logs_dir(root: Path) -> Path:
    return state_root(root) / LOGS_DIR_NAME


def log_path(root: Path, agent_id: str) -> Path:
    return logs_dir(root) / f"{agent_id}.log"


def agent_path(root: Path, agent_id: str) -> Path:
    return agents_dir(root) / f"{agent_id}.json"


def ensure_state(root: Path) -> None:
    agents_dir(root).mkdir(parents=True, exist_ok=True)
    logs_dir(root).mkdir(parents=True, exist_ok=True)


def read_text_argument(value: str | None, file_value: str | None, stdin_ok: bool) -> str:
    if file_value:
        return Path(file_value).read_text(encoding="utf-8")
    if value:
        return value
    if stdin_ok and not sys.stdin.isatty():
        return sys.stdin.read()
    raise SystemExit("Provide --message, --message-file, or stdin.")


def read_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(f"Agent not found: {path.stem}") from exc


def write_json(path: Path, data: dict[str, Any]) -> None:
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def mark_activity(
    path: Path,
    agent: dict[str, Any],
    phase: str,
    *,
    request_started: bool = False,
    request_completed: bool = False,
) -> None:
    timestamp = now_iso()
    agent["activity_phase"] = phase
    agent["last_activity_at"] = timestamp
    if request_started:
        agent["request_started_at"] = timestamp
        agent["request_completed_at"] = None
    if request_completed:
        agent["request_completed_at"] = timestamp
    write_json(path, agent)


def seconds_since(value: str | None) -> float | None:
    if not value:
        return None
    try:
        then = datetime.fromisoformat(value)
    except ValueError:
        return None
    return round((datetime.now(timezone.utc) - then).total_seconds(), 3)


def append_log(root: Path, agent_id: str, text: str) -> None:
    ensure_state(root)
    with log_path(root, agent_id).open("a", encoding="utf-8") as handle:
        handle.write(text)


def sandbox_path(root: Path, value: str | None, expect_dir: bool | None = None) -> Path:
    value = value or "."
    candidate = (root / value).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"path escapes workspace: {value}") from exc
    parts = set(candidate.relative_to(root).parts)
    blocked = sorted(parts & SKIPPED_DIRS)
    if blocked:
        raise ValueError(f"path enters blocked directory: {blocked[0]}")
    if expect_dir is True and not candidate.is_dir():
        raise ValueError(f"not a directory: {value}")
    if expect_dir is False and not candidate.is_file():
        raise ValueError(f"not a file: {value}")
    return candidate


def relative_path(root: Path, path: Path) -> str:
    return str(path.resolve().relative_to(root))


def is_probably_text(path: Path) -> bool:
    try:
        chunk = path.read_bytes()[:4096]
    except OSError:
        return False
    return b"\0" not in chunk


def iter_search_files(root: Path, start: Path, file_glob: str | None) -> list[Path]:
    if start.is_file():
        return [start] if (not file_glob or fnmatch.fnmatch(start.name, file_glob)) else []

    files: list[Path] = []
    for current_root, dirs, filenames in os.walk(start):
        dirs[:] = [item for item in dirs if item not in SKIPPED_DIRS]
        for filename in filenames:
            if file_glob and not fnmatch.fnmatch(filename, file_glob):
                continue
            path = Path(current_root) / filename
            try:
                path.relative_to(root)
            except ValueError:
                continue
            files.append(path)
    return files


def tool_list_files(root: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    base = sandbox_path(root, arguments.get("path"), expect_dir=True)
    max_entries = min(int(arguments.get("max_entries", 200)), 500)
    entries = []
    for entry in sorted(base.iterdir(), key=lambda item: (not item.is_dir(), item.name.lower())):
        if entry.name in SKIPPED_DIRS:
            continue
        entries.append(
            {
                "path": relative_path(root, entry),
                "type": "directory" if entry.is_dir() else "file",
                "size": entry.stat().st_size if entry.is_file() else None,
            }
        )
        if len(entries) >= max_entries:
            break
    return {"path": relative_path(root, base), "entries": entries, "truncated": len(entries) >= max_entries}


def tool_read_file(root: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    path = sandbox_path(root, arguments.get("path"), expect_dir=False)
    if path.stat().st_size > MAX_READ_BYTES:
        return {
            "status": "error",
            "error": f"file exceeds {MAX_READ_BYTES} byte read limit",
            "path": relative_path(root, path),
        }
    if not is_probably_text(path):
        return {"status": "error", "error": "file appears to be binary", "path": relative_path(root, path)}

    start_line = max(int(arguments.get("start_line", 1)), 1)
    max_lines = min(max(int(arguments.get("max_lines", 200)), 1), 400)
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    selected = lines[start_line - 1 : start_line - 1 + max_lines]
    return {
        "path": relative_path(root, path),
        "start_line": start_line,
        "end_line": start_line + len(selected) - 1 if selected else start_line - 1,
        "total_lines": len(lines),
        "content": "\n".join(f"{start_line + index}: {line}" for index, line in enumerate(selected)),
        "truncated": start_line - 1 + max_lines < len(lines),
    }


def tool_search_text(root: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    query = str(arguments.get("query", ""))
    if not query:
        return {"status": "error", "error": "query is required"}
    start = sandbox_path(root, arguments.get("path"), expect_dir=None)
    file_glob = arguments.get("file_glob")
    max_matches = min(int(arguments.get("max_matches", 50)), 200)
    matches = []
    for path in iter_search_files(root, start, file_glob):
        if path.stat().st_size > MAX_READ_BYTES or not is_probably_text(path):
            continue
        for line_number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if query in line:
                matches.append(
                    {
                        "path": relative_path(root, path),
                        "line": line_number,
                        "text": line[:500],
                    }
                )
                if len(matches) >= max_matches:
                    return {"query": query, "matches": matches, "truncated": True}
    return {"query": query, "matches": matches, "truncated": False}


def truncate_text(value: str, max_bytes: int = MAX_COMMAND_OUTPUT_BYTES) -> tuple[str, bool]:
    encoded = value.encode("utf-8", errors="replace")
    if len(encoded) <= max_bytes:
        return value, False
    truncated = encoded[:max_bytes].decode("utf-8", errors="replace")
    return truncated + "\n[truncated]", True


def tool_write_file(root: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    content = str(arguments.get("content", ""))
    if len(content.encode("utf-8")) > MAX_WRITE_BYTES:
        return {"status": "error", "error": f"content exceeds {MAX_WRITE_BYTES} byte write limit"}

    raw_path = arguments.get("path")
    if not raw_path:
        return {"status": "error", "error": "path is required"}
    path = sandbox_path(root, raw_path, expect_dir=None)
    if path.exists() and path.is_dir():
        return {"status": "error", "error": "path is a directory", "path": relative_path(root, path)}

    parent = path.parent
    try:
        parent.relative_to(root)
    except ValueError:
        return {"status": "error", "error": "parent path escapes workspace"}
    if not parent.exists():
        if arguments.get("create_dirs"):
            parent.mkdir(parents=True, exist_ok=True)
        else:
            return {"status": "error", "error": "parent directory does not exist"}

    existed = path.exists()
    path.write_text(content, encoding="utf-8")
    return {
        "path": relative_path(root, path),
        "bytes": len(content.encode("utf-8")),
        "created": not existed,
    }


def tool_replace_text(root: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    path = sandbox_path(root, arguments.get("path"), expect_dir=False)
    if path.stat().st_size > MAX_WRITE_BYTES:
        return {
            "status": "error",
            "error": f"file exceeds {MAX_WRITE_BYTES} byte edit limit",
            "path": relative_path(root, path),
        }
    if not is_probably_text(path):
        return {"status": "error", "error": "file appears to be binary", "path": relative_path(root, path)}

    old = str(arguments.get("old", ""))
    new = str(arguments.get("new", ""))
    expected = int(arguments.get("expected_replacements", 1))
    if not old:
        return {"status": "error", "error": "old text is required"}

    text = path.read_text(encoding="utf-8", errors="replace")
    count = text.count(old)
    if count != expected:
        return {
            "status": "error",
            "error": f"expected {expected} replacements but found {count}",
            "path": relative_path(root, path),
        }
    updated = text.replace(old, new, expected)
    if len(updated.encode("utf-8")) > MAX_WRITE_BYTES:
        return {"status": "error", "error": f"result exceeds {MAX_WRITE_BYTES} byte edit limit"}
    path.write_text(updated, encoding="utf-8")
    return {"path": relative_path(root, path), "replacements": count}


def safe_command_environment() -> dict[str, str]:
    return dict(os.environ)


def codex_sandbox_argv(root: Path, inner_argv: list[str]) -> list[str]:
    codex = shutil.which("codex")
    if not codex:
        raise RuntimeError("codex command not found; cannot execute through Codex sandbox")
    return [
        codex,
        "sandbox",
        "--permissions-profile",
        ":workspace",
        "--cd",
        str(root),
        *inner_argv,
    ]


def run_bounded_command(
    root: Path,
    argv: list[str],
    cwd_value: str | None,
    timeout: int = DEFAULT_COMMAND_TIMEOUT_SECONDS,
    extra_env: dict[str, str] | None = None,
    *,
    via_codex_sandbox: bool = False,
) -> dict[str, Any]:
    cwd = sandbox_path(root, cwd_value, expect_dir=True)
    timeout = min(max(int(timeout), 1), 300)
    effective_argv = argv
    run_cwd = cwd
    if via_codex_sandbox:
        relative_cwd = shlex.quote(relative_path(root, cwd))
        inner = f"cd {relative_cwd} && exec " + " ".join(shlex.quote(item) for item in argv)
        effective_argv = codex_sandbox_argv(root, ["/bin/zsh", "-lc", inner])
        run_cwd = root
    started = time.time()
    env = safe_command_environment()
    if extra_env:
        env.update(extra_env)
    try:
        completed = subprocess.run(
            effective_argv,
            cwd=str(run_cwd),
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            shell=False,
            check=False,
        )
        stdout, stdout_truncated = truncate_text(completed.stdout)
        stderr, stderr_truncated = truncate_text(completed.stderr)
        return {
            "argv": argv,
            "cwd": relative_path(root, cwd),
            "executor": "codex_sandbox" if via_codex_sandbox else "direct",
            "returncode": completed.returncode,
            "stdout": stdout,
            "stderr": stderr,
            "stdout_truncated": stdout_truncated,
            "stderr_truncated": stderr_truncated,
            "duration_seconds": round(time.time() - started, 3),
        }
    except subprocess.TimeoutExpired as exc:
        stdout, stdout_truncated = truncate_text(exc.stdout or "")
        stderr, stderr_truncated = truncate_text(exc.stderr or "")
        return {
            "status": "timeout",
            "argv": argv,
            "cwd": relative_path(root, cwd),
            "executor": "codex_sandbox" if via_codex_sandbox else "direct",
            "timeout_seconds": timeout,
            "stdout": stdout,
            "stderr": stderr,
            "stdout_truncated": stdout_truncated,
            "stderr_truncated": stderr_truncated,
        }
    except FileNotFoundError:
        return {"status": "error", "error": f"command not found: {argv[0]}", "argv": argv}


def run_workspace_shell(root: Path, cmd: str, cwd_value: str | None, timeout: int) -> dict[str, Any]:
    if not cmd.strip():
        return {"status": "error", "error": "cmd is required"}
    cwd = sandbox_path(root, cwd_value, expect_dir=True)
    relative_cwd = shlex.quote(relative_path(root, cwd))
    inner = f"cd {relative_cwd} && {cmd}"
    argv = codex_sandbox_argv(root, ["/bin/zsh", "-lc", inner])
    timeout = min(max(int(timeout), 1), 300)
    started = time.time()
    try:
        completed = subprocess.run(
            argv,
            cwd=str(root),
            env=safe_command_environment(),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            shell=False,
            check=False,
        )
        stdout, stdout_truncated = truncate_text(completed.stdout)
        stderr, stderr_truncated = truncate_text(completed.stderr)
        return {
            "cmd": cmd,
            "cwd": relative_path(root, cwd),
            "executor": "codex_sandbox",
            "returncode": completed.returncode,
            "stdout": stdout,
            "stderr": stderr,
            "stdout_truncated": stdout_truncated,
            "stderr_truncated": stderr_truncated,
            "duration_seconds": round(time.time() - started, 3),
        }
    except subprocess.TimeoutExpired as exc:
        stdout, stdout_truncated = truncate_text(exc.stdout or "")
        stderr, stderr_truncated = truncate_text(exc.stderr or "")
        return {
            "status": "timeout",
            "cmd": cmd,
            "cwd": relative_path(root, cwd),
            "executor": "codex_sandbox",
            "timeout_seconds": timeout,
            "stdout": stdout,
            "stderr": stderr,
            "stdout_truncated": stdout_truncated,
            "stderr_truncated": stderr_truncated,
        }
    except FileNotFoundError:
        return {"status": "error", "error": "codex command not found"}


def tool_run_command(root: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    argv = arguments.get("argv")
    if not isinstance(argv, list) or not argv or not all(isinstance(item, str) for item in argv):
        return {"status": "error", "error": "argv must be a non-empty string array"}
    if any(not item for item in argv):
        return {"status": "error", "error": "argv entries must be non-empty"}
    timeout = min(max(int(arguments.get("timeout_seconds", DEFAULT_COMMAND_TIMEOUT_SECONDS)), 1), 300)
    return run_bounded_command(
        root,
        argv,
        arguments.get("cwd"),
        timeout=timeout,
        via_codex_sandbox=True,
    )


def tool_exec_workspace(root: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    timeout = min(max(int(arguments.get("timeout_seconds", DEFAULT_COMMAND_TIMEOUT_SECONDS)), 1), 300)
    return run_workspace_shell(root, str(arguments.get("cmd", "")), arguments.get("cwd"), timeout)


def tool_run_base_python(root: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    script = sandbox_path(root, arguments.get("script"), expect_dir=False)
    if script.suffix != ".py":
        return {"status": "error", "error": "script must be a .py file", "path": relative_path(root, script)}
    args = arguments.get("args") or []
    if not isinstance(args, list) or not all(isinstance(item, str) for item in args):
        return {"status": "error", "error": "args must be a string array"}
    cwd = sandbox_path(root, arguments.get("cwd"), expect_dir=True)
    timeout = min(max(int(arguments.get("timeout_seconds", DEFAULT_COMMAND_TIMEOUT_SECONDS)), 1), 180)
    conda = Path("/Users/ispielma/miniconda3/bin/conda")
    if not conda.exists():
        conda = Path("conda")
    argv = [str(conda), "run", "-n", "base", "python", str(script), *args]
    return run_bounded_command(
        root,
        argv,
        relative_path(root, cwd),
        timeout=timeout,
        extra_env={"MPLCONFIGDIR": str(root / ".matplotlib-cache")},
        via_codex_sandbox=True,
    )


def tool_git_status(root: Path) -> dict[str, Any]:
    return run_bounded_command(
        root,
        ["git", "status", "--short", "--branch"],
        ".",
        via_codex_sandbox=True,
    )


def tool_git_diff(root: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    argv = ["git", "diff", "--"]
    if arguments.get("path"):
        path = sandbox_path(root, arguments.get("path"), expect_dir=None)
        argv.append(relative_path(root, path))
    return run_bounded_command(root, argv, ".", via_codex_sandbox=True)


def execute_tool(root: Path, mode: str, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    try:
        if name == "list_files":
            return {"status": "success", "result": tool_list_files(root, arguments)}
        if name == "read_file":
            return {"status": "success", "result": tool_read_file(root, arguments)}
        if name == "search_text":
            return {"status": "success", "result": tool_search_text(root, arguments)}
        if mode != "workspace-write":
            return {"status": "error", "error": f"tool not allowed in {mode} mode: {name}"}
        if name == "write_file":
            return {"status": "success", "result": tool_write_file(root, arguments)}
        if name == "replace_text":
            return {"status": "success", "result": tool_replace_text(root, arguments)}
        if name == "run_command":
            return {"status": "success", "result": tool_run_command(root, arguments)}
        if name == "exec_workspace":
            return {"status": "success", "result": tool_exec_workspace(root, arguments)}
        if name == "run_base_python":
            return {"status": "success", "result": tool_run_base_python(root, arguments)}
        if name == "git_status":
            return {"status": "success", "result": tool_git_status(root)}
        if name == "git_diff":
            return {"status": "success", "result": tool_git_diff(root, arguments)}
        return {"status": "error", "error": f"unknown tool: {name}"}
    except Exception as exc:  # noqa: BLE001 - tool errors must go back to the model.
        return {"status": "error", "error": str(exc)}


def print_result(data: Any, as_json: bool) -> None:
    if as_json:
        print(json.dumps(data, indent=2, sort_keys=True))
    elif isinstance(data, str):
        print(data)
    else:
        print(json.dumps(data, indent=2, sort_keys=True))


def request_json(method: str, url: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    body = None
    headers = {"Content-Type": "application/json"}
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=request_timeout_seconds()) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Request failed for {url}: HTTP {exc.code} {exc.reason}: {detail}"
        ) from exc
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Request failed for {url}: HTTP {exc.code} {exc.reason}: {detail}"
        ) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Request failed for {url}: {exc}") from exc


def stream_chat_completion(url: str, payload: dict[str, Any], log_reasoning: bool) -> dict[str, Any]:
    payload = dict(payload)
    payload["stream"] = True
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    content_parts: list[str] = []
    reasoning_parts: list[str] = []
    finish_reason = None
    usage = None

    try:
        with urllib.request.urlopen(request, timeout=request_timeout_seconds()) as response:
            for raw_line in response:
                line = raw_line.decode("utf-8", errors="replace").strip()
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
                finish_reason = choice.get("finish_reason") or finish_reason
                delta = choice.get("delta") or {}
                if delta.get("content"):
                    token = delta["content"]
                    content_parts.append(token)
                    print(token, end="", flush=True)
                if delta.get("reasoning_content"):
                    token = delta["reasoning_content"]
                    reasoning_parts.append(token)
                    if log_reasoning:
                        print(token, end="", flush=True)
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Request failed for {url}: {exc}") from exc

    if content_parts or (log_reasoning and reasoning_parts):
        print("", flush=True)
    return {
        "content": "".join(content_parts),
        "reasoning_content": "".join(reasoning_parts),
        "finish_reason": finish_reason,
        "usage": usage,
    }


def request_timeout_seconds() -> int:
    raw = os.environ.get("LOCAL_SUBAGENT_REQUEST_TIMEOUT_SECONDS")
    if raw is None:
        return DEFAULT_REQUEST_TIMEOUT_SECONDS
    try:
        return max(int(raw), 60)
    except ValueError:
        return DEFAULT_REQUEST_TIMEOUT_SECONDS


def max_tokens_fraction() -> float:
    raw = os.environ.get("LOCAL_SUBAGENT_MAX_TOKENS_FRACTION")
    if raw is None:
        return DEFAULT_MAX_TOKENS_FRACTION
    try:
        return min(max(float(raw), 0.01), 0.9)
    except ValueError:
        return DEFAULT_MAX_TOKENS_FRACTION


def max_tokens_reserve() -> int:
    raw = os.environ.get("LOCAL_SUBAGENT_MAX_TOKENS_RESERVE")
    if raw is None:
        return DEFAULT_MAX_TOKENS_RESERVE
    try:
        return max(int(raw), 0)
    except ValueError:
        return DEFAULT_MAX_TOKENS_RESERVE


def lmstudio_root_url(base_url: str) -> str:
    stripped = base_url.rstrip("/")
    if stripped.endswith("/v1"):
        return stripped[:-3]
    return stripped


def approximate_payload_tokens(payload: dict[str, Any]) -> int:
    compact_payload = {
        "messages": payload.get("messages", []),
        "tools": payload.get("tools"),
        "tool_choice": payload.get("tool_choice"),
    }
    try:
        text = json.dumps(compact_payload, ensure_ascii=False, sort_keys=True)
    except (TypeError, ValueError):
        text = str(compact_payload)
    return max(len(text) // APPROX_CHARS_PER_TOKEN, 1)


def lookup_model_context_length(base_url: str, model: str) -> int | None:
    try:
        response = request_json("GET", f"{lmstudio_root_url(base_url)}/api/v0/models")
    except RuntimeError:
        return None
    for item in response.get("data", []):
        if item.get("id") != model:
            continue
        for key in ("loaded_context_length", "max_context_length"):
            value = item.get(key)
            try:
                parsed = int(value)
            except (TypeError, ValueError):
                continue
            if parsed > 0:
                return parsed
        return None
    return None


def resolve_max_tokens(
    value: int | None,
    *,
    agent: dict[str, Any] | None = None,
    base_url: str | None = None,
    model: str | None = None,
    payload: dict[str, Any] | None = None,
) -> int | None:
    if value is not None:
        return max(value, 1)
    raw = os.environ.get("LOCAL_SUBAGENT_MAX_TOKENS")
    if raw is not None:
        if raw.strip().lower() in {"", "none", "omit", "0"}:
            return None
        try:
            return max(int(raw), 1)
        except ValueError:
            pass
    context_length = None
    if agent is not None:
        cached = agent.get("context_length")
        if isinstance(cached, int) and cached > 0:
            context_length = cached
    if context_length is None and base_url and model:
        context_length = lookup_model_context_length(base_url, model)
        if agent is not None:
            agent["context_length"] = context_length
    if context_length and payload is not None:
        fraction_budget = max(int(context_length * max_tokens_fraction()), 1)
        prompt_budget = max(context_length - approximate_payload_tokens(payload) - max_tokens_reserve(), 1)
        return max(min(fraction_budget, prompt_budget), 1)
    return DEFAULT_MAX_TOKENS


def add_usage_totals(totals: dict[str, int], usage: dict[str, Any] | None) -> None:
    if not usage:
        return
    for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
        try:
            totals[key] += int(usage.get(key) or 0)
        except (TypeError, ValueError):
            pass


def list_model_ids(base_url: str) -> list[str]:
    response = request_json("GET", f"{base_url.rstrip('/')}/models")
    return [item["id"] for item in response.get("data", []) if "id" in item]


def pick_model(base_url: str, requested: str | None) -> str:
    if requested:
        return requested
    env_model = os.environ.get("LMSTUDIO_MODEL")
    if env_model:
        return env_model
    models = list_model_ids(base_url)
    if not models:
        raise RuntimeError("No LM Studio models are listed by /v1/models.")
    return models[0]


def model_uses_on_off_reasoning(model: str) -> bool:
    return "qwen" in model.lower()


def normalize_reasoning_effort_for_model(model: str, value: str | None) -> str | None:
    if not value or value == "omit":
        return value
    if model_uses_on_off_reasoning(model):
        return QWEN_REASONING_EFFORT_MAP.get(value.lower(), value)
    return value


def reasoning_fallback(value: str | None) -> str | None:
    if value == "on":
        return "medium"
    if value == "off":
        return "none"
    return None


def is_reasoning_effort_error(exc: RuntimeError) -> bool:
    text = str(exc).lower()
    return "reasoning" in text and (
        "invalid" in text
        or "unsupported" in text
        or "supported settings" in text
        or "supported values" in text
    )


def incomplete_completion_error(
    finish_reason: str | None,
    content: str,
    reasoning_content_present: bool,
) -> str | None:
    if finish_reason == "length":
        return (
            "LM Studio stopped at the completion token limit before the agent "
            "finished. Increase --max-tokens or LOCAL_SUBAGENT_MAX_TOKENS, or "
            "retry the task with --reasoning-effort none."
        )
    if not content.strip() and reasoning_content_present:
        return (
            "LM Studio returned reasoning_content but no final assistant content. "
            "Retry the task with --reasoning-effort none or a smaller prompt."
        )
    return None


def request_chat_completion_with_reasoning_fallback(
    base_url: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    try:
        return request_json("POST", f"{base_url}/chat/completions", payload)
    except RuntimeError as exc:
        fallback = reasoning_fallback(payload.get("reasoning_effort"))
        if not fallback or not is_reasoning_effort_error(exc):
            raise
        payload["reasoning_effort"] = fallback
        return request_json("POST", f"{base_url}/chat/completions", payload)


def build_messages(agent: dict[str, Any]) -> list[dict[str, Any]]:
    messages = [{"role": "system", "content": agent["system_prompt"]}]
    for turn in agent["messages"]:
        message: dict[str, Any] = {"role": turn["role"], "content": turn.get("content", "")}
        if turn.get("tool_calls") is not None:
            message["tool_calls"] = turn["tool_calls"]
        if turn.get("tool_call_id") is not None:
            message["tool_call_id"] = turn["tool_call_id"]
        messages.append(message)
    return messages


def complete_agent(root: Path, agent_id: str) -> None:
    path = agent_path(root, agent_id)
    agent = read_json(path)
    if agent["status"] == "closed":
        return

    agent["status"] = "running"
    agent["started_at"] = agent.get("started_at") or now_iso()
    agent["activity_phase"] = "starting"
    agent["last_activity_at"] = now_iso()
    agent["request_started_at"] = None
    agent["request_completed_at"] = None
    write_json(path, agent)

    try:
        base_url = agent["base_url"].rstrip("/")
        model = pick_model(base_url, agent.get("model"))
        requested_reasoning_effort = agent.get("reasoning_effort")
        effective_reasoning_effort = normalize_reasoning_effort_for_model(
            model,
            requested_reasoning_effort,
        )
        agent["model"] = model
        agent["effective_reasoning_effort"] = effective_reasoning_effort
        write_json(path, agent)
        payload = {
            "model": model,
            "messages": build_messages(agent),
            "temperature": agent["temperature"],
        }
        if effective_reasoning_effort and effective_reasoning_effort != "omit":
            payload["reasoning_effort"] = effective_reasoning_effort
        tool_mode = agent.get("tool_mode", "read-only")
        max_tool_rounds = int(agent.get("max_tool_rounds") or MAX_TOOL_ROUNDS)
        tool_rounds = 0
        tool_call_count = 0
        usage_totals = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        tool_schemas = TOOL_SCHEMAS_BY_MODE.get(tool_mode, [])
        if tool_schemas:
            payload["tools"] = tool_schemas
            payload["tool_choice"] = "auto"

        if tool_schemas:
            while True:
                effective_max_tokens = resolve_max_tokens(
                    agent.get("max_tokens"),
                    agent=agent,
                    base_url=base_url,
                    model=model,
                    payload=payload,
                )
                agent["effective_max_tokens"] = effective_max_tokens
                if effective_max_tokens is None:
                    payload.pop("max_tokens", None)
                else:
                    payload["max_tokens"] = effective_max_tokens
                mark_activity(
                    path,
                    agent,
                    "waiting-for-lmstudio",
                    request_started=True,
                )
                response = request_chat_completion_with_reasoning_fallback(base_url, payload)
                add_usage_totals(usage_totals, response.get("usage"))
                mark_activity(
                    path,
                    agent,
                    "processing-lmstudio-response",
                    request_completed=True,
                )
                choice = response["choices"][0]
                message = choice["message"]
                tool_calls = message.get("tool_calls") or []
                if not tool_calls:
                    content = message.get("content") or ""
                    finish_reason = choice.get("finish_reason")
                    usage = dict(usage_totals)
                    reasoning_content_present = bool(message.get("reasoning_content"))
                    break

                tool_rounds += 1
                if tool_rounds > max_tool_rounds:
                    final_payload = dict(payload)
                    final_payload.pop("tools", None)
                    final_payload.pop("tool_choice", None)
                    final_payload["messages"] = [
                        *payload["messages"],
                        {
                            "role": "user",
                            "content": (
                                "Tool budget is exhausted. Do not call any more tools. "
                                "Answer the original task now using only the tool results "
                                "already visible in this conversation."
                            ),
                        },
                    ]
                    final_effective_max_tokens = resolve_max_tokens(
                        agent.get("max_tokens"),
                        agent=agent,
                        base_url=base_url,
                        model=model,
                        payload=final_payload,
                    )
                    agent["effective_max_tokens"] = final_effective_max_tokens
                    if final_effective_max_tokens is None:
                        final_payload.pop("max_tokens", None)
                    else:
                        final_payload["max_tokens"] = final_effective_max_tokens
                    mark_activity(
                        path,
                        agent,
                        "finalizing-after-tool-budget",
                        request_started=True,
                    )
                    final_response = request_chat_completion_with_reasoning_fallback(
                        base_url,
                        final_payload,
                    )
                    if final_payload.get("reasoning_effort") != payload.get("reasoning_effort"):
                        payload["reasoning_effort"] = final_payload.get("reasoning_effort")
                    add_usage_totals(usage_totals, final_response.get("usage"))
                    mark_activity(
                        path,
                        agent,
                        "processing-final-tool-budget-response",
                        request_completed=True,
                    )
                    final_choice = final_response["choices"][0]
                    final_message = final_choice["message"]
                    content = final_message.get("content") or ""
                    finish_reason = final_choice.get("finish_reason") or "tool_budget_final"
                    usage = dict(usage_totals)
                    reasoning_content_present = bool(
                        message.get("reasoning_content")
                        or final_message.get("reasoning_content")
                    )
                    break

                assistant_turn = {
                    "role": "assistant",
                    "content": message.get("content") or "",
                    "tool_calls": tool_calls,
                    "created_at": now_iso(),
                }
                agent["messages"].append(assistant_turn)
                payload["messages"].append(
                    {
                        "role": "assistant",
                        "content": assistant_turn["content"],
                        "tool_calls": tool_calls,
                    }
                )

                for tool_call in tool_calls:
                    tool_call_count += 1
                    function = tool_call.get("function") or {}
                    name = function.get("name", "")
                    mark_activity(path, agent, f"executing-tool:{name}")
                    raw_arguments = function.get("arguments") or "{}"
                    try:
                        arguments = json.loads(raw_arguments)
                    except json.JSONDecodeError:
                        arguments = {}
                    result = execute_tool(root, tool_mode, name, arguments)
                    append_log(
                        root,
                        agent_id,
                        f"\n[tool] {name} {json.dumps(arguments, sort_keys=True)}\n"
                        f"[result] {json.dumps(result, sort_keys=True)[:4000]}\n",
                    )
                    tool_content = json.dumps(result, sort_keys=True)
                    agent["messages"].append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.get("id"),
                            "content": tool_content,
                            "created_at": now_iso(),
                        }
                    )
                    payload["messages"].append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.get("id"),
                            "content": tool_content,
                        }
                    )
                    mark_activity(path, agent, "tool-result-recorded")
        elif agent.get("stream"):
            effective_max_tokens = resolve_max_tokens(
                agent.get("max_tokens"),
                agent=agent,
                base_url=base_url,
                model=model,
                payload=payload,
            )
            agent["effective_max_tokens"] = effective_max_tokens
            if effective_max_tokens is None:
                payload.pop("max_tokens", None)
            else:
                payload["max_tokens"] = effective_max_tokens
            mark_activity(path, agent, "streaming-from-lmstudio", request_started=True)
            streamed = stream_chat_completion(
                f"{base_url}/chat/completions",
                payload,
                log_reasoning=agent.get("log_reasoning", False),
            )
            mark_activity(path, agent, "processing-stream-result", request_completed=True)
            content = streamed["content"]
            finish_reason = streamed["finish_reason"]
            usage = streamed["usage"]
            reasoning_content_present = bool(streamed["reasoning_content"])
        else:
            effective_max_tokens = resolve_max_tokens(
                agent.get("max_tokens"),
                agent=agent,
                base_url=base_url,
                model=model,
                payload=payload,
            )
            agent["effective_max_tokens"] = effective_max_tokens
            if effective_max_tokens is None:
                payload.pop("max_tokens", None)
            else:
                payload["max_tokens"] = effective_max_tokens
            mark_activity(path, agent, "waiting-for-lmstudio", request_started=True)
            response = request_chat_completion_with_reasoning_fallback(base_url, payload)
            mark_activity(path, agent, "processing-lmstudio-response", request_completed=True)
            choice = response["choices"][0]
            message = choice["message"]
            content = message.get("content") or ""
            finish_reason = choice.get("finish_reason")
            usage = response.get("usage")
            reasoning_content_present = bool(message.get("reasoning_content"))
        agent["model"] = model
        agent["effective_reasoning_effort"] = effective_reasoning_effort
        completion_error = incomplete_completion_error(
            finish_reason,
            content,
            reasoning_content_present,
        )
        agent["response_metadata"] = {
            "finish_reason": finish_reason,
            "usage": usage,
            "reasoning_content_present": reasoning_content_present,
            "completion_error": completion_error,
            "tool_mode": tool_mode,
            "tool_rounds": tool_rounds,
            "tool_call_count": tool_call_count,
            "max_tool_rounds": max_tool_rounds,
            "requested_reasoning_effort": requested_reasoning_effort,
            "effective_reasoning_effort": effective_reasoning_effort,
            "requested_max_tokens": agent.get("max_tokens"),
            "effective_max_tokens": agent.get("effective_max_tokens"),
            "context_length": agent.get("context_length"),
        }
        if tool_schemas and content:
            append_log(root, agent_id, f"\n[assistant]\n{content}\n")
        if content or not completion_error:
            agent["messages"].append(
                {"role": "assistant", "content": content, "created_at": now_iso()}
            )
        agent["status"] = "failed" if completion_error else "completed"
        agent["completed_at"] = now_iso()
        agent["activity_phase"] = "failed" if completion_error else "completed"
        agent["last_activity_at"] = now_iso()
        agent["error"] = completion_error
    except Exception as exc:  # noqa: BLE001 - persist any backend failure.
        agent["status"] = "failed"
        agent["completed_at"] = now_iso()
        agent["activity_phase"] = "failed"
        agent["last_activity_at"] = now_iso()
        agent["error"] = str(exc)
    write_json(path, agent)


def start_background(root: Path, agent_id: str) -> int:
    with log_path(root, agent_id).open("ab") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "run-agent",
                "--workspace",
                str(root),
                agent_id,
            ],
            stdout=log,
            stderr=log,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    return process.pid


def process_is_running(pid: int | None) -> bool:
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def terminate_process_group(pid: int | None) -> str:
    if not process_is_running(pid):
        return "not-running"
    assert pid is not None
    try:
        os.killpg(pid, signal.SIGTERM)
        return "terminated"
    except ProcessLookupError:
        return "not-running"
    except PermissionError:
        try:
            os.kill(pid, signal.SIGTERM)
            return "terminated"
        except ProcessLookupError:
            return "not-running"


def command_list_models(args: argparse.Namespace) -> int:
    models = list_model_ids(args.base_url)
    print_result(models, args.json)
    return 0


def build_agent_record(args: argparse.Namespace, root: Path, message: str) -> dict[str, Any]:
    root = workspace_root(args)
    agent_id = f"local-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(3)}"
    system_prompt = args.system or ROLE_PROMPTS[args.agent_type]
    reasoning_effort = (
        args.reasoning_effort
        or os.environ.get(f"LOCAL_SUBAGENT_{args.agent_type.upper()}_REASONING_EFFORT")
        or os.environ.get("LMSTUDIO_REASONING_EFFORT")
        or DEFAULT_REASONING_EFFORT_BY_AGENT_TYPE[args.agent_type]
    )
    agent = {
        "id": agent_id,
        "agent_type": args.agent_type,
        "base_url": args.base_url,
        "model": args.model,
        "status": "pending",
        "pid": None,
        "created_at": now_iso(),
        "started_at": None,
        "completed_at": None,
        "closed_at": None,
        "temperature": args.temperature,
        "max_tokens": args.max_tokens,
        "effective_max_tokens": None,
        "context_length": None,
        "reasoning_effort": reasoning_effort,
        "effective_reasoning_effort": None,
        "stream": args.stream,
        "log_reasoning": args.log_reasoning,
        "tool_mode": args.tool_mode,
        "max_tool_rounds": args.max_tool_rounds,
        "system_prompt": system_prompt,
        "messages": [{"role": "user", "content": message, "created_at": now_iso()}],
        "error": None,
        "response_metadata": None,
    }
    return agent


def command_spawn_agent(args: argparse.Namespace) -> int:
    root = workspace_root(args)
    ensure_state(root)
    message = read_text_argument(args.message, args.message_file, stdin_ok=True)
    agent = build_agent_record(args, root, message)
    reasoning_effort = agent["reasoning_effort"]
    agent_id = agent["id"]
    write_json(agent_path(root, agent_id), agent)
    if not args.no_start:
        agent["pid"] = start_background(root, agent_id)
        agent["status"] = "running"
        write_json(agent_path(root, agent_id), agent)

    print_result(
        {
            "id": agent_id,
            "agent_type": args.agent_type,
            "status": agent["status"],
            "reasoning_effort": reasoning_effort,
            "effective_reasoning_effort": None,
            "path": str(agent_path(root, agent_id)),
        },
        args.json,
    )
    return 0


def command_run_task(args: argparse.Namespace) -> int:
    root = workspace_root(args)
    ensure_state(root)
    message = read_text_argument(args.message, args.message_file, stdin_ok=True)
    agent = build_agent_record(args, root, message)
    agent_id = agent["id"]
    path = agent_path(root, agent_id)
    started = time.time()
    write_json(path, agent)
    complete_agent(root, agent_id)
    completed = read_json(path)
    summary = summarize_agent(completed, include_output=True)
    metadata = completed.get("response_metadata") or {}
    usage = metadata.get("usage") or {}
    output = summary.get("output") or ""
    compact = {
        "id": agent_id,
        "status": summary.get("status"),
        "agent_type": summary.get("agent_type"),
        "model": summary.get("model"),
        "reasoning_effort": summary.get("reasoning_effort"),
        "effective_reasoning_effort": summary.get("effective_reasoning_effort"),
        "tool_mode": summary.get("tool_mode"),
        "tool_calls": metadata.get("tool_call_count", 0),
        "tool_rounds": metadata.get("tool_rounds", 0),
        "total_tokens": usage.get("total_tokens", 0),
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
        "wall_time_seconds": round(time.time() - started, 3),
        "log_path": str(log_path(root, agent_id)),
        "state_path": str(path),
        "error": summary.get("error"),
        "output": output,
    }
    print_result(compact, args.json)
    return 0


def command_run_agent(args: argparse.Namespace) -> int:
    complete_agent(workspace_root(args), args.agent_id)
    return 0


def command_wait_agent(args: argparse.Namespace) -> int:
    root = workspace_root(args)
    deadline = time.time() + (args.timeout_ms / 1000)
    last_seen: dict[str, Any] | None = None
    while time.time() <= deadline:
        for agent_id in args.agent_ids:
            agent = read_json(agent_path(root, agent_id))
            last_seen = agent
            if agent["status"] in {"completed", "failed", "closed"}:
                print_result(summarize_agent(agent, include_output=True), args.json)
                return 0 if agent["status"] == "completed" else 1
        time.sleep(args.interval)

    if last_seen is not None:
        print_result(summarize_agent(last_seen, include_output=False), args.json)
    return 2


def command_send_input(args: argparse.Namespace) -> int:
    root = workspace_root(args)
    path = agent_path(root, args.agent_id)
    agent = read_json(path)
    if agent["status"] == "running" and not args.queue:
        raise SystemExit("Agent is running. Use --queue to append input for a later turn.")
    if agent["status"] == "closed":
        raise SystemExit("Agent is closed.")

    message = read_text_argument(args.message, args.message_file, stdin_ok=True)
    agent["messages"].append({"role": "user", "content": message, "created_at": now_iso()})
    agent["status"] = "pending"
    agent["completed_at"] = None
    agent["error"] = None
    write_json(path, agent)
    if not args.no_start:
        agent["pid"] = start_background(root, args.agent_id)
        agent["status"] = "running"
        write_json(path, agent)
    print_result(summarize_agent(agent, include_output=False), args.json)
    return 0


def command_status(args: argparse.Namespace) -> int:
    agent = read_json(agent_path(workspace_root(args), args.agent_id))
    print_result(summarize_agent(agent, include_output=args.output), args.json)
    return 0


def command_list_agents(args: argparse.Namespace) -> int:
    root = workspace_root(args)
    ensure_state(root)
    agents = [
        summarize_agent(read_json(path), include_output=False)
        for path in sorted(agents_dir(root).glob("*.json"))
    ]
    print_result(agents, args.json)
    return 0


def command_close_agent(args: argparse.Namespace) -> int:
    root = workspace_root(args)
    path = agent_path(root, args.agent_id)
    agent = read_json(path)
    previous_status = agent["status"]
    termination = terminate_process_group(agent.get("pid"))
    agent["status_before_close"] = previous_status
    agent["status"] = "closed"
    agent["closed_at"] = now_iso()
    agent["pid_termination"] = termination
    write_json(path, agent)
    print_result(
        {
            "id": args.agent_id,
            "previous_status": previous_status,
            "pid": agent.get("pid"),
            "pid_termination": termination,
        },
        args.json,
    )
    return 0


def command_resume_agent(args: argparse.Namespace) -> int:
    root = workspace_root(args)
    path = agent_path(root, args.agent_id)
    agent = read_json(path)
    previous_status = agent["status"]
    if previous_status == "closed":
        restored = agent.get("status_before_close")
        if restored == "running":
            restored = "pending"
        if restored not in {"pending", "completed", "failed"}:
            restored = "completed" if any(
                message.get("role") == "assistant"
                for message in agent.get("messages", [])
            ) else "pending"
        agent["status"] = restored
        agent["closed_at"] = None
        write_json(path, agent)
    print_result(
        {
            "id": args.agent_id,
            "previous_status": previous_status,
            "status": agent["status"],
        },
        args.json,
    )
    return 0


def command_log(args: argparse.Namespace) -> int:
    root = workspace_root(args)
    path = logs_dir(root) / f"{args.agent_id}.log"
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise SystemExit(f"Log not found: {path}") from exc
    print(text, end="")
    return 0


def summarize_agent(agent: dict[str, Any], include_output: bool) -> dict[str, Any]:
    pid_running = process_is_running(agent.get("pid"))
    activity_phase = agent.get("activity_phase")
    request_started_at = agent.get("request_started_at")
    request_completed_at = agent.get("request_completed_at")
    likely_waiting_for_lmstudio = (
        agent.get("status") == "running"
        and pid_running
        and activity_phase in {"waiting-for-lmstudio", "streaming-from-lmstudio"}
        and request_started_at is not None
        and request_completed_at is None
    )
    result = {
        "id": agent["id"],
        "agent_type": agent["agent_type"],
        "status": agent["status"],
        "model": agent.get("model"),
        "created_at": agent.get("created_at"),
        "completed_at": agent.get("completed_at"),
        "error": agent.get("error"),
        "response_metadata": agent.get("response_metadata"),
        "stream": agent.get("stream"),
        "log_reasoning": agent.get("log_reasoning"),
        "reasoning_effort": agent.get("reasoning_effort"),
        "effective_reasoning_effort": agent.get("effective_reasoning_effort"),
        "tool_mode": agent.get("tool_mode"),
        "max_tool_rounds": agent.get("max_tool_rounds"),
        "pid": agent.get("pid"),
        "pid_running": pid_running,
        "activity_phase": activity_phase,
        "last_activity_at": agent.get("last_activity_at"),
        "seconds_since_activity": seconds_since(agent.get("last_activity_at")),
        "request_started_at": request_started_at,
        "request_completed_at": request_completed_at,
        "active_request_seconds": (
            seconds_since(request_started_at)
            if request_started_at and request_completed_at is None
            else None
        ),
        "likely_waiting_for_lmstudio": likely_waiting_for_lmstudio,
    }
    if include_output:
        assistant_messages = [
            message["content"]
            for message in agent.get("messages", [])
            if message.get("role") == "assistant"
        ]
        result["output"] = assistant_messages[-1] if assistant_messages else None
    return result


def add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--workspace",
        help=f"Workspace for {STATE_DIR_NAME} state. Defaults to the current directory.",
    )
    parser.add_argument(
        "--base-url",
        default=os.environ.get("LMSTUDIO_BASE_URL", DEFAULT_BASE_URL),
        help=f"OpenAI-compatible base URL. Default: {DEFAULT_BASE_URL}",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the bundled subagent-tools agent.")
    add_common(parser)
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_models = subparsers.add_parser("list-models")
    add_common(list_models)
    list_models.set_defaults(func=command_list_models)

    spawn = subparsers.add_parser("spawn-agent")
    add_common(spawn)
    spawn.add_argument("--agent-type", choices=sorted(ROLE_PROMPTS), default="default")
    spawn.add_argument("--model")
    spawn.add_argument("--system")
    spawn.add_argument("--message")
    spawn.add_argument("--message-file")
    spawn.add_argument("--temperature", type=float, default=0.2)
    spawn.add_argument(
        "--max-tokens",
        type=int,
        help=(
            "Completion token budget. If omitted, derive a smart default from "
            "LM Studio context metadata when available; fallback to "
            f"{DEFAULT_MAX_TOKENS}. Override with LOCAL_SUBAGENT_MAX_TOKENS, "
            "or set that env var to 'omit' to use the backend default."
        ),
    )
    spawn.add_argument(
        "--reasoning-effort",
        default=None,
        help=(
            "Reasoning effort passed to LM Studio. Defaults by agent type: "
            "worker=medium, explorer=low, default=low. Qwen model ids are "
            "normalized before sending. Use 'omit' to send no field."
        ),
    )
    spawn.add_argument(
        "--stream",
        action=argparse.BooleanOptionalAction,
        default=os.environ.get("LMSTUDIO_STREAM", "1") != "0",
        help="Stream chunks into the agent log while running. Default: enabled.",
    )
    spawn.add_argument(
        "--tool-mode",
        choices=["none", "read-only", "workspace-write"],
        default=os.environ.get("LOCAL_SUBAGENT_TOOL_MODE", "read-only"),
        help="Tool sandbox to expose to the local model. Default: read-only.",
    )
    spawn.add_argument(
        "--max-tool-rounds",
        type=int,
        default=int(os.environ.get("LOCAL_SUBAGENT_MAX_TOOL_ROUNDS", str(MAX_TOOL_ROUNDS))),
        help=f"Maximum model/tool iterations before stopping. Default: {MAX_TOOL_ROUNDS}.",
    )
    spawn.add_argument(
        "--log-reasoning",
        action="store_true",
        help="Also write reasoning_content chunks to the agent log for backend debugging.",
    )
    spawn.add_argument("--no-start", action="store_true")
    spawn.set_defaults(func=command_spawn_agent)

    run_task = subparsers.add_parser("run-task")
    add_common(run_task)
    run_task.add_argument("--agent-type", choices=sorted(ROLE_PROMPTS), default="default")
    run_task.add_argument("--model")
    run_task.add_argument("--system")
    run_task.add_argument("--message")
    run_task.add_argument("--message-file")
    run_task.add_argument("--temperature", type=float, default=0.2)
    run_task.add_argument(
        "--max-tokens",
        type=int,
        help=(
            "Completion token budget. If omitted, derive a smart default from "
            "LM Studio context metadata when available; fallback to "
            f"{DEFAULT_MAX_TOKENS}. Override with LOCAL_SUBAGENT_MAX_TOKENS, "
            "or set that env var to 'omit' to use the backend default."
        ),
    )
    run_task.add_argument(
        "--reasoning-effort",
        default=None,
        help=(
            "Reasoning effort passed to LM Studio. Defaults by agent type: "
            "worker=medium, explorer=low, default=low. Qwen model ids are "
            "normalized before sending. Use 'omit' to send no field."
        ),
    )
    run_task.add_argument(
        "--stream",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Stream chunks for prompt-only agents. Default: disabled for one-shot tasks.",
    )
    run_task.add_argument(
        "--tool-mode",
        choices=["none", "read-only", "workspace-write"],
        default=os.environ.get("LOCAL_SUBAGENT_TOOL_MODE", "read-only"),
    )
    run_task.add_argument(
        "--max-tool-rounds",
        type=int,
        default=int(os.environ.get("LOCAL_SUBAGENT_MAX_TOOL_ROUNDS", str(MAX_TOOL_ROUNDS))),
    )
    run_task.add_argument("--log-reasoning", action="store_true")
    run_task.set_defaults(func=command_run_task)

    run = subparsers.add_parser("run-agent")
    add_common(run)
    run.add_argument("agent_id")
    run.set_defaults(func=command_run_agent)

    wait = subparsers.add_parser("wait-agent")
    add_common(wait)
    wait.add_argument("agent_ids", nargs="+")
    wait.add_argument("--timeout-ms", type=int, default=30000)
    wait.add_argument("--interval", type=float, default=1.0)
    wait.set_defaults(func=command_wait_agent)

    send = subparsers.add_parser("send-input")
    add_common(send)
    send.add_argument("agent_id")
    send.add_argument("--message")
    send.add_argument("--message-file")
    send.add_argument("--queue", action="store_true")
    send.add_argument("--no-start", action="store_true")
    send.set_defaults(func=command_send_input)

    status = subparsers.add_parser("status")
    add_common(status)
    status.add_argument("agent_id")
    status.add_argument("--output", action="store_true")
    status.set_defaults(func=command_status)

    list_agents = subparsers.add_parser("list-agents")
    add_common(list_agents)
    list_agents.set_defaults(func=command_list_agents)

    close = subparsers.add_parser("close-agent")
    add_common(close)
    close.add_argument("agent_id")
    close.set_defaults(func=command_close_agent)

    resume = subparsers.add_parser("resume-agent")
    add_common(resume)
    resume.add_argument("agent_id")
    resume.set_defaults(func=command_resume_agent)

    log = subparsers.add_parser("log")
    add_common(log)
    log.add_argument("agent_id")
    log.set_defaults(func=command_log)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
