#!/usr/bin/env python3
"""Package integrity and Harbor compliance checker for W06 Skill."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ALLOWED_EXTS = {
    ".md",
    ".txt",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".csv",
    ".tex",
    ".py",
    ".sh",
    ".js",
    ".html",
    ".css",
    ".svg",
}

MAX_FILES = 50
MAX_FILE_BYTES = 500 * 1024
MAX_TOTAL_BYTES = 2 * 1024 * 1024
MAX_SKILL_MD_LINES = 190

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"(?i)(?:api_key|secret_key|password|access_token)\s*[:=]\s*['\"][^'\"]{8,}['\"]"),
]


def _check_frontmatter(skill_md: Path) -> list[str]:
    errs: list[str] = []
    text = skill_md.read_text(encoding="utf-8")
    lines = text.splitlines()
    if len(lines) >= MAX_SKILL_MD_LINES:
        errs.append(f"SKILL.md has {len(lines)} lines (must be < {MAX_SKILL_MD_LINES}).")
    if not lines or lines[0].strip() != "---":
        errs.append("SKILL.md must start with YAML frontmatter '---'.")
        return errs
    try:
        end_idx = lines.index("---", 1)
    except ValueError:
        errs.append("SKILL.md YAML frontmatter is not closed with '---'.")
        return errs
    fm_lines = lines[1:end_idx]
    fm: dict[str, str] = {}
    for ln in fm_lines:
        if ":" in ln:
            k, v = ln.split(":", 1)
            fm[k.strip()] = v.strip()
    if not fm.get("name"):
        errs.append("SKILL.md frontmatter missing non-empty 'name'.")
    if not fm.get("description"):
        errs.append("SKILL.md frontmatter missing non-empty 'description'.")
    return errs


def _check_python_stdlib(py_file: Path, local_modules: set[str]) -> list[str]:
    errs: list[str] = []
    src = py_file.read_text(encoding="utf-8")
    try:
        tree = ast.parse(src, filename=str(py_file))
    except SyntaxError as exc:
        return [f"{py_file}: syntax error: {exc}"]

    stdlib = set(sys.stdlib_module_names)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top not in stdlib and top not in local_modules:
                    errs.append(f"{py_file}: disallowed non-stdlib import '{alias.name}'")
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                top = node.module.split(".")[0]
                if top not in stdlib and top not in local_modules:
                    errs.append(f"{py_file}: disallowed non-stdlib import '{node.module}'")
    return errs


def check_skill_pack(skill_dir: Path) -> tuple[bool, list[str], dict[str, int]]:
    errors: list[str] = []
    if not skill_dir.exists() or not skill_dir.is_dir():
        return False, [f"Skill directory does not exist: {skill_dir}"], {}

    required_files = [
        "SKILL.md",
        "SUBMISSION.md",
        "GITHUB_URL.txt",
        "scripts/inspect_manuscript.py",
        "scripts/audit_dehedge.py",
        "scripts/write_w06_outputs.py",
        "references/DEHEDGE_PLAYBOOK.md",
    ]
    for rel in required_files:
        if not (skill_dir / rel).is_file():
            errors.append(f"Missing required file: {rel}")

    all_entries = list(skill_dir.rglob("*"))
    files: list[Path] = []
    total_bytes = 0

    for p in all_entries:
        if p.is_symlink():
            errors.append(f"Symlink not allowed: {p}")
            continue
        if p.name == "__pycache__" or p.suffix == ".pyc":
            errors.append(f"Bytecode artifact not allowed: {p}")
            continue
        if p.is_file():
            files.append(p)
            size = p.stat().st_size
            total_bytes += size
            if size > MAX_FILE_BYTES:
                errors.append(f"File exceeds 500KB limit: {p} ({size} bytes)")
            if p.name != "LICENSE" and p.suffix.lower() not in ALLOWED_EXTS:
                errors.append(f"Disallowed file extension: {p}")
            try:
                content = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                errors.append(f"Non-UTF-8 / binary file not allowed: {p}")
                continue
            for pat in SECRET_PATTERNS:
                if pat.search(content):
                    errors.append(f"Potential secret detected in {p}")

    if len(files) > MAX_FILES:
        errors.append(f"Too many files: {len(files)} > {MAX_FILES}")
    if total_bytes > MAX_TOTAL_BYTES:
        errors.append(f"Total size exceeds 2MB: {total_bytes} bytes")

    skill_md = skill_dir / "SKILL.md"
    if skill_md.is_file():
        errors.extend(_check_frontmatter(skill_md))

    sub_md = skill_dir / "SUBMISSION.md"
    if sub_md.is_file():
        sub_txt = sub_md.read_text(encoding="utf-8")
        for sec in ("好任务", "好作品", "好效果"):
            if sec not in sub_txt:
                errors.append(f"SUBMISSION.md missing required section '{sec}'.")

    gh_txt = skill_dir / "GITHUB_URL.txt"
    if gh_txt.is_file():
        first_line = gh_txt.read_text(encoding="utf-8").splitlines()[0].strip() if gh_txt.read_text(encoding="utf-8").splitlines() else ""
        if not first_line.startswith("https://github.com/"):
            errors.append(f"GITHUB_URL.txt first line must be a GitHub URL, got: {first_line!r}")

    py_files = [f for f in files if f.suffix == ".py"]
    local_modules = {f.stem for f in py_files}
    for pf in py_files:
        errors.extend(_check_python_stdlib(pf, local_modules))

    stats = {
        "file_count": len(files),
        "total_bytes": total_bytes,
        "skill_md_lines": len(skill_md.read_text(encoding="utf-8").splitlines()) if skill_md.is_file() else 0,
    }
    return len(errors) == 0, errors, stats


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    skill_dir = root / "skill"
    ok, errors, stats = check_skill_pack(skill_dir)
    print(f"pack_check: skill_dir={skill_dir}")
    print(f"stats: {stats}")
    if ok:
        print("PASS: All W06 Harbor & Skill package checks passed.")
        return 0
    print("FAIL:")
    for e in errors:
        print(f"  - {e}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
