# API audit report

## Summary

- **API:** Stripe API, base URL `https://api.stripe.com`, contract `https://raw.githubusercontent.com/stripe/openapi/master/openapi/spec3.json` (OpenAPI `3.0.0`, `info.version: 2026-09-30.endive`).
- **Scope:** 612 operations on 431 paths (spec stats: 273 GET, 307 POST, 32 DELETE). No API key was given, so every probe was unauthenticated or used the obviously fake key `invalid`. All authenticated `/v1` routes answer the same 401 before route-specific logic (probes 02, 11, 17, 23, 26), so I sampled one probe per distinct behaviour, not one per group: `GET /v1/customers` (core resource) for auth, HEAD, CORS, headers and versioning; `GET /v1/customers/{customer}`; `GET /v1/invoices/create_preview` (a POST-only route, used for the 405 fallback); `OPTIONS /v1/customers/search`; unknown, trailing-slash and wrong-case paths; root, `/v1` and `/healthcheck`; plain HTTP; and the `/v2` namespace, which is live but missing from this spec. Depth areas: (1) money and data types, (2) errors and retry semantics across v1 and v2, (3) lists and search paging, (4) CORS and the edge layer, (5) reads that take structured input (QUERY fit). Sibling specs in the same repo (`spec3.sdk.json`, `spec3.beta.sdk.json`, `spec3.private_preview.sdk.json`, plus `fixtures3*.json`) are listed but not audited. `spec3.sdk.json` has 413 paths and none under `/v2`. 26 of the 30-request budget used. No 429 was received.
- **Graded against:** the `api-design` standard (plus `openapi-docs` for Contract and docs, and `agent-api` for Agent readiness), not Stripe's own guidelines. Several rules are written for a smaller, greenfield system, and Stripe deliberately keeps long-standing conventions (unix timestamps, its own error envelope, `starting_after` cursors). Those rules are applied as written.
- **Overall:** At the protocol level Stripe is a mature, very consistent API. Money is always integer minor units plus a currency, or a decimal string. Idempotency keys are a model others copy (the standard cites them). Errors are precise and link to docs. TLS is enforced and HSTS is preloaded. Most gaps are Stripe conventions that predate the standard: unix-second timestamps, a custom error envelope instead of RFC 9457, `has_more` paging with no next cursor, and no ETags or `RateLimit-*` headers. The published contract is much thinner than the behaviour. It documents no error statuses except `default`, no headers at all (not even `Idempotency-Key` or `Stripe-Version`), no examples, and no numeric limits. It also leaves out the live `/v2` namespace. **Fix first:** the CORS layer reflects any `Origin` while also sending `Access-Control-Allow-Credentials: true` (probes 06, 07).
- **Top three findings:**
  1. medium (high if `api.stripe.com` honours any cookie or ambient credential): arbitrary `Origin` reflected with `Access-Control-Allow-Credentials: true` (probes 06, 07).
  2. medium: the contract documents only `default` error responses for all 612 operations, no 401 or 403 on any secured operation, and zero request or response headers (spec stats).
  3. medium: no request id on any of the 26 responses, against Stripe's docs promise that every request has one. A client-sent `X-Request-Id` and `traceparent` are not echoed (probe 07).

