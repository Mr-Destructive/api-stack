# What changes between local and production

Local servers talk to clients directly. Production adds proxies, CDNs, gateways, serverless runtimes and CI. Each can rewrite requests and responses. Design for that, and test the deployed service through every layer after each deploy.

## Intermediaries rewrite things

- **Compression weakens ETags.** Many CDNs turn `"v2"` into `W/"v2"` when they compress. Strict `If-Match` checks then fail with 412, but only in production. Local tests and clients that don't send `Accept-Encoding` won't show it. Test writes with a client that does.
- **Methods get blocked.** Some proxies and static hosts reject unfamiliar methods such as QUERY, or answer 405 at the edge. Check every layer.
- **Headers get dropped or merged.** Check `Location`, `Content-Location`, `Link`, CORS and custom headers. Expose custom headers to browsers explicitly.
- **Bodies get buffered.** A proxy can hold back streamed responses. Measure event delivery through every layer.

## Serverless and edge runtimes have limits

- Response size, request size, execution time, memory and concurrency are all capped. Set your own limits below the platform's, so callers get a clean problem response rather than a platform error page.
- Large files go through object storage, with a redirect from the API. Document the redirect in the contract.
- Startup work must be quick and safe to repeat. Local disk is small and shared.
- In-memory state is per instance. Use a shared store for anything that must be global, such as rate limits.

## Deploys can half-succeed

- A deploy can report success while some assets are missing. After deploy, verify key routes and assets. Retry once, then fail loudly.
- Keep destructive setup scripts away from production. Keep one-time setup separate from migrations.

## Automated runs

- Check that one automated run triggers the next. Some CI setups don't start new runs from commits made with their built-in token.
- Scheduled jobs can run late, skip, or be disabled after inactivity. Alert on staleness, rather than assuming the schedule ran.
- Pin runtime versions in CI. Test in CI, not only locally.

## Testing the deployed service

- Run the contract suite against production after each deploy, throttled under your own rate limit. A 429 during the run means the limiter works, and is not a failure.
- Soften only data-dependent assertions. Keep status, content type, headers and schema checks strict.
- Test each client end to end against production, including writes with concurrency control and error paths.
- Check browser-facing parts in a real browser: docs pages, CORS preflights, and any sandboxed previews.
