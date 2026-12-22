# Gatling DSL Reference — The 5 Blocks

Loaded on demand when the user needs detail on a block: protocol setup, feeders, scenario chains, injection profiles, throttling, pause distributions, or assertions. The checks for common mistakes stay in `SKILL.md`.

## Table of Contents
- [Block 1: Protocol](#block-1-protocol)
- [Block 2: Feeders](#block-2-feeders)
- [Block 3: Scenario](#block-3-scenario)
- [Block 4: Injection Profiles](#block-4-injection-profiles)
- [Block 5: Assertions](#block-5-assertions)

---

## Block 1: Protocol

```java
// Java / Kotlin
HttpProtocolBuilder httpProtocol = http
    .baseUrl(System.getProperty("baseUrl", "https://api.example.com"))
    .acceptHeader("application/json")
    .contentTypeHeader("application/json");
```

```scala
// Scala
val httpProtocol = http
  .baseUrl(sys.props.getOrElse("baseUrl", "https://api.example.com"))
  .acceptHeader("application/json")
```

```typescript
// TypeScript / JavaScript
// File must be named *.gatling.ts / *.gatling.js and placed directly in src/
import {
  simulation, scenario, rampUsers, csv, global,
  StringBody, jsonPath, getEnvironmentVariable,  // ← jsonPath and StringBody live here, NOT in @gatling.io/http
} from "@gatling.io/core";
import { http, status } from "@gatling.io/http";  // ← do NOT import jsonPath from here — it is not exported

// process.env is NOT available at GraalVM runtime — use getEnvironmentVariable instead
const httpProtocol = http
  .baseUrl(getEnvironmentVariable("BASE_URL", "https://api.example.com"))
  .acceptHeader("application/json");
```

## Block 2: Feeders

```java
csv("data/users.csv").circular()  // sustained tests: loops forever (recommended)
csv("data/users.csv").random()    // picks records randomly, allows repeats
csv("data/users.csv").queue()     // each record used once — only for unique data
csv("data/users.csv").shuffle()   // random order, each used once

// Programmatic feeder — when each user needs a unique generated value
Iterator<Map<String, Object>> feeder =
    Stream.generate(() -> Map.<String, Object>of("id", UUID.randomUUID().toString()))
          .iterator();
```

## Block 3: Scenario

```java
// Java
ScenarioBuilder scn = scenario("My Flow")
    .feed(userFeeder)
    .exec(http("POST Login")
        .post("/auth/login")
        .body(StringBody("""{"username":"#{username}","password":"#{password}"}"""))
        .check(status().is(200))
        .check(jsonPath("$.token").saveAs("token")))   // extract token for reuse
    .pause(1, 3)                                        // think time
    .exec(http("GET Data")
        .get("/data")
        .header("Authorization", "Bearer #{token}")    // inject extracted token
        .check(status().is(200))
        .check(jsonPath("$.id").saveAs("resourceId")))
    .pause(1)
    .exec(http("POST Action")
        .post("/actions")
        .header("Authorization", "Bearer #{token}")
        .body(StringBody("""{"resourceId":"#{resourceId}"}"""))
        .check(status().is(201)));
```

```typescript
// TypeScript
const scn = scenario("My Flow")
  .feed(userFeeder)
  .exec(http("POST Login").post("/auth/login")
    .body(StringBody('{"username":"#{username}","password":"#{password}"}'))  // ← StringBody required; raw string causes NullPointerException
    .asJson()                                                                   // ← sets Content-Type: application/json
    .check(status().is(200))
    .check(jsonPath("$.token").exists())
    .check(jsonPath("$.token").saveAs("token")))
  .pause(1, 3)
  .exec(http("GET Data").get("/data")
    .header("Authorization", "Bearer #{token}")
    .check(status().is(200)));
```

Loops and conditionals:

```java
repeat(3).on(exec(http("Poll").get("/status")))                    // fixed iterations
during(Duration.ofSeconds(30)).on(                                  // time-based loop
    exec(http("Ping").get("/ping")).pause(5))
doIf("#{isPremium}").then(exec(http("VIP").get("/vip")))           // conditional branch
randomSwitch().on(                                                   // weighted paths
    percent(60.0).exec(http("Browse").get("/products")),
    percent(40.0).exec(http("Search").get("/search")))
group("Checkout Flow").on(                                          // group for cleaner reports
    exec(http("Cart").get("/cart"))
        .exec(http("Pay").post("/pay")))
```

## Block 4: Injection Profiles

Choose the profile that matches the test goal — using the wrong one produces
misleading results.

**`injectOpen`** — controls *arrival rate* (new users/second). Default for web APIs and stateless services.

| Profile | Command | When to use |
|---|---|---|
| Spike (smoke only) | `atOnceUsers(5)` | Verify the test runs — not a load test |
| Ramp | `rampUsers(100).during(60)` | Standard load test |
| Steady rate | `constantUsersPerSec(20).during(120)` | Capacity / soak test |
| Accelerating | `rampUsersPerSec(5).to(50).during(60)` | Finding the breaking point |
| Stress peak | `stressPeakUsers(500).during(30)` | Stress test |
| Stairs | `incrementUsersPerSec(5).times(5).eachLevelLasting(30)` | Progressive capacity |

**`injectClosed`** — controls *concurrent count* (users active simultaneously). Use for systems with connection pools, queues, or session limits.

| Profile | Command | When to use |
|---|---|---|
| Constant concurrent | `constantConcurrentUsers(50).during(120)` | Fixed connection pool size |
| Ramp concurrent | `rampConcurrentUsers(10).to(50).during(60)` | Gradual concurrency increase |
| Stairs concurrent | `incrementConcurrentUsers(5).times(5).eachLevelLasting(30)` | Progressive capacity (closed) |

**Scala note:** use `.inject(...)` — Scala has no `injectOpen`/`injectClosed` distinction at the call site; the step type determines the model.

**Throttling — cap RPS regardless of user count:**

Use `.throttle()` when the goal is to test at a fixed request rate rather than
a fixed user count. It overrides injection and is useful for SLA compliance tests.

```java
setUp(scn.injectOpen(constantUsersPerSec(50).during(Duration.ofMinutes(10))))
    .throttle(
        reachRps(100).in(Duration.ofSeconds(10)),  // ramp to 100 RPS over 10s
        holdFor(Duration.ofMinutes(5))              // hold at 100 RPS for 5 min
    )
    .protocols(httpProtocol);
```

**Pause distributions — choose based on realism needed:**

```java
.pause(1, 3)                                    // uniform: between 1-3s (default)
.pause(Duration.ofSeconds(2),
       PauseType.EXPONENTIAL)                   // exponential: closer to real user behavior
.pace(Duration.ofSeconds(5))                    // cadence: fixed cycle regardless of response time
```

## Block 5: Assertions

Assertions turn the test into a pass/fail gate. Without them, the test is just
an observation. Include at minimum the first line; add per-endpoint assertions
for critical paths.

```java
.assertions(
    global().failedRequests().count().lt(1L),           // minimum: zero errors
    global().successfulRequests().percent().gt(99.0),   // success rate
    global().responseTime().percentile(95).lt(1000),    // p95 < 1s
    global().responseTime().percentile(99).lt(2000),    // p99 < 2s
    global().requestsPerSec().gt(50.0),                 // throughput floor
    details("POST Login").responseTime().percentile(99).lt(500)  // per-endpoint
)
```

Use `percentile(95)` and `percentile(99)`, not `mean()`. Mean hides the tail:
a p99 of 10 seconds is invisible when mean is 200ms.

**Kotlin note:** `percentile()` requires a `Double` argument — write
`.percentile(95.0).lt(1000)`, not `.percentile(95).lt(1000)` (Int causes a
compile error in Kotlin even though Java accepts it via widening).

**Scala note:** assertion methods (`global`, `responseTime`, `successfulRequests`,
`percent`) are zero-arg methods with an implicit `GatlingConfiguration` parameter.
Call them **without parentheses** — `global()` is a compile error in Scala:

```scala
// Wrong — compile error: "not enough arguments for method global"
global().successfulRequests().percent().gt(99.0)

// Correct — no () on zero-arg methods with implicit params
global.successfulRequests.percent.gt(99.0)
global.responseTime.percentile(95).lt(800)
details("POST Login").responseTime.percentile(99).lt(300)
```
