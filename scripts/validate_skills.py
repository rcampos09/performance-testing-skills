#!/usr/bin/env python3
"""
Structural validator for performance-testing-skills.
Checks every skill under skills/<name>/SKILL.md against the Agent Skills spec.
Exits 0 on success, 1 if any check fails.
"""

import json
import os
import re
import sys
from pathlib import Path

import yaml

SKILLS_DIR = Path("skills")
MAX_SKILL_MD_LINES = 500
MAX_NAME_LEN = 64
MAX_DESC_LEN = 1024
NAME_RE = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
# Anthropic best practices: reserved words, XML tags, 3rd-person descriptions, TOC, min evals
RESERVED_WORDS = ("anthropic", "claude")
XML_TAG_RE = re.compile(r"</?[a-zA-Z][^>]*>")
FIRST_PERSON_RE = re.compile(r"^\s*(i can|i will|i help|you can|use this to)\b", re.IGNORECASE)
TOC_THRESHOLD_LINES = 100  # reference files longer than this need a table of contents
TOC_HEADING_RE = re.compile(r"^#{1,6}\s*(table of contents|contents|índice|indice)\b", re.IGNORECASE | re.MULTILINE)
MIN_EVALS = 3
# Set STRICT_TOC=1 once every skill has TOCs, to turn the TOC warning into an error.
STRICT_TOC = os.environ.get("STRICT_TOC") == "1"

errors = []
warnings = []


def error(skill: str, msg: str):
    errors.append(f"  ❌ [{skill}] {msg}")


def warn(skill: str, msg: str):
    warnings.append(f"  ⚠️  [{skill}] {msg}")


def parse_frontmatter(text: str):
    """Extract YAML frontmatter between --- delimiters."""
    if not text.startswith("---"):
        return None, text
    end = text.find("\n---", 3)
    if end == -1:
        return None, text
    raw_yaml = text[3:end].strip()
    body = text[end + 4:]
    try:
        return yaml.safe_load(raw_yaml), body
    except yaml.YAMLError as e:
        return {"__parse_error__": str(e)}, ""


def validate_skill(skill_dir: Path):
    skill_name = skill_dir.name
    skill_md = skill_dir / "SKILL.md"

    # ── SKILL.md must exist ───────────────────────────────────────────────────
    if not skill_md.exists():
        error(skill_name, "SKILL.md not found")
        return

    content = skill_md.read_text(encoding="utf-8")
    lines = content.splitlines()

    # ── Line count ────────────────────────────────────────────────────────────
    if len(lines) > MAX_SKILL_MD_LINES:
        warn(
            skill_name,
            f"SKILL.md has {len(lines)} lines (max {MAX_SKILL_MD_LINES}). "
            "Move reference material to references/",
        )

    # ── Frontmatter ───────────────────────────────────────────────────────────
    fm, _ = parse_frontmatter(content)

    if fm is None:
        error(skill_name, "Missing YAML frontmatter (--- delimiters not found)")
        return

    if "__parse_error__" in fm:
        error(skill_name, f"Invalid YAML in frontmatter: {fm['__parse_error__']}")
        return

    # name
    name = fm.get("name")
    if not name:
        error(skill_name, "frontmatter missing required field: name")
    else:
        if name != skill_name:
            error(
                skill_name,
                f"frontmatter 'name' ({name!r}) does not match directory name ({skill_name!r})",
            )
        if len(name) > MAX_NAME_LEN:
            error(skill_name, f"'name' exceeds {MAX_NAME_LEN} chars ({len(name)})")
        if not NAME_RE.match(name):
            error(
                skill_name,
                f"'name' ({name!r}) must be lowercase letters, digits, and single hyphens only — "
                "no leading/trailing hyphens, no consecutive hyphens",
            )

        for word in RESERVED_WORDS:
            if word in name:
                error(skill_name, f"'name' must not contain reserved word {word!r}")
        if XML_TAG_RE.search(name):
            error(skill_name, "'name' must not contain XML tags")

    # description
    desc = fm.get("description")
    if not desc:
        error(skill_name, "frontmatter missing required field: description")
    else:
        desc_str = str(desc).strip()
        if len(desc_str) > MAX_DESC_LEN:
            error(
                skill_name,
                f"'description' exceeds {MAX_DESC_LEN} chars ({len(desc_str)})",
            )
        if XML_TAG_RE.search(desc_str):
            error(skill_name, "'description' must not contain XML tags")
        if FIRST_PERSON_RE.match(desc_str):
            warn(skill_name, "'description' should be third person (it is injected into the system prompt)")
        if len(desc_str) < 50:
            warn(skill_name, "'description' is very short — include WHAT it does AND WHEN to trigger")

    # license (recommended, not required)
    if not fm.get("license"):
        warn(skill_name, "frontmatter missing recommended field: license")

    # ── references/: TOC, links, paths ───────────────────────────────────────
    validate_references(skill_dir, content)

    if "\\" in re.sub(r"```.*?```", "", content, flags=re.DOTALL) and re.search(
        r"\b(scripts|references|evals)\\", content
    ):
        warn(skill_name, "Windows-style backslash path found — use forward slashes")

    # ── evals/evals.json (optional but validated if present) ─────────────────
    evals_file = skill_dir / "evals" / "evals.json"
    if evals_file.exists():
        validate_evals(skill_name, evals_file)


