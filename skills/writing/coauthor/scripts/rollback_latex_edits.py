#!/usr/bin/env python3
"""Resolve Spielman manuscript markup to its pre-edit text.

Rollback semantics:
  \\edit[old]{new} -> old
  \\edit{new}      -> ""
  \\delete{old}    -> old

With no file or --text argument, input is read from stdin.
"""

from __future__ import annotations

import argparse
import difflib
from pathlib import Path
import re
import sys


class MarkupError(ValueError):
    """Raised when a recognized markup command is malformed."""


def _is_command_at(text: str, index: int, command: str) -> bool:
    if not text.startswith(command, index):
        return False
    end = index + len(command)
    return end == len(text) or not text[end].isalpha()


def _group(text: str, start: int, opening: str, closing: str) -> tuple[str, int]:
    if start >= len(text) or text[start] != opening:
        raise MarkupError(f"expected {opening!r} at offset {start}")

    depth = 1
    brace_depth = 0
    index = start + 1
    while index < len(text):
        char = text[index]
        if char == "\\":
            index += 2
            continue

        if opening == "[":
            if char == "{":
                brace_depth += 1
            elif char == "}" and brace_depth:
                brace_depth -= 1
            elif brace_depth == 0:
                if char == opening:
                    depth += 1
                elif char == closing:
                    depth -= 1
        else:
            if char == opening:
                depth += 1
            elif char == closing:
                depth -= 1

        if depth == 0:
            return text[start + 1 : index], index + 1
        index += 1

    raise MarkupError(f"unclosed {opening!r} group at offset {start}")


def rollback(text: str) -> str:
    """Return text with edit/delete markup resolved to the pre-edit version."""
    output: list[str] = []
    index = 0

    while index < len(text):
        if _is_command_at(text, index, r"\edit"):
            argument = index + len(r"\edit")
            if argument < len(text) and text[argument] == "[":
                old, argument = _group(text, argument, "[", "]")
                if argument >= len(text) or text[argument] != "{":
                    raise MarkupError(
                        f"replacement \\edit lacks a new-text group at offset {index}"
                    )
                _, index = _group(text, argument, "{", "}")
                output.append(rollback(old))
                continue
            if argument < len(text) and text[argument] == "{":
                _, index = _group(text, argument, "{", "}")
                continue

        if _is_command_at(text, index, r"\delete"):
            argument = index + len(r"\delete")
            if argument < len(text) and text[argument] == "{":
                old, index = _group(text, argument, "{", "}")
                output.append(rollback(old))
                continue

        output.append(text[index])
        index += 1

    return "".join(output)


_BASELINE_BLOCK = re.compile(
    r"(?m)^% AGENT BASELINE START\n.*?^% AGENT BASELINE END\n?",
    re.DOTALL,
)


def _read(path: str | None, supplied_text: str | None) -> str:
    if supplied_text is not None:
        return supplied_text
    if path is None or path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def _prepare(text: str, strip_agent_baselines: bool) -> str:
    if strip_agent_baselines:
        text = _BASELINE_BLOCK.sub("", text)
    return rollback(text)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("file", nargs="?", help="input file; omit or use - for stdin")
    source.add_argument("--text", help="literal input text")
    parser.add_argument(
        "--compare",
        nargs=2,
        metavar=("STARTING_FILE", "CANDIDATE_FILE"),
        help="compare the exact rolled-back outputs of two files",
    )
    parser.add_argument(
        "--strip-agent-baselines",
        action="store_true",
        help="remove temporary AGENT BASELINE comment blocks before rollback",
    )
    args = parser.parse_args()

    try:
        if args.compare:
            starting_path, candidate_path = args.compare
            starting = _prepare(
                Path(starting_path).read_text(encoding="utf-8"),
                args.strip_agent_baselines,
            )
            candidate = _prepare(
                Path(candidate_path).read_text(encoding="utf-8"),
                args.strip_agent_baselines,
            )
            if starting == candidate:
                print("rollback comparison passed: outputs are exactly equal")
                return 0
            sys.stdout.writelines(
                difflib.unified_diff(
                    starting.splitlines(keepends=True),
                    candidate.splitlines(keepends=True),
                    fromfile=f"rolled back: {starting_path}",
                    tofile=f"rolled back: {candidate_path}",
                )
            )
            return 1

        print(
            _prepare(_read(args.file, args.text), args.strip_agent_baselines),
            end="",
        )
        return 0
    except (MarkupError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
