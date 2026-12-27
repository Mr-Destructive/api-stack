# API audit report

## Summary

- **API:** Cloudflare API, base URL `https://api.cloudflare.com/client/v4`. Contract: `https://raw.githubusercontent.com/cloudflare/api-schemas/main/openapi.json` (OpenAPI 3.0.3, 32.7 MB, downloaded 2026-12-27). Docs: `https://developers.cloudflare.com/api/` (the host root redirects there, probe 17).
- **Scope:** spec stats count **4,159 operations** on 2,602 paths (GET 2,029, POST 893, DELETE 536, PUT 413, PATCH 288). No credential was given, so this was a live but unauthenticated audit. Only two documented GETs work without auth (`GET /ips`, `GET /versions/calendar`), so I probed those fully. On authenticated routes I probed only the unauthenticated behaviour, one probe per distinct behaviour: `/zones` (the core resource), `/user/tokens/verify`, a KV POST-only read route, a deprecated route, the undocumented `/graphql`, unknown routes, discovery paths, HEAD, OPTIONS/CORS and one QUERY. 30 of 30 allowed requests went out (probes `01`–`30`). Everything else comes from reading the spec, with spec-stats counts confirmed by script. Areas I took deeper: (1) versioning (the date-based `api-version` header and its calendar), (2) caching and conditional reads on the public routes, (3) auth and error behaviour across backends, (4) money and limits in the contract, (5) POST-as-read and QUERY fit.
- **Graded against:** the `api-design` standard (plus `openapi-docs` for Contract and docs and `agent-api` for agent readiness), not Cloudflare's own guidelines. Several rules are written for a smaller, single-team system. I applied them as written.
- **Overall:** The API is consistent at the edges a client meets first. It has one versioned prefix, one JSON envelope (`success`/`errors`/`messages`/`result`) with stable numeric error codes, explicit `Cache-Control` on every response, a `cf-ray` id on every response, and every secured route probed refused anonymous calls. The contract is huge and machine-generated. Its structure is sound (0 broken refs, 0 duplicate operationIds), but it is thin where people and agents need it: 4.9% of success responses have examples, 9.8% of request bodies are strict, and 860 secured operations document no auth failure. The design gaps are retry safety (only 7 operations accept `Idempotency-Key`), money typed as binary floats in billing schemas, offset paging on most lists, and conditional reads that send an `ETag` but ignore `If-None-Match`. **Fix first:** idempotency keys on creating POSTs, because a retried create can duplicate resources and agents retry often.
- **Top three findings:**
  - high (inferred): creating POSTs don't accept `Idempotency-Key` (7 of 4,159 operations document it).
  - high (inferred): money is typed as a binary float (`balance` "in US cents. Can be fractional", `BilledCost`, `amount_due` are `type: number`).
  - medium: `ETag` sent but `If-None-Match` ignored. A matching tag gets a full 200, never a 304 (probes 02, 04).

