#!/usr/bin/env python3
"""Read-only audit of core packages and optional lab sketches.

This reports repository structural health, not AI task quality or routing.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

from catalog import NAME_RE, read_frontmatter, validate

ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {'.md', '.yaml', '.yml', '.py', '.ps1', '.json', '.txt'}
RESOURCE_LINK = re.compile(r'\]\(((?:references|scripts|assets|examples)/[^)#]+)(?:#[^)]+)?\)')


def audit(root: Path) -> tuple[list[str], list[str]]:
    catalog, errors = validate(root)
    warnings: list[str] = []
    if errors:
        return errors, warnings
    trigger_file = root / 'skills' / 'TRIGGER_TESTS.md'
    trigger_text = trigger_file.read_text(encoding='utf-8') if trigger_file.is_file() else ''
    for entry in catalog['entries']:
        skill_dir = root / 'skills' / entry['name']
        file = skill_dir / 'SKILL.md'
        if entry['tier'] == 'lab' and read_frontmatter(file) is None:
            warnings.append(f"{entry['name']}: prototype lacks frontmatter; do not install as an active skill")
        if entry['tier'] == 'reference':
            continue
        if entry['tier'] == 'core':
            section = re.search(r'^## ' + re.escape(entry['name']) + r'\s*\n(.*?)(?=^## |\Z)', trigger_text, re.M | re.S)
            if not section or 'Should trigger:' not in section.group(1) or 'Should not trigger:' not in section.group(1):
                errors.append(f"{entry['name']}: missing positive or negative trigger specification")
            content = file.read_text(encoding='utf-8')
            for relative in RESOURCE_LINK.findall(content):
                if not (skill_dir / relative).is_file():
                    errors.append(f"{entry['name']}: broken resource link {relative}")
        for path in skill_dir.rglob('*'):
            if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
                continue
            try:
                content = path.read_text(encoding='utf-8')
            except UnicodeDecodeError:
                errors.append(f"{path.relative_to(root)}: invalid UTF-8")
                continue
            if '\ufffd' in content:
                errors.append(f"{path.relative_to(root)}: Unicode replacement character detected")
    return errors, warnings


def audit_package(root: Path, name: str) -> list[str]:
    """Inspect one installable package, independently of portfolio metadata."""
    if not NAME_RE.fullmatch(name):
        return ["expected a skill name, not a path"]
    skills = (root / "skills").resolve()
    package = skills / name
    if package.resolve().parent != skills or not package.is_dir() or package.is_symlink():
        return [f"{name}: package missing or redirects outside its own directory"]
    header = package / "SKILL.md"
    if not header.is_file() or header.is_symlink():
        return [f"{name}: missing regular SKILL.md"]
    errors = []
    try:
        text = header.read_text(encoding="utf-8-sig")
        metadata = read_frontmatter(header)
    except (OSError, UnicodeError) as exc:
        return [f"{name}: cannot read SKILL.md: {exc}"]
    if not metadata or metadata.get("name") != name:
        errors.append(f"{name}: missing or mismatched frontmatter name")
    if not metadata or not 0 < len(metadata.get("description", "")) <= 1024:
        errors.append(f"{name}: missing or invalid description")
    for relative in RESOURCE_LINK.findall(text):
        target = package / relative
        if not target.resolve().is_relative_to(package.resolve()) or not target.is_file():
            errors.append(f"{name}: broken or out-of-package resource link {relative}")
    import ast
    for path in sorted(package.rglob("*")):
        if path.is_symlink():
            errors.append(f"{path.relative_to(package)}: links are not portable package resources")
            continue
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            content = path.read_text(encoding="utf-8")
            if "\ufffd" in content:
                errors.append(f"{path.relative_to(package)}: Unicode replacement character")
            if path.suffix.lower() == ".py":
                ast.parse(content, filename=str(path.relative_to(package)))
        except (OSError, UnicodeError, SyntaxError) as exc:
            errors.append(f"{path.relative_to(package)}: {exc}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", metavar="NAME", help="Audit just one package; do not check portfolio or run scripts")
    args = parser.parse_args()
    root = ROOT
    if args.skill is not None:
        errors = audit_package(root, args.skill)
        for error in errors:
            print("FAIL:", error, file=sys.stderr)
        if errors:
            return 1
        print(f"PASS: {args.skill} package structure and Python syntax; no scripts or model tests run")
        return 0
    errors, warnings = audit(root)
    for item in warnings:
        print('INFO:', item)
    for item in errors:
        print('FAIL:', item, file=sys.stderr)
    if errors:
        print(f"Audit failed: {len(errors)} structural issues", file=sys.stderr)
        return 1
    import json
    data = json.loads((root / 'skills' / 'catalog.json').read_text(encoding='utf-8'))
    counts = Counter(x['tier'] for x in data['entries'])
    print(f"PASS: core={counts['core']}, lab={counts['lab']}, reference={counts['reference']}; model behavior not measured")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
