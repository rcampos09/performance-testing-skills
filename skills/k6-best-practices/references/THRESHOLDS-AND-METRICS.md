# k6 Thresholds & Custom Metrics

Loaded on demand when the user asks about threshold syntax beyond the basics (per-tag thresholds, `abortOnFail`, throughput floors) or about custom metrics (`Trend`, `Counter`, `Gauge`, `Rate`).

## Table of Contents
- [Thresholds Reference](#thresholds-reference)
- [Aborting a Run on Breach](#aborting-a-run-on-breach)
- [Custom Metrics](#custom-metrics)

---

## Thresholds Reference

Thresholds are the only mechanism that fails a run (exit code 99). Use `check()` for per-request diagnostics only.

```javascript
export const options = {
  thresholds: {
    // Global response time
    http_req_duration: ['p(95)<500', 'p(99)<1000'],

    // Per-tagged endpoint (tag set on the request)
    'http_req_duration{endpoint:checkout}': ['p(99)<2000'],

    // Error rate
    http_req_failed: ['rate<0.01'],

    // Check pass rate
    checks: ['rate>0.99'],

    // Throughput floor
    http_reqs: ['rate>50'],

    // Custom metric (defined below)
    'checkout_duration_ms': ['p(95)<300'],
  },
};
```

## Aborting a Run on Breach

```javascript
export const options = {
  thresholds: {
    http_req_duration: [
      // delayAbortEval waits 1m before evaluating, which avoids aborting during ramp-up
      { threshold: 'p(95)<500', abortOnFail: true, delayAbortEval: '1m' },
    ],
  },
};
```

## Custom Metrics

Pick the type by what is measured: `Trend` for durations or sizes (percentiles), `Counter` for totals, `Rate` for ratios, `Gauge` for a last-seen value.

```javascript
import http from 'k6/http';
import { Counter, Trend, Rate } from 'k6/metrics';

const BASE_URL = __ENV.BASE_URL || 'https://staging.example.com';

const checkoutMs = new Trend('checkout_duration_ms');
const authErrors = new Counter('auth_errors_total');
const cacheHits  = new Rate('cache_hit_rate');

export default function (data) {
  const start = Date.now();
  const res = http.post(
    `${BASE_URL}/api/orders`,
    JSON.stringify({ productId: '123' }),
    {
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${data.token}`,
      },
      tags: { endpoint: 'checkout' },
    }
  );

  checkoutMs.add(Date.now() - start, { step: 'payment' });
  if (res.status === 401) authErrors.add(1);
  cacheHits.add(res.headers['X-Cache'] === 'HIT');
}
```

Keep tag values low-cardinality (endpoint names, not user IDs or full URLs); the cardinality section of `DESIGN-PATTERNS.md` explains why.