## Scorecard

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | Spec stats: 860 secured ops without 401/403/4XX. Request examples on 110 of 1,443 bodies, success examples on 207 of 4,188. Strict bodies on 142 of 1,443. 621 tags used but never defined. 245 date-named fields without a format. 1 keyword set to null. `/graphql` served but not in the spec (probe 26 vs 12). The `Ratelimit` headers in the docs are missing from the spec. The `/client/v4/` root returns 404 (probe 16). Full lint not run, structural check only. |
| Versioning and naming | gap | medium | `/client/v4` prefix plus a dated `api-version` header (probes 05–08). 0 of 388 deprecated ops document `Deprecation`/`Sunset` headers. Naming mixes snake, kebab and camel case (`dns_records`, `ai-gateway`, `accessibilityTree`, `get-by-ids` vs `get_by_ids`). |
| Data types (dates, money) | gap | high | Money as `type: number`: `aig-billing_GetCreditBalanceResult.balance`, `billable-usage-api_cost_and_usage_data.BilledCost` (20 money-named number props). Timestamps named `*_on` (`lists_created_on` holds an RFC 3339 timestamp). The 2,972 `date-time` formats are good. |
| Errors | gap | medium | A Cloudflare envelope, not RFC 9457 (0 ops use `problem+json`). 50 error responses are `text/plain`, a second shape. No `request_id` in error bodies. Missing credentials return 403 (probe 09) or 400 (probes 22, 23, 26, 27), never 401. Wrong method returns 400 (probe 14) or 405 without `Allow` (probe 03). |
| Lists | gap | medium | Paging: 332 offset, 60 cursor, 101 both. `page`/`per_page` with `result_info`, no `Link` header. Sort is allowlisted by enums (`order` on `/zones`, `/dns_records`), which is good. Live limits not checked (auth). |
| Caching and concurrency | gap | medium | `Cache-Control` explicit on all 30 responses. `ETag` on `/ips`, but `If-None-Match` (weak and strong) ignored (probes 02, 04). `/versions/calendar` is `public, max-age=300` and changes with `api-version`, but sends no `Vary` (probes 05, 08). `If-Match` documented on 10 ops. |
| Retries and idempotency | missing | high | `Idempotency-Key` documented on 7 ops (`POST /accounts`, two live_inputs creates, two cloudforce-one message ops, …) out of 893 POSTs and 146 documented 201 creates. Inferred from the contract. |
| Limits | gap | medium | No rate-limit headers on any of 30 responses, including 200s on public routes. The docs promise `Ratelimit`/`Ratelimit-Policy` "when calling REST APIs". `dns_records` `per_page` maximum is 5,000,000. 413 documented on 48 ops, no documented default body cap. |
| Auth | gap | medium | Four schemes, including the legacy account-wide `X-Auth-Email`+`X-Auth-Key`. Unauthenticated errors steer callers to the legacy key (probe 09). Scopes declared per op (`x-forge-oauth-scopes` on 3,564 of 4,154 secured ops). Cross-tenant and wrong-scope checks not run (no credential). |
| Security risks | not checked | - | Needs credentials. Seen: no CORS headers at all (probe 14), no stack traces or internals in any error, `__cf_bm` bot cookie only (not a session), HSTS/`nosniff`/`X-Frame-Options` on one backend family only (probes 09–11, 14, 15, 21, 22, 24). |
| Production behaviour | not checked | - | No access. Seen: an unknown method (QUERY) is answered 503 by the edge (probe 13). `ETag` strength differs by instance or path (strong in probes 04, 18, 25; weak without compression in probe 19, `cf-placement: local-FRA`). |
| Observability | gap | medium | `cf-ray` on all 30 responses and `cf-auditlog-id` on API responses, but no `X-Request-Id`. A client-supplied `X-Request-Id` and `traceparent` are not echoed (probe 01). No id in error bodies. |
| Testing | not checked | - | No access to Cloudflare's test suites. Public conformance evidence was not looked up. |
| Clients | pass | - | Docs only: `info.description` links official SDKs. The spec carries SDK generator metadata (`x-fern-sdk-*`, `x-stainless-*`, `x-forge-*` on ~3,884 ops), so clients are generated from the contract. |
| Agent readiness | gap | medium | 1 yes, 13 no, 0 n/a, 0 not checked (see the table below). |
| QUERY fit | gap | medium | POST-as-read on reads with structured bodies (KV `bulk/get`, cloudforce-one `requests` list, `telemetry/query`, `vectorize/.../query`). QUERY is blocked at the edge (probe 13, 503). |

## Operations

4,159 operations in the contract. The table lists the sample plus counts. Other routes were read only in the spec.

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET | `/ips` | none (`security: [{}]`) | read | yes | 01, 02, 04, 18, 19, 25, 28 | keep GET |
| HEAD | `/ips` | none | read | no (HEAD not declared) | 03 → 405, no `Allow` | keep GET |
| GET | `/versions/calendar` | none (`security: []`) | read | yes | 05–08 | keep GET |
| GET | `/zones` | token or key | read | yes | 09, 10, 11, 15, 21 (403/400) | keep GET |
| HEAD | `/zones` | token or key | read | no | 24 → 400, GET gives 403 | keep GET |
| OPTIONS | `/zones` | — | — | no | 14 → 400 "Method OPTIONS not available" | — |
| QUERY | `/zones` | — | — | no | 13 → 503 at the edge | QUERY blocked by edge (503 on unknown method) |
| GET | `/user/tokens/verify` | bearer | read | yes | 22 → 400 | keep GET |
| POST | `/accounts/{account_id}/storage/kv/namespaces/{namespace_id}/bulk/get` | token or key | read ("Retrieves the text-based values of up to 100 keys") | yes | spec. GET probe 23 → 400 auth-first | QUERY blocked by edge (503 on unknown method) |
| POST | `/accounts/{account_id}/cloudforce-one/requests` | key only | read ("Lists … with filtering and pagination") | yes | spec | QUERY blocked by edge (503 on unknown method) |
| POST | `/accounts/{account_id}/workers/observability/telemetry/query` | global | read ("Run a temporary or saved query") | yes | spec | QUERY blocked by edge (503 on unknown method) |
| POST | `/accounts/{account_id}/vectorize/v2/indexes/{index_name}/query` | token or key | read ("Finds vectors closest to a given vector") | yes | spec | QUERY blocked by edge (503 on unknown method) |
| GET | `/accounts/{account_id}/ai-gateway/gateways/{gateway_id}/logs` | token or key | read, `filters` is an array of `{key, operator, value[]}` objects | yes | spec | QUERY blocked by edge (503 on unknown method) (inferred, not probed) |
| GET | `/accounts/{account_id}/access/bookmarks` | token or key | read, `deprecated: true` | yes | 27 → 400, no Deprecation header visible | keep GET |
| GET | `/graphql` | token or key | read (GraphQL analytics) | **no** | 26 → 400 auth error. Unknown routes give 404 (12) | not assessed (outside contract) |
| GET | `/`, `/openapi.json`, `/IPS`, `!/client/v3/ips` | — | — | no | 16, 29, 20, 30 → 404 | — |
| GET | `https://api.cloudflare.com/` | — | — | no | 17 → 301 to developers.cloudflare.com/api/ | — |
| PUT / PATCH / DELETE / writing POST | 2,130 ops | various | write | yes | spec only, not probed | n/a (write) |
| GET (other) | ~2,020 ops | various | read | yes | spec only | keep GET (8 GETs take nested params: see Ambiguous) |