## Scorecard

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | spec stats: `error_responses_default_only: 612`, `secured_ops_without_401_or_403: 612`, `request_bodies_with_example: 0`, `success_responses_with_example: 0`, `watched_headers_documented: {}`, 133 `limit` params with no `maximum`/`default`, `tags_defined: 0`, 5 missing descriptions, 16 missing summaries; `/v2/*` and `/healthcheck` live but not in spec (probes 14, 19, 22, 24). Full lint not run (no Redocly or Spectral); structural check: 0 unresolved refs, 0 duplicate operationIds. |
| Versioning and naming | ambiguous | - | `/v1` path prefix plus dated `Stripe-Version` header (docs). Deprecation headers on retired routes not checked (needs key). Plural collections and action sub-resources (`/cancel`, `/refund`) follow the standard. |
| Data types (dates, money) | gap | medium | Money pass: integer minor units plus `currency`; 116 `format: decimal` fields are all `type: string`. Dates fail: 528 `format: unix-time` integers (spec stats); only 171 of 478 timestamp properties are named `*_at` (`created`, `date`, `period_end`, …). |
| Errors | gap | medium | Body `{"error":{"message","type"}}` as `application/json`, not `application/problem+json` (probes 01–04, 08); no `type` URI, no `request_id`; v2 uses two more shapes (probes 14, 19, 24). Unknown routes give a precise 404 with remediation text (probes 01, 12). |
| Lists | gap | medium | `has_more` + `starting_after=<last id>`, no `next_cursor` or `Link` (spec `CustomerResourceCustomerList`; docs pagination page). Search uses a second style, `page`/`next_page`. Max 100 documented in prose only; live enforcement not checked (needs key). |
| Caching and concurrency | gap | medium | `Cache-Control: no-cache, no-store` on every API response (probes 01–21, 23–26), but not on `/healthcheck` (probe 22) or bare preflights. No `ETag`/`If-None-Match` in spec or docs (inferred). `Vary: Origin` only, no `Authorization` or `Stripe-Version` (probes 02, 07). |
| Retries and idempotency | not checked | - | Live replay needs a POST and a key. Docs: every v1 POST accepts `Idempotency-Key`, 24 h retention, mismatched params error, `Idempotent-Replayed: true`, `Stripe-Should-Retry`. The contract documents none of it (filed under Contract). |
| Limits | gap | medium | Docs: 429 carries only `Stripe-Rate-Limited-Reason`, no `RateLimit-*` and no `Retry-After`; no headers seen on any probe. No documented request-body cap. |
| Auth | gap | medium | Spec declares two schemes, `basicAuth` and `bearerAuth` (both answer, probes 03/04, `WWW-Authenticate` differs); no per-operation security or scopes (`operation_level_security: 0`). Missing and fake keys both give 401 (probes 02, 03, 10). Cross-caller and wrong-scope checks not run (no key). |
| Security risks | gap | medium | Origin reflection with credentials (probes 06, 07). Strengths: plain HTTP refused with 403 (probe 16), HSTS 2 years with preload, CSP `default-src 'none'`, `frame-ancestors 'none'`. |
| Production behaviour | gap | low | `QUERY` stopped at the nginx edge with an HTML 403 and none of the API's headers (probe 09). Public `/healthcheck` liveness route (probe 22); no readiness route found (inferred). Public status page and changelog exist (docs). |
| Observability | gap | medium | 0 of 26 responses carry `Request-Id` (grep of probes 01–26), though it is listed in `Access-Control-Expose-Headers`; client `X-Request-Id`/`traceparent` not echoed (probe 07). |
| Testing | not checked | - | No access. Public evidence: `fixtures3.json` in the spec repo, `stripe-mock`, and sandboxes (docs). No contract-suite results are public. |
| Clients | pass | - | Official SDKs are generated from `spec3.sdk.json` in the same repo, plus the Stripe CLI. Client code holds the URLs, as the standard asks. |
| Agent readiness | gap | medium | 3 yes, 10 no, 1 not checked (see table). |
| QUERY fit | gap | medium | `POST /v1/invoices/create_preview` is POST-as-read; nested-object GETs (`/v1/credit_notes/preview`, `/v1/credit_notes/preview/lines`, `/v1/billing/credit_balance_summary`). QUERY blocked by the nginx edge (probe 09) and the CORS preflight (probe 25). |

## Operations

