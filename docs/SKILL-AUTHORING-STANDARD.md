# Skill Authoring Standard

Single checklist every skill in this repo must pass. It combines the
[Anthropic skill best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
with the checks of [NVIDIA SkillSpector](https://docs.nvidia.com/skills/scanning-agent-skills).

## Table of Contents
- [Frontmatter](#frontmatter)
- [Content](#content)
- [Progressive disclosure](#progressive-disclosure)
- [Scripts](#scripts)
- [Evals](#evals)
- [Security scan](#security-scan)
- [Release checklist](#release-checklist)

## Frontmatter
- `name`: matches directory, max 64 chars, lowercase/digits/hyphens, no `anthropic` or `claude`, no XML tags. Existing `*-best-practices` names are kept on purpose so installs do not break.
- `description`: max 1024 chars, third person, says WHAT it does and WHEN to use it, with tool-specific triggers. Do not use generic triggers ("load testing") that other skills in this repo also cover; add "Not for X, use Y" when skills could be confused.
- Same fields in every skill: `license`, `compatibility`, `model`, `metadata.author`, `metadata.version`, `metadata.tags`.

## Content
- Only add what Claude does not already know. Prefer one default approach plus an escape hatch over lists of options.
- One term per concept, used consistently.
- No date-conditional instructions. Deprecated material goes in a `<details>` "Old patterns" block.
- Complex workflows: a copyable `- [ ]` checklist and a validate → fix → repeat loop ("only proceed when validation passes").
- Strict outputs use "ALWAYS use this exact template"; flexible ones say "sensible default, use judgment".

## Progressive disclosure
- `SKILL.md` body under 500 lines (target about 400); it acts as an index and says when to load each reference.
- References live in `references/`, linked directly from `SKILL.md` (one level deep, never reference → reference).
- Every reference over 100 lines starts with a table of contents.
- Descriptive file names (`EXECUTORS.md`, not `doc2.md`). Forward slashes only.

## Scripts
- Handle errors inside the script; do not leave failures for Claude to improvise.
- Document every constant (no unexplained numbers).
- State intent in `SKILL.md`: "run `scripts/x`" vs "read `scripts/x`".
- List required tools and an install step; never assume they exist.
- No network downloads of code, no `eval`, no `sudo`, no destructive commands outside the target project.

## Evals
- At least 3 evals in `evals/evals.json`, each with assertions.
- Benchmark with skill-creator before a release (see `CLAUDE.md`, Level 3); spot-check with Haiku, Sonnet and Opus.

## Security scan
```bash
python -m pip install --upgrade skillspector   # Python 3.12 or 3.13
skillspector scan skills/<name>/ --no-llm      # static, no credentials (same as CI)
skillspector scan skills/<name>/               # adds semantic analysis; needs a model provider
```
- Release is blocked by any CRITICAL or HIGH finding until fixed or formally accepted.
- Semantic analysis may send file contents to the configured model provider; run it locally only.
- Accepted findings go in a `.skillspector-baseline.yaml` with a written justification in the PR.

## Release checklist
- [ ] `python scripts/validate_skills.py` passes (use `STRICT_TOC=1` to enforce TOCs)
- [ ] SkillSpector static and semantic scans: no CRITICAL or HIGH
- [ ] Version bumped in frontmatter and recorded in `CHANGELOG.md`
- [ ] Evals benchmarked, delta at or above the baseline
- [ ] `CLAUDE.md` and `README.md` tables updated
