#!/usr/bin/env python3
"""Manage life-coach plan, memory, and research markdown files."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
import sys

FILES = {
    ("plan", "global"): ("plan.md", "Plan"),
    ("memory", "global"): ("memory.md", "Memory"),
    ("research", "global"): ("research.md", "Research"),
    ("plan", "local"): ("plan_local.md", "Plan Local"),
    ("memory", "local"): ("memory_local.md", "Memory Local"),
    ("research", "local"): ("research_local.md", "Research Local"),
}

KINDS = ("plan", "memory", "research")

INTAKE_QUESTIONS = [
    ("Goals", "What are you trying to build, become, or protect over the next 6-24 months?"),
    ("Principles", "What rules, values, or standards should advice preserve even under pressure?"),
    ("Energy", "When do you have the most and least energy, and what reliably drains or restores it?"),
    ("Work and business", "What work, career, research, or business bets matter most right now?"),
    ("Money", "What financial constraints, goals, or risk limits should shape decisions?"),
    ("Family and relationships", "Who is materially affected by your choices, and what do they need from you?"),
    ("Health and routines", "What sleep, exercise, focus, or recovery patterns should plans respect?"),
    ("Current commitments", "What recurring obligations, deadlines, or projects are already on the calendar?"),
    ("Open decisions", "What unresolved questions should the advisor keep tracking?"),
]

SOURCE_MARKERS = ("http://", "https://", "file:", "Source:", "Sources:", "Citation:", "Citations:")


def default_root() -> Path:
    return Path(__file__).resolve().parents[1]


def scope_from_args(args: argparse.Namespace) -> str:
    if getattr(args, "global_scope", False):
        return "global"
    return "local"


def read_scopes(args: argparse.Namespace) -> tuple[str, ...]:
    if getattr(args, "global_scope", False):
        return ("global",)
    if getattr(args, "local_scope", False):
        return ("local",)
    return ("global", "local")


def ensure_scopes(kind: str, args: argparse.Namespace) -> tuple[str, ...]:
    if getattr(args, "global_scope", False):
        return ("global",)
    if getattr(args, "local_scope", False):
        return ("local",)
    if kind == "plan":
        return ("global", "local")
    return ("local",)


def file_path(root: Path, kind: str, scope: str) -> Path:
    try:
        filename, _ = FILES[(kind, scope)]
    except KeyError as exc:
        choices = ", ".join(f"{kind} --{scope}" for kind, scope in FILES)
        raise SystemExit(f"unknown file type {kind!r} with scope {scope!r}; choose one of: {choices}") from exc
    return root / filename


def heading_for(kind: str, scope: str) -> str:
    return FILES[(kind, scope)][1]


def ensure_file(root: Path, kind: str, scope: str) -> Path:
    path = file_path(root, kind, scope)
    if not path.exists():
        path.write_text(f"# {heading_for(kind, scope)}\n", encoding="utf-8")
    return path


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


def read_context(root: Path, kind: str, scopes: tuple[str, ...], title: str | None) -> str:
    chunks: list[str] = []
    for scope in scopes:
        text = read_section(file_path(root, kind, scope), title).strip()
        if text:
            chunks.append(text)
    return "\n\n".join(chunks) + ("\n" if chunks else "")


def append_entry(root: Path, kind: str, scope: str, title: str, body: str, entry_date: str) -> Path:
    path = ensure_file(root, kind, scope)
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


def menu(root: Path) -> str:
    research = sections(file_path(root, "research", "global")) + sections(file_path(root, "research", "local"))
    local_memory = sections(file_path(root, "memory", "local"))
    global_memory = sections(file_path(root, "memory", "global"))
    lines = [
        "do you want to:",
        "  * Update your overall plan?",
        "  * Perform some research?",
        "      - I have already researched:",
        *bullets(research),
        "  * Or discuss a specific problem: thus far I have learned:",
        "      - We have been discussing the following locally:",
        *bullets(local_memory),
        "      - Or globally:",
        *bullets(global_memory),
    ]
    return "\n".join(lines)


def intake() -> str:
    lines = ["Plan context is missing. Ask these questions, then save answers with `remember.py add plan ...`:"]
    lines.extend(f"- {title}: {question}" for title, question in INTAKE_QUESTIONS)
    return "\n".join(lines)


def start(root: Path) -> str:
    missing_plan = (
        not file_path(root, "plan", "global").exists()
        or not file_path(root, "plan", "local").exists()
    )
    ensure_file(root, "plan", "global")
    ensure_file(root, "plan", "local")
    if missing_plan:
        return intake()
    return ""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        help="context root; defaults to the life-coach skill directory",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    add = subparsers.add_parser("add", help="append a structured ## entry")
    add.add_argument("kind", choices=KINDS)
    add.add_argument("title")
    add.add_argument("body", nargs="?", help="entry body; defaults to stdin")
    add.add_argument("--date", default=date.today().isoformat())
    add.add_argument("--local", dest="local_scope", action="store_true", help=argparse.SUPPRESS)
    add.add_argument("--global", dest="global_scope", action="store_true", help="write global file")

    ensure = subparsers.add_parser("ensure", help="create context file headers if missing")
    ensure.add_argument("kind", choices=KINDS)
    ensure.add_argument("--local", dest="local_scope", action="store_true", help=argparse.SUPPRESS)
    ensure.add_argument("--global", dest="global_scope", action="store_true", help="create global file only")

    read = subparsers.add_parser("read", help="read global and local context, or one ## section")
    read.add_argument("kind", choices=KINDS)
    read.add_argument("section", nargs="?")
    read.add_argument("--local", dest="local_scope", action="store_true", help=argparse.SUPPRESS)
    read.add_argument("--global", dest="global_scope", action="store_true", help="read global file")

    sec = subparsers.add_parser("sections", help="list global and local ## sections")
    sec.add_argument("kind", choices=KINDS)
    sec.add_argument("--local", dest="local_scope", action="store_true", help=argparse.SUPPRESS)
    sec.add_argument("--global", dest="global_scope", action="store_true", help="read global file")

    subparsers.add_parser("start", help="print startup guidance")
    subparsers.add_parser("menu", help="print the no-context menu")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    root = Path(args.root) if args.root else default_root()

    if args.command == "add":
        body = args.body if args.body is not None else sys.stdin.read()
        print(append_entry(root, args.kind, scope_from_args(args), args.title, body, args.date))
    elif args.command == "ensure":
        for scope in ensure_scopes(args.kind, args):
            print(ensure_file(root, args.kind, scope))
    elif args.command == "read":
        sys.stdout.write(read_context(root, args.kind, read_scopes(args), args.section))
    elif args.command == "sections":
        for scope in read_scopes(args):
            for title in sections(file_path(root, args.kind, scope)):
                print(title)
    elif args.command == "start":
        text = start(root)
        if text:
            print(text)
    elif args.command == "menu":
        print(menu(root))


if __name__ == "__main__":
    main()
