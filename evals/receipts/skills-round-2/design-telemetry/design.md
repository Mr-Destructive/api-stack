# Telemetry API: design note

Contract: `openapi.json` (OpenAPI 3.1) in this folder. If this note and the contract disagree, the contract wins.

## Requirement

- **Callers:** devices (write readings, read their own config), browser dashboards (read series, watch live readings), scripts (bulk reads, admin config changes). No AI agents are named as clients, so the agent-api conventions are not applied.
- **Most common work:** devices writing batches of readings (high volume, flaky networks, retries happen); dashboards reading one metric for one device over a time range.
- **Duration:** everything is short. No job resources are needed.
- **Live updates:** yes, one-way, server to operator, for one device.
- **Retry, cache, audit:** ingest must be safe to retry without duplicating data. Dashboard reads and device config polls should revalidate cheaply. Config changes are versioned and audited (who, when, version).
- **Who sees what:** a device token sees only its own device. Read tokens see the devices their account owns. Only admin tokens change config.

## Style verdict

**REST with OpenAPI, plus one server-sent events (SSE) stream.**

- Fits: readings and config are resources with plain create, read and update needs. Batch ingest is a POST to a collection. The live view is one-way, so SSE (plain HTTP, resumable with `Last-Event-ID`) is simpler than WebSockets.
- Where it doesn't fit: browsers can't set an Authorization header on `EventSource`. We keep one auth scheme and ask browsers to read the stream with `fetch()` and a streamed body instead. If the dashboard team can't do that, the fallback is a short-lived, single-use stream ticket, not a token in the URL.
- Not chosen: WebSocket (nothing flows client to server), GraphQL (one dashboard shape), gRPC (browsers are clients; devices could use it later as a separate ingest path).

## Resources and methods

| Method | Path | Purpose | Scope |
|---|---|---|---|
| GET | `/v1` | Route index and doc links | public |
| GET | `/healthz`, `/readyz` | Liveness; readiness (checks stores and broker) | public |
| POST | `/v1/devices/{device_id}/readings` | Ingest up to 500 readings | `readings:write` |
| GET | `/v1/devices/{device_id}/readings` | Raw readings, cursor-paged; also backfill after a stream gap | `readings:read` |
| GET | `/v1/devices/{device_id}/series` | Aggregated buckets for `metric`, `from`, `to`, `resolution` | `readings:read` |
| GET | `/v1/devices/{device_id}/readings/stream` | SSE live readings | `readings:read` |
| GET | `/v1/devices/{device_id}/config` | Read config (ETag) | `config:read` |
| PUT | `/v1/devices/{device_id}/config` | Replace config (`If-Match`) | `config:write` |
| PATCH | `/v1/devices/{device_id}/config` | JSON Merge Patch (`If-Match`) | `config:write` |

Device registration and token issuance are out of scope for this brief.

## Errors

- One shape everywhere: problem details (`application/problem+json`) with `type`, `title`, `status`, `detail`, `request_id`, and `errors[]` of `{field, message}`. `type` URIs are stable and each one resolves to a page.
- Codes: 400 malformed, 401 no or bad token, 403 missing scope, 404 missing or not yours, 409 same Idempotency-Key still in flight, 412 stale `If-Match`, 413 body over cap, 415 wrong media type, 422 valid JSON but invalid input (including ranges that are too wide and tampered cursors), 428 missing `If-Match`, 429 and 503 with `Retry-After`.
- Batch items that fail carry the same problem shape inside their result.

## Auth

- Bearer tokens with a `tlm_` prefix, stored hashed, revocable by id. Scopes are declared per operation (`security` and `x-scopes`) and enforced from the contract.
- Device tokens are bound to one device and hold `readings:write` and `config:read`. Dashboard and script tokens hold `readings:read`. Admin tokens add `config:write`.
- A device id the token can't see returns 404, the same as a missing device (*opinion*; 403 would reveal that the id exists).
- CORS: an allowlist of dashboard origins (no `*`, no echoing whatever origin arrives). Methods: GET, POST, PUT, PATCH, OPTIONS. Exposed headers: ETag, Link, Retry-After, RateLimit, RateLimit-Policy, X-Request-Id, Idempotent-Replayed.

## Limits

- Ingest: at most 500 readings and 256 KiB per request, both enforced while the body is read. Other bodies: 16 KiB.
- `recorded_at` may be at most 5 minutes in the future and at most 30 days in the past. Values outside that window are rejected per item.
- Raw list: window at most 7 days, `limit` 1–1000 (default 100), cursor at most 512 characters.
- Series: at most 2000 buckets per request (for example 1m resolution allows about 33 hours). Wider requests get a 422 that states the maximum.
- Rate limits per token: ingest 60 requests/min, reads 600 requests/min, 5 concurrent streams. Sent as `RateLimit` / `RateLimit-Policy`.
- Request timeout: 10 seconds, after which the work is cancelled and the caller gets a 503. Streams close after 1 hour, and a keepalive goes out every 15 seconds.

## Versioning and retirement

The path starts with `/v1`. Additive changes stay in v1. A retired route keeps working and sends `Deprecation`, `Sunset` (once the date is known) and `Link: rel="successor-version"`.

## Decisions (one line each)

- **QUERY on `GET /series`: no.** The four inputs are short, non-sensitive scalars that fit a URL, and GET stays bookmarkable and cacheable. Revisit if a request needs many devices or metrics, or filter expressions.
- **QUERY on `GET /readings`: no.** Short scalar filters, nothing sensitive in the URL.
- **QUERY on ingest: no.** It writes.
- **QUERY on the stream: no.** It's a subscription.
- **QUERY on config: no.** It's a fetch by id.
- **Ingest returns 200 with one result per item, in request order** (`accepted`, `duplicate`, `rejected`), so a partly bad batch doesn't lose the good readings. Only problems with the whole request (JSON, count, size) fail it all.
- **Two layers of dedupe on ingest.** Each reading is identified by (device, metric, recorded_at), so a resend without a key stores nothing new. An optional `Idempotency-Key` also replays the exact original response for 24 hours.
- **Same Idempotency-Key with a different body gets 422. A repeat while the first request is still running gets 409.**
- **Raw readings and aggregated series are separate operations** rather than one route whose shape changes with `resolution`. Each response has one fixed schema.
- **Reading values are JSON numbers (doubles).** These are physical measurements, not money. Non-finite values are rejected.
- **Stream event id = per-device ingest `sequence`**, which only increases. The stream is in ingest order, not `recorded_at` order, because late readings would otherwise break resume.
- **Missed events can be fetched** with `GET /readings?after_sequence=n`. If `Last-Event-ID` is older than the 1-hour buffer, the server sends a `resync` event first instead of silently skipping.
- **Empty series buckets are returned** with `count: 0` and null aggregates, so charts can tell "no data" apart from zero.
- **Reads use `Cache-Control: private, no-cache` with an ETag**, not a `max-age`. Late readings can change past buckets, so clients revalidate and usually get a 304.
- **Config uses a typed `Settings` schema and rejects unknown keys.** A config sent to devices shouldn't accept typos silently.
- **PATCH uses JSON Merge Patch.** `null` removes a key, so the device falls back to its default, and an absent key is unchanged. A list like `enabled_metrics` is replaced whole.
- **Config writes require `If-Match` (428 if missing)** and accept `Idempotency-Key`, so a retry after a lost response replays the success instead of returning 412 for its own change.
- **Devices poll config with `If-None-Match`** instead of having a push channel. Polling is cheap and works through any network.
- **No device list or registry endpoint.** The brief doesn't ask for one.
