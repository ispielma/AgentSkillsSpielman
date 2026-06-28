#!/usr/bin/env python3
"""Manage life-coach plan, memory, and research markdown files."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
import sys

KINDS = ("plan", "memory", "research")

LOCAL_FILES = {
    "plan": ("coach/plan.md", "Local Plan"),
    "memory": ("coach/memory.md", "Memory"),
    "research": ("coach/research.md", "Research"),
}

SOURCE_MARKERS = ("http://", "https://", "file:", "Source:", "Sources:", "Citation:", "Citations:")


def default_project_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if parent.name == ".agents":
            return parent.parent
    return Path.cwd()


def default_global_root() -> Path:
    return Path.home() / ".agents" / "life-coach"


def local_path(project_root: Path, kind: str) -> Path:
    try:
        filename, _ = LOCAL_FILES[kind]
    except KeyError as exc:
        raise SystemExit(f"unknown file type {kind!r}; choose one of: {', '.join(KINDS)}") from exc
    return project_root / filename


def global_plan_path(global_root: Path) -> Path:
    return global_root / "plan.md"


def heading_for(kind: str, scope: str) -> str:
    if kind == "plan" and scope == "global":
        return "Global Plan"
    return LOCAL_FILES[kind][1]


def ensure_path(path: Path, heading: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(f"# {heading}\n", encoding="utf-8")
    return path


def ensure_file(project_root: Path, global_root: Path, kind: str, scope: str) -> Path:
    if scope == "global":
        if kind != "plan":
            raise SystemExit("only plan supports --global")
        return ensure_path(global_plan_path(global_root), heading_for(kind, scope))
    return ensure_path(local_path(project_root, kind), heading_for(kind, scope))


def sections(path: Path) -> list[str]:
    if not path.exists():
        return []
    found: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## ") and not line.startswith("### "):
            title = line[3:].strip()
            if title:
                found.append(title)
    return found


def read_section(path: Path, title: str | None) -> str:
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8")
    if not title:
        return text

    lines = text.splitlines()
    target = f"## {title}".strip().lower()
    captured: list[str] = []
    in_section = False
    for line in lines:
        if line.startswith("## ") and not line.startswith("### "):
            if in_section:
                break
            in_section = line.strip().lower() == target
        if in_section:
            captured.append(line)
    return "\n".join(captured).strip() + ("\n" if captured else "")


def read_paths(project_root: Path, global_root: Path, kind: str, args: argparse.Namespace) -> list[Path]:
    if getattr(args, "global_scope", False):
        if kind != "plan":
            raise SystemExit("only plan supports --global")
        return [global_plan_path(global_root)]
    if getattr(args, "local_scope", False) or kind != "plan":
        return [local_path(project_root, kind)]
    return [global_plan_path(global_root), local_path(project_root, kind)]


def read_context(project_root: Path, global_root: Path, kind: str, args: argparse.Namespace) -> str:
    chunks: list[str] = []
    for path in read_paths(project_root, global_root, kind, args):
        text = read_section(path, getattr(args, "section", None)).strip()
        if text:
            chunks.append(text)
    return "\n\n".join(chunks) + ("\n" if chunks else "")


def append_entry(
    project_root: Path,
    global_root: Path,
    kind: str,
    global_scope: bool,
    title: str,
    body: str,
    entry_date: str,
) -> Path:
    scope = "global" if global_scope else "local"
    path = ensure_file(project_root, global_root, kind, scope)
    clean_body = body.strip()
    if not clean_body:
        raise SystemExit("entry body is empty")
    if kind == "research" and not any(marker in clean_body for marker in SOURCE_MARKERS):
        raise SystemExit("research entries must cite actual sources with a URL, file:, Source:, or Citation: marker")
    existing = path.read_text(encoding="utf-8").rstrip()
    if kind == "plan":
        heading = title.strip()
    else:
        heading = f"{entry_date} - {title.strip()}"
    entry = f"## {heading}\n\n{clean_body}\n"
    path.write_text(f"{existing}\n\n{entry}", encoding="utf-8")
    return path


def bullets(items: list[str], indent: str = "         ") -> list[str]:
    if not items:
        return [f"{indent}+ none found"]
    return [f"{indent}+ {item}" for item in items[:12]]


def menu(project_root: Path) -> str:
    research = sections(local_path(project_root, "research"))
    memory = sections(local_path(project_root, "memory"))
    lines = [
        "do you want to:",
        "  * Update your overall plan?",
        "  * Perform some research?",
        "      - I have already researched:",
        *bullets(research),
        "  * Or discuss a specific problem: thus far I have learned:",
        "      - We have been discussing the following locally:",
        *bullets(memory),
    ]
    return "\n".join(lines)


def start(project_root: Path, global_root: Path) -> str:
    global_exists = global_plan_path(global_root).exists()
    local_exists = local_path(project_root, "plan").exists()
    ensure_file(project_root, global_root, "plan", "global")
    ensure_file(project_root, global_root, "plan", "local")
    if global_exists or local_exists:
        return "plan=exists"
    return "plan=missing"


def ensure_scopes(kind: str, args: argparse.Namespace) -> tuple[str, ...]:
    if getattr(args, "global_scope", False):
        if kind != "plan":
            raise SystemExit("only plan supports --global")
        return ("global",)
    if getattr(args, "local_scope", False) or kind != "plan":
        return ("local",)
    return ("global", "local")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        help="project root; defaults to the project containing .agents, or the current directory",
    )
    parser.add_argument(
        "--global-root",
        help="global life-coach data root; defaults to ~/.agents/life-coach",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    add = subparsers.add_parser("add", help="append a structured ## entry")
    add.add_argument("kind", choices=KINDS)
    add.add_argument("title")
    add.add_argument("body", nargs="?", help="entry body; defaults to stdin")
    add.add_argument("--date", default=date.today().isoformat())
    add.add_argument("--local", dest="local_scope", action="store_true", help=argparse.SUPPRESS)
    add.add_argument("--global", dest="global_scope", action="store_true", help="write global plan")

    ensure = subparsers.add_parser("ensure", help="create context file headers if missing")
    ensure.add_argument("kind", choices=KINDS)
    ensure.add_argument("--local", dest="local_scope", action="store_true", help=argparse.SUPPRESS)
    ensure.add_argument("--global", dest="global_scope", action="store_true", help="create global plan only")

    read = subparsers.add_parser("read", help="read context, or one ## section")
    read.add_argument("kind", choices=KINDS)
    read.add_argument("section", nargs="?")
    read.add_argument("--local", dest="local_scope", action="store_true", help=argparse.SUPPRESS)
    read.add_argument("--global", dest="global_scope", action="store_true", help="read global plan")

    sec = subparsers.add_parser("sections", help="list ## sections")
    sec.add_argument("kind", choices=KINDS)
    sec.add_argument("--local", dest="local_scope", action="store_true", help=argparse.SUPPRESS)
    sec.add_argument("--global", dest="global_scope", action="store_true", help="read global plan")

    subparsers.add_parser("start", help="ensure plan files and print plan=missing or plan=exists")
    subparsers.add_parser("menu", help="print the no-context menu")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    project_root = Path(args.root) if args.root else default_project_root()
    global_root = Path(args.global_root) if args.global_root else default_global_root()

    if args.command == "add":
        if args.global_scope and args.kind != "plan":
            raise SystemExit("only plan supports --global")
        body = args.body if args.body is not None else sys.stdin.read()
        print(append_entry(project_root, global_root, args.kind, args.global_scope, args.title, body, args.date))
    elif args.command == "ensure":
        for scope in ensure_scopes(args.kind, args):
            print(ensure_file(project_root, global_root, args.kind, scope))
    elif args.command == "read":
        sys.stdout.write(read_context(project_root, global_root, args.kind, args))
    elif args.command == "sections":
        for path in read_paths(project_root, global_root, args.kind, args):
            for title in sections(path):
                print(title)
    elif args.command == "start":
        print(start(project_root, global_root))
    elif args.command == "menu":
        print(menu(project_root))


if __name__ == "__main__":
    main()
