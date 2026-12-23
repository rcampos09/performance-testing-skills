---
name: gatling-best-practices
description: >
  Guides developers and testers in writing, fixing, and structuring Gatling load
  test simulations in Java, Kotlin, Scala, JavaScript, or TypeScript. Use when the
  user mentions Gatling, a Gatling simulation, injection profiles
  (rampUsers, constantUsersPerSec), feeders, or the Gatling Maven or Gradle plugin,
  asks to scaffold or fix a Gatling project, or wants to migrate a JMeter or k6
  test to Gatling. Not for writing k6 or Locust scripts (use k6-best-practices or
  locust-best-practices), planning a test strategy (use performance-testing-strategy),
  or interpreting results (use performance-report-analysis).
license: MIT
compatibility: "Claude Code, Cursor, Windsurf. Supports all 5 Gatling languages: Java, Kotlin, Scala (JVM — requires Java 11+, Maven or Gradle) and JavaScript, TypeScript (requires Node.js; verified with Node 24, the Gatling packages declare no minimum)."
model: sonnet
metadata:
  author: rcampos
  version: "1.2.3"
  tags: [gatling, load-testing, performance, java, kotlin, scala, javascript, typescript]
---

# Gatling Scenario Builder

Enforces a consistent, production-ready pattern for Gatling simulations across
all five officially supported languages: **Java**, **Kotlin**, **Scala**,
**JavaScript**, and **TypeScript**.

## Output Format

When producing or fixing a simulation, always deliver three things:

1. **A complete, runnable simulation file** for the chosen language, never a
   partial snippet. The user should be able to copy it and run it immediately.
2. **The exact run command** with the environment parameters needed
   (`baseUrl`, `users`, etc.).
3. **A one-line explanation** of the injection profile chosen and why it fits
   the stated load goal.

## Workflow

Copy this checklist and tick it off:

```
- [ ] 1. Gather context (language, build tool, protocol, goal)
- [ ] 2. New project: have the user run the scaffold script, or create the files
        by hand from references/PROJECT-SETUP.md
- [ ] 3. Generate the full 5-block skeleton for the chosen language
- [ ] 4. Check the simulation against every item in Common Mistakes
- [ ] 5. Validate: `bash scripts/validate.sh [project-dir]`, then a one-user smoke run
- [ ] 6. If validation or the smoke run fails, fix and repeat step 5. Deliver only when it passes.
```

## Step 1 — Gather context

Ask only what is unknown:

- **Language:** Java (most common) · Kotlin · Scala · JavaScript · TypeScript
- **Build tool:** Maven · Gradle · npm (JS/TS only)
- **Protocol:** HTTP/REST · WebSocket · MQTT · JMS
- **Goal:** New project from scratch · Fix existing simulation · Specific DSL question

Load a reference only when its trigger applies:

| Reference | Load when |
|---|---|
| [references/PROJECT-SETUP.md](references/PROJECT-SETUP.md) | Creating build files by hand, or a build or run fails before the first request (directory layout, Gradle and Maven fixes, `process is not defined`, feeder not found) |
| [references/DSL-REFERENCE.md](references/DSL-REFERENCE.md) | The user needs detail on protocol, feeders, scenario chains, injection profiles, throttling, pauses, or assertions, in any language |
| [references/PROTOCOLS.md](references/PROTOCOLS.md) | WebSocket, MQTT, or JMS (dependencies and DSL) |
| [references/DESIGN-PATTERNS.md](references/DESIGN-PATTERNS.md) | Folder structure, architecture, separation of concerns, scaling beyond one simulation file (Config → Requests → Scenarios → Simulations, in Java, Scala, and TypeScript) |

## Step 2 — New project? Use the scaffold script

The scaffold script is **interactive**: it requires keyboard input and cannot
be run non-interactively. **Tell the user to run it themselves** in their
terminal; do NOT attempt to execute it with the Bash tool:

```bash
# macOS / Linux (also WSL or Git Bash on Windows)
bash scripts/scaffold.sh

# Windows PowerShell — Java, Kotlin, Scala only. Not tested on Windows: check the generated project
.\scripts\scaffold.ps1
```

JavaScript and TypeScript scaffolding exists only in `scaffold.sh`. The script
refuses to write into a directory that already exists.

If the user asks you to generate the project directly (without running the
script), skip to Step 3 and create the files by hand following
[references/PROJECT-SETUP.md](references/PROJECT-SETUP.md) and the 5-block pattern.

After scaffolding, or whenever the user shares an existing Gatling project,
execute the validator with the Bash tool (do not read it; only its output
consumes tokens):

```bash
bash scripts/validate.sh [project-dir]
```

Report the results. The script catches the most common configuration problems
before the user wastes time on a broken run.

## Step 3 — Apply the 5-block pattern

Every simulation must have these five blocks in this order. Generate the
complete skeleton for the chosen language first, then fill in the details;
starting from a partial file leads to structural errors. The detail for each
block is in [references/DSL-REFERENCE.md](references/DSL-REFERENCE.md).

```
Block 1 → Protocol    baseUrl, headers, connection settings
Block 2 → Feeders     test data injected per virtual user
Block 3 → Scenario    ordered chain of requests with pauses and checks
Block 4 → Injection   how many users, at what rate, for how long
Block 5 → Assertions  pass/fail thresholds (success rate, response time p95)
```

JavaScript and TypeScript read configuration with `getEnvironmentVariable("BASE_URL", "default")`
from `@gatling.io/core`. **`process.env` does not exist in the Gatling JS runtime** and
crashes the run with `ReferenceError: process is not defined`.

---

## Common Mistakes — Check Every Simulation for These

These five errors appear in almost every first-draft Gatling simulation. Scan
for them before delivering any code.

### 1. Missing `pause()` between requests

