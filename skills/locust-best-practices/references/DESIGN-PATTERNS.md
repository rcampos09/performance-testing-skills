# Locust — Design Patterns & Project Structure

## When to load this file

Load when the user asks about: folder structure, multi-file locustfiles, shared auth helpers,
multiple user classes, TaskSet vs @task, data factories, modular design, or reusable components.

## Table of Contents
- [Project structure for production locustfiles](#project-structure-for-production-locustfiles)
- [Pattern 1 — Shared auth helper](#pattern-1--shared-auth-helper)
- [Pattern 2 — CSV data loader (module-level, split per worker)](#pattern-2--csv-data-loader-module-level-split-per-worker)
- [Pattern 3 — Multiple user classes with population weights](#pattern-3--multiple-user-classes-with-population-weights)
- [Pattern 4 — TaskSet for hierarchical flows](#pattern-4--taskset-for-hierarchical-flows)
- [Pattern 5 — Environment variable configuration](#pattern-5--environment-variable-configuration)
- [Anti-patterns to avoid](#anti-patterns-to-avoid)

---

## Project structure for production locustfiles

```
load-tests/
├── locustfile.py          ← entry point — imports and assembles user classes
├── users/
│   ├── __init__.py
│   ├── shop_user.py       ← HttpUser subclass for e-commerce flows
│   └── admin_user.py      ← HttpUser subclass for admin flows
├── tasks/
│   ├── __init__.py
│   ├── catalog.py         ← browsing tasks shared across user types
│   └── checkout.py        ← purchase flow tasks
├── data/
│   ├── users.csv          ← test credentials
│   └── products.json      ← product catalog for parameterization
└── common/
    ├── __init__.py
    ├── auth.py            ← login helpers
    └── data_loader.py     ← CSV/JSON loaders
```

**Rule:** Keep `locustfile.py` thin — it should only import and expose user classes.
All logic lives in `users/`, `tasks/`, and `common/`.

---

## Pattern 1 — Shared auth helper

Extract login logic into a reusable function, not duplicated across user classes:

```python
# common/auth.py
import os

def login(client):
    """Logs in and returns the session credential. Raises on failure."""
    with client.post(
        "/auth/login",
        json={
            "username": os.environ["TEST_USER"],
            "password": os.environ["TEST_PASSWORD"],
        },
        catch_response=True,
    ) as response:
        if response.status_code != 200:
            response.failure(f"Login failed: {response.status_code}")
            return None
        return response.json()["access_token"]


# users/shop_user.py
from locust import HttpUser, task, between
from common.auth import login

class ShopUser(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        self.token = login(self.client)
        if self.token is None:
            self.stop()  # no session: end this user instead of sending requests that must fail

    def _headers(self):
        return {"Authorization": f"Bearer {self.token}"}
```

---

## Pattern 2 — CSV data loader (module-level, split per worker)

Load the file once per process at import time and hand rows out with a cycling iterator, so rows wrap around when there are more users than rows.

In a **distributed** run (`--processes`, or `--master` with workers) every worker process runs its own copy of the locustfile. If each one cycles through the whole file, users on different workers get the **same** rows: with 4 users, 4 rows and 2 workers, rows 1 and 2 were used twice and rows 3 and 4 never. Give each worker its own slice instead:

```python
import csv
import itertools
import logging
import os
from pathlib import Path

from locust import HttpUser, between, events, task

# ── Load once per process, read-only ───────────────────────────────────────
DATA_FILE = Path(os.environ.get("DATA_FILE") or Path(__file__).parent / "data" / "users.csv")   # not relative to the working directory
with open(DATA_FILE, newline="", encoding="utf-8") as f:
    USERS = list(csv.DictReader(f))

_rows = None


@events.test_start.add_listener
def shard_rows(environment, **kwargs):
    """Give each worker its own slice of the rows, so no two users in the run share one."""
    global _rows
    index = getattr(environment.runner, "worker_index", 0)   # 0 when not distributed
    count = int(os.environ.get("WORKER_COUNT") or environment.parsed_options.expect_workers or 1)
    mine = USERS[index::count]
    if not mine:
        logging.error("No CSV rows left for worker %s: %s rows for %s workers", index, len(USERS), count)
        environment.runner.quit()
        return
    _rows = itertools.cycle(mine)   # wraps around if there are more users than rows


# ── User class ─────────────────────────────────────────────────────────────
class ShopUser(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        row = next(_rows)
        # Store ALL credential fields as instance attributes, not just the ones
        # you use immediately. Future tasks (token refresh, re-login) need them.
        self.username = row["username"]
        self.password = row["password"]    # keep this even if only used once
        self.token = None
        with self.client.post(
            "/auth/login",
            json={"username": self.username, "password": self.password},
            catch_response=True,
        ) as response:
            if response.status_code == 200:
                self.token = response.json()["access_token"]
            else:
                response.failure(f"Login failed: {response.status_code}")

        if self.token is None:
            self.stop()
```

- With `--processes N` the worker count comes from `expect_workers` automatically. With workers on **separate machines**, set `WORKER_COUNT` to the number of workers on each of them.
- You need at least as many rows as workers. A worker with no rows logs an error and quits, and the run continues with fewer users than requested.
- Without distribution (a single process) there is one slice holding every row, so the same code works for both.

**Why store `self.password` even after login?**
Token expiry handlers, retry logic, and re-authentication tasks all need `self.password`.
If you drop it to a local variable, those later uses will crash with `AttributeError`.

---

## Pattern 3 — Multiple user classes with population weights

Simulate different user personas in a single test run:

```python
# locustfile.py
from locust import HttpUser, task, between

class BrowserUser(HttpUser):
    """60% of the users — anonymous browsing."""
    weight = 6
    wait_time = between(2, 5)

    @task
    def browse(self):
        self.client.get("/products")

class AuthenticatedUser(HttpUser):
    """30% of the users — logged-in users browsing their wishlist."""
    weight = 3
    wait_time = between(1, 3)

    def on_start(self):
        # login ...
        pass

    @task
    def view_wishlist(self):
        self.client.get("/wishlist")

class PowerUser(HttpUser):
    """10% of the users — users who frequently purchase."""
    weight = 1
    wait_time = between(1, 2)

    @task
    def checkout(self):
        self.client.post("/checkout", json={"cart_id": 1})
```

**Run command for multiple classes:**
```bash
locust -f locustfile.py --headless -u 100 -r 10 -t 5m --host https://api.example.com
# Locust distributes users by weight automatically: 60 BrowserUser, 30 AuthenticatedUser, 10 PowerUser
```

`weight` sets the share of **users**, not of requests. Each class also has its own `wait_time` and task rate, so a class with shorter think time sends more requests per user. If the traffic mix matters, check the request counts per endpoint in the results.

---

## Pattern 4 — TaskSet for hierarchical flows

Use `TaskSet` only when a user flow has a clear nested structure. For most cases,
plain `@task` methods on `HttpUser` are simpler and preferred.

```python
from locust import HttpUser, TaskSet, task, between

class ForumTasks(TaskSet):
    """Nested task set — user browses the forum section."""

    @task(3)
    def read_thread(self):
        self.client.get("/forum/threads/1")

    @task(1)
    def post_reply(self):
        self.client.post("/forum/threads/1/replies", json={"body": "test"})

    @task(1)
    def exit_forum(self):
        self.interrupt()  # returns control to parent HttpUser


class WebUser(HttpUser):
    wait_time = between(1, 3)
    tasks = [ForumTasks]  # delegate to TaskSet

    @task(5)
    def homepage(self):
        self.client.get("/")
```

**When to use TaskSet vs @task:**

| Use TaskSet when... | Use @task when... |
|---|---|
| Flow has clear nested sections (forum → thread → reply) | Tasks are independent and at the same level |
| You need `interrupt()` to exit a section | Flow is a flat sequence of steps |
| Modeling hierarchical site navigation | Modeling a simple API consumer |

> **Caution:** a user only leaves a TaskSet through `self.interrupt()`. Without an exit
> task that calls it, the parent's other tasks never run again.

---

## Pattern 5 — Environment variable configuration

Never hardcode any URL, credential, or test parameter:

```python
import os
from locust import HttpUser, task, between

def require_env(name):
    """Stop the run before any traffic if a required variable is missing."""
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"Missing required environment variable: {name}")
    return value


# All config from environment — with safe defaults for local dev
TARGET_HOST   = os.environ.get("TARGET_HOST", "http://localhost:8080")
TEST_USER     = require_env("TEST_USER")      # required — no default
TEST_PASSWORD = require_env("TEST_PASSWORD")  # required — no default
THINK_TIME_MIN = float(os.environ.get("THINK_TIME_MIN", "1"))
THINK_TIME_MAX = float(os.environ.get("THINK_TIME_MAX", "3"))

class ApiUser(HttpUser):
    host = TARGET_HOST
    wait_time = between(THINK_TIME_MIN, THINK_TIME_MAX)
```

**Run with env vars:**
```bash
TARGET_HOST=https://staging.api.com \
TEST_USER=alice \
TEST_PASSWORD=secret \
THINK_TIME_MIN=0.5 \
locust -f locustfile.py --headless -u 50 -r 5 -t 5m
```

---

## Anti-patterns to avoid

| Anti-pattern | Problem | Fix |
|---|---|---|
| Login in `__init__` instead of `on_start` | It only works if `super().__init__()` runs first, and `__init__` is not the documented hook for per-user setup (`on_start` pairs with `on_stop`) | Use `on_start` for per-VU setup |
| Global mutable state (shared lists, counters) | Greenlets share memory, and each distributed worker has its own copy, so shared state is wrong in both ways | Use `self.*` instance attributes, or split the data per worker (Pattern 2) |
| Importing heavy libraries inside tasks | Python caches imports, but the first one runs inside a task and blocks the event loop while the module loads | Import at module level |
| Hardcoded sleep instead of `wait_time` | Bypasses Locust's wait_time system — harder to control | Use `wait_time = between(min, max)` |
| One massive locustfile > 300 lines | Hard to maintain | Split into `users/`, `tasks/`, `common/` modules |
