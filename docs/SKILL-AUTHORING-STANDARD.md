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
- Every reference over 100 lines starts with a table of contents (the validator fails the build otherwise).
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

## Verify by running
Guidance that reads well can still be wrong. In this repo, running the examples found a gRPC interceptor that recorded failed calls as successes, scaffolds that did not build, and formulas that were off by 25% to 50%. For each skill:
- Run every code example and command against a real target (a local server is enough), including the failure paths: wrong credentials, missing environment variables, an unreachable host.
- Recompute every number and formula, and check numeric claims (thresholds, durations, version requirements) against official documentation or a measurement. If no source exists, label the value as a heuristic.
- State the versions an example was verified with, and say plainly what was not tested.
- Keep claims about a tool's behavior (defaults, exit codes, supported features) tied to what the installed version does, not to memory.

## Security scan
```bash
python -m pip install --upgrade skillspector   # Python 3.12 or 3.13
skillspector scan skills/<name>/ --no-llm      # static, no credentials (same as CI)
skillspector scan skills/<name>/               # adds semantic analysis; needs a model provider
```
- Release is blocked by any CRITICAL or HIGH finding until fixed or formally accepted.
- Semantic analysis may send file contents to the configured model provider; run it locally only.
- Accepted findings go in a `.skillspector-baseline.yaml` with a written justification in the PR.

### Writing for the scanner
Things that triggered findings in this repo, and what to do instead:
- Do not quote attack strings, even to warn about them (for example the usual "ignore previous instructions" phrase): the scanner reads them as an injection attempt. Describe the behavior in other words.
- Keep `curl ... | sh` and similar out of skill text and eval prompts. Use a harmless stand-in command.
- Avoid unpinned `npx <package>` in instructions (rule RP1); pin a version or use the project's own script.
- A double-quoted phrase inside bold text (`**"like this"**`) stopped the scanner's parser for the rest of the file (rule AE1). Use a code span instead.
- Rule AE1 ("referenced artifact not completely inspected") is a coverage gap, not a risk. CI ignores it, but try to find its cause before accepting it.
- JavaScript template literals (`${...}` inside backticks) in code blocks make the parser report an unresolved expansion boundary (AE1) for the file. It is not tied to one line: rewriting only the flagged lines moves the diagnostic elsewhere, and only removing every `${` clears it. `k6-best-practices` accepts this rather than weaken idiomatic examples; in other skills prefer plain string concatenation if the code reads the same.

## Release checklist
- [ ] `python scripts/validate_skills.py` passes
- [ ] Every code example and command was run, or its claim was checked against a source (see "Verify by running")
- [ ] SkillSpector static and semantic scans: no CRITICAL or HIGH
- [ ] Version bumped in frontmatter and recorded in `CHANGELOG.md`
- [ ] Evals benchmarked, delta at or above the baseline
- [ ] `CLAUDE.md` and `README.md` tables updated
