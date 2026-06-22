#!/usr/bin/env python3
"""
Quick validation script for skills - minimal version
"""

import re
import sys
from pathlib import Path

import yaml

MAX_SKILL_NAME_LENGTH = 64
UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)


def validate_skill(skill_path):
    """Basic validation of a skill"""
    skill_path = Path(skill_path)

    skill_md = skill_path / "SKILL.md"
    if not skill_md.exists():
        return False, "SKILL.md not found"

    content = skill_md.read_text()
    if not content.startswith("---"):
        return False, "No YAML frontmatter found"

    match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
    if not match:
        return False, "Invalid frontmatter format"

    frontmatter_text = match.group(1)

    try:
        frontmatter = yaml.safe_load(frontmatter_text)
        if not isinstance(frontmatter, dict):
            return False, "Frontmatter must be a YAML dictionary"
    except yaml.YAMLError as e:
        return False, f"Invalid YAML in frontmatter: {e}"

    allowed_properties = {"name", "description", "license", "allowed-tools", "metadata"}

    unexpected_keys = set(frontmatter.keys()) - allowed_properties
    if unexpected_keys:
        allowed = ", ".join(sorted(allowed_properties))
        unexpected = ", ".join(sorted(unexpected_keys))
        return (
            False,
            f"Unexpected key(s) in SKILL.md frontmatter: {unexpected}. Allowed properties are: {allowed}",
        )

    if "name" not in frontmatter:
        return False, "Missing 'name' in frontmatter"
    if "description" not in frontmatter:
        return False, "Missing 'description' in frontmatter"
    if "metadata" not in frontmatter:
        return False, "Missing 'metadata' in frontmatter"

    name = frontmatter.get("name", "")
    if not isinstance(name, str):
        return False, f"Name must be a string, got {type(name).__name__}"
    name = name.strip()
    if name:
        if not re.match(r"^[a-z0-9-]+$", name):
            return (
                False,
                f"Name '{name}' should be hyphen-case (lowercase letters, digits, and hyphens only)",
            )
        if name.startswith("-") or name.endswith("-") or "--" in name:
            return (
                False,
                f"Name '{name}' cannot start/end with hyphen or contain consecutive hyphens",
            )
        if len(name) > MAX_SKILL_NAME_LENGTH:
            return (
                False,
                f"Name is too long ({len(name)} characters). "
                f"Maximum is {MAX_SKILL_NAME_LENGTH} characters.",
            )

    description = frontmatter.get("description", "")
    if not isinstance(description, str):
        return False, f"Description must be a string, got {type(description).__name__}"
    description = description.strip()
    if description:
        if "<" in description or ">" in description:
            return False, "Description cannot contain angle brackets (< or >)"
        if len(description) > 1024:
            return (
                False,
                f"Description is too long ({len(description)} characters). Maximum is 1024 characters.",
            )

    metadata = frontmatter.get("metadata", {})
    if not isinstance(metadata, dict):
        return False, f"Metadata must be a map, got {type(metadata).__name__}"
    skill_uuid = metadata.get("uuid", "")
    if not isinstance(skill_uuid, str) or not skill_uuid:
        return False, "Missing 'metadata.uuid' in frontmatter"
    if not UUID_RE.match(skill_uuid):
        return False, f"metadata.uuid must be a canonical lowercase UUID, got {skill_uuid!r}"

    spielman_yaml = skill_path / "agents" / "spielman.yaml"
    if not spielman_yaml.exists():
        return False, "Missing agents/spielman.yaml"
    try:
        spielman = yaml.safe_load(spielman_yaml.read_text())
    except yaml.YAMLError as e:
        return False, f"Invalid YAML in agents/spielman.yaml: {e}"
    if not isinstance(spielman, dict):
        return False, "agents/spielman.yaml must be a YAML dictionary"
    if spielman.get("schema") != 1:
        return False, "agents/spielman.yaml must contain schema: 1"
    for key in ("exclude", "preserve"):
        if key in spielman:
            value = spielman[key]
            if not isinstance(value, list) or not all(
                isinstance(item, str) for item in value
            ):
                return False, f"agents/spielman.yaml {key} must be a list of strings"
    if "requires" in spielman:
        requires = spielman["requires"]
        if not isinstance(requires, dict):
            return False, "agents/spielman.yaml requires must be a map"
        allowed_requires = {"protocols"}
        unexpected_requires = set(requires) - allowed_requires
        if unexpected_requires:
            unexpected = ", ".join(sorted(unexpected_requires))
            return False, f"Unexpected agents/spielman.yaml requires key(s): {unexpected}"
        protocols = requires.get("protocols", [])
        if not isinstance(protocols, list) or not all(
            isinstance(item, str) for item in protocols
        ):
            return False, "agents/spielman.yaml requires.protocols must be a list of strings"
        for protocol in protocols:
            if protocol.startswith("/") or ".." in protocol or "/" not in protocol:
                return False, f"Invalid protocol dependency: {protocol}"
    if (
        "source_repo" in spielman
        and spielman["source_repo"] is not None
        and not isinstance(spielman["source_repo"], str)
    ):
        return False, "agents/spielman.yaml source_repo must be a string if present"

    return True, "Skill is valid!"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python quick_validate.py <skill_directory>")
        sys.exit(1)

    valid, message = validate_skill(sys.argv[1])
    print(message)
    sys.exit(0 if valid else 1)
