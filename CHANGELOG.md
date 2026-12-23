# Changelog

All notable improvements to performance-testing-skills are documented here.
Entries are grouped by skill and ordered from newest to oldest.
Benchmark data comes from [skill-creator](https://github.com/anthropics/skills/tree/main/skills/skill-creator) iterations.

Format: `[version] — date | benchmark results | key findings | what was fixed`

---

## locust-best-practices

### [1.3.1] — 2026-12-23 (distributed runs checked as separate processes)

Master and workers were run as separate processes on one machine (`--master`, `--worker`, `--expect-workers`, `--master-port`) against a local server. Not run: separate machines, so network and firewall behavior is untested. Results:
- Works as documented: 4 users across 2 workers used 4 different CSV rows, with and without `WORKER_COUNT` (the worker receives `expect_workers` from the master); 2 worker commands with `--processes 2` each satisfied `--expect-workers 4` and shared the rows correctly; the master exited 0.
- **Documentation gap, now fixed:** with `-f -` the worker gets only the locustfile, saved in a temporary directory. The CSV path built from `__file__` pointed to that directory, the worker crashed with `FileNotFoundError`, and the master waited forever on "0 of 2 connected". The same happens with an `import` of a local module (`ModuleNotFoundError`). `RUNNING.md` now says what `-f -` sends and recommends running `-f locustfile.py` with the project on each worker; `DESIGN-PATTERNS.md` Pattern 2 takes the CSV path from `DATA_FILE` when set (verified with `-f -` workers started in an empty directory).

### [1.3] — 2026-12-22 (standards alignment + guidance verified by running it)

**Repeated runs (3 per eval, 4 evals that showed a gap):** with skill 91.2%, without 68.4%, +22.8pp on those evals; the CSV parameterization eval varied most without the skill (2, 1 and 3 of 4).

**Benchmark of v1.3 (13 evals, 1 run each, blind grader agents):** with skill 54/59 (91.5%), without skill 49/59 (83.1%), +8.4pp. The skill scored higher in 5 evals, equal in 8 and lower in none; the largest gap was CSV parameterization (4/4 against 2/4).

Every example and claim was run against Locust 2.48.0 with local HTTP, WebSocket and gRPC servers. What failed or was wrong:
- **gRPC interceptor reported failed calls as successes** (stats showed 0% failures while the log filled with `_InactiveRpcError`): `method(...)` returns a future and the error only surfaces when the result is requested, outside the `try/except`. It now waits with `call.exception()`; the task catches `grpc.RpcError`. The example also installed a `grpc-gevent` package that does not exist on PyPI and imported `grpc_gevent`; gevent support is `grpc.experimental.gevent` in `grpcio`, and the `grpc-interceptor` install was missing.
- **WebSocket client raised `UnboundLocalError`** on any failed send or receive (`result` was only defined inside the `try`).
- **CSV loader gave the same rows to users on different workers** in distributed runs (4 users, 4 rows, 2 workers: rows 1 and 2 used twice, 3 and 4 never). Rows are now split per worker with `worker_index`; a worker with no rows logs an error and quits.
- **The standard template misbehaved on failure:** after a failed login, users kept sending requests with `Bearer None` (16 of 21 requests were noise); now `self.stop()`. The environment check inside a `test_start` listener did not stop the run (Locust only logs listener exceptions); it now runs at import and exits with a clear message.
- `constant_throughput` was described as an open model with fixed RPS; it is a per-user rate cap in a closed model.
- `compatibility` said Python 3.8+; current Locust requires 3.11+.
- `FastHttpUser`: the claim that it lacks cookie support was false (verified).
- `weight` sets the share of users, not of traffic. The claim that login in `__init__` fails because the client is not initialized was false when `super().__init__()` runs first.
- `RUNNING.md`: Locust exits 1 by default when requests fail (the old text said 0); `--processes` cannot be combined with `--master` and is unsupported on Windows (except WSL); the SLA listener now reports every breach instead of only the first and no longer gates on the mean; `upload-artifact@v4` → `v7`; a log field named `user_id` held the user count.
- Evals: `self.user_id` (which does not exist in Locust) was accepted as a valid solution in eval 5; the exit-code eval 8 asserted the wrong default. Added evals 9-13 (failed login noise, env check that does not stop the run, gRPC hidden failures, distributed CSV rows, `constant_throughput` and RPS).

**Structure:** description rewritten (Locust-specific triggers, "not for" boundaries), workflow checklist with a smoke-test loop, reference-loading table, table of contents in all references.

**SkillSpector (static):** score 16 → 9 (`SAFE`), coverage 100%; the `EA4` warning ("loop forever" wording in a TaskSet note) is gone.

### [1.1] — 2026-03-15 (iteration 1 — fixes applied)

**Benchmark (iteration 1):**

| Config | Pass Rate | Time | Tokens |
|---|---|---|---|
| with_skill | 95.1% | 77.8s | 19,383 |
| without_skill | 91.4% | 70.0s | 12,193 |
| Delta | **+3.7pp** | +7.8s | +7,190 |

**Key findings:**
- Eval 7 (WebSocket) is the biggest win: with_skill 100% vs. without_skill 60%. Skill correctly enforces `abstract=True` on the base WebSocket user class — baseline missed this entirely.
- Eval 5 (CSV parameterization) showed a regression: with_skill 75% vs. without_skill 100%. Skill-guided agent stored `self.username` but forgot `self.password`. Guidance was not explicit enough.
- Evals 2, 3, 4, 6, 8 tie at 100% — `catch_response`, `LoadTestShape`, `name=`, `weight`, and `quitting` event are well-known enough that baseline handles them without the skill.
- Eval 1 assertion was too strict: penalized a correct `LoadTestShape` response that properly omits `-u`/`-r` flags.

**Fixes applied:**

| Issue | Fix |
|---|---|
| Eval 5 regression — only `self.username` stored | Added explicit instruction: store **all** CSV fields as instance attributes (`self.username` AND `self.password`) |
| Eval 1 assertion too strict | Reworded to accept LoadTestShape responses without `-u`/`-r` |

### [1.2] — 2026-03-15 (iteration 2 — fixes confirmed)

**Benchmark (iteration 2 — v1.2 vs v1.1):**

| Config | Pass Rate | Time | Tokens |
|---|---|---|---|
| with_skill (v1.2) | **100% (8/8)** | — | +1,088 vs v1.1 |
| old_skill (v1.1) | **100% (8/8)** | — | — |
| Delta | 0pp (ceiling) | +2.6s | +6% |

**Fix confirmed:** Eval 5 (CSV parameterization) — `self.password` now stored correctly (was 75% in iter 1, now 100%). DESIGN-PATTERNS.md updated with thread-safe `itertools.cycle` + `threading.Lock` pattern.

**Improvement vs. iteration 1:** 95.1% → 100% (+4.9pp). Both configs at ceiling — baseline already knows Locust well. Skill value concentrated in advanced cases (WebSocket, CSV distribution).

### [1.0] — 2026-03-15 (initial release)

---

## k6-best-practices

### [1.5] — 2026-12-22 (standards alignment: Anthropic best practices + SkillSpector)

**Repeated runs (3 per eval, 4 evals that showed a gap):** with skill 95.5%, without 83.3%, +12.1pp on those evals; scores were stable across runs.

**Benchmark of v1.5 (6 evals, 1 run each, blind grader agents):** with skill 33/34 (97.1%), without skill 29/34 (85.3%), +11.8pp. The model alone missed `sleep()` between requests, the three check/threshold mechanisms, the `preAllocatedVUs` formula and the fact that `open()` only works in the init context. Eval 6 `bundler_optional_and_pinned` failed in both configurations because no answer gave an unversioned command and none gave a pinned one; the assertion was over-specific and now only requires a pinned version when an esbuild command is given.

**Changes:**
- `SKILL.md` reduced from 496 to ~370 lines. Thresholds/custom metrics moved to `references/THRESHOLDS-AND-METRICS.md`, CLI/run commands and TypeScript running to `references/RUNNING.md`. A table in Step 1 states when to load each reference.
- Description rewritten: specific k6 triggers, explicit "not for" boundaries (Gatling, Locust, JMeter, strategy, report analysis).
- Added a workflow checklist with a validate-and-fix loop (`k6 inspect`, then a smoke run).
- Replaced the five-block reference sections with one complete, runnable skeleton (verified with `k6 inspect`).
- TypeScript: k6 v0.57+ runs `.ts` natively (types are stripped, not checked), so the default is `k6 run src/load.ts` plus `tsc --noEmit`. esbuild is optional for npm dependencies and pinned (`esbuild@0.28.2`); `@types/k6` updated from `^0.54.0` to `^2.4.1`.
- **Bug fix:** the old esbuild command produced a bundle with no exports (k6 failed with `no exported functions in script`) and did not resolve `k6/*` imports. Now uses `--format=esm --external:k6 --external:'k6/*'`.
- Added table of contents to all reference files and a 6th eval (TypeScript project setup).

**SkillSpector (static):** score 71 → 49 (`DO_NOT_INSTALL` → `CAUTION`), coverage 40% → 71%. One `AE1` finding remains: the scanner's bounded parser reports a `static_parse_limit` ("expansion boundary unresolved") in `SKILL.md` and `references/DESIGN-PATTERNS.md`, so it lists the reference as partially inspected. Checked on scratch copies: the trigger is JavaScript template literals (`${...}`); replacing every `${` makes the diagnostic disappear, but keeping `${` in any single region of the file makes it reappear at a different place (it moved from line 317 to 145 to 380 as lines were removed or neutralized), and rewriting only the flagged lines had no effect. Fixing it would mean dropping template literals from all 27 uses in idiomatic k6 examples, which makes the examples worse for no security gain. Accepted: a scanner limit, not a risk; the CI gate ignores `AE1` explicitly.

### [1.4] — 2026-03-15 (iteration 2 — structural improvement confirmed)

**Benchmark (iteration 2 — v1.4 vs v1.3):**

| Config | Pass Rate | Time | Tokens |
|---|---|---|---|
| with_skill (v1.4) | **100%** | 79.6s | 20,064 |
| old_skill (v1.3) | **100%** | 74.5s | 19,479 |
| Delta | 0pp | +5.1s | +585 |

**Key finding:** Both versions scored 100% — the `clarifies_open_is_init_only` failure in iteration 1 was **statistical noise** (N=1 per eval), not a systematic gap. Deltas under ~20pp are unreliable with a single run per eval.

**What this means for the skill:** v1.4 moves the `open()` dual-error instruction to the Output Format section (more prominent placement) — a structural improvement that cannot be measured at N=1 but follows best practices for instruction visibility.

**Statistical note:** To reliably detect gaps < 20pp, run each eval N ≥ 3 times. This applies to all skills in this repo.

---

### [1.3] — 2026-03-14

**Benchmark (iteration 1):**

| Config | Pass Rate | Time | Tokens |
|---|---|---|---|
| with_skill | 95% ± 11% | 61.4s | 19,557 |
| without_skill | 78.8% ± 5% | 43.5s | 10,616 |
| Delta | **+16pp** | +17.9s | +8,941 |

**Key findings:**
- Skill excels at enforcing explicit executor patterns, p95×1.2 VU sizing formula, and all 3 failure mechanisms (`check()` / threshold / `fail()`)
- `clarifies_open_is_init_only` failed in both configs — skill had the information but no instruction to surface it when fixing OOM issues. Baseline already knows this, so the assertion doesn't discriminate

**Fix:** Added explicit instruction: when fixing any `open()` or OOM issue, always clarify both error variants (OOM from plain variable vs. runtime error from `open()` inside `default()`).

### [1.2] — 2026-03-07 _(prior to skill-creator benchmarking)_
Improved `open()` error distinction, import ordering, TS setup, and modular trigger.

### [1.1] — initial release

---

## gatling-best-practices

### [1.2.3] — 2026-12-23 (documentation)

- `scaffold.ps1` and the PowerShell line in `SKILL.md` now say plainly that the script was never run on Windows; it will not be tested, so check the generated project before relying on it.

### [1.2.2] — 2026-12-22 (Scala `asJson` fix + benchmark pilot)

**Repeated runs (3 per eval, 4 evals that showed a gap):** with skill 98.5%, without 80.3%, +18.2pp on those evals; scores were stable across runs.

**Benchmark pilot (v1.2.1, 6 evals, 1 run each, Sonnet 5.5 executors, graded blind by skill-creator's grader agent):** with skill 31/32 (96.9%), without skill 27/32 (84.4%), +12.5pp. With one run per eval this is below the ~20pp noise threshold, so it shows the skill does not hurt, not that it helps by a measured margin. No assertion passed without the skill and failed with it. Without the skill the model already satisfied most assertions (Kotlin/Gradle, env variables and the Gradle plugin error scored the same); the differences were in what the assertions did not measure: a wrong import (`status` from the core package) and a file name Gatling would not discover in the TypeScript migration, a `pause()` missing from the fixed scenario, older Gatling and plugin versions.

**Benchmark of v1.2.2 with the corrected 7 evals (1 run each, blind grader agents):** with skill 35/36 (97.2%), without skill 30/36 (83.3%), +13.9pp. Evals 1, 3, 4, 5 and 6 reused the responses from the pilot (the v1.2.2 change only touches the Scala note); eval 2 with skill and eval 7 were rerun. Again below the ~20pp noise threshold for a single run, but the direction is consistent: the skill scored higher in 4 of 7 evals, equal in 3, lower in none. Without the skill the model missed: a `pause()` in the fixed scenario (eval 2), a response-body check (eval 1), correct imports plus a discoverable `*.gatling.ts` file and `tsconfig.json` (eval 3), and an explicit statement that `process.env` is unavailable (eval 5). Eval 7 did not discriminate (both answers used `.asJson` correctly) and one of its assertions wrongly required Scala imports; that assertion now only checks the parentheses.

- **Fixed a wrong claim in the skill found by the benchmark graders and confirmed by compiling:** `SKILL.md` said `.asJson()` does not chain after `.body()` in Scala. It does chain; the compile error comes from the parentheses. In Scala `asJson` takes none: `.body(...).asJson` compiles, `.asJson()` fails with `not enough arguments for method apply` (Gatling 3.17.0, Scala 2.13).
- Checked and left unchanged: `-DbaseUrl` / `-Dusers` on `gradle gatlingRun` do reach the Gatling JVM with plugin 3.17.0 (a probe printed both values), so no `systemProperties` block is needed.
- Evals: `extracts_token_with_saveAs` (eval 1) could not pass on a login-only test and now checks the response body; `typescript_syntax` (eval 3) named the non-existent `@gatling.io/sdk` package and is now `typescript_imports_resolve`; the eval 3 injection assertion accepts the open or closed equivalent of the JMeter thread group; the eval 4 token assertion accepts `jmesPath`; the eval 5 assertion requires stating that `process.env` is unavailable. Added `project_is_discoverable` (eval 3: `*.gatling.ts` in `src/` plus `tsconfig.json`) and eval 7 (Scala JSON content type).

### [1.2.1] — 2026-12-22 (compatibility metadata)

- `compatibility` no longer claims "Node.js 18+": the Gatling JS packages declare no minimum Node version, and only Node 24 was run. "Java 11+" is confirmed: the Gatling 3.17.0 classes are compiled for Java 11 (class-file major version 55); runs used Java 21.

### [1.2] — 2026-12-22 (standards alignment + scaffold fixes verified by running them)

**Scaffold fixes.** Every generated project was built and run against a local HTTP server (Gatling 3.17.0, Java 21, Gradle 9.3, Node 24). Running the generated output exposed the failures below (Java + Maven and Scala + Maven needed no template fix):
- **TypeScript/JavaScript crashed on first run** with `ReferenceError: process is not defined`: the templates used `process.env`, which does not exist in Gatling's JS runtime. They now use `getEnvironmentVariable` (also fixed in `DESIGN-PATTERNS.md`).
- **JS/TS feeder not found:** `users.csv` was written to `src/resources/`; Gatling reads `resources/` at the project root.
- **Gradle (all languages) failed to build:** no language plugin before `io.gatling.gradle`, no `repositories`, and sources under `src/test/` instead of `src/gatling/`. The pinned Gradle 8.7 wrapper properties (without `gradlew`) and the claim that Gradle 9 is unsupported were wrong and are removed.
- **Kotlin + Gradle:** `status().`is`(200)` lost `is` inside the unquoted heredoc (backticks ran as a command), and `percentile(95)` needs a Double.
- **Kotlin + Maven:** `src/test/kotlin` was not a test source root and `kotlin-stdlib` was missing.
- **Package directory** was created with literal backslashes (`com\/example\/perf`).
- `scaffold.ps1`: JS/TS declared a non-existent npm package (`@gatling.io/sdk`) and wrote no simulation; it now stops with a clear message (PowerShell was not available to test a port). Not tested: the JVM paths of `scaffold.ps1`.
- Hardening: the scripts refuse to write into an existing directory and validate the package and class name.
- Run commands: `gradle gatlingRun --simulation <class>` (the `gatlingRun-<class>` task does not exist); `npm test` instead of an unpinned `npx`.
- Gatling and plugin versions 3.14.5 → 3.17.0 (verified with Maven and Gradle).

**Skill changes:**
- `SKILL.md` reduced from 496 to ~290 lines. Block details moved to `references/DSL-REFERENCE.md`; layouts, build files and a failure lookup table moved to `references/PROJECT-SETUP.md`. A table in Step 1 states when to load each reference.
- Description rewritten: Gatling-specific triggers and explicit "not for" boundaries. Added `model: sonnet`, a workflow checklist with a validate loop, and table of contents in all references.
- Evals: new eval 5 (JS/TS environment variables) and eval 6 (Gradle language plugin error); updated the Gradle and TypeScript run-command expectations.

**SkillSpector (static):** the three unpinned `npx gatling` findings (RP1) are gone. Remaining: LP3, a warning that the skill declares no tool scope although its scripts read environment variables and the generated projects reference the network.

### [1.1] — 2026-03-14

**Benchmark (iteration 1):**

| Config | Pass Rate | Time | Tokens |
|---|---|---|---|
| with_skill | 95.8% ± 8% | 71.4s | 18,676 |
| without_skill | 59.8% ± 31% | 59.5s | 11,266 |
| Delta | **+36pp** | +11.9s | +7,410 |

**Key findings:**
- Biggest win: Kotlin+Gradle eval — skill scores 7/7 vs. baseline's 1/7. Kotlin-specific gotchas (Double literals for `percentile()`, `gatlingRun-<Class>` task format, feeder pattern) are exactly what the skill was built to capture
- `without_skill` has very high variance (±31%) — baseline performance is unpredictable by eval type, confirming the skill's consistency value
- `uses_ramp_not_atOnce` assertion was too strict — penalized `rampConcurrentUsers()` even though it is valid and often more correct than `rampUsers()`

**Fix:** Updated eval assertion to accept any ramp-based strategy (`rampUsers`, `rampConcurrentUsers`, `rampUsersPerSec`).

### [1.0] — initial release

---

## performance-testing-strategy

### [1.4] — 2026-12-22 (standards alignment + formulas checked by measurement)

**Repeated runs (3 per eval, 6 evals that showed a gap):** with skill 100%, without 71.7%, +28.3pp on those evals; whole-suite estimate +21.2pp.

**Benchmark of v1.4 (8 evals, 1 run each, blind grader agents):** with skill 42/44 (95.5%), without skill 33/44 (75.0%), +20.5pp, the only skill above the single-run noise threshold. Without the skill the model skipped the smoke test before endurance or regression tests and put tool-specific code (a k6 script) into the strategy. Eval 1 `sizes_load_at_200_users` and `sizes_spike_at_3x` failed in both configurations because they were wrong: the expected traffic is 3x the normal 200, so the load test is sized at 600 and the spike goes above it, which is what both answers did. Rewritten as `sizes_load_at_expected_peak` and `spike_goes_beyond_expected_peak`; not re-graded.

Test-type parameters were compared with the Grafana k6 test-type documentation, and the throughput formulas were checked with a closed-model test against a 500 ms endpoint.
- **Throughput formula was wrong:** it ignored response time. For 100 users, 5 requests per iteration, 2 s think time and 0.5 s responses it gave 50 RPS; the correct figure is 40 RPS (`users × requests ÷ Σ(response + think)`). Measured: 20 users, 1 s think time, 0.5 s responses produced 13.7 RPS (Little's Law: 13.3; the old formula: 20). With no think time: 38.9 measured, 40 predicted.
- **No sizing method despite promising one:** added peak RPS from daily volume and concurrent users from RPS (Little's Law), with worked examples and the rule to state every assumption.
- **Internal contradiction removed:** `SKILL.md` forbids runtime-specific API names in the strategy, while `METRICS-AND-SLAS.md` listed `runtime.MemStats` and `HeapInuse`. Runtime notes are now generic and marked as use-only-when-the-user-names-the-runtime.
- Test types: load ramp-up 5–15% with a steady state at least 5× the ramp (was 10–20%); soak 2 h minimum, typically 3–8 h (k6 cites 3 to 72 h); stress test also named capacity/breakpoint, with an auto-scaling caution (the environment's scaling policy is measured too); the closed-model coordinated-omission caveat; the open-vs-closed rule of thumb is labeled as common practice, not a tool default.
- Added: do not average percentiles; error-rate thresholds are defaults to adjust to the error budget; the "2× smoke p95" SLAs are provisional regression thresholds; the think-time multiplier is `(response + think) ÷ response`.
- Structure: description with "not for" boundaries, workflow checklist with a verify-and-fix loop, reference table, table of contents in both references. Evals 6-8 added (sizing from daily volume, throughput including response time, breaking point with autoscaling).

**SkillSpector (static):** score 9 (`SAFE`) before and after, coverage 100%; only the EA5 warning (`model` field) remains. This skill had no security findings; the changes are about correctness.

### [1.3] — 2026-03-14 (iteration 2 — fixes confirmed)

**Benchmark (iteration 2):**

| Config | Pass Rate | Time | Tokens |
|---|---|---|---|
| with_skill | **100% (5/5 perfect)** | 179.8s | 26,948 |
| without_skill | 73.4% | 176.3s | 20,301 |
| Delta | **+26.6pp** | +3.5s | +6,647 (+33%) |

**Fixes confirmed:**
- `resource-leak-investigation`: `no_tool_specific_syntax` now passes — JVM flags, Node.js APIs, and Go metric names no longer appear in prerequisites
- `no-sla-defined`: `recommends_smoke_then_load` now passes — skill correctly stops at Smoke → Load for low-risk internal systems

**Improvement vs. iteration 1:** 89.8% → 100% (+10.2pp). Delta grew from +19pp to +26.6pp.

---

### [1.3] — 2026-03-14 (iteration 1)

**Benchmark (iteration 1):**

| Config | Pass Rate | Time | Tokens |
|---|---|---|---|
| with_skill | 89.8% ± 9.5% | 144.2s | 23,535 |
| without_skill | 70.6% ± 8.7% | 100.2s | 12,264 |
| Delta | **+19pp** | +44.0s | +11,271 |

**Key findings:**
1. `no-sla-defined` is the skill's Achilles heel — both configs over-engineer test selection for a 20-user internal system. The quick-selection guide lacked a strong "steady + low-concurrency + internal = Smoke → Load only, stop there" rule. Baseline recommended 5 test types; skill still added Stress.
2. `resource-leak-investigation` had a skill bug — skill injected JVM flags (`-XX:+HeapDumpOnOutOfMemoryError`), Node.js API calls (`process.on()`), and Go metric names into its prerequisites section, causing `no_tool_specific_syntax` to fail — the skill's own content, not Claude going rogue.
3. `no_tool_specific_syntax` is the strongest discriminator — baseline fails it in 4 of 5 evals (always slips into k6 code or tool names). Skill passes 4 of 5 (only failed because of bug above).
4. `full-production-readiness` had an assertion design issue — `load_at_launch_and_year1` rewarded putting Year-1 growth in Load test. The skill correctly assigned it to Stress.
5. Smoke-first enforcement — baseline skips it in 3 of 5 evals. Skill enforces it perfectly in all 5.

**Fixes applied:**

| Eval | Finding | Fix |
|---|---|---|
| `no-sla-defined` | Skill added Stress for a 20-user internal tool | Added row to quick-selection table: "Low-risk internal (≤50 users) → Smoke → Load only, stop here" |
| `resource-leak-investigation` | Skill output included JVM flags and Node.js API calls in metrics section | Added instruction in Step 4: always express metrics in generic terms — never include runtime flags, API calls, or platform-specific names |
| `full-production-readiness` | Eval penalized skill for correctly placing Year-1 growth in Stress | Reworded assertion to accept any test type that addresses both launch and Year-1 horizons |

### [1.2] — 2026-03-07 _(prior to skill-creator benchmarking)_
Added test type tags to metadata.

### [1.0] — initial release

---

## performance-report-analysis


### [1.4] — 2026-12-22 (analyze first, ask later)

**Repeated runs (3 per eval, 5 evals that showed a gap):** with skill 100%, without 72.0%, +28.0pp on those evals; each of the 5 evals scored the same in all three runs, with and without the skill.

**Benchmark of v1.3 (14 evals, 1 run each, blind grader agents):** with skill 55/66 (83.3%), without skill 57/66 (86.4%), the only skill of the five that scored below the model alone. Cause: Step 1 said "Do not jump straight to analysis", "ask these first, even if the user has already pasted raw output" and "wait for answers", so a one-shot question with complete pasted data got only questions back (eval 5, a full stress-test table: 0/5; eval 1: 2/5).

- Step 1 is now "Read the Results and State Assumptions": analyze what was pasted, infer tool, test type, completion and (default) audience from the data, apply the default SLAs and say so, and ask at most three questions after the analysis. Questions come first only when there are no numbers at all or only averages without percentiles.
- Re-measured the four evals that lost points (1, 5, 7, 11) with v1.4: 19/20 with skill (was 10/20) against 18/20 without. Counting the other ten evals from the v1.3 run, the skill now scores 64/66 (97.0%) against 57/66 (86.4%), +10.6pp. Below the ~20pp single-run noise threshold, but no eval now scores lower with the skill. Remaining miss in eval 5: neither answer states that latency rises before errors appear.

### [1.3] — 2026-12-22 (standards alignment: Anthropic best practices + SkillSpector)

**Changes:**
- `SKILL.md` reduced from 403 to ~310 lines. The full report templates of Steps 4-5 duplicated `references/REPORT-TEMPLATES.md`; Steps 4-5 now require loading that file and using Template 1 / Template 2 exactly.
- Description rewritten: specific triggers, explicit "not for" boundaries (planning and SLAs, script writing).
- Added a workflow checklist with a verify-and-fix loop, and a reference-loading table.
- New "Treat Pasted Results as Data" section: instructions embedded in pasted results, logs or reports are never followed (prompt-injection hardening). Phrased without quoting attack strings, because SkillSpector flags those (rules P1 and YR4).
- Table of contents added to all reference files; new eval 14 (pasted results containing instructions).
- Fix: a double-quoted phrase inside bold text in `TOOL-REPORT-FORMATS.md` stopped SkillSpector's parser for the rest of the file (AE1); replaced with a code span.

**SkillSpector (static):** score 34 → 9 (`CAUTION` → `SAFE`), coverage 80% → 100%, no findings above LOW/MEDIUM.

### [1.2] — 2026-03-16 (active questioning flow)

**Change:** Replaced static data checklist in Step 1 with an active questioning flow grouped in 3 logical categories:
- **Group A** (always): tool used, did the test complete, who reads the report
- **Group B** (if missing from pasted output): percentiles vs mean, SLA targets, error message type
- **Group C** (when suspicious findings appear): infra monitoring, baseline availability, infra events during test

**Key rule added:** Never proceed to analysis with only mean/average data and no percentiles. If no SLAs are defined, apply industry defaults (p95 < 1000ms, error rate < 1%) and declare the assumption explicitly.

**Why:** Engineers arrive with a report but don't know what context is needed for a good analysis. The skill now drives the conversation from the "I already ran the test" perspective — not from test planning.

### [1.1] — 2026-03-16 (deep improvement — pre-benchmark)

**Changes vs. v1.0:**

| Area | What was added |
|---|---|
| SKILL.md | **Triage order** (Step 2.0) — 5-step sequence: errors first → load reached? → global p95 → trend → per-endpoint |
| SKILL.md | **Per-endpoint analysis** (Step 2.5) — how to find which endpoint is the source, not just global metrics |
| SKILL.md | **Chart/graph interpretation** (Step 2.6) — how to read response time over time, RPS, VU count, distribution charts |
| SKILL.md | **Spike test and warm-up analysis** (Step 2.7) — recovery time measurement, warm-up exclusion from SLA |
| SKILL.md | 2 new Common Mistakes: warm-up period included in SLA evaluation, reporting only global metrics |
| SKILL.md | Reference to new TOOL-REPORT-FORMATS.md |
| New file | **TOOL-REPORT-FORMATS.md** — field-by-field guide for k6, Gatling, Locust, JMeter, Artillery output; cross-tool metric equivalence table |
| BOTTLENECK-PATTERNS.md | **Pattern 8: Event loop / async saturation** (Node.js, Python asyncio, reactive systems) |
| BOTTLENECK-PATTERNS.md | **Pattern 9: Cache invalidation storm / Thundering Herd** — TTL expiry, stampede pattern, remediation |
| BOTTLENECK-PATTERNS.md | Enhanced Pattern 7 (Cold Start) — per-runtime breakdown of what causes warm-up, hockey-stick chart description |
| evals.json | 5 new evals (total: 13): k6 checks vs http_req_failed distinction, Gatling per-endpoint analysis, spike test recovery, per-endpoint isolation, incomplete data handling |

**Motivation:** QA engineers consistently ask: "What do I look at first?", "How do I read this Gatling/k6 report?", "Why does my global error rate look bad when only one endpoint is failing?". These additions address those exact questions.

### [1.0] — 2026-03-15 (initial release)

**Scope:** Post-test analysis skill — clearly differentiated from `performance-testing-strategy` (pre-test planning).

**What this skill covers:**
- Interpreting load test results from any tool (k6, Gatling, Locust, JMeter, Artillery)
- Classifying findings by severity (Critical / High / Medium / Low / Informational)
- Identifying bottleneck patterns (CPU, memory leak, DB, thread pool, network, third-party)
- Producing a **technical report** for engineers and QA
- Producing a **business report** for stakeholders — metric translation to user impact language
- Detecting regressions against a baseline

**Scope boundary explicitly stated in skill:**
> "This skill covers analysis and communication of results *after* a test has run. For planning which tests to run, sizing VUs, or setting SLAs, use `performance-testing-strategy` instead."

**Reference files:**
- `references/BOTTLENECK-PATTERNS.md` — 7 bottleneck patterns with signatures, confirmation steps, remediation options
- `references/REPORT-TEMPLATES.md` — 3 report templates: technical, business stakeholder, regression gate

**Evals:** 8 evals covering:
1. Load test result interpretation (SLA breach + root cause hypothesis)
2. Technical report generation
3. Business report generation (no jargon, stakeholder language)
4. Error rate pattern — bug vs. capacity signal distinction
5. Stress test analysis + breaking point + recovery verification
6. Endurance memory leak identification
7. Regression detection and release gate recommendation
8. Mean vs. percentile education (communicating p99 to non-technical stakeholders)

---

## Benchmark Baseline (as of 2026-03-14)

_Final baseline after all skill-creator iterations (2026-03-15)._

| Skill | Version | Iteration | With skill | Without skill | Delta |
|---|---|---|---|---|---|
| `k6-best-practices` | v1.4 | 2 | **100%** | 78.8% ± 5% | — |
| `gatling-best-practices` | v1.1 | 1 | 95.8% ± 8% | 59.8% ± 31% | +36pp |
| `performance-testing-strategy` | v1.3 | 2 | **100%** | 73.4% | +26.6pp |
| `locust-best-practices` | v1.2 | 2 | **100%** | 91.4% | +8.6pp |
| `performance-report-analysis` | v1.2 | — | not yet benchmarked | — | — |

> ⚠️ **Statistical note:** Pass rate deltas under ~20pp require N ≥ 3 runs per eval to be reliable. Results with high variance (±10%+) should be interpreted with caution.