## Findings

- **[standard, high] Creating POSTs don't accept `Idempotency-Key`**
  - Area: Retries and idempotency
  - Rule: conventions.md, Retries: "Creating POSTs accept `Idempotency-Key`. Store the outcome per caller and key, for a bounded time, and replay it." SKILL.md: "Other writes where a retry could repeat an effect do too."
  - Evidence: spec stats `watched_headers_documented: request:idempotency-key: 7`. Among the 7 are `POST /accounts`, `POST /accounts/{account_id}/media/live_inputs`, `POST /accounts/{account_id}/stream/live_inputs` and cloudforce-one v2 message ops. There are 893 POSTs and 146 documented `201` creates, for example `POST /accounts/{account_id}/access/ai-controls/mcp/portals` (`#/paths/~1accounts~1{account_id}~1access~1ai-controls~1mcp~1portals/post`). A timed-out create can't be retried safely: data impact.
  - Inferred: yes (contract only, writes not probed)

- **[standard, high] Money typed as binary floats**
  - Area: Data types (dates, money)
  - Rule: conventions.md, Data: "Money as integer minor units plus a currency code, or as decimal strings. Never binary floats."
  - Evidence: `#/components/schemas/aig-billing_GetCreditBalanceResult/properties/balance` is `type: number`, "Credit balance in US cents. Can be fractional". `aig-billing_GetInvoicePreviewResult` `amount_due`/`amount_paid`/`amount_remaining` are `type: number` ("in US cents"). `billable-usage-api_cost_and_usage_data.BilledCost` is `type: number`, "A charge serving as the basis for invoicing". Spec stats: `money_like_number_fields: 79`. My script found 20 number-typed properties named amount/price/cost/balance. These are balances and billing records, so money impact applies.
  - Inferred: yes (contract only)

- **[standard, medium] `If-None-Match` ignored, never 304**
  - Area: Caching and concurrency
  - Rule: conventions.md, Caching: "Reads send an `ETag` and honour `If-None-Match` with 304."
  - Evidence: probe 01 `GET /ips` → `etag: W/"38f79d05…"`. Probe 02 resends it as `If-None-Match` → `HTTP/2 200` with the full body. Probe 04 sends the strong form → `HTTP/2 200`. Only 5 operations document `If-None-Match` and 9 document a 304. `/versions/calendar` sends no ETag (probe 05).
  - Inferred: no

- **[standard, medium] `Vary` missing for `api-version` on a publicly cacheable response**
  - Area: Caching and concurrency
  - Rule: conventions.md, Caching: "Send `Vary` for every request header that changes the response."
  - Evidence: probe 05 (no header) → `api-version: 2026-10-01.epoch`. Probe 08 (`api-version: 2026-12-01.rolling`) → `api-version: 2026-12-01.rolling`. Both have `cache-control: public, max-age=300` and no `Vary`. A shared cache can return one caller's resolved version to another. Today the body is identical and only the header differs.
  - Inferred: no

- **[standard, medium] Errors use a custom envelope, not problem details, plus a second `text/plain` shape**
  - Area: Errors
  - Rule: conventions.md, Errors: "Use RFC 9457 `application/problem+json` for every error". SKILL.md: "with a stable `type`, a `request_id`, and field-level errors."
  - Evidence: every live error is `application/json` `{"success":false,"errors":[{"code":…,"message":…}],"messages":[],"result":null}` (probes 09–12, 14, 22). No `type`, no `request_id`, no field errors. Spec: 0 ops use `problem+json`. 50 error responses are `text/plain` (for example `GET /accounts/{account_id}/analytics/sql/introspection`). 17 are `application/scim+json`. Under rules.md the documented envelope alone would be a medium `gap`. The `text/plain` errors are a second shape and don't qualify as an alternative.
  - Inferred: no