Sample of 612. Counts: 273 GET (all secured; 126 cursor-paged lists, 7 search lists), 307 POST (writes, except the preview below), 32 DELETE.

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET | /v1/customers | key (basic or bearer) | read (list) | yes | probes 02–04, 07, 10, 15, 23, 26: 401 | keep GET |
| HEAD | /v1/customers | key | read | no (HEAD not in spec) | probe 05: 401, same headers as GET, no body | keep GET |
| OPTIONS | /v1/customers | none | preflight | no | probes 06 (204, origin reflected), 18 (204, no `Allow`) | - |
| QUERY | /v1/customers | - | - | no | probe 09: 403 HTML from nginx edge | keep GET |
| GET | /v1/customers/{customer} | key | read | yes | probe 17 (`constructor` id): 401 | keep GET |
| GET | /v1/customers/search | key | read | yes | probe 25 (preflight for QUERY: 204, no CORS headers) | keep GET (query string is short) |
| POST | /v1/invoices/create_preview | key | read (preview; description: "preview the upcoming invoice") | yes | spec `/paths/~1v1~1invoices~1create_preview/post`; probe 11 (GET → 401, auth before method) | QUERY blocked by nginx edge and CORS |
| GET | /v1/credit_notes/preview | key | read ("Get a preview of a credit note without creating it") | yes | spec param `lines`: deepObject array of objects | QUERY blocked by nginx edge (QUERY + keep GET once unblocked) |
| GET | /v1/credit_notes/preview/lines | key | read | yes | spec param `lines`: deepObject array of objects | QUERY blocked by nginx edge (QUERY + keep GET once unblocked) |
| GET | /v1/billing/credit_balance_summary | key | read | yes | spec param `filter`: deepObject with nested array of objects | QUERY blocked by nginx edge (QUERY + keep GET once unblocked) |
| POST | /v1/tax/calculations | key | write (creates a stored Calculation object) | yes | spec description | n/a (write) |
| POST | other 305 POSTs | key | write | yes | spec | n/a (write) |
| DELETE | 32 routes | key | write | yes | spec | n/a (write) |
| GET | / | none | - | no | probe 01: 404 JSON | - |
| GET | /v1 | none | - | no | probe 20: 404 JSON, no index | - |
| GET | /healthcheck | none | read | no | probe 22: 200 text/plain | keep GET |
| GET | /v2/core/events | key | read | no (not in any spec in the repo) | probes 14, 24: 401 with v2 error shape; `/v2/no_such_resource` → 404 (probe 19), so the route exists | keep GET |
| GET/HEAD | /v1/no_such_resource, /v1/customers/, /V1/customers | none | - | no | probes 08, 12, 13, 21: 404 | - |
| GET | http://api.stripe.com/v1/customers | none | - | - | probe 16: 403 "only accessible over HTTPS" | - |

## Findings

Standard violations only, most severe first.

- **[standard, medium] Any Origin is reflected while `Access-Control-Allow-Credentials: true` is sent**
  - Area: Security risks
  - Rule: conventions.md › Auth: "CORS: `Access-Control-Allow-Origin: *` only for public APIs without credentials. Never reflect arbitrary origins together with credentials."
  - Evidence: probe 06, preflight from `Origin: https://audit-probe.example` → `204`, `access-control-allow-origin: https://audit-probe.example`, `access-control-allow-credentials: true`, `access-control-allow-headers: authorization,stripe-version,idempotency-key` (request headers echoed back). Probe 07, actual GET from the same origin → `access-control-allow-origin: https://audit-probe.example`, `access-control-allow-credentials: true`.
  - Severity: "never" with security impact would be high. Stripe's documented auth is a secret key in `Authorization`, which a hostile page doesn't have, so the impact depends on whether `api.stripe.com` honours any cookie or other ambient credential. That can't be tested here. Scored medium; high if any cookie-authenticated route exists on this host.
  - Inferred: no (behaviour); impact inferred.

- **[standard, medium] Errors are not problem details; three error shapes on one host**
  - Area: Errors
  - Rule: conventions.md › Errors: "Use RFC 9457 `application/problem+json` for every error", with a stable `type` URI and a `request_id`.
  - Evidence: v1 → `content-type: application/json`, `{"error":{"message":"…","type":"invalid_request_error"}}` with no `code` on 401 (probes 02, 03) or 404 (probes 01, 08). v2 401 → `{"error":{"code":"api_keys_missing","message":…,"type":…,"user_message":"An error has occurred."}}` (probe 14). v2 404 → `{"error":{"code":"not_found","message":…}}` with no `type` (probe 19). Spec: all 612 operations use `default` → `#/components/schemas/error` as `application/json`. The v1 envelope is Stripe's documented convention, applied consistently within v1 (gap at medium per rules.md). v2's two shapes differ from each other and don't qualify as one convention.
  - Inferred: no

- **[standard, medium] No request id on any response; client correlation ids ignored**
  - Area: Observability
  - Rule: conventions.md › Observability: "`X-Request-Id` on every response. Accept a client-supplied id only if it matches a strict pattern. Otherwise generate one."
  - Evidence: no `Request-Id` header in any of probes 01–26 (grep), although `Access-Control-Expose-Headers` lists `Request-Id`. Probe 07 sent `X-Request-Id: audit-probe-0001` and a `traceparent`; neither came back. Stripe docs (docs.stripe.com/api/request_ids): "Each API request has an associated request identifier. You can find this value in the response headers, under `Request-Id`." The docs promise more than the API delivers on unauthenticated errors. Authenticated responses not checked.
  - Inferred: no

