# Conventions

Defaults that work well together. Deviate when there's a reason, write the reason down, and apply the deviation everywhere.

## Contract and docs

- One OpenAPI document (split into files per group if large, bundled at build). Served at `/v1/openapi.json`, rendered docs at `/docs`.
- A short human guide: conventions, auth, errors, paging, limits, which routes use QUERY and why, and how old routes map to new ones. Plain, specific words.
- Routing, auth scopes and request validation derived from the contract where possible, so the two cannot drift.
- A browser requesting `/` can get a small HTML index (switch on `Accept: text/html`); clients get JSON.

## Versioning and evolution

- Prefix `/v1`. Breaking changes need a new version; additive changes (new optional fields, new endpoints) don't.
- Clients must ignore unknown fields; servers must not repurpose existing ones.
- When replacing routes, keep the old ones working as aliases with `Deprecation` (RFC 9745), `Sunset` if a date is known, and `Link: <new>; rel="successor-version"`.
- Every group root returns an index of its routes and doc links. No route listed in an index may 404.

## Resources and methods

- Collections are plural nouns (`/v1/orders`), items `/v1/orders/{id}`, sub-resources nested at most one level.
- GET reads, QUERY reads with a body (see query-method.md), POST creates or triggers, PUT replaces, PATCH updates partially (JSON Merge Patch or JSON Patch, declared), DELETE removes.
- `201 Created` with `Location` for creation. `202 Accepted` with a status resource for async work.
- Long-running work is a resource: `POST /v1/runs` → `GET /v1/runs/{id}` → `GET /v1/runs/{id}/events` (SSE with `id:` lines so clients resume via `Last-Event-ID`) → `POST /v1/runs/{id}/cancel`. One documented event schema for every stream, with exactly one terminal event.
- Stateful interactions (sessions, games, carts, workflows) live on the server. Accept intents ("make this move"), never client-computed results ("my new score is 40").
- A dependency that is gone or broken returns a clear 503 problem explaining it, not an empty success.

## Data

- One field naming style (snake_case or camelCase), everywhere including errors and query bodies.
- Timestamps ISO 8601 in UTC (`2026-01-02T03:04:05Z`), named `*_at`; calendar dates `YYYY-MM-DD`, named `*_on`. Store them in sortable form.
- Money as integer minor units plus currency code, or decimal strings. Never binary floats.
- Ids are opaque strings. Ids that act as capabilities (anyone holding it can act) come from a CSPRNG with at least 96 bits.
- Nullable vs absent is defined in the schema and consistent.

## Errors

RFC 9457 `application/problem+json` for every error:

```json
{
  "type": "https://api.example.com/problems/invalid-parameters",
  "title": "Invalid parameters",
  "status": 422,
  "detail": "limit must be between 1 and 100.",
  "instance": "/v1/orders?limit=0",
  "request_id": "a1b2c3",
  "errors": [{ "field": "limit", "message": "must be between 1 and 100" }]
}
```