- **[standard, medium] Spec stats gaps: auth errors, examples, strict bodies**
  - Area: Contract and docs
  - Rule: openapi-docs, Every operation: "`responses`: Every success, and every documented failure: 401, 403, 404, 409, 422, 429 where they apply." Examples: "One realistic example for each request body and success response." Parameters and schemas: "Request bodies set `additionalProperties: false`."
  - Evidence: spec stats `secured_ops_without_401_or_403: 860` (these document neither 401/403 nor a `4XX` range, for example `GET /accounts/{account_id}/access/ai-controls/mcp/analytics/portals/{portal_id}/tool-calls/timeseries` documents only `200`, `400`). Another 2,762 ops rely on a generic `4XX` range. Examples: `request_bodies_with_example: 110` of 1,443, `success_responses_with_example: 207` of 4,188. `request_bodies_strict: 142` of 1,443.
  - Inferred: no (spec)

- **[standard, medium] Served behaviour missing from or contradicting the contract**
  - Area: Contract and docs
  - Rule: openapi-docs, Generated and published specs: "A documented response the server never returns, or a returned response that isn't documented, is a finding." rules.md: "Docs promise more than the spec … raise a second finding under Contract and docs."
  - Evidence: (a) `GET /graphql` reaches an auth check (probe 26, 400 code 9106), while an unknown route gives 404 code 10404 (probe 12). The route exists but no `/graphql` path is in the spec (only `/accounts/{account_id}/cloudforce-one/events/graphql`). (b) The docs page `fundamentals/api/reference/limits` lists `Ratelimit` and `Ratelimit-Policy` headers. The spec documents `x-ratelimit-*` on only 2 ops and `Ratelimit` on none. (c) Probe 10 returns `errors[].error_chain`, but `zones_messages` (the `/zones` failure schema) declares only `code` and `message`. (d) The response-envelope schemas are copied per product: 95 `*_messages`, 93 `*_api-response-common-failure` and 38 `*_result_info` schemas, which differ in detail (for example, `error_chain` appears in only 3).
  - Inferred: (a) yes, that the route is served

- **[standard, medium] Descriptions too thin for use, non-use, effects and retries. Deprecations don't name a replacement.**
  - Area: Contract and docs
  - Rule: openapi-docs: "`description`: In this order: when to use it, when not to (and what to use instead), what it changes, and whether a retry is safe." Deprecation: "Its first sentence names the replacement and the removal date."
  - Evidence: median description length is 75 characters, and 1,591 of 4,159 are under 60 (script over the spec). Example: `GET /user/tokens/verify`: "Test whether a token works." Deprecated: `GET /accounts/{account_id}/access/bookmarks` is `deprecated: true` with the description "Lists Bookmark applications." Only 35 of 388 deprecated ops carry `x-sunset`, and 206 carry `x-stainless-deprecation-message`.
  - Inferred: no

- **[standard, medium] Scope rules spread across three undocumented extensions**
  - Area: Contract and docs (also Auth)
  - Rule: openapi-docs: "Scopes the scheme can't express … pick one extension field, for example `x-scope`, put it on every operation, and state the rule once in `info.description`."
  - Evidence: `x-forge-oauth-scopes` on 3,564 ops, `x-api-token-group` on 3,664, and `x-cfPermissionsRequired` on 815 (one of them null: `#/paths/~1accounts~1{account_id}~1r2~1metrics/get/x-cfPermissionsRequired`, spec stats `schema_keywords_set_to_null: 1`). None is explained in `info.description`.
  - Inferred: no

- **[standard, medium] No route index at the group root**
  - Area: Contract and docs
  - Rule: conventions.md, Contract and docs: "Every group of routes has a root that lists its routes and doc links."
  - Evidence: `GET /client/v4/` → 404 `No route for that URI` (probe 16). `GET /client/v4/openapi.json` → 404 (probe 29). The host root redirects to the docs (probe 17), which helps, but it is not a route list.
  - Inferred: no

- **[standard, medium] Offset paging on most lists, and no `Link` header**
  - Area: Lists
  - Rule: conventions.md, Lists: "Cursor pagination: a `data` array, a `page` object with `limit` and `next_cursor`, and a `Link` header with `rel="next"`."
  - Evidence: spec stats `paging_offset: 332`, `paging_cursor: 60`, `paging_both: 101`. `GET /zones`: `page`, `per_page` (default 20, max 50), `result_info.total_pages`. `GET /zones/{zone_id}/dns_records` uses both styles, and its description explains the switch. The mixed styles don't qualify as a documented alternative. Live paging not checked (auth).
  - Inferred: no (spec)