- **[standard, medium] Contract documents no error statuses, no 401/403, and no headers**
  - Area: Contract and docs
  - Rule: openapi-docs › Every operation: "`responses`: Every success, and every documented failure: 401, 403, 404, 409, 422, 429 where they apply." › Headers that matter: "Document these wherever they apply: … `Idempotency-Key` … `Retry-After` and `RateLimit-*` … `Deprecation`".
  - Evidence: spec stats `error_responses_specific: 0`, `error_responses_default_only: 612`, `secured_ops_without_401_or_403: 612`; response codes across the spec are only `200` and `default` (612 each). `watched_headers_documented: {}`, `all_headers_documented: {}`, and no `in: header` parameters anywhere. Yet the docs define `Idempotency-Key`, `Stripe-Version`, `Stripe-Account`, `Request-Id`, `Idempotent-Replayed`, `Stripe-Should-Retry` and `Stripe-Rate-Limited-Reason`, and Stripe's status table lists 400, 401, 402, 403, 409, 424 and 429 (docs.stripe.com/error-low-level).
  - Inferred: no

- **[standard, medium] Numeric limits in prose but not in the schema**
  - Area: Contract and docs
  - Rule: openapi-docs › Parameters and schemas: "The description and the schema must agree … If it says up to 100, set `maximum: 100`."
  - Evidence: all 133 `limit` parameters say "Limit can range between 1 and 100, and the default is 10" with schema `{"type":"integer"}`: 0 have `maximum`, 0 have `default` (script over spec, e.g. `/paths/~1v1~1customers/get/parameters[limit]`).
  - Inferred: no

- **[standard, medium] Live routes missing from the contract (`/v2/*`, `/healthcheck`)**
  - Area: Contract and docs
  - Rule: api-audit / discovery: "Routes missing from the contract … are findings"; conventions.md › Contract and docs: "One OpenAPI document, served at a stable path."
  - Evidence: `GET /v2/core/events` → 401 with a v2-specific error (probes 14, 24), while `GET /v2/no_such_resource` → 404 (probe 19), so the route exists. No spec in `stripe/openapi/openapi/` has `/v2` paths (spec3.json: 0; spec3.sdk.json: 0 of 413). `GET /healthcheck` → 200 (probe 22), not in the spec. No index at `/` or `/v1` (probes 01, 20).
  - Inferred: partly (v2 may be published elsewhere; not found in the repo the user named).

- **[standard, medium] No examples anywhere in the contract**
  - Area: Contract and docs
  - Rule: openapi-docs › Examples: "One realistic example for each request body and success response … A failure example for each operation's main error."
  - Evidence: spec stats `request_bodies_with_example: 0` of 314, `success_responses_with_example: 0` of 612. The repo ships examples separately as `fixtures3.json`, which the spec doesn't reference.
  - Inferred: no

- **[standard, medium] Descriptions miss use, non-use, effects and retry safety; some missing; no tags**
  - Area: Contract and docs
  - Rule: openapi-docs › Every operation: "`description`: In this order: when to use it, when not to …, what it changes, and whether a retry is safe." "`tags`: One per resource."
  - Evidence: spec stats `missing_description: 5` (`POST /v1/application_fees/{id}/refund`, `POST /v1/charges/{charge}/dispute`, `POST /v1/charges/{charge}/dispute/close`, `GET /v1/customers/{customer}/discount`, `GET /v1/customers/{customer}/subscriptions/{subscription_exposed_id}/discount`), `missing_summary: 16`, `tags_defined: 0`. No operation description mentions idempotency (0 of 612 contain "idempoten"). Descriptions are HTML fragments.
  - Inferred: no

- **[standard, medium] Deprecated operations name no removal date, and most name no replacement**
  - Area: Contract and docs
  - Rule: openapi-docs › Deprecation: "Its first sentence names the replacement and the removal date."
  - Evidence: 6 operations have `deprecated: true`. The four card and bank-account sub-resource GETs (e.g. `GET /v1/customers/{customer}/cards`: "You can see a list of the cards belonging to a customer…") name no replacement. The two Issuing `approve`/`decline` operations name a replacement in a later sentence ("respond directly to the webhook request"). None gives a removal date.
  - Inferred: no