- `type` URIs are stable and resolve to a page describing the problem.
- Precise codes: 400 malformed, 401 unauthenticated, 403 authenticated but not allowed, 404 absent (also for other users' resources), 405 with `Allow`, 409 conflict, 412 precondition failed, 413 too large, 415 media type, 422 well-formed but invalid, 429 with `Retry-After`, 503 with `Retry-After`.
- 500s return a generic detail. Log the cause with the request id; never echo stack traces, SQL, file paths, upstream URLs or configuration.
- Lookups by user-supplied keys use own-property checks, so names like `constructor` or `__proto__` give 404, not 500.

## Lists

- Cursor pagination: `{ "data": [...], "page": { "limit": 20, "next_cursor": "..." } }` plus `Link: <...>; rel="next"`. Include `total` only if it's cheap and accurate.
- Cursors are opaque, signed or strictly validated, and bounded in length. A tampered cursor gives 422.
- `limit` has a default and a maximum. `sort` and `fields` are allowlisted. Filters are bound as values, never concatenated into queries. Escape `%`, `_` and the escape character in LIKE patterns.

## Caching and concurrency

- Reads send an `ETag` and honor `If-None-Match` with 304. `Cache-Control` is explicit for every response class (`no-store` for private or volatile data).
- Updates to versioned resources accept `If-Match` and return 412 when stale, backed by an atomic version check in storage (`UPDATE ... WHERE id = ? AND version = ?`).
- Tags that encode an exact version may be matched in weak form too (`W/"..."`), because intermediaries weaken tags when they compress (production.md). Send `Cache-Control: no-transform` on responses whose tags clients send back.
- `Vary` on every request header that changes the response (`Accept`, `Accept-Encoding`, `Authorization`).

## Retries and idempotency

- GET, HEAD, OPTIONS, QUERY, PUT and DELETE are idempotent by definition; keep them that way.
- Creating POSTs accept `Idempotency-Key`. Store the outcome per (caller, key) for a bounded window and replay it. Never store secrets in the replay record; a replay of a token-creating request returns 409 instead.

## Limits

- Request bodies capped while reading, not by trusting `Content-Length` (chunked bodies have none). Defaults: 64 KB for JSON and query bodies, explicit caps for uploads.
- Server-side timeouts that actually interrupt work (cancel the query, abort the fetch).
- Result caps on rows and bytes, checked as results are produced.
- Concurrency caps on expensive routes, answered with 503 and `Retry-After`.
- Rate limits keyed on something callers can't mint for free (authenticated principal, else client IP; IPv6 by /64), with `RateLimit-*` headers. In-memory counters per process are approximate; use the platform's limiter for anything that matters.
- Caps on anything a caller can multiply: page counts, ranges, repeat counts, items in a batch, nesting depth, archive expansion.

## Auth

- One scheme for machines: `Authorization: Bearer <token>`. Tokens look like `prefix_<id>_<secret>` so they're greppable and revocable by id. Store a hash of the secret, compare in constant time.
- Scopes declared per operation in the contract and enforced from it. A token can never create a token with more scopes or a longer lifetime than itself.
- Auth checks never write the token record back (that races with revocation). Track usage separately.
- Access to another principal's resources returns 404, identical to not found.
- Browser sessions: cookies `HttpOnly; Secure; SameSite=Lax`, plus an origin check on every state-changing request.
- CORS: `Access-Control-Allow-Origin: *` only for credential-less public APIs. Never reflect arbitrary origins together with credentials.

## Observability

- `X-Request-Id` on every response. Accept a client-supplied id only if it matches a strict pattern (`^[A-Za-z0-9._:-]{1,128}$`), else generate one.
- Structured logs with request id, route, status, latency and principal id (never secrets).

## Testing

- A contract suite that, for every documented operation, calls it and checks status, content type, documented headers, and the body against the schema in strict mode (undocumented fields fail). The suite fails if any operation has no test case.
- Error paths per route where they apply: 400, 401/403, 404, 405, 409, 412, 413, 415, 422, 429.
- Third-party and upstream data come from local fixtures; tests never call live services in loops.
- Regression tests for every security finding.
- After deploy, run the contract suite against production with data-dependent assertions softened and requests throttled under the rate limit. Expected differences (real data counts, locked admin routes) are listed, everything else must pass.
- Exercise each client end to end against production too.

## Clients

- A typed client package is the only place that knows URLs, methods and wire types. CLIs and UIs parse input and format output, nothing else.
- CLI basics:
  - Subcommands per resource.
  - `--json` on every command (NDJSON for streams); human tables on a terminal, plain tab-separated rows when piped.
  - `-` reads stdin.
  - `--help` with examples, shell completions, `NO_COLOR`.
- Configuration precedence: flag, then environment variable, then config file under the platform config directory. A base-URL variable lets the client point at local development.
- Exit codes are documented and distinct (for example 0 ok, 1 error, 2 usage, 3 not found, 4 rejected or unavailable, 5 network, 130 interrupted).
- Credential files are private (0600), written via temp file, sync and rename. Prefer env or config over passing tokens as arguments (visible in process lists).
- Server-supplied text is untrusted: strip terminal control sequences (ESC, C0 and C1 except newline and tab), including OSC 52 clipboard writes and OSC 8 links, before printing.
- Don't send `Authorization` across a redirect to a different origin. Open only http(s) URLs in a browser.
- Long operations stream progress, and Ctrl+C cancels the server-side work, not just the client.