- **[standard, medium] No rate-limit headers observed, though the docs promise them**
  - Area: Limits
  - Rule: conventions.md, Limits: "Send `RateLimit-*` headers."
  - Evidence: none of the 30 responses carries `Ratelimit`, `Ratelimit-Policy`, `RateLimit-*` or `X-RateLimit-*` (grep over `probes/*.txt`), including 200s on public REST routes (probes 01, 05). The docs say: "The following headers are returned when calling REST APIs: `Ratelimit` … `Ratelimit-Policy`". The draft-IETF `Ratelimit` form would count as a documented alternative if it were sent. High if authenticated calls also lack it. Not testable without a token.
  - Inferred: partly (authenticated behaviour unknown)

- **[standard, medium] An effectively unbounded page size on DNS records**
  - Area: Limits (also Lists)
  - Rule: conventions.md, Limits: "Cap result rows and bytes as they are produced." "Cap anything a caller can multiply."
  - Evidence: `#/components/schemas/dns-records_per_page`: `"default": 100, "maximum": 5000000`. Other lists cap at 50. This would be high if the server accepts it, since one request could pull a whole large zone (availability). Not testable without a token.
  - Inferred: yes

- **[standard, medium] More than one machine auth scheme, including the legacy account-wide key**
  - Area: Auth
  - Rule: conventions.md, Auth: "One scheme for machines: bearer tokens. Make tokens greppable with a recognisable prefix, and revocable by id."
  - Evidence: `components.securitySchemes`: `api_token` (bearer), `api_email` + `api_key` (`X-Auth-Email`/`X-Auth-Key`), `user_service_key`. Global `security` accepts any. Unauthenticated `GET /zones` replies only "Missing X-Auth-Email header" / "Missing X-Auth-Key header" (probe 09), which points callers at the legacy key, not the token. `POST /accounts/{account_id}/cloudforce-one/requests` accepts the legacy key only (`security: [{api_email, api_key}]`). This would be high if the legacy key can't be scoped or revoked by id. Not checked here.
  - Inferred: partly

- **[standard, medium] No deprecation headers on retired routes**
  - Area: Versioning and naming
  - Rule: SKILL.md, Versioning: "Retired routes keep working, with a Deprecation header (RFC 9745) and a link to the successor."
  - Evidence: 0 of 388 deprecated ops document `Deprecation` or `Sunset` response headers (script). Probe 27 on a deprecated route returned only the auth error, so the live header is unknown.
  - Inferred: yes

- **[standard, medium] POST used to read**
  - Area: QUERY fit
  - Rule: conventions.md, Resources and methods: "GET reads. QUERY reads with a body. POST creates or triggers."
  - Evidence: `POST …/storage/kv/namespaces/{namespace_id}/bulk/get` ("Retrieves the text-based values of up to 100 keys"), `POST …/cloudforce-one/requests` ("Lists Cloudforce One intelligence requests with filtering and pagination", with a body of `created_after`/`completed_before`/… filters), `POST …/workers/observability/telemetry/query` (structured query body), `POST …/vectorize/v2/indexes/{index_name}/query` (a vector input). Verdicts are in the Operations table.
  - Inferred: no (spec)

- **[standard, medium] `201 Created` without `Location`**
  - Area: Contract and docs (the rule is in "Resources and methods", which has no scorecard row)
  - Rule: conventions.md: "`201 Created` with a `Location` header for creation."
  - Evidence: spec stats `creates_201: 146`, `creates_201_without_location: 142`. Example: `POST /accounts/{account_id}/access/ai-controls/mcp/portals`.
  - Inferred: yes (contract only)

- **[standard, medium] No `X-Request-Id`, and the client's id is not accepted**
  - Area: Observability
  - Rule: conventions.md, Observability: "`X-Request-Id` on every response. Accept a client-supplied id only if it matches a strict pattern."
  - Evidence: probe 01 sent `X-Request-Id: audit-probe-0001` and a `traceparent`. Neither came back. The response carries `cf-ray` and `cf-auditlog-id` instead. `cf-ray` is on all 30 responses, a consistent alternative, but no error body includes it.
  - Inferred: no

- **[standard, low] Missing credentials don't get 401, and the status differs by backend**
  - Area: Errors
  - Rule: conventions.md, Errors: "401 not authenticated. 403 authenticated but not allowed."
  - Evidence: `GET /zones` with no auth → 403 (probes 09, 15, 21). `GET /user/tokens/verify` → 400 (22). KV, `/graphql` and bookmarks → 400 code 9106 "Missing X-Auth-Key, X-Auth-Email or Authorization headers" (23, 26, 27). `HEAD /zones` → 400 while GET gives 403 (24 vs 09). No `WWW-Authenticate` anywhere.
  - Inferred: no