def validate_references(skill_dir: Path, skill_md_text: str):
    skill_name = skill_dir.name
    refs_dir = skill_dir / "references"

    # Every references/ file mentioned in SKILL.md must exist
    for rel in sorted(set(re.findall(r"references/[A-Za-z0-9_.\-]+\.md", skill_md_text))):
        if not (skill_dir / rel).exists():
            error(skill_name, f"SKILL.md links to missing file: {rel}")

    if not refs_dir.exists():
        return

    for ref in sorted(refs_dir.glob("*.md")):
        text = ref.read_text(encoding="utf-8")
        n_lines = len(text.splitlines())
        if n_lines > TOC_THRESHOLD_LINES and not TOC_HEADING_RE.search(text):
            msg = f"references/{ref.name} has {n_lines} lines but no table of contents"
            (error if STRICT_TOC else warn)(skill_name, msg)
        # References must stay one level deep: no links to other reference files
        for other in re.findall(r"\]\((?:\./)?(?:references/)?([A-Za-z0-9_.\-]+\.md)\)", text):
            if other != ref.name and (refs_dir / other).exists():
                warn(skill_name, f"references/{ref.name} links to {other} — keep references one level deep")


def validate_evals(skill_name: str, evals_file: Path):
    try:
        data = json.loads(evals_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        error(skill_name, f"evals/evals.json is not valid JSON: {e}")
        return

    if not isinstance(data, dict):
        error(skill_name, "evals/evals.json must be a JSON object")
        return

    if "skill_name" not in data:
        error(skill_name, "evals/evals.json missing 'skill_name' field")

    evals = data.get("evals")
    if not isinstance(evals, list):
        error(skill_name, "evals/evals.json missing 'evals' array")
        return

    if len(evals) < MIN_EVALS:
        warn(skill_name, f"evals/evals.json has {len(evals)} eval(s); at least {MIN_EVALS} recommended")

    for i, ev in enumerate(evals):
        prefix = f"evals[{i}]"
        for field in ("id", "prompt", "expected_output"):
            if field not in ev:
                error(skill_name, f"{prefix} missing required field: {field}")

        assertions = ev.get("assertions", [])
        if not isinstance(assertions, list) or len(assertions) == 0:
            warn(skill_name, f"{prefix} has no assertions — add at least one to make the eval useful")
        else:
            for j, a in enumerate(assertions):
                for field in ("name", "description"):
                    if field not in a:
                        error(skill_name, f"{prefix}.assertions[{j}] missing field: {field}")


def main():
    if not SKILLS_DIR.exists():
        print("❌ 'skills/' directory not found. Run from repo root.")
        sys.exit(1)

    skill_dirs = sorted(
        d for d in SKILLS_DIR.iterdir() if d.is_dir() and not d.name.startswith(".")
    )

    if not skill_dirs:
        print("⚠️  No skill directories found under skills/")
        sys.exit(0)

    print(f"🔍 Validating {len(skill_dirs)} skill(s)...\n")

    for skill_dir in skill_dirs:
        validate_skill(skill_dir)

    # ── Report ────────────────────────────────────────────────────────────────
    if warnings:
        print("Warnings:")
        for w in warnings:
            print(w)
        print()

    if errors:
        print("Errors:")
        for e in errors:
            print(e)
        print(f"\n💥 Validation failed — {len(errors)} error(s) found.")
        sys.exit(1)

    print(f"✅ All {len(skill_dirs)} skill(s) passed validation.")
    if warnings:
        print(f"   {len(warnings)} warning(s) — review but not blocking.")


if __name__ == "__main__":
    main()