- **[standard, medium] Timestamps are unix-second integers, with mixed names**
  - Area: Data types
  - Rule: conventions.md › Data: "Timestamps in ISO 8601 UTC, named `*_at`. Calendar dates as `YYYY-MM-DD`, named `*_on`."
  - Evidence: spec stats `schema_formats: {'unix-time': 528}`; e.g. `customer.created`: `{"type":"integer","format":"unix-time"}`. Of 478 timestamp properties, 171 end in `_at`; the rest use `created`, `date`, `available_on` (a timestamp named like a date), `period_end`, `expires` and others (103 distinct names). No data or money impact, so medium.
  - Inferred: no

- **[standard, medium] Lists return `has_more` with no next cursor or link; search pages differently**
  - Area: Lists
  - Rule: conventions.md › Lists: "Cursor pagination: a `data` array, a `page` object with `limit` and `next_cursor`, and a `Link` header with `rel="next"`."
  - Evidence: spec list schema (e.g. `CustomerResourceCustomerList`) has `data`, `has_more`, `object`, `url` and no next cursor; the client must build `starting_after` from the last item's id (docs pagination page). Seven `/search` routes use `page` with a `next_page` token instead. That is a second paging style. Spec stats counted it as `paging_offset: 7`, but the description says `page` is an opaque cursor from `next_page`, so it is not offset paging. Documented alternative convention, so gap at medium. Live max-size enforcement not checked (needs key), which would be high if 100 isn't enforced.
  - Inferred: no

- **[standard, medium] No ETag or conditional reads (inferred)**
  - Area: Caching and concurrency
  - Rule: conventions.md › Caching and concurrency: "Reads send an `ETag` and honour `If-None-Match` with 304."
  - Evidence: no `ETag` in the spec (no headers documented at all), none in the reference docs read, and none on any API response (probes 01–26; the only `ETag` seen came from the plain-HTTP 403 page, probe 16). 200 responses not observable without a key.
  - Inferred: yes

- **[standard, medium] `Vary` omits `Authorization` and `Stripe-Version`**
  - Area: Caching and concurrency
  - Rule: conventions.md › Caching and concurrency: "Send `Vary` for every request header that changes the response."
  - Evidence: `vary: Origin` only (probes 02, 03, 07). `Authorization` changes the response (probe 02 vs 03 message) and `Stripe-Version` changes response shape (docs). `Cache-Control: no-store` keeps the real impact low, so medium, not high.
  - Inferred: no

- **[standard, medium] No `Cache-Control` on `/healthcheck`**
  - Area: Caching and concurrency
  - Rule: conventions.md › Caching and concurrency: "Set `Cache-Control` explicitly on every response."
  - Evidence: probe 22 headers: `server`, `date`, `content-type`, `content-length`, `strict-transport-security` only. Every `/v1` and `/v2` GET/HEAD response has it (probes 01–05, 07, 08, 10–17, 19–21, 23, 24, 26).
  - Inferred: no

- **[standard, medium] No `RateLimit-*` or `Retry-After` on 429**
  - Area: Limits
  - Rule: conventions.md › Limits: "Send `RateLimit-*` headers."; › Errors: "429 and 503 with `Retry-After` where a wait helps."
  - Evidence: Stripe docs (docs.stripe.com/rate-limits): 429 responses "include a `Stripe-Rate-Limited-Reason` header". No quota or reset header is described, and clients are told to use exponential backoff. No rate-limit headers on any probe. Documented alternative convention. It tells you why, not when, so availability impact is limited: medium.
  - Inferred: docs only (no 429 was triggered)

- **[standard, medium] No documented request-body cap**
  - Area: Limits
  - Rule: conventions.md › Limits: "Set a default body cap and document it."
  - Evidence: no body-size limit in the spec or the docs pages read (rate limits, idempotency, errors, pagination). Not probed, per rules.md (oversized bodies only when the limit is documented). High if the server has no cap; that can't be tested.
  - Inferred: yes