- **[standard, low] Wrong method gets 400, or 405 without `Allow`; HEAD unsupported**
  - Area: Errors (HEAD mismatch also Contract and docs)
  - Rule: conventions.md, Errors: "405 with `Allow`." SKILL.md (audit): HEAD gets "the same status and headers as GET and no body".
  - Evidence: `OPTIONS /zones` → 400 code 7001 "Method OPTIONS not available for that URI." (probe 14). `HEAD /ips` → 405 with no `Allow` (03), while GET is 200 (01). `HEAD /zones` → 400 vs GET 403 (24). `QUERY /zones` → 503 code 7010 "Service unavailable" from the edge, without the API's `api-version` or `cf-auditlog-id` headers (13).
  - Inferred: QUERY edge block inferred from the missing headers

- **[standard, low] Timestamps named `*_on`, and date fields without a format**
  - Area: Data types (dates, money)
  - Rule: conventions.md, Data: "Timestamps in ISO 8601 UTC, named `*_at`. Calendar dates as `YYYY-MM-DD`, named `*_on`." openapi-docs: "Timestamps use `format: date-time`".
  - Evidence: `#/components/schemas/lists_created_on`: "The RFC 3339 timestamp…", `type: string`, no `format`. Spec stats `date_named_fields_without_format: 245` (`created_on`, `creation_date`, `created_date`, `completed_at`, …).
  - Inferred: no

- **[standard, low] Several naming styles in paths, fields and operationIds**
  - Area: Versioning and naming
  - Rule: conventions.md, Data: "One field-naming style everywhere, including errors and query bodies." SKILL.md: "Verbs only in action sub-resources."
  - Evidence: paths `dns_records`, `ai-gateway`, `browser-run/accessibilityTree`, `vectorize/indexes/{}/get-by-ids` vs `v2/…/get_by_ids`. KV body field `withMetadata` next to `per_page`. operationIds: 3,148 kebab, 644 camel, 367 other. 4 name a different method than they use (`delete-accounts-account_id-logpush-validate-destination` is a POST, `post_ConfigUpdate` is a PATCH, `delete-catalog` is a POST).
  - Inferred: no

- **[standard, low] Tags used but not defined**
  - Area: Contract and docs
  - Rule: openapi-docs: "`tags`: One per resource, each with a one-line description."
  - Evidence: spec stats `tags_defined: 0`, `tags_used_but_not_defined: 621`.
  - Inferred: no

## Opinions

- **[opinion, low] An invalid or future `api-version` silently falls back**
  - Why: a typo pins a client to the oldest behaviour without warning. The docs say omitted headers fall back. They don't say what happens to malformed ones, and the parameter declares a pattern (`^\d{4}-\d{2}-\d{2}(\.[a-z]+)?$`).
  - Evidence: probe 06 `api-version: bogus` → 200, `api-version: 2026-10-01.epoch`. Probe 07 `2099-01-01` → same.
- **[opinion, low] An unknown value for a documented parameter is ignored**
  - Why: `networks=bogus` returns the default set (probe 18), the same as no parameter. The parameter is a free string described as "Specified as `jdcloud`", so it should be an enum.
  - Evidence: probes 18 and 28 (`jdcloud` changes the result and ETag).
- **[opinion, low] The spec isn't served from the API host**
  - Why: the contract lives on GitHub raw. `/client/v4/openapi.json` is 404 (probe 29). A stable repository path works, but agents look next to the API first.
  - Evidence: probe 29.
- **[opinion, low] Security headers depend on the backend**
  - Why: HSTS, `nosniff` and `X-Frame-Options` appear on one backend family (`/zones`, `/user/tokens/verify`) but not on `/ips`, `/versions/calendar` or the KV/graphql routes.
  - Evidence: header grep over probes. HSTS only in 09, 10, 11, 14, 15, 21, 22, 24.

## Ambiguous

- **[ambiguous] `GET` with a JSON-encoded array of filter objects**
  - Rules: QUERY reference ("nested filters, boolean logic … continue" toward QUERY) vs `api-design` step 5 ("Does every layer in the path pass the method? If not, use GET"). The edge blocks QUERY (probe 13), so GET is the right call today, but `filters` on `GET …/ai-gateway/gateways/{gateway_id}/logs` declares no `style`/`content` for its array of `{key, operator, value[]}` objects, so its encoding is undefined in the contract. Spec stats lists 8 such GETs.
  - Evidence: `#/paths/~1accounts~1{account_id}~1ai-gateway~1gateways~1{gateway_id}~1logs/get/parameters` (`filters`).