Without think time, all requests fire at the maximum possible rate, generating
10–100× more load than real users would. This makes results meaningless and
can crash the system under test.

```java
// Wrong
scenario("Flow").exec(http("A").get("/a")).exec(http("B").get("/b"))

// Correct — add realistic think time between actions
scenario("Flow").exec(http("A").get("/a")).pause(1, 3).exec(http("B").get("/b"))
```

### 2. Hardcoded dynamic tokens

Hardcoded tokens mean every virtual user sends the same session — the server
sees one user repeated, not many distinct users. CSRF tokens and JWTs are
server-side validated; they must come from the actual login response.

```java
// Wrong — static token shared across all users
.header("Authorization", "Bearer eyJhbGciOiJIUzI1NiJ9.abc123")

// Correct — extract per user from the login response
.exec(http("Login").post("/auth/login")
    .check(jsonPath("$.token").saveAs("token")))
.exec(http("API Call").get("/data")
    .header("Authorization", "Bearer #{token}"))
```

### 3. `atOnceUsers` for load tests

`atOnceUsers` fires all users simultaneously. It is only appropriate for smoke
tests (2–5 users). Using it for real load tests generates an unrealistic spike
that tells you nothing about capacity.

```java
// Wrong — not a load test, just a spike
setUp(scn.injectOpen(atOnceUsers(100)))

// Correct — ramp up, then hold to measure steady-state capacity
setUp(scn.injectOpen(
    rampUsers(100).during(60),
    constantUsersPerSec(10).during(120)
))
```

### 4. No assertions

Without assertions, Gatling exits with code `0` (success) even if every
request returns 500. This means CI/CD pipelines never catch performance
regressions. Define what "passing" looks like before the test runs.

```java
// Wrong — always exits 0 regardless of results
setUp(scn.inject(...).protocols(httpProtocol))

// Correct — fail the build if thresholds are breached
setUp(scn.inject(...).protocols(httpProtocol))
    .assertions(
        global().successfulRequests().percent().gt(99.0),
        global().responseTime().percentile(95).lt(1000)
    )
```

### 5. `.queue()` feeder strategy for long tests

`.queue()` consumes each CSV record once, in order. When the file runs out,
the test fails mid-run. Use `.circular()` for any test that may run longer
than the number of records allows.

```java
// Wrong — crashes when file is exhausted
FeederBuilder<String> f = csv("data/users.csv").queue()

// Correct for sustained tests — loops back to the start
FeederBuilder<String> f = csv("data/users.csv").circular()

// Use .queue() only when each record must be unique (e.g., user registration)
```

### 6. Check failure marks the request as FAILED

A `.check()` that doesn't find its target fails the entire request — even if
the server responded 200. This silently inflates error rates and hides the real
problem: the field was absent or the path was wrong.

```java
// Wrong — if $.token is absent (e.g., login failed), request is marked FAILED
.check(jsonPath("$.token").saveAs("token"))

// Correct — validate existence first so the error message is meaningful
.check(status().is(200))
.check(jsonPath("$.token").exists())
.check(jsonPath("$.token").saveAs("token"))

// When the field is genuinely optional — use .optional() to avoid false failures
.check(jsonPath("$.refreshToken").optional().saveAs("refreshToken"))
```

### 7. Missing `Content-Type` when sending a request body

Forgetting `Content-Type` on POST/PUT requests causes the server to reject with
`415 Unsupported Media Type`. Use `.asJson()` — it sets both `Content-Type` and
`Accept` headers in one call.

```java
// Wrong — server returns 415
.post("/api/users").body(StringBody("""{"name":"#{name}"}"""))

// Correct — use the .asJson() shorthand (Java / Kotlin / JS / TS; Scala: see the note below)
.post("/api/users").body(StringBody("""{"name":"#{name}"}""")).asJson()

// Equivalent explicit form
.post("/api/users")
    .header("Content-Type", "application/json")
    .body(StringBody("""{"name":"#{name}"}"""))
```

**Scala note:** in Scala `asJson` takes no parentheses. `.body(...).asJson` compiles and chains normally; `.asJson()` fails with `not enough arguments for method apply` (checked with Gatling 3.17.0 on Scala 2.13). Setting the header on the protocol also works, but it applies to every request:

```scala
// Per request
http("POST Login").post("/api/auth/login")
  .body(StringBody("""{"email":"#{email}","password":"#{password}"}"""))
  .asJson
  .check(status.is(200))

// Or once for all requests, on the protocol
val httpProtocol = http
  .baseUrl(sys.props.getOrElse("baseUrl", "https://api.example.com"))
  .contentTypeHeader("application/json")
```

---

## Run Commands

```bash
# Maven
mvn gatling:test -Dgatling.simulationClass=perf.MySimulation \
                 -DbaseUrl=https://staging.example.com -Dusers=50

# Gradle (plugin 3.17 works with Gradle 9)
gradle gatlingRun --simulation perf.MySimulation -DbaseUrl=https://staging.example.com -Dusers=50

# TypeScript / JavaScript: the project's npm script runs `gatling run --simulation <Name>`
BASE_URL=https://staging.example.com USERS=50 npm test
```

Reports open at: `target/gatling/<simulation>-<timestamp>/index.html` (Maven, npm) or
`build/reports/gatling/<simulation>-<timestamp>/index.html` (Gradle).

---

## References

- [Scenario DSL](https://docs.gatling.io/concepts/scenario/)
- [Injection Profiles](https://docs.gatling.io/concepts/injection/)
- [Checks](https://docs.gatling.io/concepts/checks/)
- [Feeders](https://docs.gatling.io/concepts/session/feeders/)
- [Assertions](https://docs.gatling.io/concepts/assertions/)
- Local references: see the table in Step 1.