- **[standard, medium] Two machine auth schemes, no per-operation scopes in the contract**
  - Area: Auth
  - Rule: conventions.md › Auth: "One scheme for machines: bearer tokens." "Declare scopes per operation in the contract, and enforce them from the contract."
  - Evidence: `components.securitySchemes` has `basicAuth` (key as username) and `bearerAuth`; global `security: [{basicAuth: []}, {bearerAuth: []}]`; `operation_level_security: 0`. Both work live (probe 03 → `WWW-Authenticate: Bearer`, probe 04 → `Basic`). Restricted keys with per-resource permissions exist in Stripe's docs but aren't in the contract. Medium; high if restricted-key permissions aren't enforced (needs keys to test).
  - Inferred: no

- **[standard, medium] POST used as a read: `POST /v1/invoices/create_preview`**
  - Area: QUERY fit
  - Rule: conventions.md › Resources and methods: "GET reads. QUERY reads with a body. POST creates or triggers."
  - Evidence: spec `/paths/~1v1~1invoices~1create_preview/post`: "preview the upcoming invoice … preview the effects of creating or updating a subscription". Its input is deeply nested (`subscription_details`, `schedule_details`, `invoice_items`). QUERY is blocked at the edge (probe 09) and by CORS (probe 25), so the verdict is `QUERY blocked by nginx edge`.
  - Inferred: no

- **[standard, low] operationIds encode method and path, not verb and noun**
  - Area: Contract and docs
  - Rule: openapi-docs › Every operation: "`operationId`: Verb and noun, camelCase, unique, never renamed after release."
  - Evidence: `PostCustomersCustomer` (update a customer), `GetCustomersCustomer`, `PostInvoicesCreatePreview`: PascalCase built from method and path. Unique (0 duplicates). Naming only.
  - Inferred: no

## Opinions

- **[opinion, low] Unknown routes answer 404 before auth, while known routes answer 401 before method checks**
  - Why: anyone can confirm which routes exist without a key. The route list is public, so the impact is small, but it also hides the 405 path (GET to a POST-only route gives 401, probe 11).
  - Evidence: probes 08, 19 (404) vs 11, 14 (401).
- **[opinion, low] The rejected key is echoed in the error message**
  - Why: "Invalid API Key provided: invalid" puts caller-supplied secret material in the body. Stripe is believed to mask real keys; not tested, because token-shaped values were not sent.
  - Evidence: probes 03, 04.
- **[opinion, low] `Access-Control-Allow-Origin: *` together with `Access-Control-Allow-Credentials: true`**
  - Why: browsers reject this pair, so the header has no effect and confuses readers. It sits next to the reflection finding.
  - Evidence: probes 01, 02, 08.
- **[opinion, medium] v1 idempotency replays 500s as final**
  - Why: `agent-api` says "Never replay a temporary 500 as final". Stripe v1 docs: "Retries with the same key return the saved response, including `500` errors". v2 changed this. Not an `api-design` rule (conventions say only "replay it").
  - Evidence: docs.stripe.com/api/idempotent_requests, docs.stripe.com/error-low-level.
- **[opinion, low] A non-API edge layer answers some requests**
  - Why: an unknown method gets an nginx HTML 403 without the API's headers, and `/healthcheck` uses a different HSTS max-age (31556926 vs 63072000). Two layers set security headers separately.
  - Evidence: probes 09, 22 vs 02.

## Ambiguous

- **[ambiguous] Path version plus dated header version**
  - Rules: conventions.md "One version scheme" vs "Breaking changes need a new version". Stripe uses `/v1`/`/v2` for major namespaces and a dated `Stripe-Version` header (pinned per account) for breaking changes within v1, and documents why. It can be read as one layered scheme or as two.
  - Evidence: spec paths `/v1/*`; `info.version: 2026-09-30.endive`; live `/v2` (probe 14); probe 23 (`Stripe-Version: 1999-01-01` without a key → plain 401, so version validation happens after auth).
- **[ambiguous] `If-Match` on updates**
  - Rules: "Updates to versioned resources take `If-Match`". Stripe objects expose no version, so it's unclear whether the rule applies. Concurrency is handled by object locks with `lock_timeout` 429s (docs).
  - Evidence: no `If-Match` or version field in the spec; docs.stripe.com/rate-limits "Object lock timeouts".

## Agent readiness