- **[ambiguous] 27 request bodies on GET/HEAD/DELETE**
  - Rules: standard is silent on GET with a body (the QUERY reference calls it "undefined semantics"). Spec stats `request_bodies_on_get_head_delete: 27`. Most are likely DELETE bodies, which HTTP permits. Not sampled.
  - Evidence: spec stats.

## Agent readiness

The checklist comes from an IETF individual draft (-01), not a standard.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | Spec only: 4,159 unique operationIds, none missing. Caveat: 4 name the wrong method (`delete-catalog` is a POST) and 51 contain spaces or parentheses. |
| 2 | Descriptions say when to use, when not, side effects | no | Median 75 chars. "Test whether a token works." Only 156 mention "instead". |
| 3 | Strict inputs: enums, unknown fields rejected | no | 142 of 1,443 bodies strict. `networks=bogus` silently ignored (probe 18). |
| 4 | Small responses, field selection, list default and max | no | Defaults and maxima exist (`per_page` 20/50), but no field selection, and `dns_records` max is 5,000,000. |
| 5 | Cursor pagination returning the next step | no | Offset on 332 lists vs cursor on 60. |
| 6 | Stable, documented order for every list | no | `GET /zones` `order` has no default. `dns_records` documents `type asc`. |
| 7 | Conditional reads | no | ETag sent, `If-None-Match` ignored (probes 02, 04). |
| 8 | Stable error codes and retry-safety answer | no | Stable numeric codes (10404, 9106, 7001), but no `retryable` field or retry guidance. Bundled item needs both. |
| 9 | Idempotency keys on every write with an effect | no | 7 ops. |
| 10 | Risky writes previewable or confirmed, and marked | no | Strength: `x-forge-require-confirmation` on 289 ops (215 of 536 DELETEs). But not every risky write has it, dry-run exists on only 27 ops, and the extension isn't documented in the spec. |
| 11 | Machine-readable limits and wait advice | no | Docs promise `Ratelimit`. None on 30 live responses, including public 200s. `Retry-After` documented on 142 responses. |
| 12 | Deprecations machine-readable and named in description | no | `deprecated: true` on 388, but 0 document `Deprecation` headers, and descriptions often don't say so (bookmarks). |
| 13 | Correlation id accepted, passed through, logged | no | Own `cf-ray`, but client `X-Request-Id`/`traceparent` not echoed (probe 01). |
| 14 | Returned content marked as data | no | No untrusted-content marking in the envelope or schemas. |

Count: yes 1, no 13, n/a 0, not checked 0 → `gap`.

## Insights

- **Strengths:**
  - **A dated version header with a public calendar.** `GET /versions/calendar` is public, cacheable and matches its spec example exactly (probe 05). Every API response echoes the resolved `api-version`, and a valid request changes it (probe 08). Clients can pin behaviour and see which version served them. Worth copying, given a `Vary` fix and an error for malformed values.
  - **One envelope with stable numeric codes across backends.** Every API error I saw had the same `success/errors[{code,message}]/messages/result` shape. Codes are distinct per cause: 10404 unknown route, 9106/9107 missing auth, 6111/6103 malformed header, 7001 wrong method. `error_chain` gives nested causes (probe 10).
  - **Strict credential parsing.** A malformed bearer or key is rejected for format before any lookup (probes 10, 11), with a precise nested code.
  - **Per-operation scopes and confirmation metadata in the contract.** `x-forge-oauth-scopes` on 86% of secured ops, and `x-forge-require-confirmation` with a human sentence ("Rolling this token will invalidate the current secret…") on 289 ops. That is the risk metadata the agent-api skill asks for, just not yet documented or complete.
  - **`Cache-Control` set on every response** (30 of 30), `no-store` on private and error responses, `public, max-age=300` on the calendar.
  - **Structurally clean for its size.** 0 unresolved refs, 0 duplicate operationIds, every op has a summary and description, 2,972 `date-time` formats.
- **Patterns:**
  - **Several backends behind one host.** Unauthenticated responses split into two families. `/zones` and `/user/tokens/verify` send HSTS, `X-Frame-Options`, `nosniff`, `pragma`, a 1981 `expires` and legacy messages (403 "Missing X-Auth-Email header"). KV, `/graphql` and bookmarks send a lean header set and 400 "Missing X-Auth-Key, X-Auth-Email or Authorization headers". Missing-auth status codes, security headers and HEAD behaviour all follow this split. No shared auth layer sets them.
  - **A spec assembled per product.** 95 copies of `*_messages`, 93 of the failure envelope, 38 of `result_info`, mixed operationId styles, and three generator vocabularies (`x-fern-*`, `x-stainless-*`, `x-forge-*`) point to per-team specs merged mechanically. That explains the uneven examples, strictness and 401/403 coverage: each team's conventions survive the merge. Shared components and one lint gate would fix most Contract and docs findings at once.
