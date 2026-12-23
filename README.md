# performance-testing-skills

A collection of [Claude Code](https://claude.ai/code) skills for performance and load
testing. Install one or all — each skill activates automatically when you describe a
relevant task.

## Install

```bash
# Install all skills in this repo
npx skills add rcampos09/performance-testing-skills

# Install a specific skill
npx skills add rcampos09/performance-testing-skills --skill gatling-best-practices
```

Compatible with **Claude Code**, **Cursor**, and **Windsurf**.

## Available Skills

| Skill | Version | Triggers on | Languages |
|---|---|---|---|
| [`gatling-best-practices`](skills/gatling-best-practices/SKILL.md) | 1.2.3 | Gatling, simulations, injection profiles, feeders, the Gatling Maven and Gradle plugins, migrating a JMeter or k6 test to Gatling | Java · Kotlin · Scala · TypeScript · JavaScript |
| [`performance-testing-strategy`](skills/performance-testing-strategy/SKILL.md) | 1.4 | performance test plan, which test types to run (Smoke, Load, Stress, Spike, Soak), how many users, sizing the load, SLA definition, where to start | Tool-agnostic |
| [`k6-best-practices`](skills/k6-best-practices/SKILL.md) | 1.5 | k6, executors, scenarios, thresholds, checks, SharedArray, arrival rate, open and closed model, WebSocket, gRPC | JavaScript · TypeScript |
| [`locust-best-practices`](skills/locust-best-practices/SKILL.md) | 1.3.1 | Locust, locustfile, HttpUser, TaskSet, wait_time, catch_response, LoadTestShape, spawn rate, distributed runs | Python |
| [`performance-report-analysis`](skills/performance-report-analysis/SKILL.md) | 1.4 | analyze test results, p95 high, error rate under load, bottleneck analysis, technical and business reports, explain results to a manager | Tool-agnostic |

Each skill says in its description what it is **not** for, so the right one is picked when
several could apply (for example, writing a k6 script versus interpreting its results).

## How it works

Once installed, skills activate automatically — no slash command needed. Just describe
your task in natural language and Claude picks up the right skill.

Each skill delivers:
1. **A complete, runnable file** — never a partial snippet
2. **The exact run command** with environment parameters
3. **A one-line explanation** of the approach chosen and why

## Requirements

What each tool needs, and the versions the skills' examples were last run with.

| Tool | Requirement | Last verified with |
|---|---|---|
| Java (Gatling, JVM languages) | 11 or later (Gatling 3.17 is compiled for Java 11) | Java 21 |
| Maven | no minimum declared by the Gatling plugin | 3.9.9 |
| Gradle | Gradle 9 works with the Gatling plugin | 9.3.1 |
| Node.js (Gatling JS/TS) | no minimum declared by the Gatling packages | 24 |
| Gatling | 3.17 (scaffold and examples) | 3.17.0 |
| k6 | 0.57 or later to run TypeScript directly; older versions were not tested | 2.4.0 |
| Python (Locust) | 3.11 or later (`pip install locust`) | 3.13 with Locust 2.48 |

Windows: `scripts/scaffold.ps1` covers Java, Kotlin and Scala only and was not run on Windows.
For Gatling JavaScript or TypeScript projects use `scripts/scaffold.sh` (WSL or Git Bash). Locust's
`--processes` option is not available on Windows outside WSL.

## Quality & security

Every skill follows the [Skill Authoring Standard](docs/SKILL-AUTHORING-STANDARD.md)
(based on Anthropic's skill best practices) and is scanned in CI with
[NVIDIA SkillSpector](https://docs.nvidia.com/skills/scanning-agent-skills).

Code examples and commands are run against real targets before they are published, and the
numbers in the guidance are checked by calculation or measurement. [`CHANGELOG.md`](CHANGELOG.md)
records what was found and fixed in each skill.

## Author

**Rodrigo Campos Tapia**
- Email: [rcampos.tapia@gmail.com](mailto:rcampos.tapia@gmail.com)
- Web: [rodrigo-campos.dev](https://rodrigo-campos.dev/)
- LinkedIn: [linkedin.com/in/rcampostapia](https://www.linkedin.com/in/rcampostapia/)

## License

MIT
