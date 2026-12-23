---
name: locust-best-practices
description: >
  Guides developers and testers in writing, fixing, and structuring Locust load test
  scripts (locustfiles) in Python. Use when the user mentions Locust, a locustfile,
  HttpUser, TaskSet, wait_time, catch_response, LoadTestShape, spawn rate, or the
  Locust CLI flags, asks to fix, review, or distribute a Locust test, or wants to
  benchmark an HTTP, WebSocket, or gRPC service with Locust. Not for k6 or Gatling
  scripts (use k6-best-practices or gatling-best-practices), planning a test strategy
  (use performance-testing-strategy), or interpreting results (use
  performance-report-analysis).
license: MIT
compatibility: "Claude Code, Cursor, Windsurf. Requires Python 3.11+ (the requirement of current Locust releases) and locust installed (pip install locust)."
model: sonnet
metadata:
  author: rcampos
  version: "1.3.1"
  tags: [locust, load-testing, performance, python]
---

# Locust Scenario Builder

Enforces a consistent, production-ready pattern for Locust load test scripts in
**Python**, covering HTTP/REST APIs with realistic user behavior, custom load shapes,
and proper response validation.

## Output Format

When producing or fixing a locustfile, always deliver three things:

1. **A complete, runnable locustfile**, never a partial snippet.
2. **The exact run command** with all flags needed (`--headless`, `-u`, `-r`, `-t`, `--host`).
3. **A one-line explanation** of the wait_time strategy chosen and why it fits the load goal.

## Workflow

Copy this checklist and tick it off:

```
- [ ] 1. Gather context (goal, protocol, workload, auth, data)
- [ ] 2. Load only the references the request needs
- [ ] 3. Generate the full locustfile from the template in Step 4
- [ ] 4. Check it against every item in Common Mistakes
- [ ] 5. Smoke test: `locust -f locustfile.py --headless -u 1 -r 1 -t 10s --only-summary`
        and confirm exit code 0, no tracebacks, and 0 failures
- [ ] 6. If the smoke test fails, fix and repeat step 5. Deliver only when it passes.
```

---

## Step 1 — Gather Context

Ask only what is unknown:

- **Goal:** New locustfile · Fix existing locustfile · Specific API question
- **Protocol:** HTTP/REST (default) · WebSocket · gRPC
- **Workload:** Fixed concurrent users or a target request rate (RPS)?
- **Auth:** None · Login on start · Token from environment variable?
- **Data:** Static · CSV file · Generated per user?

Load a reference only when its trigger applies:

| Reference | Load when the user asks about |
|---|---|
| [references/SHAPES.md](references/SHAPES.md) | Custom load profiles, multi-stage ramps, spike simulation, `LoadTestShape` |
| [references/PROTOCOLS.md](references/PROTOCOLS.md) | WebSocket, gRPC, or any non-HTTP protocol (client wrappers, `events.request.fire()`, library compatibility) |
| [references/DESIGN-PATTERNS.md](references/DESIGN-PATTERNS.md) | Project structure, multiple user classes, `TaskSet`, shared auth helpers, CSV data at scale (including distributed runs), modular locustfiles |
| [references/RUNNING.md](references/RUNNING.md) | Headless mode, CI/CD, exit codes, SLA-based build failures, distributed testing (master/worker, multiple cores), logging |

---

## Step 2 — Apply the 4-Block Pattern

Every locustfile must follow this structure. Generate the complete skeleton first, then fill in details.

```
Block 1 → Imports + config    locust imports, constants, env vars
Block 2 → User class          HttpUser with host, wait_time, on_start, @task methods
Block 3 → Shape (optional)    LoadTestShape for custom ramp profiles
Block 4 → Run command         locust CLI with all flags as a comment at the bottom
```

---

## Step 3 — HttpUser Rules

### 3.1 Always use `catch_response=True` for validation

Never rely on HTTP status alone. Always validate the response body:

```python
# Wrong — only checks HTTP status, misses business logic errors
self.client.get("/api/users")

# Correct — validates response content
with self.client.get("/api/users", catch_response=True) as response:
    if response.status_code != 200:
        response.failure(f"Expected 200, got {response.status_code}")
    elif "users" not in response.json():
        response.failure("Missing 'users' key in response")
```

### 3.2 Group dynamic URLs with `name=`