The checklist is from an IETF individual draft (-01), not a standard.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | no | Stable, but generated from method and path (`PostCustomersCustomer` = update). |
| 2 | Descriptions say when, when not, side effects | no | No when-not, effects or retry text; 5 missing (spec stats). |
| 3 | Strict inputs, enums, unknown fields rejected | yes | Docs and spec only: `request_bodies_strict: 314/314`, enums used; live rejection not checked (needs key). |
| 4 | Small responses, field selection, list default and max | no | Default 10 and max 100 (docs), but no field selection; `expand` only adds data. |
| 5 | Cursor pagination returning the next step | no | `has_more` only; the client derives `starting_after` (search does return `next_page`). |
| 6 | Stable, documented order for lists | yes | Docs only: "return objects in reverse chronological order". |
| 7 | Conditional reads | not checked | Needs a 200; spec and docs document no `ETag`. |
| 8 | Errors with stable codes and retry answer | no | `code` exists "for some errors" and `Stripe-Should-Retry` is documented, but live v1 401s carry no `code` and no retry header (probes 02, 03). |
| 9 | Idempotency keys on every write with an effect | yes | Docs only: every v1 POST accepts `Idempotency-Key`; GET/DELETE are idempotent by definition. Not in the contract. |
| 10 | Risky writes previewable and marked | no | Some previews (`create_preview`, `credit_notes/preview`), but no risk metadata in the spec and no general dry-run. |
| 11 | Machine-readable limits, `RateLimit-*`, `Retry-After` | no | Only `Stripe-Rate-Limited-Reason` (docs). |
| 12 | Machine-readable deprecations named in description | no | `deprecated: true` on 6 ops, but no removal dates and mostly no replacement; Deprecation header not observed. |
| 13 | Correlation id accepted, passed through, logged | no | Client `X-Request-Id`/`traceparent` not echoed, and no own id sent on these responses (probe 07). |
| 14 | Returned content marked as data | no | User text (`description`, `metadata`, `name`) sits next to control fields, unmarked. |

Totals: yes 3, no 10, n/a 0, not checked 1. Result: gap, medium. None of the "no" items blocks a task outright: an agent can still recover through the HTTP status and the error `type`.

## Insights

- **Strengths:**
  - Money is exemplary: amounts are integer minor units with `currency`, and every one of the 116 `format: decimal` fields is a string (script over spec). The only float near money is `exchange_rate.rates`, a computed display rate, so not a finding.
  - Idempotency is the model the standard itself cites: every v1 POST, 24 h retention, parameter mismatch rejected, `Idempotent-Replayed: true` on replays, and retry guidance in `Stripe-Should-Retry` (docs).
  - Error messages that teach: the trailing-slash 404 says "If you are trying to list objects, remove the trailing slash" (probes 01, 12), and the missing-key 401 shows the exact header format (probe 02).
  - Transport hardening: plain HTTP refused with a JSON 403 instead of redirected, so a key sent in clear once isn't silently accepted (probe 16); HSTS preload; CSP `default-src 'none'`; `no-store` on every API response.
  - One list envelope (`object: list`, `data`, `has_more`, `url`) across 126 list operations, and request bodies are strict (`additionalProperties: false` on all 314).
- **Patterns:**
  - **The contract is generated for SDKs, not as the behavioural contract.** That one root cause explains several findings: only `default` errors, no headers, no examples (shipped separately as `fixtures3.json`), limits in prose, no tags, no scopes, and operationIds made from paths. The real contract lives in docs.stripe.com. An agent or linter reading the spec alone misses idempotency, versioning, rate-limit and retry semantics, which are the parts that matter most for money.
  - **Conventions that predate the standard** explain the data, errors and lists findings (unix seconds, `{error:{…}}`, `starting_after`). They are applied consistently within v1, which is why they score gap at medium rather than high.
  - **v2 is a second API on the same host** with its own error shape (and two shapes within it, probes 14 vs 19), its own pagination (docs) and its own idempotency semantics, but no published spec in this repo.
  - **The edge layer has its own behaviour**: method filtering (HTML 403 for QUERY), CORS that reflects origins, and a different HSTS value on `/healthcheck`.
