# Telemetry API: design note

## Requirement

- **Callers:** devices (machine clients, many, often on poor networks), dashboards in browsers, operator live views in browsers, and scripts (admin and reporting). No AI agent is named as a client; scripts may be agent-driven, so errors and limits follow the `agent-api` error shape anyway.
- **Most common work:** devices write readings in batches (high volume, retried often). Dashboards read one device's readings for a time range, metric and resolution. Admins occasionally read and replace a small per-device config document.
- **Duration:** every call is short. Aggregation is bounded by range and point caps, so there is no job resource.
- **Live updates:** yes, one-way (server to operator) for one device's new readings.
- **Retries:** device batch uploads are retried after timeouts and must not create duplicates. Config updates must not overwrite each other.
- **Audit:** config changes (who changed what, when).
- **Visibility:** a device token can write only its own readings and read only its own config. Users see only devices in their tenant.

## Style verdict

**REST with OpenAPI, plus one server-sent events (SSE) stream.**
Fits: devices, readings and config are resources; the range read is a plain filtered GET; the live view is one-way, so SSE (with `Last-Event-ID` resume) is simpler than WebSocket and works in browsers with `EventSource`.
Doesn't fit: very high-rate device fleets might later want MQTT or gRPC ingestion; REST batches of up to 500 are adequate for the stated load. No GraphQL: one shape per client is enough.

## Resources

| Resource | Path |
|---|---|
| API root (lists routes and doc links) | `/v1` |
| Devices | `/v1/devices`, `/v1/devices/{device_id}` |
| Readings of a device | `/v1/devices/{device_id}/readings` |
| Live readings stream | `/v1/devices/{device_id}/readings/stream` |
| Device config (singleton sub-resource) | `/v1/devices/{device_id}/config` |
| Health | `/healthz` (liveness), `/readyz` (readiness) |
| Contract | `/openapi.json` |

A reading: `metric` (string, allowlisted pattern), `value` (number), `recorded_at` (ISO 8601 UTC, device clock), `seq` (optional per-device sequence number); the server adds `id` and `received_at`.

## Methods

| Operation | Method and path | Notes |
|---|---|---|
| `listDevices` | GET `/v1/devices` | Cursor paging, sort allowlist `id`, `name`. |
| `getDevice` | GET `/v1/devices/{device_id}` | ETag. |
| `ingestReadings` | POST `/v1/devices/{device_id}/readings` | 1–500 readings; `Idempotency-Key` required; 200 with one result per item. |
| `listReadings` | GET `/v1/devices/{device_id}/readings?metric=&from=&to=&resolution=` | Raw points or aggregated buckets; cursor paging; ETag. |
| `streamReadings` | GET `/v1/devices/{device_id}/readings/stream?metric=` | `text/event-stream`; resume with `Last-Event-ID`. |
| `getDeviceConfig` | GET `/v1/devices/{device_id}/config` | ETag. |
| `replaceDeviceConfig` | PUT `/v1/devices/{device_id}/config` | `If-Match` required; 412 when stale, 428 when missing. |
| `updateDeviceConfig` | PATCH `/v1/devices/{device_id}/config` | JSON Merge Patch; `null` deletes a key; `If-Match` required. |

## Errors

One shape for every error: problem details (`application/problem+json`) with `type`, `title`, `status`, `detail`, `instance`, plus `code` (stable), `retryable` (bool), `next_step` (names only real operations), `request_id`, and `errors[]` (`field`, `message`) for validation.
Status use: 400 malformed JSON or missing `Content-Type`; 401 no/invalid token; 403 valid token lacking scope; 404 missing device or another tenant's device; 409 `Idempotency-Key` reused with a different body; 412 stale `If-Match`; 413 body too large; 415 wrong media type; 422 valid JSON that fails validation (bad range, unknown field, too many points); 428 missing `If-Match`; 429 rate or budget exceeded with `Retry-After`; 503 dependency down with `Retry-After`. A 500 carries a generic detail only.

## Auth

