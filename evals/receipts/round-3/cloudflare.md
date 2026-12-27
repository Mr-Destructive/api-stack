# API audit report

## Summary

- **API:** Cloudflare API (Client API v4). Base URL `https://api.cloudflare.com/client/v4`. Contract: `https://raw.githubusercontent.com/cloudflare/api-schemas/main/openapi.json` (OpenAPI 3.0.3, `info.version` 4.0.0, 32.7 MB).
- **Scope:** The spec has 2,602 paths and **4,159 operations** (GET 2,029, POST 893, DELETE 536, PUT 413, PATCH 288) in 236 route groups (spec stats). No credential was provided, and all but 5 operations require one (`security: []` only on `GET /ips`, `GET /versions/calendar`, the alert e-mail unsubscribe GET/POST and `POST /pages/webhooks/deploy_hooks/{id}`). Every unauthenticated call to a protected route got the same kind of auth rejection before the route's own logic ran, so I probed one route per distinct behaviour, not one per group. The sample was 25 requests: the 2 public read routes in depth (GET, HEAD, conditional GET, compression, bad parameter, request-id echo, version header, CORS), 6 protected routes from different groups (`/zones`, `/user/tokens/verify`, `/radar/...`, `/accounts/{id}/access/bookmarks` (deprecated), `/accounts/{id}/cloudforce-one/requests` (a read-only POST), `/zones/{id}`), unknown routes, discovery paths, one OPTIONS preflight, one HEAD and OPTIONS method check, and one QUERY for the 405 check. Everything else comes only from reading the spec and the provider docs.
- **Graded against:** the `api-design` standard, not the provider's own guidelines. Many rules (one error shape, cursor paging, idempotency on every create) were written for a smaller, greenfield system. Cloudflare is a 4,000-operation platform with its own documented conventions, so several gaps are deliberate, documented alternatives. Those are scored `gap` at medium.
- **Overall:** The contract is unusually complete. Every operation has an `operationId`, a summary and a description, there are no duplicate ids or unresolved `$ref`s, every operation documents an error response, and the provider ships a dated version calendar with an `api-version` response header. The live behaviour around that contract is weaker in the parts I could see from outside:
  - A missing credential gets 400 on most routes and 403 on `/zones`, never 401.
  - Unsupported methods get 405 with no `Allow` header, and HEAD is not supported uniformly.
  - A QUERY request gets a retry-inviting 503.
  - An `ETag` is sent, but `If-None-Match` is ignored.
  - Unknown query values are silently accepted.
  - Client correlation ids are dropped.
  - No rate-limit headers appeared on any of 25 responses, although the docs promise them.

  **Fix first:** document and honour `Idempotency-Key` on creating POSTs. Only 4 of 893 POSTs document it, and money-moving POSTs such as `POST /accounts/{account_id}/ai-gateway/billing/topup`, which charges a payment method, do not.
- **Top three findings:**
  1. **High:** creating POSTs, including a charging top-up, have no documented `Idempotency-Key` (4 of 893 POSTs document one).
  2. **High:** machines can authenticate with several schemes, including the unscoped legacy Global API Key, not one bearer-token scheme.
  3. **Medium:** an unsupported method (`QUERY`) returns `503 Service unavailable` instead of 405, which tells clients to retry (probe 08).

## Scorecard