Without grouping, each unique URL creates a separate stats entry — flooding the report:

```python
# Wrong — creates N separate stats rows
for user_id in range(100):
    self.client.get(f"/user/{user_id}")

# Correct — groups all under one stats entry
for user_id in range(100):
    self.client.get(f"/user/{user_id}", name="/user/[id]")
```

### 3.3 Use `on_start` for auth — never share tokens across users

Each virtual user must authenticate independently:

```python
# Wrong — shared token is a race condition and not realistic
shared_token = None

class MyUser(HttpUser):
    def on_start(self):
        global shared_token  # ❌ shared state across users

# Correct — each user gets its own token
class MyUser(HttpUser):
    def on_start(self):
        response = self.client.post("/auth/login", json={
            "username": os.environ["TEST_USER"],
            "password": os.environ["TEST_PASSWORD"],
        })
        self.token = response.json()["access_token"]

    @task
    def get_profile(self):
        self.client.get("/profile", headers={"Authorization": f"Bearer {self.token}"})
```

If the login fails, end that user with `self.stop()` (see the template in Step 4). Otherwise it keeps sending requests that must fail, and those failures bury the real cause.

### 3.4 Choose `wait_time` based on the load goal

| Goal | wait_time | Why |
|---|---|---|
| Simulate real users with think time | `between(1, 5)` | Realistic pacing |
| Each user runs a task at a steady rate | `constant_throughput(2)` | At most 2 task runs per second per user |
| Fixed time between the starts of two runs | `constant_pacing(1)` | Inverse of `constant_throughput`: one run every second |
| Fixed pause after each task | `constant(1)` | Think time of exactly 1 second |

Locust is a **closed model**: the number of users is fixed. `constant_throughput(r)` caps the rate of *each* user, so total RPS is about `users × r` only while each task finishes within `1 / r` seconds; a slower task simply runs back to back. To hit a target RPS, size the user count from the expected latency, or drive the ramp with a `LoadTestShape`, and confirm the real rate in the results.

> **Never use `wait_time = constant(0)`**: zero think time generates 10–100× more load than real users and produces unrealistic results.

### 3.5 Use `@task` weight to reflect real traffic distribution

```python
class ShopUser(HttpUser):
    wait_time = between(1, 3)

    @task(10)   # 10× more common — most users just browse
    def browse_products(self):
        self.client.get("/products")

    @task(3)    # 3× — some users search
    def search(self):
        self.client.get("/search?q=shoes", name="/search")

    @task(1)    # 1× — few users actually purchase
    def checkout(self):
        self.client.post("/checkout", json={"cart_id": self.cart_id})
```

---

## Step 4 — Standard Locustfile Template

```python
import os

from locust import HttpUser, task, between

# ---------------------------------------------------------------------------
# Block 1 — Config. Fail fast: a missing variable must stop the run before any traffic.
# ---------------------------------------------------------------------------
BASE_URL = os.environ.get("TARGET_HOST", "http://localhost:8080")

missing = [v for v in ("TEST_USER", "TEST_PASSWORD") if not os.environ.get(v)]
if missing:
    raise SystemExit(f"Missing required environment variables: {', '.join(missing)}")


# ---------------------------------------------------------------------------
# Block 2 — User class
# ---------------------------------------------------------------------------
class ApiUser(HttpUser):
    host = BASE_URL
    wait_time = between(1, 3)

    def on_start(self):
        """Runs once per virtual user before any task executes."""
        self.token = None
        with self.client.post(
            "/auth/login",
            json={
                "username": os.environ["TEST_USER"],
                "password": os.environ["TEST_PASSWORD"],
            },
            catch_response=True,
        ) as response:
            if response.status_code == 200:
                self.token = response.json()["access_token"]
            else:
                response.failure(f"Login failed: {response.status_code}")

        if self.token is None:
            self.stop()  # no session: end this user instead of sending requests that must fail

    def _auth_headers(self):
        return {"Authorization": f"Bearer {self.token}"}

    @task(3)
    def get_items(self):
        with self.client.get(
            "/api/items",
            headers=self._auth_headers(),
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"GET /api/items failed: {response.status_code}")

    @task(1)
    def create_item(self):
        with self.client.post(
            "/api/items",
            json={"name": "test-item", "value": 42},
            headers=self._auth_headers(),
            catch_response=True,
        ) as response:
            if response.status_code not in (200, 201):
                response.failure(f"POST /api/items failed: {response.status_code}")

# ---------------------------------------------------------------------------
# Run command (headless):
# TEST_USER=alice TEST_PASSWORD=secret locust -f locustfile.py \
#   --headless -u 50 -r 5 -t 5m --host http://your-api.com \
#   --html report.html --csv results
# ---------------------------------------------------------------------------
```

