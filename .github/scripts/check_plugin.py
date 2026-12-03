#!/usr/bin/env python3
"""Validate plugin JSON manifests and SKILL.md frontmatter. Stdlib only.

Checks:
  - every JSON file under .claude-plugin/, plugins/keystone/.claude-plugin/ and
    plugins/keystone/hooks/ parses;
  - every plugins/keystone/skills/*/SKILL.md starts with a frontmatter block
    delimited by `---` lines, `name` equals the folder name, `description` is
    non-empty, and any value containing ": " is quoted (an unquoted ": " makes
    the YAML invalid and Claude Code loads empty metadata).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins" / "keystone"
JSON_DIRS = [ROOT / ".claude-plugin", PLUGIN / ".claude-plugin", PLUGIN / "hooks"]
KEY_RE = re.compile(r"^([A-Za-z0-9_-]+):(.*)$")


def check_json(errors: list[str]) -> int:
    count = 0
    for d in JSON_DIRS:
        if not d.is_dir():
            errors.append(f"{d.relative_to(ROOT).as_posix()}: directory missing")
            continue
        for path in sorted(d.rglob("*.json")):
            count += 1
            try:
                json.loads(path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError) as e:
                errors.append(f"{path.relative_to(ROOT).as_posix()}: invalid JSON: {e}")
    return count


def is_quoted(value: str) -> bool:
    return len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'"


def unquote(value: str) -> str:
    return value[1:-1] if is_quoted(value) else value


def check_skill(skill_md: Path, errors: list[str]) -> None:
    rel = skill_md.relative_to(ROOT).as_posix()
    lines = skill_md.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        errors.append(f"{rel}: missing frontmatter (first line must be ---)")
        return
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        errors.append(f"{rel}: frontmatter not closed with ---")
        return

    fields: dict[str, str] = {}
    for lineno, line in enumerate(lines[1:end], start=2):
        if not line.strip() or line.lstrip().startswith("#") or line[0] in " \t-":
            continue  # blank, comment, or continuation/list item of a nested value
        m = KEY_RE.match(line)
        if not m:
            errors.append(f"{rel}:{lineno}: unparseable frontmatter line: {line!r}")
            continue
        key, value = m.group(1), m.group(2).strip()
        if value and value[0] in "\"'" and not is_quoted(value):
            errors.append(f"{rel}:{lineno}: `{key}` has an unterminated quote")
        elif ": " in value and not is_quoted(value) and value[0] not in "|>[{":
            errors.append(f"{rel}:{lineno}: `{key}` contains ': ' and must be quoted")
        fields[key] = unquote(value)

    folder = skill_md.parent.name
    name = fields.get("name")
    if name is None:
        errors.append(f"{rel}: frontmatter has no `name`")
    elif name != folder:
        errors.append(f"{rel}: name {name!r} does not match folder {folder!r}")
    if not fields.get("description", "").strip():
        errors.append(f"{rel}: `description` is missing or empty")


def main() -> int:
    errors: list[str] = []
    n_json = check_json(errors)
    skills = sorted((PLUGIN / "skills").glob("*/SKILL.md"))
    if not skills:
        errors.append("plugins/keystone/skills: no SKILL.md files found")
    for s in skills:
        check_skill(s, errors)
    if errors:
        print(f"check_plugin: {len(errors)} problem(s):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print(f"check_plugin: OK ({n_json} JSON files, {len(skills)} skills)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