| Area | Result | Severity if gap or missing | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | Spec stats: 4,159 operations, 0 missing operationId, summary or description, 0 unresolved refs. But only 207 of 4,188 success responses and 110 of 1,443 request bodies have examples. 621 tags are used but none are defined. 27 request bodies sit on GET, HEAD or DELETE. Rate-limit headers are documented as `x-ratelimit-*` on 2 operations, while the docs name `Ratelimit` and `Ratelimit-Policy`. No OpenAPI document is served on the API host (probe 19, 404). There is no route index (probes 05, 11). |
| Versioning and naming | gap | low | `/client/v4` path prefix plus a dated `api-version` header (`GET /versions/calendar`, probe 04; `api-version: 2026-10-01.epoch` on responses). A bogus `api-version` is silently accepted (probe 17). Path segments mix kebab case (940), snake case (856) and camel case (17). Properties are 12,500 snake case and 6,519 camel case. 138 date-time fields are named `*_on`. |
| Data types (dates, money) | gap | medium | Timestamps are ISO 8601 `date-time` with a `Z` suffix (spec `zones_zone.created_on`). 27 money fields are `type: number`, for example `bill-subs_account_billing_history.amount` (example `20.99`). The charge input to `POST .../billing/topup` is an integer in cents (good). |
| Errors | gap | medium | Cloudflare's documented envelope `{success, errors[{code,message}], messages, result}` is used consistently (probes 05–07, 11, 13, 14, 18). It is not `application/problem+json`, and has no `type` URI or `request_id`. A missing credential gets 400 (probes 18, 21, 23, 24) or 403 (probe 06), never 401. 405 responses have no `Allow` (probes 02, 15). QUERY gets 503 (probe 08). |
| Lists | gap | medium | Documented offset paging (`page` and `per_page`, `result_info`) on 269 GET operations. Cursor paging appears on 83 operations and both on some (`GET /zones/{zone_id}/dns_records`). `GET /zones` has `per_page` default 20 and maximum 50, and `order` is an enum (allowlist). Live paging was not checked (auth). |
| Caching and concurrency | gap | medium | `Cache-Control` was explicit on all 25 responses. `GET /ips` sends an ETag but answers `If-None-Match` with 200, not 304 (probe 03). The gzip response weakens the ETag to `W/` and has no `Vary: Accept-Encoding` (probe 22). `If-Match` is documented on 10 operations and `ETag` on 25. |
| Retries and idempotency | gap | high | An `Idempotency-Key` parameter is declared on 5 operations: 4 POSTs (`POST /accounts`, `POST …/media/live_inputs`, `POST …/stream/live_inputs`, `POST …/cloudforce-one/v2/requests/{project_type}/{request_id}/messages/new`) and 1 PUT. That is 4 of 893 POSTs. `POST /accounts/{account_id}/ai-gateway/billing/topup` ("charged to the account's default payment method") has none. |
| Limits | gap | medium | The docs promise `Ratelimit`, `Ratelimit-Policy` and `retry-after`, plus a 200 requests/second per-IP limit, but none appeared on any of the 25 responses, including 2xx from public routes. Body caps were not checked (auth). |
| Auth | gap | high | Global security allows `X-Auth-Email` + `X-Auth-Key` (legacy Global API Key), bearer `api_token`, or `X-Auth-User-Service-Key`. Per-operation scopes appear only as vendor extensions (`x-api-token-group` on 3,664 operations, `x-forge-oauth-scopes` on 3,565), not in `security` requirements. Unauthenticated requests are rejected (probes 06, 18, 21, 23, 24). |
| Security risks | pass | | No arbitrary-origin reflection: no `Access-Control-Allow-Origin` on a public GET with a foreign `Origin` (probe 25), and the preflight was rejected (probe 09). Bot and load-balancer cookies only (`__cf_bm`, `__cflb`), no sessions. Responses carry `nosniff`, HSTS and `X-Frame-Options` on auth-layer responses (probe 06). Errors leak no internals. URL-fetching routes (browser-rendering) were not probed (see Not checked). |
| Production behaviour | gap | medium | QUERY gets `503 Service unavailable` with no `Retry-After` from a layer that sets no `api-version` header (probe 08). Rule: "A dependency that is down returns a clear 503". Here 503 signals an outage that does not exist. HEAD works on `/versions/calendar` (probe 16) but gets 405 on `/ips` (probe 02). Status page and conformance suite were not checked. |
| Observability | gap | medium | Every response carries `cf-ray`, most carry `cf-auditlog-id`, but none carry `X-Request-Id`, and error bodies have no request id. A client `X-Request-Id` and `traceparent` were ignored (probe 12). |
| Testing | not checked | | No access to the provider's test suites. |
| Clients | pass | | Official generated SDKs are evident from the spec: `x-stainless-*` and `x-fern-sdk-group-name`/`x-fern-sdk-method-name` on 3,884 operations. Inferred from the spec extensions; the SDK repositories were not opened. |
| Agent readiness | gap | medium | 4 yes, 9 no, 1 not checked of 14 (draft checklist, see below). |
| QUERY fit | gap | medium | Several POST-as-read routes take structured filter bodies (see Operations). QUERY is blocked at the front layer (probe 08 → 503). |