Put the required-variable check at module level, as above. A check inside an `events.test_start` listener does **not** stop the test: Locust only logs the exception and the users start anyway.

---

## Step 5 — Common Mistakes

### 1. No `catch_response=True` — silent failures
Without it, a 500 response with a valid HTTP connection still counts as success in Locust's stats. Always use `catch_response=True` and call `response.failure()` explicitly.

### 2. Missing `name=` on dynamic URLs
Every unique URL path creates a new row in the stats table. Parameterized paths like `/user/123`, `/user/456` explode the report. Use `name="/user/[id]"`.

### 3. Shared mutable state between users
Locust users run in greenlets (gevent), not threads, but shared state still causes race conditions in logic. Always store per-user state (`self.token`, `self.cart_id`) as instance attributes.

When loading credentials from CSV, store **all fields** as instance attributes in `on_start`, not just one:
```python
# Wrong — only stores username, password is lost
self.username = row["username"]

# Correct — store every field the user will need
self.username = row["username"]
self.password = row["password"]
```

In a **distributed** run, each worker process loads the CSV on its own and starts from row 1, so users on different workers share rows. Split the rows per worker (see `references/DESIGN-PATTERNS.md`).

### 4. `wait_time = constant(0)` or no `wait_time`
Omitting think time generates unrealistic load and will saturate your test machine before the target system. Always define a meaningful `wait_time`.

### 5. Hardcoded host and credentials
Never hardcode `host`, usernames, or passwords. Always use environment variables, and validate the required ones when the file loads (Step 4):
```python
host = os.environ.get("TARGET_HOST", "http://localhost:8080")
```

### 6. Asserting only status code, not response body
A 200 with `{"error": "token expired"}` will pass a status-only check. Always validate the response body for business logic correctness.

### 7. Carrying on after a failed login
A user whose `on_start` login failed keeps running tasks with no valid session. Every request fails, which hides the one real failure (the login) behind noise. End that user with `self.stop()`.

### 8. Using `FastHttpUser` without understanding the tradeoff
`FastHttpUser` uses `geventhttpclient` instead of `requests`. It exposes the same API in most cases (cookies included) and uses less CPU on the load generator, but features specific to `requests` (session adapters, custom auth classes) do not carry over. Switch only when the load generator's CPU is the proven bottleneck, not the target system, and compare a short run against `HttpUser` first.

---

## Step 6 — Run Commands Reference

```bash
# Basic headless run — 50 users, 5/sec ramp, 5 minutes
locust -f locustfile.py --headless -u 50 -r 5 -t 5m --host https://api.example.com

# With HTML report and CSV output
locust -f locustfile.py --headless -u 100 -r 10 -t 10m \
  --host https://api.example.com \
  --html report.html --csv results

# Run specific user class only
locust -f locustfile.py --headless -u 50 -r 5 -t 5m \
  --host https://api.example.com ApiUser

# With environment variables
TARGET_HOST=https://api.example.com \
TEST_USER=alice \
TEST_PASSWORD=secret \
locust -f locustfile.py --headless -u 50 -r 5 -t 5m

# Open web UI (no --headless) — useful for interactive exploration
locust -f locustfile.py --host https://api.example.com
```

Locust exits with code **1** when any request failed (`--exit-code-on-error`, default 1) and 0 otherwise. It does not check response-time thresholds; see `references/RUNNING.md` to fail a build on an SLA.

**Flag reference:**

| Flag | Meaning |
|---|---|
| `-u` | Peak number of concurrent users |
| `-r` | Spawn rate — users added per second |
| `-t` | Total run time (e.g. `30s`, `5m`, `2h`) |
| `--headless` | No web UI — run and exit automatically |
| `--host` | Target base URL |
| `--html` | Generate HTML report at path |
| `--csv` | Generate CSV stats files at prefix |
| `--only-summary` | Suppress per-interval stats output |
