---
name: k6-best-practices
description: >
  Guides developers and testers in writing, fixing, and structuring k6 (Grafana k6)
  load test scripts in JavaScript or TypeScript for HTTP/REST, WebSocket, and gRPC.
  Use when the user mentions k6, a k6 script or options block, executors, scenarios,
  thresholds, checks, SharedArray, VUs, arrival rate, or the open/closed workload
  model, or asks to fix, review, or benchmark an API with k6. Not for Gatling,
  Locust, or JMeter scripts, test-strategy planning (use performance-testing-strategy),
  or interpreting results (use performance-report-analysis).
license: MIT
compatibility: "Claude Code, Cursor, Windsurf. Requires k6 installed (brew install k6 / apt install k6 / choco install k6). k6 v0.57+ runs TypeScript natively; Node.js 18+ is needed only for type checking (tsc) or bundling npm dependencies."
model: sonnet
metadata:
  author: rcampos
  version: "1.5"
  tags: [k6, load-testing, performance, javascript, typescript]
---

# k6 Scenario Builder

Enforces a consistent, production-ready pattern for k6 load test scripts using
**JavaScript** or **TypeScript**, covering HTTP/REST, WebSocket, and gRPC protocols.

## Output Format

When producing or fixing a script, always deliver three things:

1. **A complete, runnable script file**, never a partial snippet.
2. **The exact run command** with the environment variables needed.
3. **A one-line explanation** of the executor chosen and why it fits the load goal.

