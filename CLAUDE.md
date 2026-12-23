# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Purpose

This repo is an **Agent Skills repository** for publishing performance testing skills to [skills.sh](https://skills.sh) / [agentskills.io](https://agentskills.io). It does not contain runnable tests — it contains skill definitions that guide AI agents in building them.

Each skill lives in `skills/<skill-name>/` and is independently installable. The repo is designed to grow: new skills for other tools (k6, JMeter, Locust, etc.) follow the same structure.

## Repository Structure

```
skills/
└── <skill-name>/          ← directory name must match the `name` field in frontmatter
    ├── SKILL.md            ← required; YAML frontmatter + markdown instructions
    ├── evals/              ← optional; evals.json test cases for quality assurance
    │   └── evals.json
    ├── references/         ← optional; topic files loaded on demand by agents
    │   └── PROTOCOLS.md
    └── scripts/            ← optional; automation scripts referenced from SKILL.md
        ├── scaffold.sh
        └── validate.sh
```

The standard discovery path for the skills CLI is `skills/<skill-name>/SKILL.md`. No category subfolders.

## SKILL.md Format

Every skill file must follow the [Agent Skills specification](https://agentskills.io/specification):

```yaml
---
name: skill-name          # required: lowercase, hyphens only, max 64 chars, must match parent dir name
description: >            # required: max 1024 chars, must say WHAT the skill does AND WHEN to use it
  ...
license: MIT              # optional but recommended
compatibility: ...        # optional; list supported agents (Claude Code, Cursor, Windsurf) and runtimes
model: sonnet             # optional; which Claude model to use (sonnet recommended for code generation)
allowed-tools: Read, Bash # optional; restricts tools when skill is active (omit to allow all tools)
metadata:                 # optional
  author: ...
  version: "1.0"
---
```

**`name` constraints:** lowercase + hyphens only · no leading/trailing hyphens · no consecutive hyphens (`--`) · max 64 chars · must exactly match the parent directory name.

**`description` constraints:** must include both what the skill does and the trigger conditions (when to use it) · max 1024 chars · include keywords agents can match on.

## Content Guidelines

- Keep `SKILL.md` under 500 lines. Move detailed reference material to `references/`.
- Files in `references/` are loaded on demand — keep them focused and single-topic.
- The body has no format restrictions; write whatever helps agents perform the task.
- Recommended sections: When to Use · Instructions · step-by-step DSL guidance · Best Practices.

## Adding a New Skill

1. Create `skills/<new-skill-name>/SKILL.md` — the directory name must equal the `name` frontmatter field.
2. Validate frontmatter against the constraints above before committing.
3. If the body exceeds ~500 lines, extract reference material into `skills/<new-skill-name>/references/`.
4. Run every code example and command before publishing (see "Verify by running" in the standard).
5. Add the skill to the `Current Skills` table below and to `README.md`.

## Testing a Skill

There are four levels of testing, from fastest to most thorough. All skills must follow
[docs/SKILL-AUTHORING-STANDARD.md](docs/SKILL-AUTHORING-STANDARD.md).

### Level 0 — Security scan (every push, also run locally)

CI runs [NVIDIA SkillSpector](https://docs.nvidia.com/skills/scanning-agent-skills) statically (`--no-llm`, SARIF) on every skill. Run it locally, including the semantic (LLM) analysis, before opening a PR:

```bash
python -m pip install --upgrade skillspector   # Python 3.12 or 3.13
skillspector scan skills/<skill-name>/ --no-llm
skillspector scan skills/<skill-name>/          # needs a model provider; may send file contents to it
```

No CRITICAL or HIGH findings may remain. See "Writing for the scanner" in the standard for what tends to trigger findings.

### Level 1 — Structural validation (automatic, every push)

The CI workflow (`.github/workflows/validate-skills.yml`) runs `scripts/validate_skills.py` on every push to `main`. It validates frontmatter, name constraints (including reserved words), line count, evals.json structure and the minimum of 3 evals, that every `references/` file linked from `SKILL.md` exists, and that references over 100 lines have a table of contents. Free, no API key required.

Run locally before committing:

```bash
python3 -m venv /tmp/skills-venv
/tmp/skills-venv/bin/pip install PyYAML -q
/tmp/skills-venv/bin/python scripts/validate_skills.py
```

### Level 2 — Manual smoke test (quick check)

After any change to a skill, install and run a prompt in a clean directory:

```bash
# 1. Create a clean test directory
mkdir ~/skills-test && cd ~/skills-test

# 2. Install the updated skill
npx skills add rcampos09/performance-testing-skills --skill <skill-name> --yes

# 3. Open Claude Code and run a test prompt
# 4. Analyze the output — look for missing patterns, wrong syntax, or incomplete scripts
# 5. Fix issues in the skill files, commit, push
```

### Level 3 — Benchmark with skill-creator (before releases)

Use [skill-creator](https://github.com/anthropics/skills/tree/main/skills/skill-creator) to run the `evals/evals.json` test cases and measure quality quantitatively. Runs each eval **with** and **without** the skill, then grades the output against assertions using Claude as a judge.

**One-time setup:**

```bash
mkdir ~/skill-creator-workspace
cd ~/skill-creator-workspace
npx skills add anthropics/skills --skill skill-creator --yes
```

**Running a benchmark** (open Claude Code in `~/skill-creator-workspace`):

```
Test my skill <skill-name> located at
/path/to/skills/<skill-name>/
Use the evals in evals/evals.json.
Create a workspace at ~/skill-creator-workspace/<skill-name>-iteration-1
```

**What the benchmark produces:**

| Metric | Meaning |
|---|---|
| Pass rate with skill | % of assertions that pass when skill is active |
| Pass rate without skill | Baseline — what the model does alone |
| Delta | The value the skill adds (+pp = percentage points) |
| Tokens | Cost per response (with skill costs more — expected) |

**How to interpret results:**
- Delta > 0 → skill adds value; the higher the better
- Same result with and without skill → assertion may be too easy, or skill doesn't help here
- Assertion fails in both → gap in SKILL.md — add explicit instruction
- Assertion passes without skill but fails with → skill is confusing the model — simplify that section

**After reviewing results**, fix the specific assertion gap in SKILL.md, bump the `version` in frontmatter, commit, and re-run to confirm the fix.

**Baseline benchmarks (single run per eval, graded blind with skill-creator's grader agent, so differences under ~20pp are noise):**

| Skill | Evals | With skill | Without skill | Delta |
|---|---|---|---|---|
| `performance-testing-strategy` v1.4 | 8 | 95.5% | 75.0% | +20.5pp |
| `gatling-best-practices` v1.2.2 | 7 | 97.2% | 83.3% | +13.9pp |
| `k6-best-practices` v1.5 | 6 | 97.1% | 85.3% | +11.8pp |
| `performance-report-analysis` v1.4 (*) | 14 | 97.0% | 86.4% | +10.6pp |
| `locust-best-practices` v1.3 | 13 | 91.5% | 83.1% | +8.4pp |

(*) v1.3 scored 83.3% against 86.4%, below the model alone, because it asked questions before analyzing; v1.4 fixed that and only evals 1, 5, 7 and 11 were re-run.

**Repeated runs (3 per eval) on the evals where the first run showed a difference:** the scores were nearly identical from run to run (most evals gave the same score all three times), so the gaps are systematic, not run-to-run noise. On those evals only: strategy 100% vs 71.7% (+28.3pp, 6 evals), report-analysis 100% vs 72.0% (+28.0pp, 5), locust 91.2% vs 68.4% (+22.8pp, 4), gatling 98.5% vs 80.3% (+18.2pp, 4), k6 95.5% vs 83.3% (+12.1pp, 4). Because those evals were picked for showing a gap, these figures overstate the whole-suite delta; averaging them back into the full suites gives strategy +21.2pp, gatling +11.1pp, report-analysis +10.6pp, k6 +7.8pp, locust +7.3pp (the evals with no gap in run 1 were not repeated).

Results before this table (k6 1.3: +16pp, Gatling 1.1: +36pp) used an earlier model and less direct assertions, so they are not comparable. Grade blind with the `grader` agent; grading your own outputs biases the result.

## Installing Skills

Skills are installed via the `skills` CLI from [skills.sh](https://skills.sh):

```bash
# Install all skills in the repo
npx skills add rcampos09/performance-testing-skills

# Install a specific skill by name within the repo
npx skills add rcampos09/performance-testing-skills --skill gatling-best-practices
npx skills add rcampos09/performance-testing-skills --skill performance-testing-strategy
npx skills add rcampos09/performance-testing-skills --skill k6-best-practices
npx skills add rcampos09/performance-testing-skills --skill locust-best-practices
npx skills add rcampos09/performance-testing-skills --skill performance-report-analysis

# Opt out of anonymous telemetry
DISABLE_TELEMETRY=1 npx skills add rcampos09/performance-testing-skills
```

The CLI discovers skills automatically from the `skills/<name>/SKILL.md` path convention.

## Current Skills

| Skill | Version | File | Description |
|---|---|---|---|
| `gatling-best-practices` | 1.2.3 | `skills/gatling-best-practices/SKILL.md` | Guides building production-ready Gatling load test scenarios (Java, Kotlin, Scala, JS, TS) |
| `performance-testing-strategy` | 1.4 | `skills/performance-testing-strategy/SKILL.md` | Guides QA engineers in designing a complete performance testing strategy (Smoke, Load, Stress, Spike, Endurance) |
| `k6-best-practices` | 1.5 | `skills/k6-best-practices/SKILL.md` | Guides developers and testers in writing production-ready k6 load test scripts (JavaScript, TypeScript) |
| `locust-best-practices` | 1.3.1 | `skills/locust-best-practices/SKILL.md` | Guides developers and testers in writing production-ready Locust load test scripts (Python) |
| `performance-report-analysis` | 1.4 | `skills/performance-report-analysis/SKILL.md` | Interprets load test results, identifies bottlenecks, and produces technical and business reports |

Keep the version here in step with `metadata.version` in each `SKILL.md` and with `CHANGELOG.md`.

## References

- [Agent Skills Specification](https://agentskills.io/specification)
- [skills.sh](https://skills.sh)
- [agentskills/agentskills on GitHub](https://github.com/agentskills/agentskills)
