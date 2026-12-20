# What changes between local and production

Local servers talk to clients directly. Production adds proxies, CDNs, gateways, serverless runtimes and CI. Each can rewrite requests and responses. Design for these up front and test the deployed service, through every layer, after each deploy.

## Intermediaries rewrite things

- **Compression weakens ETags.** CDNs that compress responses (gzip, brotli, zstd) often turn `ETag: "v2"` into `W/"v2"`. Weak tags never satisfy `If-Match` under strict comparison, so optimistic-concurrency writes fail with 412 in production only. Local tests and plain curl (no `Accept-Encoding`) won't show it; most HTTP client libraries ask for compression automatically. Fix: accept the weak form of a tag that encodes an exact version, send `Cache-Control: no-transform` where clients echo tags, and test writes with a client that sends `Accept-Encoding`.
- **Methods get blocked.** Static hosts and some proxies reject unfamiliar methods such as QUERY, or answer 405 from the edge without reaching your code. Check each layer.
- **Headers get added, dropped or merged.** Verify `Location`, `Content-Location`, `Link`, CORS headers and custom headers survive. Expose custom headers to browsers with `Access-Control-Expose-Headers`.
- **Bodies get buffered or re-encoded.** Streaming responses (SSE) may be buffered by a proxy unless it's configured not to; test event delivery latency through it.

## Serverless and edge runtimes have hard limits

- **Response size caps** (single-digit MB on several platforms). Serve large files from static or object storage and redirect from the API route; document the redirect in the contract.
- **Request size, execution time, memory and concurrency caps.** Set your own limits below the platform's, so callers get a clean problem response rather than a platform error page.
- **Build conventions.** Some builders generate files into your project (for example an entry point at the repository root). Keep the layout they expect; don't put library code where generated files go.
- **Cold starts and ephemeral disk.** Initialization (loading data, building indexes) must be fast and safe to repeat; temp space is small and shared across requests.
- **Per-instance state is not global.** In-memory caches, counters and rate limits are per instance or per isolate. Use platform primitives for anything that must be global.

## Deploy tooling can half-succeed

- A deploy can report success while some assets are missing at the edge. Make the deploy command verify key routes and assets afterwards, retry once, then fail loudly.
- Keep deploy tooling current; old major versions accumulate known bugs.
- Never run destructive setup scripts (schemas that drop tables) against production; separate one-time setup from migrations.

## CI and scheduled jobs

- In some CI systems, commits pushed with the built-in token don't trigger other workflows, so a job that commits data can silently stop deploying. Chain workflows explicitly (run-after-completion triggers with a success check) or deploy in the same job.
- Schedules can start hours late, skip runs, or be disabled after long inactivity. Make every run leave a trace, and alert on staleness rather than trusting the schedule.
- `continue-on-error` style switches hide failures. Prefer a sanity gate that fails loudly and publishes nothing broken.
- Runtime versions on CI differ from local (for example test-runner argument handling). Pin them and test on CI, not just locally.

## Testing the deployed service

- Run the contract suite against production after every deploy, throttled under your own rate limit (a 429 during the run proves the limiter works; it is not a failure).
- Soften only data-dependent assertions. Keep status, content type, headers and schema checks strict.
- Exercise each client end to end against production: reads, writes with concurrency control, error paths, downloads, and anything that crosses a size limit.
- Check the browser-facing parts in a real browser: docs pages, CORS preflights, sandboxed previews.