When fixing any OOM error or `open()` misuse, cover both failure modes (Common Mistakes #4), even if the user mentions only one.

## Workflow

Copy this checklist and tick it off:

```
- [ ] 1. Gather context (language, protocol, goal, workload model)
- [ ] 2. Load only the references the request needs
- [ ] 3. Generate the full 5-block skeleton, then fill in details
- [ ] 4. Check the script against every item in Common Mistakes
- [ ] 5. Validate: `k6 inspect script.js` (syntax and options), then a smoke run `k6 run --vus 1 --iterations 1 script.js`
- [ ] 6. If validation fails, fix and repeat step 5. Only deliver once it passes.
```

---

## Step 1 — Gather Context

Ask only what is unknown:

- **Language:** JavaScript (default) · TypeScript
- **Protocol:** HTTP/REST · WebSocket · gRPC
- **Goal:** New script · Fix existing script · Specific DSL question
- **Workload model:** Fixed concurrent users (closed) or fixed arrival rate in RPS (open)?

Load a reference only when its trigger applies:

| Reference | Load when the user asks about |
|---|---|
| [references/EXECUTORS.md](references/EXECUTORS.md) | Executor types, workload models, multi-scenario setup, `startTime` / `exec` / `gracefulStop` |
| [references/PROTOCOLS.md](references/PROTOCOLS.md) | WebSocket or gRPC (connection setup, events, streaming, gotchas) |
| [references/DESIGN-PATTERNS.md](references/DESIGN-PATTERNS.md) | Folder structure, shared data and helpers, reusable checks, multi-step flows, TypeScript project setup |
| [references/THRESHOLDS-AND-METRICS.md](references/THRESHOLDS-AND-METRICS.md) | Per-tag thresholds, `abortOnFail`, custom metrics (`Trend`, `Counter`, `Rate`, `Gauge`) |
| [references/RUNNING.md](references/RUNNING.md) | CLI flags, environment variables, outputs (JSON, InfluxDB, Cloud), running TypeScript |

---

## Step 2 — Apply the 5-Block Pattern

Every k6 script has these five blocks in order. Generate the complete skeleton first:

```javascript
import http from 'k6/http';
import { check, group, sleep, fail } from 'k6';
import { SharedArray } from 'k6/data';

// Block 1: Options (executor, VUs, duration, SLA gates)
export const options = {
  scenarios: {
    load: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '2m', target: 50 },   // ramp up
        { duration: '5m', target: 50 },   // hold
        { duration: '2m', target: 0 },    // ramp down
      ],
      gracefulRampDown: '30s',
      gracefulStop: '30s',
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<500', 'p(99)<1000'],
    http_req_failed: ['rate<0.01'],
    checks: ['rate>0.99'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'https://staging.example.com';
const JSON_HEADERS = { 'Content-Type': 'application/json' };

// Block 2: Data, loaded once and shared read-only across VUs
const users = new SharedArray('users', () => JSON.parse(open('./data/users.json')));

// Block 3: Setup, runs once. Stateless shared initialization only, never per-VU auth.
export function setup() {
  const res = http.post(`${BASE_URL}/api/seed`, null, {
    headers: { Authorization: `Bearer ${__ENV.ADMIN_TOKEN}` },
  });
  if (res.status !== 200) fail(`Seed failed: ${res.status}, aborting test`);
  return { seedId: res.json('id') };
}

function login(cred) {
  const res = http.post(`${BASE_URL}/auth/login`, JSON.stringify(cred), { headers: JSON_HEADERS });
  return res.json('access_token');
}

// Block 4: Default function, the VU workload
export default function (data) {
  const token = login(users[(__VU - 1) % users.length]);   // per-VU identity
  const auth = { Authorization: `Bearer ${token}` };

  group('Browse', () => {
    const res = http.get(`${BASE_URL}/api/products`, { headers: auth, tags: { endpoint: 'products' } });
    check(res, { 'products 200': (r) => r.status === 200 });
    sleep(Math.random() * 2 + 1);   // think time
  });

  group('Checkout', () => {
    const res = http.post(`${BASE_URL}/api/orders`, JSON.stringify({ productId: data.seedId }), {
      headers: { ...auth, ...JSON_HEADERS },
      tags: { endpoint: 'checkout' },
    });
    check(res, { 'order created 201': (r) => r.status === 201 });
    sleep(1);
  });
}

// Block 5: Teardown (optional; required to close gRPC/WebSocket connections)
export function teardown(data) {
  http.del(`${BASE_URL}/api/seed/${data.seedId}`, null, {
    headers: { Authorization: `Bearer ${__ENV.ADMIN_TOKEN}` },
  });
}
```

Data access patterns: deterministic `users[(__VU - 1) % users.length]` (each VU always uses the same record) or random `users[Math.floor(Math.random() * users.length)]`. For CSV, k6 has no built-in parser: `open('./data/users.csv').split('\n').slice(1).filter(Boolean).map(...)` inside the `SharedArray` callback.

---

## Common Mistakes — Check Every Script for These

### 1. No `sleep()` between requests — generates unrealistic load

Without think time, VUs hammer the server at maximum speed. Always add `sleep()` between logical steps.

```javascript
// Wrong — zero think time, unrealistic throughput
export default function() {
  http.get(`${BASE_URL}/api/products`);
  http.get(`${BASE_URL}/api/cart`);
}

// Correct — realistic think time between steps
import { sleep } from 'k6';

export default function() {
  http.get(`${BASE_URL}/api/products`);
  sleep(Math.random() * 2 + 1);  // 1–3s think time
  http.get(`${BASE_URL}/api/cart`);
  sleep(1);
}
```

### 2. `check()` as a test gate — it never fails the test

`check()` records pass/fail statistics but **never stops or fails the test**. This is the most common k6 misconception. Use `thresholds` to actually fail.

```javascript
// Wrong — test always exits 0 even if every request returns 500
check(res, { 'status is 200': (r) => r.status === 200 });

// Correct — thresholds fail the test; check() provides per-request diagnostics
export const options = {
  thresholds: {
    http_req_failed:   ['rate<0.01'],   // < 1% errors — fails test if breached
    http_req_duration: ['p(95)<500'],   // p95 < 500ms — fails test if breached
    checks:            ['rate>0.99'],   // > 99% checks pass
  },
};
check(res, { 'status is 200': (r) => r.status === 200 });  // keep for diagnostics
```

**Three failure mechanisms:**
- `check()` — per-iteration assertion, records stats, never stops the test
- `threshold` — aggregate SLA gate, fails the test on breach (exit code 99)
- `fail(msg)` — stops the current iteration immediately, use for unrecoverable errors

### 3. Hardcoded base URL — breaks multi-environment usage

```javascript
// Wrong
const res = http.get('https://hardcoded-prod.example.com/api/users');

// Correct — parameterize all environment-specific values
const BASE_URL = __ENV.BASE_URL || 'https://staging.example.com';
```

Run: `k6 run --env BASE_URL=https://prod.example.com script.js`

### 4. Storing test data in a plain variable — multiplied per VU

Any variable declared at init context scope is **copied once per VU**. For a 50 MB JSON file with 200 VUs, that is 10 GB of RAM. Use `SharedArray` — loaded once, shared across all VUs as read-only.

```javascript
// Wrong — 50 MB × 200 VUs = 10 GB RAM
import { open } from 'k6';  // open() is init-context only
const users = JSON.parse(open('./data/users.json'));  // per-VU copy

// Correct — 50 MB total regardless of VU count
import { SharedArray } from 'k6/data';
const users = new SharedArray('users', () => JSON.parse(open('./data/users.json')));
```

**Two `open()` errors to always explain together:**
- Plain variable at init context → OOM (per-VU copy). Fix: `SharedArray`.
- `open()` inside `default()` → runtime error (`can't call open() in the VU context`). Fix: move to init context.

### 5. Imports not at the top of the file — breaks convention and readability

All `import` statements must be the **very first lines** of the file — before `export const options`, before `SharedArray`, before any other code. ES modules technically hoist imports regardless of position, but placing them anywhere else creates scripts that are hard to read and breaks the init-context mental model.

```javascript
// Wrong — imports scattered between blocks
export const options = { ... };         // ❌ options before imports

import { SharedArray } from 'k6/data'; // ❌ import mid-file
const users = new SharedArray(...);

import http from 'k6/http';            // ❌ another import even later
import { check, sleep } from 'k6';

// Correct — all imports first, then options, then data, then functions
import http                        from 'k6/http';
import { check, group, sleep, fail } from 'k6';
import { SharedArray }             from 'k6/data';

export const options = { ... };

const users = new SharedArray('users', () => JSON.parse(open('./data/users.json')));

export default function() { ... }
```

### 6. `ramping-vus` for a fixed RPS target — wrong workload model

`ramping-vus` controls concurrent users (closed model). Throughput varies with response time. For a fixed RPS goal, use `constant-arrival-rate`.

```javascript
// Wrong for "maintain 100 RPS" — actual RPS drops when server is slow
executor: 'ramping-vus', stages: [{ duration: '5m', target: 100 }]

// Correct — arrival rate is constant regardless of response time
executor: 'constant-arrival-rate',
rate: 100,
timeUnit: '1s',
duration: '5m',
preAllocatedVUs: 50,   // rule: ceil(rate × p95_seconds × 1.2)
maxVUs: 200,
```

### 7. Under-sized `preAllocatedVUs` — silent dropped iterations

`constant-arrival-rate` drops iterations when VUs run out. Monitor `dropped_iterations` in output.

```
preAllocatedVUs = ceil(rate × p95_response_time_in_seconds × 1.2)
Example: 100 RPS, p95 = 400ms → ceil(100 × 0.4 × 1.2) = 48 → use 50
```

### 8. `gracefulStop` shorter than p99 response time — inflated errors

k6 waits `gracefulStop` duration after the test ends for in-flight iterations to complete. If p99 is 2s and `gracefulStop` is the default 30s, you are fine. But if p99 is 45s (batch job), set `gracefulStop: '60s'` explicitly.

```javascript
scenarios: {
  load: {
    executor: 'constant-vus',
    vus: 100,
    duration: '5m',
    gracefulStop: '60s',   // set to at least 2× p99 response time
  }
}
```

### 9. One shared token for all VUs — all users share the same identity

`setup()` runs once before all VUs start. A token returned from `setup()` is shared by every VU — they all authenticate as the same user, producing unrealistic server-side behavior (single session, no per-user data isolation).

```javascript
// Wrong — 100 VUs, all acting as the same user
export function setup() {
  const res = http.post(`${BASE_URL}/auth/login`, JSON.stringify({ username: 'admin', password: 'secret' }), ...);
  return { token: res.json('access_token') };  // shared by all VUs
}

// Correct — each VU logs in with its own credentials from SharedArray
import { SharedArray } from 'k6/data';
const credentials = new SharedArray('creds', () => JSON.parse(open('./data/users.json')));

export default function() {
  const cred = credentials[(__VU - 1) % credentials.length];  // deterministic per VU
  const res = http.post(`${BASE_URL}/auth/login`,
    JSON.stringify({ username: cred.username, password: cred.password }),
    { headers: { 'Content-Type': 'application/json' } }
  );
  const token = res.json('access_token');
  // use token for subsequent requests in this iteration
}
```

Use `setup()` only for shared, stateless initialization (e.g., seeding a test dataset via an admin API call).

### 10. Missing `Content-Type` on POST — server returns 415

```javascript
// Wrong — 415 Unsupported Media Type
http.post(`${BASE_URL}/api/users`, JSON.stringify({ name: 'Alice' }));

// Correct
http.post(`${BASE_URL}/api/users`, JSON.stringify({ name: 'Alice' }), {
  headers: { 'Content-Type': 'application/json' },
});
```

---

---

## Executor Selection Guide

**Closed model** — controls concurrent users. Use when connection count or session state matters.

| Executor | When to use | Required params |
|---|---|---|
| `constant-vus` | Steady-state, fixed concurrency | `vus`, `duration` |
| `ramping-vus` | Ramp up/down, standard load test | `stages`, `startVUs` |
| `per-vu-iterations` | Each VU runs exactly N iterations | `vus`, `iterations`, `maxDuration` |
| `shared-iterations` | Exactly N total iterations across all VUs | `vus`, `iterations`, `maxDuration` |

**Open model** — controls arrival rate. Use for public APIs where RPS is the goal.

| Executor | When to use | Required params |
|---|---|---|
| `constant-arrival-rate` | Fixed RPS target | `rate`, `timeUnit`, `preAllocatedVUs`, `maxVUs`, `duration` |
| `ramping-arrival-rate` | Escalating RPS (stress test) | `stages`, `timeUnit`, `preAllocatedVUs`, `maxVUs` |
| `externally-controlled` | Live VU adjustment via REST API | `vus`, `maxVUs`, `duration` |

**Default choice:** `ramping-vus`. Switch to `constant-arrival-rate` when the SLA is expressed in RPS.

---

## References

- Local: see the table in Step 1.
- Official docs: [k6 JavaScript API](https://grafana.com/docs/k6/latest/javascript-api/) · [Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/) · [Metrics Reference](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/)
