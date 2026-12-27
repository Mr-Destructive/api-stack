# Conventions

Defaults that work well together. To deviate, write the reason down and apply the deviation everywhere.

## Contract and docs

- One OpenAPI document, served at a stable path, with rendered docs next to it.
- A short human guide: conventions, auth, errors, paging, limits, which routes use QUERY and why, and how old routes map to new ones.
- Derive routing, auth scopes and validation from the contract where you can, so they can't drift apart.
- Every group of routes has a root that lists its routes and doc links. Nothing in that list may 404.

## Versioning and evolution

- One version scheme. Breaking changes need a new version. Additive changes (new optional fields, new endpoints) don't.
- Clients must ignore unknown fields. Servers must not give an existing field a new meaning.
- When replacing a route, keep the old one working as an alias. Mark it with a [Deprecation header (RFC 9745)](https://www.rfc-editor.org/rfc/rfc9745.html), a Sunset header if the date is known, and a `Link` with `rel="successor-version"`.

## Resources and methods

- Collections are plural nouns (`/v1/orders`). Items are `/v1/orders/{id}`. Sub-resources nest at most one level.
- GET reads. QUERY reads with a body. POST creates or triggers. PUT replaces. PATCH updates partially. DELETE removes.
- `201 Created` with a `Location` header for creation. `202 Accepted` with a status resource for async work.
- Long-running work is a resource: create it, read its status, read its events, cancel it. Stream events with resume support.
- Stateful work (sessions, carts, workflows) stays on the server. Accept intents, such as "make this move" or "add this item". Don't accept client-computed results.
- A dependency that is down returns a clear 503 problem. Don't return an empty success.

## Data

- One field-naming style everywhere, including errors and query bodies.
- Timestamps in ISO 8601 UTC, named `*_at`. Calendar dates as `YYYY-MM-DD`, named `*_on`. Use sortable forms.
- Money as integer minor units plus a currency code, or as decimal strings. Never binary floats.
- Ids are opaque strings. If an id grants access on its own (a capability), generate it with a cryptographically secure random source and at least 96 bits.
- Nullable and absent are different. Define the difference in the schema, and keep it the same everywhere.

## Errors

Use one machine-readable error shape for every error. Problem details (RFC 9457, `application/problem+json`) is a good default, and the example uses it:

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

- `type` URIs are stable, and each resolves to a page that explains the problem.
- Use precise status codes. 400 malformed. 401 not authenticated. 403 authenticated but not allowed. 404 missing, and also another caller's resource. 405 with `Allow`. 409 conflict. 412 precondition failed. 413 too large. 415 unsupported media type. 422 well-formed but invalid. 429 and 503 with `Retry-After` where a wait helps.
- A 500 returns a generic detail. Log the cause with the request id. Never echo stack traces, queries, file paths, upstream URLs or config.
- Lookups by caller-supplied keys must not match inherited object properties (for example `constructor`). Those return 404.

## Lists

- Paging returns a ready-to-use next step. Opaque cursors suit data that changes while it's read; a next link works for any style. One shape, for example a `data` array, a `page` object with `limit` and `next_cursor`, and a `Link` header with `rel="next"`. Add a total only if it is cheap and accurate.
- Cursors are opaque and validated, with a bounded length. A tampered cursor gets 422.
- `limit` has a default and a maximum. `sort` and `fields` are allowlisted. Filters are bound as values, never spliced into queries. Escape wildcards in pattern matches.

## Caching and concurrency

- Reads send an `ETag` and honour `If-None-Match` with 304.
- Set `Cache-Control` explicitly on every response. Use `no-store` for private or changing data.
- Updates to versioned resources take `If-Match` and return 412 when stale. Back this with an atomic version check in storage.
- Compression can weaken ETags (see `production.md`). Match weak forms of tags that encode an exact version, and send `Cache-Control: no-transform` where clients echo tags back.
- Send `Vary` for every request header that changes the response.

## Retries and idempotency

- GET, HEAD, OPTIONS, QUERY, PUT and DELETE are idempotent by definition. Keep them that way.
- Prior art for the pattern: [Stripe documents it](https://docs.stripe.com/api/idempotent_requests), and [Google AIP-155](https://google.aip.dev/155) uses a `request_id` field. An [IETF draft for the header](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/) exists; its current status is unconfirmed.
- Creating POSTs accept `Idempotency-Key`. Store the outcome per caller and key, for a bounded time, and replay it. Never store secrets in a replay record. A replayed request that would create a token gets 409.

## Limits

- Cap request bodies while reading them. Don't trust `Content-Length` alone, since chunked bodies don't have one.
- Set a default body cap and document it.
- Time out work that can run long, and make the timeout really stop the work.
- Cap result rows and bytes as they are produced.
- Cap anything a caller can multiply: page counts, ranges, batch sizes, nesting depth, archive expansion.
- Limit concurrency on expensive routes. Answer overload with 503 and `Retry-After`.
- Rate-limit by a key callers can't mint for free, such as the authenticated principal or, failing that, the client address. Send machine-readable rate-limit headers: the IETF `RateLimit` fields, or a documented equivalent.

## Auth

- One scheme for machines, typically bearer tokens. Make tokens greppable with a recognisable prefix, and revocable by id. Store only a hash of the secret, and compare it in constant time.
- Declare scopes per operation in the contract, and enforce them from the contract.
- A token can never create a token with more scopes or a longer life than itself.
- Don't write to the token record on every auth check. That races with revocation. Track usage separately.
- Another caller's resource returns 404, the same as a missing one. *Opinion:* a common choice. 403 is also defensible, though it tells callers the id exists.
- Browser sessions use `HttpOnly`, `Secure` and `SameSite` cookies, plus an origin check on every state-changing request.
- CORS: `Access-Control-Allow-Origin: *` only for public APIs without credentials. Never reflect arbitrary origins together with credentials.

## Observability

- `X-Request-Id` on every response. Accept a client-supplied id only if it matches a strict pattern. Otherwise generate one.
- Structured logs with request id, route, status, latency and principal id. Never log secrets.

## Testing

- A contract suite that calls every documented operation and checks status, content type, headers and body against the schema. Undocumented fields fail in strict mode. Any operation without a test is a failure.
- Error paths per route: 400, 401, 403, 404, 405, 409, 412, 413, 415, 422, 429, wherever they apply.
- Tests use local fixtures for upstream data, never live services.
- Every security finding gets a regression test.
- After deploy, run the contract suite against the deployed service. Soften only data-dependent assertions.