- **Surprises:**
  - `HEAD` on a public GET route is 405 (probe 03), so HEAD-based health checks and link checkers fail.
  - `/ips` returns its ETag twice, as a header and as `result.etag` in the body, yet ignores it in `If-None-Match`. The header is weak on some responses and strong on others. Probe 19 (`local-FRA`, no `Accept-Encoding` sent) was weak, probes 04, 18 and 25 strong. Strict comparisons will flap between instances.
  - The edge answers an unknown method with **503 "Service unavailable"** (probe 13), which looks like an outage to clients and monitors, not a 405 or 501.
  - The analytics GraphQL endpoint, one of the most used read paths, isn't in the OpenAPI document at all (probe 26).

## Not checked

- Every authenticated happy path, list limit, sort enforcement, cursor tamper check, `If-Match`/412 and rate-limit decrement: no credential was given.
- Wrong-credential handling: the obviously fake bearer and key were rejected as malformed before any lookup (probes 10, 11), so per rules.md this check is not checked. Token-shaped values weren't sent.
- Wrong scope and another caller's resource (404 vs 403): need two test credentials.
- The 405 check on a known route: auth runs first (probe 23: GET on POST-only KV route → 400 auth error), and the edge blocks QUERY (probe 13). The OPTIONS 400 (probe 14) is the only wrong-method evidence from the API itself.
- Further QUERY probes: stopped after the edge block (probe 13), as rules.md requires. Routes that pass QUERY steps 1–4 are marked blocked by inference.
- Oversized bodies: no default body limit is documented, and no POST was sent.
- Request validation order (does `per_page=1000` get a 400?): auth runs first (probe 21 → 403).
- Live `Deprecation` header on deprecated routes: probe 27 stopped at auth.
- URL-fetching POSTs (`browser-rendering/*`, `ai/websearch`, `logpush/validate/*`): never sent, by rule.
- Testing and Production behaviour: no access, and public status and changelog evidence was not reviewed.
- Full OpenAPI lint: no Redocly or Spectral available. Structural check via spec stats only.
- Agent evals: no running build to evaluate (not one of the 14).

## Requests sent

- GET: 26
- HEAD: 2
- OPTIONS: 1
- QUERY: 1 (`/zones`, the 405 and edge check for QUERY fit step 5. The edge returned 503, so no more were sent.)
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 30 of 30

All saved as `scratch/probes/01.txt` … `30.txt`. No 429 was received. No rate-limit headers were returned, so remaining quota couldn't be tracked.

## Next steps

Offered, not taken:

- **Idempotency:** add `Idempotency-Key` (header parameter plus replay semantics) to every creating POST, starting with the 146 operations that document `201`. Reason: safe retries.
- **Money:** change `aig-billing_*` `balance`/`amount_*` and `billable-usage-api_cost_and_usage_data.*Cost`/`*Price` from `type: number` to decimal strings (`type: string`, `format: decimal`) or integer minor units with `currency`. Reason: "Never binary floats".
- **`GET /ips`:** honour `If-None-Match` with 304, emit one ETag form, and add `HEAD`. **`GET /versions/calendar`:** add `Vary: api-version` and an ETag.
- **Contract (`openapi-docs`):** define a shared `ApiResponseFailure` (with `error_chain`) and `ResultInfo`, and `$ref` them everywhere instead of 93 copies. Add `401` and `403` to the 860 secured ops without them. Add `Ratelimit`/`Ratelimit-Policy` response headers to the shared responses. Add `Location` to the 142 `201` responses. Define the 621 tags. Add `format: date-time` to the 245 date fields. Fix `x-cfPermissionsRequired: null` on `GET /accounts/{account_id}/r2/metrics`. Document `/graphql`. Explain `x-forge-oauth-scopes` and `x-forge-require-confirmation` in `info.description`. Set `style`/`content` for `filters` on `aig-config-list-gateway-logs`.
- **Errors:** return 401 with `WWW-Authenticate: Bearer` for missing credentials on every backend, and mention the token scheme first. Return 405 with `Allow` for unsupported methods (OPTIONS, HEAD). Have the edge answer unknown methods with 405 or 501, not 503.
- **Limits:** lower `dns-records_per_page.maximum` from 5,000,000, or document the actual server cap.
- **QUERY:** once the edge passes the method, offer QUERY on KV `bulk/get`, cloudforce-one `requests` list, `telemetry/query` and `vectorize/.../query`, keeping POST as an alias during migration.