## Operations

The sample covers probed routes and the reads that take a body, chosen for QUERY fit. The full surface is 4,159 operations; see the spec.

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET | /ips | none | read | yes | probes 01, 03, 10, 12, 17, 22: 200 JSON with ETag | keep GET |
| HEAD | /ips | none | read | no (HEAD not in spec) | probe 02: 405, no Allow | keep GET |
| OPTIONS | /ips | none | read | no | probe 15: 405, no Allow | n/a |
| QUERY | /ips | none | read | no | probe 08: 503 "Service unavailable" | keep GET (input fits a GET URL) |
| GET | /versions/calendar | none | read | yes | probe 04: 200, `Cache-Control: public, max-age=300`; probe 25 with Origin: no ACAO | keep GET |
| HEAD | /versions/calendar | none | read | no | probe 16: 200, same headers, no body | keep GET |
| GET | / (root) | none | read | no | probe 05: 404 code 10404 | n/a |
| GET | /openapi.json, https://api.cloudflare.com/llms.txt | none | read | no | probes 19, 20: 404 | n/a |
| GET | /zones | token | read | yes | probe 06: 403 "Missing X-Auth-Email header"; probe 07 (`Bearer invalid`): 400 code 6003/6111; probe 13 (invalid key/email): 400 | keep GET |
| OPTIONS | /zones | none | read | no | probe 09 (preflight): 400 code 7001 | n/a |
| GET | /zones/{zone_id} | token | read | yes | probe 14 (`constructor`): 404 code 7003, before auth | keep GET |
| GET | /user/tokens/verify | token | read | yes | probe 24: 400 code 1001 "Missing Authorization header" | keep GET |
| GET | /radar/http/summary/device_type | token | read | yes | probe 23: 400 code 9106 | keep GET |
| GET | /accounts/{account_id}/access/bookmarks | token | read (deprecated) | yes, `deprecated: true` | probe 21: 400 code 9106, no Deprecation header (pre-auth) | keep GET |
| POST | /accounts/{account_id}/cloudforce-one/requests | token | read ("Lists Cloudforce One intelligence requests with filtering and pagination") | yes | probe 18: 400 code 9106 before body validation | QUERY blocked by front layer (503) |
| POST | /accounts/{account_id}/analytics/query/{dataset}/summary | token | read ("Returns aggregate summary stats") | yes | spec only; body has `filters`, `groupBy`, `stats` | QUERY blocked by front layer (503), inferred |
| POST | /accounts/{account_id}/cloudforce-one/events | token | read ("Lists events, with filters sent in a JSON request body … suits long or complex search filters") | yes | spec only; GET twin exists | QUERY + keep GET, blocked by front layer (503), inferred |
| POST | /accounts/{account_id}/analytics_engine/sql | token | read (SQL text body; "Prefer this method for longer queries") | yes | spec only; GET twin with `?query=` | QUERY + keep GET, blocked by front layer (503), inferred |
| POST | /accounts/{account_id}/browser-extension/config/logs/extension-events/search | token | read | yes | spec only; structured search body, documents 413 | QUERY blocked by front layer (503), inferred |
| POST | /accounts/{account_id}/browser-rendering/* | token | read, server fetches a caller URL | yes | spec only | keep POST (upload or transform), not probed (SSRF rule) |
| POST | /accounts/{account_id}/ai-gateway/billing/topup | dashboard session | write (charges) | yes | spec only; no Idempotency-Key | n/a (write) |
| POST | /pages/webhooks/deploy_hooks/{deploy_hook_id} | none (capability id) | write (starts deploy) | yes | spec only | n/a (write) |
| GET | /zones/{zone_id}/dns_records | token | read | yes | spec only; flat filters | keep GET |

## Findings

- **[standard, high] Creating and charging POSTs don't accept Idempotency-Key**
  - Area: Retries and idempotency
  - Rule: conventions.md, "Retries and idempotency": "Creating POSTs accept `Idempotency-Key`." SKILL.md §4: "Other writes where a retry could repeat an effect do too."
  - Evidence: an `Idempotency-Key` parameter is declared on 5 operations: 4 POSTs (`POST /accounts`, `POST …/media/live_inputs`, `POST …/stream/live_inputs`, `POST …/cloudforce-one/v2/…/messages/new`) and 1 PUT. That is 4 of 893 POSTs. `POST /accounts/{account_id}/ai-gateway/billing/topup`: "Create a credit top-up … charged to the account's default payment method", with no idempotency header, so a retried call after a timeout can charge twice. Its description says only a dashboard session may call it ("API token, OAuth, and service credentials receive 403"), which lowers exposure but not the money impact.
  - Inferred: yes (from the spec; not probed, since it's a write).

- **[standard, high] Several machine auth schemes, including an unscoped legacy key**
  - Area: Auth
  - Rule: conventions.md, "Auth": "One scheme for machines: bearer tokens." "Declare scopes per operation in the contract, and enforce them from the contract."
  - Evidence: `components.securitySchemes`: `api_email` + `api_key` (`X-Auth-Email`/`X-Auth-Key`), `api_token` (bearer), `user_service_key`. Global `security` accepts any of them. The legacy Global API Key carries the user's full rights with no scopes (security impact). Scopes live in vendor extensions (`x-api-token-group`, `x-forge-oauth-scopes`) while every `security` requirement lists `[]`. Live: probe 06's error asks for `X-Auth-Email`/`X-Auth-Key`, the legacy scheme, rather than a bearer token.
  - Inferred: partly. The schemes come from the spec. That the Global API Key is unscoped is from Cloudflare's public docs, not probed.

- **[standard, medium] Unsupported method returns 503 instead of 405**
  - Area: Errors / Production behaviour
  - Rule: conventions.md, "Errors": "405 with `Allow`." "429 and 503 with `Retry-After` where a wait helps." Resources and methods: "A dependency that is down returns a clear 503 problem."
  - Evidence: probe 08, `QUERY /client/v4/ips` → `HTTP/2 503`, body `{"errors":[{"code":7010,"message":"Service unavailable"}]}`, with no `Allow`, no `Retry-After` and no `api-version` header (so it was answered before the API layer). As a status-code choice this would be low. It moves up one level because 503 tells clients and proxies that a retry may succeed, which invites useless retries.
  - Inferred: no.

- **[standard, medium] ETag sent but If-None-Match ignored**
  - Area: Caching and concurrency
  - Rule: conventions.md, "Caching and concurrency": "Reads send an `ETag` and honour `If-None-Match` with 304."
  - Evidence: probe 01, `etag: "38f79d050aa027e3be3865e495dcc9bc"`. Probe 03 sent `If-None-Match` with that exact value and got `HTTP/2 200` with the full 505-byte body.
  - Inferred: no.

- **[standard, medium] Compressed response varies by Accept-Encoding without Vary**
  - Area: Caching and concurrency
  - Rule: conventions.md: "Send `Vary` for every request header that changes the response."
  - Evidence: probe 22, `GET /ips` with `Accept-Encoding: gzip` → `content-encoding: gzip`, `etag: W/"38f7…"`, no `Vary` header. Probe 01 without it got identity encoding.
  - Inferred: no.

- **[standard, medium] Rate-limit headers promised in docs, absent on responses, and misnamed in spec**
  - Area: Limits (and Contract and docs)
  - Rule: conventions.md, "Limits": "Send `RateLimit-*` headers."
  - Evidence: the docs ([limits](https://developers.cloudflare.com/fundamentals/api/reference/limits/)) say REST calls return `Ratelimit` and `Ratelimit-Policy`, and list a per-IP limit of 200/second. None of the 25 probe responses carried either header (`grep -il ratelimit probes/*` found nothing), including the 2xx responses on public routes (probes 01, 04). The spec documents `x-ratelimit-limit`/`x-ratelimit-remaining` on only 2 operations, which disagrees with the docs. The headers may only be sent on authenticated calls. I couldn't check that.
  - Inferred: partly (authenticated behaviour unknown).

- **[standard, medium] Errors use a provider envelope, not problem details (documented alternative)**
  - Area: Errors
  - Rule: conventions.md, "Errors": "Use RFC 9457 `application/problem+json` for every error" with `type`, `request_id`, field-level `errors`.
  - Evidence: every error probed is `content-type: application/json` with `{"success":false,"errors":[{"code":…,"message":…}],"messages":[],"result":null}` (probes 05, 06, 07, 11, 14, 18). The spec has 0 `problem+json` media types. The envelope is documented ([make API calls](https://developers.cloudflare.com/fundamentals/api/how-to/make-api-calls/)) and applied consistently, so it is scored `gap` at medium under the alternative-convention rule. Stable numeric codes and an `error_chain` (probe 07) are a plus.
  - Inferred: no.

- **[standard, medium] Offset paging as the main list convention (documented alternative)**
  - Area: Lists
  - Rule: conventions.md, "Lists": "Cursor pagination: a `data` array, a `page` object with `limit` and `next_cursor`, and a `Link` header with `rel="next"`."
  - Evidence: 269 GET operations take `page`/`per_page` and only 83 take `cursor`. `result_info` has `page`, `per_page`, `total_count` and `total_pages` (spec `zones_result_info`). `GET /zones/{zone_id}/dns_records` supports both. Documented, so medium.
  - Inferred: no (spec), live paging not checked.

- **[standard, medium] Money as binary numbers**
  - Area: Data types
  - Rule: conventions.md, "Data": "Money as integer minor units plus a currency code, or as decimal strings. Never binary floats."
  - Evidence: 27 money-named fields are `type: number`, for example `bill-subs_account_billing_history.amount` (example `20.99`, with `currency`), `aig-billing_GetInvoiceHistoryResult.amount_due`, and `aig-billing_SetTopupConfigResult.amount` ("in cents", but `number`, not `integer`). These are billing history and display values. The charging input (`POST …/billing/topup` `amount`) is an integer, so no wrong charge follows. That makes it medium, not high.
  - Inferred: no.

- **[standard, medium] No request id in the standard header or error body; client ids dropped**
  - Area: Observability
  - Rule: conventions.md, "Observability": "`X-Request-Id` on every response. Accept a client-supplied id only if it matches a strict pattern." Errors: problem includes `request_id`.
  - Evidence: probe 12 sent `X-Request-Id: audit-req-0001` and a W3C `traceparent`. Neither was echoed. Only `cf-ray` and `cf-auditlog-id` came back, and no error body has a request id (probes 06, 07). `cf-ray` is Cloudflare's own, consistent id, which softens this.
  - Inferred: no.

- **[standard, medium] Reads disguised as POST**
  - Area: QUERY fit
  - Rule: conventions.md, "Resources and methods": "GET reads. QUERY reads with a body. POST creates or triggers."
  - Evidence: `POST /accounts/{account_id}/cloudforce-one/requests`, summary "List Requests". `POST …/analytics/query/{dataset}/summary` "Returns aggregate summary stats". `POST …/cloudforce-one/events` "Lists events". `POST …/browser-extension/…/extension-events/search`. Probe 18 shows the POST read route is live (rejected only for auth).
  - Inferred: no (spec wording).

- **[standard, medium] No route index or served contract**
  - Area: Contract and docs
  - Rule: conventions.md, "Contract and docs": "One OpenAPI document, served at a stable path" and "Every group of routes has a root that lists its routes and doc links."
  - Evidence: probe 05, `GET /client/v4/` → 404 code 10404. Probe 19, `GET /client/v4/openapi.json` → 404. The contract is served from GitHub (`cloudflare/api-schemas`), which is stable, so this is medium.
  - Inferred: no.

- **[standard, medium] Spec examples and tags are thin**
  - Area: Contract and docs
  - Rule: conventions.md, "Contract and docs", plus the `openapi-docs` rules on examples and tags.
  - Evidence: spec stats show 207 of 4,188 success responses with an example (about 5%), 110 of 1,443 request bodies with an example, 621 tags used but 0 defined at the top level, 142 of 1,443 request bodies strict, and 27 request bodies on GET, HEAD or DELETE operations. `GET /ips` parameter `networks` has no enum, although its description allows only `jdcloud`. A full lint did not run, because no OpenAPI validator is installed. These come from a structural check with `spec_stats.py`.
  - Inferred: no.

- **[standard, low] Missing credentials don't return 401, and the status varies by route**
  - Area: Errors
  - Rule: conventions.md, "Errors": "401 not authenticated. 403 authenticated but not allowed."
  - Evidence: no credentials gets 403 on `GET /zones` (probe 06) but 400 on `GET /radar/...` (probe 23), `GET /user/tokens/verify` (probe 24), the deprecated bookmarks GET (probe 21) and the POST read (probe 18), all with error code 9106 or 1001. A malformed bearer gets 400 (probe 07). No `WWW-Authenticate` header was sent.
  - Inferred: no.

- **[standard, low] 405 without Allow**
  - Area: Errors
  - Rule: conventions.md, "Errors": "405 with `Allow`."
  - Evidence: probe 02 (`HEAD /ips`) and probe 15 (`OPTIONS /ips`) both return `HTTP/2 405` with no `Allow` header.
  - Inferred: no.

- **[standard, low] Mixed naming styles and `*_on` timestamps**
  - Area: Versioning and naming
  - Rule: conventions.md, "Data": "One field-naming style everywhere, including errors and query bodies." "Timestamps in ISO 8601 UTC, named `*_at`. Calendar dates as `YYYY-MM-DD`, named `*_on`." SKILL.md: "One naming style for all fields."
  - Evidence: 12,500 snake_case and 6,519 camelCase properties in the spec, for example `ipv4_cidrs` (probe 01) next to `groupBy` and `datasetId`/`pageSize` in analytics and cloudforce-one bodies. Path segments: 940 kebab, 856 snake, 17 camel (`browser-rendering/accessibilityTree`). 138 `date-time` fields end in `_on` (`zones_zone.created_on`, `activated_on`). Verb segment: `POST …/cloudforce-one/events/queries/create`.
  - Inferred: no.

## Opinions

- **[opinion, low] Unknown query values silently accepted**
  - Why: an agent or client that misspells a filter gets unfiltered data and no signal. The standard's strict-validation rule is written for QUERY bodies and list `sort`/`fields`, not every query parameter.
  - Evidence: probe 10, `GET /ips?networks=bogus` → 200 with the default list.

- **[opinion, low] Invalid `api-version` silently falls back**
  - Why: a client pinning a mistyped version silently gets the earliest release rather than an error.
  - Evidence: probe 17 sent `api-version: 1999-01-01.bogus` and got 200 with `api-version: 2026-10-01.epoch`. The spec says requests "that omit the `api-version` header fall back to the earliest release" but says nothing about invalid values.

- **[opinion, low] Path version and header version together**
  - Why: two version axes (`/client/v4` and the dated `api-version` trains) are harder to reason about than one. This could also be read under "One version scheme". I keep it as an opinion because the header versions releases within v4, which the provider documents (`GET /versions/calendar` description).
  - Evidence: probe 04, and the `api-version` response header on every API-layer response.

- **[opinion, medium] HEAD support is uneven**
  - Why: HTTP (RFC 9110 §9.1) expects general-purpose servers to support HEAD wherever GET works, but `api-design` doesn't state it.
  - Evidence: `HEAD /versions/calendar` → 200 (probe 16). `HEAD /ips` → 405 (probe 02).

## Ambiguous

- **[ambiguous] CORS for an API not meant for browsers**
  - Rules: the standard is silent on whether a server-to-server API must answer preflights. Its CORS rule covers only what to send when CORS is enabled.
  - Evidence: the preflight to `/zones` gets 400 "Method OPTIONS not available" (probe 09). A public GET with a foreign Origin gets no ACAO (probe 25). The Cloudflare docs pages I read don't mention CORS.

- **[ambiguous] Auth checked before route existence on some paths, after on others**
  - Rules: the standard is silent on ordering.
  - Evidence: an unknown top-level route gets 404 without auth (probes 05, 11). `GET /zones/constructor` gets 404 code 7003 before auth (probe 14), which passes the inherited-property rule ("Lookups by caller-supplied keys must not match inherited object properties … Those return 404"). Known protected routes get 400 or 403. Unknown versus forbidden is distinguishable, which leaks the route map, though the map is public anyway.

## Agent readiness

The checklist comes from an IETF individual draft (draft-gaikwad-agent-friendly-http-api-profile-01), so treat it as guidance. Result: 4 yes, 9 no, 1 not checked, which scores `gap`. Severity is medium: no item blocks a read or write.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | 4,159 of 4,159 have an `operationId`, 0 duplicates. Stability over time not verified. |
| 2 | Descriptions say when to use, when not to, and side effects | no | All operations have descriptions, but sampled ones rarely give "when not" or side effects (for example `GET /zones` "Lists, searches, sorts, and filters your zones"). Some do (`POST …/billing/topup` names the charge). |
| 3 | Strict inputs, enums, unknown fields rejected | no | Only 142 of 1,443 bodies are strict. `networks=bogus` was accepted (probe 10). Enums exist on some params (`/zones` `order`). |
| 4 | Small responses with field selection, list default and maximum | no | Defaults and maximums exist (`/zones` `per_page` 20/50), but there is no general field-selection parameter. Field selection is the missing half. |
| 5 | Cursor pagination returning the next step | no | Offset paging on 269 lists, cursor on 83. |
| 6 | Stable, documented order for every list | not checked | `order`/`direction` exist on some lists, but default order is undocumented on the sampled routes, and I couldn't verify it live without auth. |
| 7 | Conditional reads (ETag, If-None-Match) | no | ETag sent but ignored (probe 03). |
| 8 | Stable error codes plus a clear retry answer | no | Stable numeric codes yes (probes 06, 07). There is no retry-safety field, and probe 08's 503 implies retry wrongly. The retry half is missing. |
| 9 | Idempotency keys on every write with an effect | no | 5 of about 2,130 write operations declare one. |
| 10 | Risky writes previewable or confirmable, and marked risky | yes | `x-forge-require-confirmation` on 289 operations marks them machine-readably, and `dry_run` appears in some bodies. Inferred from the extensions. Confirmation is enforced by Cloudflare tooling, not verified at the server. |
| 11 | Machine-readable limits and wait advice | yes | The docs define `Ratelimit`, `Ratelimit-Policy` and `retry-after`, and `retry-after` is documented on 142 operations. Not observed live (see Limits). |
| 12 | Deprecations machine-readable and named | yes | `deprecated: true` on 388 operations, `x-sunset` on 35, `x-stainless-deprecation-message` on 206. The live Deprecation header was not checked. |
| 13 | Correlation id accepted, passed through, logged | no | The API sends its own `cf-ray` but ignored `X-Request-Id` and `traceparent` (probe 12). |
| 14 | Returned content marked as data, not control | no | No untrusted-field naming or statement in the spec. User-written fields such as names and descriptions are plain strings. |

## Not checked

- **Every authenticated behaviour:** happy paths, response conformance, paging, sort allowlist enforcement, body caps and 413, 415/422 splits, cross-account access, and the live Deprecation header on deprecated routes. No credential was given. Every protected route rejected the request at the auth layer (probes 06, 18, 21, 23, 24).
- **405 check through the API layer:** QUERY was rejected by a front layer with 503 (probe 08), so per the edge rule no further QUERY probes were sent, and the 405 behaviour of the origin for QUERY is unknown. QUERY on POST-as-read routes was not sent: the front layer blocks the method, and the routes need auth.
- **Oversized bodies:** I couldn't find the limit without auth.
- **Wrong scope and another caller's resource:** would need two test credentials.
- **URL-fetching routes** (`/accounts/{account_id}/browser-rendering/*`, `/browser-run/*`, `/ai/websearch`, crawl): the skill forbids probes that make the server fetch a caller-supplied URL.
- **Public write routes:** the deploy-hook POST (starts a deployment) and the alert e-mail unsubscribe POST were not sent. They are writes. The capability-id strength (at least 96 bits) of deploy hook ids was not checked.
- **Public read `GET …/alerting/v3/policies/{policy_id}/email/unsubscribe`** ("Shows details"): not probed, because it needs a real policy id.
- **Rate-limit quota:** no rate-limit headers were returned, so remaining quota could not be watched. No 429 was received across 25 requests.
- **Testing:** no access to Cloudflare's contract suites.
- **Production behaviour beyond the probes:** status page and changelog not reviewed.
- **Full OpenAPI lint:** no validator (Spectral, Redocly, openapi-spec-validator) is installed. Only the structural `spec_stats.py` check ran.

## Requests sent

- GET: 19
- HEAD: 2
- OPTIONS: 2
- QUERY: 1 (`/ips`, the single 405 check; the front layer answered 503, so no more were sent)
- POST: 1 (`/accounts/{account_id}/cloudforce-one/requests`, spec: "Lists Cloudforce One intelligence requests with filtering and pagination", which stores nothing. The body had one unknown field, and the request was rejected at auth.)
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 25 of 30

Raw requests and responses are in `scratch/probes/01.txt` to `25.txt`. In probes 02 and 16 (HEAD), curl wrote the headers into the body section; no body bytes were returned.

## Next steps

These are offered, not taken.

**Contract fixes, for `openapi-docs` to apply:**
- `POST /accounts/{account_id}/ai-gateway/billing/topup` and every other creating POST: add an `Idempotency-Key` request header parameter and document the replay window. A retry must not repeat a charge or a create.
- All operations: document `Ratelimit` and `Ratelimit-Policy` response headers (as a shared component), and replace the 2 `x-ratelimit-*` entries, so the spec matches the limits docs.
- `GET /ips`: add `enum: [jdcloud]` to `networks`. It is the only documented value, and unknown values are currently ignored.
- All operations with per-op permissions: express scopes in `security` requirements, or document why they live in `x-api-token-group`/`x-forge-oauth-scopes`. Machine clients can then read them from standard fields.
- Add top-level `tags` with descriptions for the 621 tags used, and add response examples. About 95% of success responses lack one.
- Move request bodies off the 27 GET, HEAD or DELETE operations, or document them as QUERY candidates.

**Server fixes:**
- Answer unsupported methods with 405 and `Allow`, at the front layer too. QUERY now gets 503.
- Honour `If-None-Match` with 304 where an ETag is sent.
- Add `Vary: Accept-Encoding` to compressed responses.
- Return 401 with `WWW-Authenticate` for missing or invalid credentials, the same on every route.
- Send rate-limit headers on every response.
- Accept a strictly validated client `X-Request-Id` or `traceparent` and echo it. Add the request id to error bodies.

**Re-audit:**
- Re-run with a read-only test API token to check happy paths, paging, body caps and Deprecation headers.