- **Surprises:**
  - The CORS layer reflects any origin and allows any request header the browser asks for, with credentials on (probe 06), while the same layer refuses a CORS preflight for `QUERY` with no headers at all (probe 25).
  - `Request-Id` is in `Access-Control-Expose-Headers` on every response but sent on none of these 26.
  - `GET` on a POST-only route returns 401, not 405, so a client can't learn the right method without a key (probe 11).
  - `available_on` is a unix timestamp, though the `_on` suffix suggests a calendar date.
  - Spec-stats heuristics misread Stripe: `page` on search is an opaque cursor, not offset paging, and `request_bodies_on_get_head_delete: 7` are all DELETEs with form bodies (`invoice_now`, `prorate` on subscription cancel), a deliberate Stripe pattern rather than GET bodies.

## Not checked

- Happy paths, response schemas, list max-size enforcement, unknown-parameter rejection, enum enforcement, ETag/304, `Deprecation` headers, `Stripe-Version` validation, and 200-response headers (`Request-Id`, `Vary`): every `/v1` and `/v2` route needs an API key and none was given.
- Wrong-scope (restricted key) and cross-account access (`Stripe-Account`): need test credentials.
- The 405 check: QUERY is blocked at the edge (probe 09), and the fallback GET on the POST-only `create_preview` returned 401 because auth runs first (probe 11). `Allow` therefore not checked; a plain OPTIONS returns 204 with no `Allow` (probe 18).
- Idempotency replay, writes and preview POSTs: need a key, and writes are out of scope.
- Oversized body (413): no documented limit.
- Rate-limit headers live: no 429 reached, and the budget forbids forcing one.
- Whether the rejected-key echo masks real keys: token-shaped values are never sent.
- Whether any cookie is accepted on `api.stripe.com` (decides the CORS finding's severity).
- Full OpenAPI lint: no Redocly or Spectral available; a structural check ran instead (0 broken refs, 0 duplicate operationIds).
- Sibling specs (`spec3.sdk.json`, beta, private preview) and the v2 contract (not in the repo).
- Testing row: no access to Stripe's test suites.

## Requests sent

- GET: 20
- HEAD: 2
- OPTIONS: 3
- QUERY: 1 (`/v1/customers`, the 405 check; the edge blocked it with an HTML 403, so per rules.md no further QUERY probes were sent to `create_preview` or `credit_notes/preview`)
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 26 of 30

## Next steps

Offered, not taken.

- **CORS:** stop reflecting arbitrary origins with `Access-Control-Allow-Credentials: true` on `api.stripe.com`. Send `*` without credentials, or keep an allowlist.
- **Contract, all operations:** add `400`, `401`, `402`, `403`, `404`, `409`, `429` responses referencing `#/components/schemas/error` alongside `default`. Reason: 612 secured operations document no auth failures.
- **Contract, headers:** add `Idempotency-Key` (request, all POSTs), `Stripe-Version` and `Stripe-Account` (request, all operations), and `Request-Id`, `Idempotent-Replayed`, `Stripe-Should-Retry`, `Stripe-Rate-Limited-Reason` (responses) as reusable `components.parameters`/`components.headers`. Reason: these carry retry and money-safety semantics.
- **Contract, `limit` (133 parameters):** add `minimum: 1`, `maximum: 100`, `default: 10`. Reason: the prose and the schema disagree.
- **Contract, examples:** reference `fixtures3.json` objects as `examples` on success responses and request bodies.
- **Contract, coverage:** publish the `/v2` spec next to `spec3.json`, and document `/healthcheck` or move it off the API host.
- **Contract, deprecations:** put the replacement and removal date in the first sentence of the six deprecated operations.
- **Observability:** send `Request-Id` on every response, including auth and routing errors, and accept a validated client id or `traceparent`.
- **Limits:** add `Retry-After` to rate-limited 429s, and consider `RateLimit-*` alongside `Stripe-Rate-Limited-Reason`. Document the request-body cap.
- **QUERY:** if the edge allowed it, `POST /v1/invoices/create_preview` and the nested-input GETs (`/v1/credit_notes/preview`, `/v1/credit_notes/preview/lines`, `/v1/billing/credit_balance_summary`) are candidates for QUERY, keeping GET for the simple case.
- Re-run with a sandbox (test-mode) restricted key to check happy paths, list limits, unknown-parameter rejection, ETag, `Vary` and cross-account behaviour.
