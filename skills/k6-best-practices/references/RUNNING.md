# Running k6 Tests

Loaded on demand when the user asks how to run a script, pass environment variables, choose an output (JSON, InfluxDB, Grafana Cloud), or run TypeScript.

---

## Run Commands

```bash
# Basic run
k6 run script.js

# Smoke test: override VUs and duration from the CLI
k6 run --vus 2 --duration 30s script.js

# Pass environment variables (read in the script with __ENV.NAME)
k6 run --env BASE_URL=https://staging.example.com \
       --env USERNAME=perf_user \
       --env PASSWORD="$PERF_PASSWORD" \
       script.js

# Output to JSON for post-analysis
k6 run --out json=results.json script.js

# Output to InfluxDB + Grafana
k6 run --out influxdb=http://localhost:8086/k6 script.js

# Grafana Cloud execution
k6 cloud run script.js
```

Never put real credentials in a committed command; read them from the shell environment as shown for `PASSWORD`.

## TypeScript

k6 v0.57 and later runs `.ts` files directly, with no flag and no build step:

```bash
k6 run script.ts
```

This only strips types; it does **not** type-check. Run `npm run typecheck` (which calls `tsc --noEmit` from the project's pinned `typescript` dependency) for type errors. Do not call the compiler through an unversioned `npx` shortcut: that downloads an unrelated package with the same name. Bundling with esbuild is only needed for scripts that import npm packages, because k6 does not use Node.js module resolution. The TypeScript project layout is in the `DESIGN-PATTERNS.md` reference.