- One scheme for machines: bearer tokens with a recognisable prefix (`tlm_dev_` for device tokens, `tlm_usr_` for user and script tokens), stored hashed, revocable by id.
- A device token is bound to one device: it may call `ingestReadings` and `getDeviceConfig` for that device only; any other `device_id` returns 404.
- Browser dashboards use an `HttpOnly; Secure; SameSite=Lax` session cookie (same origin), with an origin check on state-changing requests. Cookies let `EventSource` authenticate the stream, which cannot set headers.
- Scopes, declared per operation: `devices:read`, `readings:write`, `readings:read`, `config:read`, `config:write`.

## Limits

- Body cap 512 KiB on `ingestReadings` (enforced while reading), 16 KiB on config writes; 64 KiB default elsewhere.
- Batch: 1–500 readings. More gets 422 `batch_too_large`.
- `listReadings`: `to - from` at most 7 days for `raw`, 31 days for `1m`, 366 days for `5m` and above; at most 2,000 points per page (default 500); otherwise 422 `range_too_large` with a `next_step` that suggests a coarser resolution.
- Streams: at most 5 concurrent streams per principal, heartbeat comment every 15 s, server closes after 1 h (client resumes with `Last-Event-ID`). Replay window for resume is 10 minutes.
- Rate limits per token: ingest 60 batches/min per device; reads 600/min per principal. `RateLimit-Policy` and `RateLimit` headers on every response; 429 with `Retry-After`.
- Idempotency records are kept 24 h per (principal, key).
- Aggregation queries time out at 10 s (503 `query_timeout`, retryable with a narrower range).

## Decisions (one line each)

- **QUERY for `listReadings`: no.** The input is four scalars (`metric`, `from`, `to`, `resolution`), nothing sensitive, and the URL is short; a plain GET is cacheable and works with every proxy and with browser caches.
- **QUERY for `listDevices`: no.** Simple paging and an optional name prefix fit a GET URL.
- **QUERY for `streamReadings`: no.** A stream subscription is a sign QUERY is forced; it's a GET for `EventSource`.
- **QUERY for config reads: no.** Fetch of one thing by id.
- **No POST-as-read anywhere**, so QUERY never reaches step 4 of the fit test. Revisit if dashboards need multi-device, multi-metric filters with boolean logic.
- **Ingest returns 200 with per-item results, not 207**: every item gets `index`, `status` (`accepted`, `duplicate`, `rejected`) and an error for rejected ones; the batch never fails as a whole for one bad item.
- **Dedup by `(device_id, metric, recorded_at, seq)` as well as `Idempotency-Key`**: a device that loses its key on reboot still won't double-count; repeats come back as `duplicate`.
- **`Idempotency-Key` is required, not optional, on ingest**: devices on flaky links always retry.
- **Ingest is nested under the device, and the device id must match the token**: no cross-device writes, and the path names the target.
- **`recorded_at` (device clock) is kept separate from `received_at` (server clock)**: clocks drift; ranges filter on `recorded_at`, and readings more than 24 h in the future are rejected.
- **`value` is a JSON number (double)**: sensor readings are measurements, not money; the never-floats rule is for money.
- **`resolution` is an enum (`raw`, `1m`, `5m`, `1h`, `1d`)**, with bucket fields `min`, `max`, `avg`, `count`, so an aggregate is exact and labelled.
- **`from` is inclusive and `to` exclusive**, so adjacent ranges never overlap.
- **Range reads are ordered by `recorded_at` ascending, then `id`**: a stable order for cursors.
- **`Cache-Control: private, max-age=0, must-revalidate` with ETag on ranges whose `to` is in the past; `no-store` on ranges reaching now.** Closed ranges rarely change; open ones always do.
- **SSE over WebSocket**: one-way, browser native, resumable with event ids that are the reading `id`.
- **Config uses PUT and Merge Patch, both requiring `If-Match`**: a small document edited by several admins; missing `If-Match` is 428, stale is 412.
- **Config is never deleted**: it always exists for a device (defaults when unset), so there is no DELETE.
- **Devices are not created through this API** in this version: provisioning is out of the brief; the list and get exist so dashboards can find devices.
- **Another tenant's device returns 404**, the same as a missing one (opinion; 403 would leak existence).
- **Errors carry `code`, `retryable` and `next_step`** from `agent-api`, because scripts may be agent-driven and devices need a machine answer on whether to retry.
- **`traceparent` and `X-Request-Id` accepted on every request** and echoed; request id on every response and log line.
- **Config `body` is admin-written data**: documented as data, never instructions, for any agent that reads it.
