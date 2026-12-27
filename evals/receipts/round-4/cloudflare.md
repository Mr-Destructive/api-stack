# API audit report

## Summary

- **API:** Cloudflare API v4, `https://api.cloudflare.com/client/v4`. Contract: `https://raw.githubusercontent.com/cloudflare/api-schemas/main/openapi.json` (OpenAPI 3.0.3, `info.version` 4.0.0, 32.7 MB). Guide: developers.cloudflare.com/fundamentals/api/.
- **Scope:** spec stats count **4,159 operations** on 2,602 paths (2,029 GET, 893 POST, 536 DELETE, 413 PUT, 288 PATCH). No token was provided, so every live check was unauthenticated. The spec declares 4 operations with `security: []` and 7 with optional auth (an empty `{}` alternative), among them `GET /ips`. Live sample (27 requests): the two public reads (`GET /versions/calendar`, `GET /ips`) probed in depth; auth behaviour on five secured groups (zones, user tokens, billable usage, logpush, browser isolation); unknown route; wrong method (QUERY, OPTIONS, GET on a POST-only route); CORS preflight; root discovery. Everything else was read from the spec only.
  - Depth areas: (1) date-based versioning via the `api-version` header; (2) caching and conditional requests on the public reads; (3) auth and error-shape consistency across groups; (4) method handling and POST-as-read (QUERY fit); (5) money and billing types (spec only).
- **Graded against:** the `api-design` standard (plus `openapi-docs` for Contract and docs), not Cloudflare's own guidelines. Many rows are written for a smaller system and are applied as written.
- **Overall:** A huge, well-described spec (every operation has an id, summary and description, no broken refs, no duplicate ids) on top of a consistent `{success, errors, messages, result}` envelope with numeric error codes. The weak spots are where layers meet. Missing credentials return 403 or 400, never 401, with three different code and message pairs (probes 08, 16, 22). Unknown methods get a 503 "Service unavailable" from the edge (12, 13). The new `api-version` header silently falls back to the oldest release on malformed or future values (03, 25), and is served `public, max-age=300` with no `Vary: api-version` (02, 27). `GET /ips` sends an ETag but ignores `If-None-Match` (06, 07). In the spec, billing amounts are binary floats, and 937 operations list three auth schemes in one requirement object, which in OpenAPI means all three are needed at once. **Fix first:** billing money as floats (high) and the AND-ed security requirements, which make generated clients send API key, email and token together.
- **Top three findings:**
  1. high: billing and cost amounts typed as `number` (float), e.g. `bill-subs_amount` with example 20.99.
  2. medium: missing credentials return 403 or 400 with three different error codes, never 401 (probes 08, 16, 22).
  3. medium: `api-version` response varies by request header, but responses are cacheable publicly without `Vary`, and invalid versions silently fall back (02, 03, 25, 27).

## Scorecard

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | 4,159 ops, all with operationId, summary and description; 0 unresolved refs. But: 937 ops AND three security schemes; 621 tags used, 0 defined; 142 of 1,443 request bodies strict; 110 request and 207 of 4,188 success responses have examples; 860 secured ops without 401/403/4XX; 142 of 146 `201`s without `Location`; ETag on `/ips` undocumented (05); spec example error code 7003 "No route for the URI", live 10404 "No route for that URI" (11); `api-version` header documented on 3 refs only. Full lint not run (no Redocly or Spectral). |
| Versioning and naming | gap | medium | `/client/v4` prefix plus `api-version` date header. Malformed and future versions silently served as `2026-10-01.epoch` (03, 25). 388 deprecated ops, 0 document `Deprecation`/`Sunset` headers; 109 name no replacement. Snake_case mostly, but FOCUS fields are PascalCase (`BilledCost`). |
| Data types (dates, money) | gap | high | 2,976 `date-time` fields (good). 79 money-like number fields: `bill-subs_amount` `number` example 20.99; `billable-usage-api_cost_and_usage_data.BilledCost`/`ListUnitPrice` `number` (example 5e-06). Registrar prices are decimal strings (good). |
| Errors | gap | medium | Envelope with numeric `code`, not RFC 9457; no request id in body. Missing auth: 403 (08), 400 (16, 22, 23). OPTIONS: 400 on `/zones` (15), 405 on `/versions/calendar` (17), no `Allow`. Unknown method: 503 (12, 13). 151 named failure schemas plus 2,153 inline. |
| Lists | gap | medium | Offset/page paging in 332 ops, cursor in 60, both in 101. `result_info` has `page`, `per_page`, `total_count`; no `Link rel=next`. `GET /zones` documents `per_page` default 20, max 50 and an `order` enum. Live limits not checked (auth). |
| Caching and concurrency | gap | medium | `/ips`: ETag sent, `If-None-Match` ignored for weak and strong tags (06, 07); compression weakens the tag (05 vs 07). `/versions/calendar`: no ETag. Explicit `Cache-Control` on every response seen. `If-Match` documented on 10 ops only. |
| Retries and idempotency | gap | high | `Idempotency-Key` documented on 7 header uses (4 POSTs inline) out of 893 POSTs; 146 documented `201` creates. Spec-only, inferred. |
| Limits | gap | medium | Docs promise `Ratelimit`/`Ratelimit-Policy` headers; none on 27 responses (all unauthenticated). Spec documents `x-ratelimit-*` on 2 ops. `Retry-After` documented 142 times. Body caps not documented globally. |
| Auth | gap | medium | Bearer tokens plus legacy `X-Auth-Email`+`X-Auth-Key` and `X-Auth-User-Service-Key`. Per-op permissions exist only as `x-api-token-group` (3,662 of 4,159 ops), not in `security` scopes. 937 ops' requirement objects AND all three schemes. Missing-auth message on `/zones` asks for legacy key headers, not a token (08). Wrong-credential checks `not checked`: fake values rejected as malformed (09, 10). |
| Security risks | gap | medium | No CORS at all (15, 17), so browser exposure is minimal. HSTS, `nosniff`, `X-Frame-Options` on the zones layer (08) but not on newer layers (16, 23). 400 on malformed token format reveals format rules (09, 10), a minor info leak. URL-fetching POSTs (webhook evaluate, logpush validate) not probed. |
| Production behaviour | gap | medium | Edge answers unknown methods with 503 and no `Retry-After` (12, 13): a retryable-looking error for a permanent condition. Two backend layers visible by headers (legacy: `pragma`, `expires: 1981`, HSTS; newer: `cf-placement`, minimal headers). |
| Observability | gap | medium | `cf-ray` on all 27 responses and `cf-auditlog-id` on 25. `X-Request-Id` from the client not echoed (02). Neither id is in the error body. |
| Testing | not checked | - | No public conformance suite found; Cloudflare's test setup is not visible from outside. |
| Clients | pass | - | Official SDKs and Terraform linked from `info.description`; spec carries generator hints (`x-fern-*`, `x-forge-*`, `x-stainless-*`) on ~3,884 ops, so clients come from one contract. Not tested. |
| Agent readiness | gap | medium | 3 yes, 9 no, 2 not checked of 14 (table below). |
| QUERY fit | gap | medium | POST-as-read exists (`billable/usage` POST says "It is a read-only operation ... POST is used so that filter criteria can be supplied in a request body"). Edge blocks QUERY with 503 (12, 13). Verdicts below. |

## Operations

Sample plus counts. 4,159 operations in total; full list in the spec.

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET | /versions/calendar | none (`security: []`) | read | yes | 01-03, 24, 25, 27: 200 | keep GET |
| HEAD | /versions/calendar | none | read | implied | 04: 200, same headers, no body | keep GET |
| OPTIONS | /versions/calendar | none | - | no | 17: 405, no `Allow` | - |
| QUERY | /versions/calendar | none | - | no | 12: 503 edge | QUERY blocked by edge |
| GET | /ips | optional (`[{}]`) | read | yes | 05-07, 18, 19: 200 | keep GET |
| GET | /zones | token or key+email | read | yes | 08: 403; 09, 10: 400 | keep GET (flat filters) |
| OPTIONS | /zones | - | - | no | 15: 400 "Method OPTIONS not available" | - |
| QUERY | /zones | - | - | no | 13: 503 edge | QUERY blocked by edge |
| GET | /user/tokens/verify | token | read | yes | 22: 400, code 1001 | keep GET |
| GET | /accounts/{id}/billable/usage | token or key+email | read | yes | 23: 400, code 9106 | keep GET |
| POST | /accounts/{id}/billable/usage | token or key+email | read (spec says read-only) | yes | spec only | QUERY blocked by edge (QUERY otherwise; keep GET) |
| POST | /accounts/{id}/cloudforce-one/events | token | read ("Lists events, with filters sent in a JSON request body ... suits long or complex `search` filters") | yes | spec only | QUERY blocked by edge (QUERY + keep GET) |
| POST | /accounts/{id}/registrar/domain-check | token | read ("uses POST to accept a list of domains"; max 20) | yes | spec only | keep GET (flat list of ≤20 names fits a URL); QUERY blocked by edge in any case |
| POST | /accounts/{id}/vectorize/v2/indexes/{name}/query | token | read ("Finds vectors closest to a given vector") | yes | spec only | QUERY blocked by edge (large numeric vector input) |
| POST | /accounts/{id}/logpush/transformers/preview | token | read ("stateless ... nothing is persisted") | yes | 16: GET gives 400 auth (auth before method) | keep POST (upload or transform) |
| GET | /accounts/{id}/browser-isolation/watermarks | token | read, deprecated (sunset 2027-02-01) | yes | 26: 400 auth, no `Deprecation` header | keep GET |
| GET | /accounts/{id}/cloudforce-one/events/indicators (and 7 others with nested params) | token | read | yes | spec stats `get_ops_with_nested_query_params: 8` | QUERY blocked by edge (QUERY + keep GET otherwise) |
| GET | / (under /client/v4) | none | - | no | 20: 404 | - |
| GET | https://api.cloudflare.com/ | none | - | no | 21: 301 to developers.cloudflare.com/api/ | - |
| GET | /no-such-route-audit | none | - | no | 11: 404 code 10404 (routing runs before auth) | - |
| (writes) | 893 POST, 413 PUT, 288 PATCH, 536 DELETE | mixed | write | yes | not probed | n/a (write) |
| GET | /accounts/{id}/alerting/v3/policies/{id}/email/unsubscribe | none | write via GET | yes | not probed (changes state) | n/a (session) |

## Findings

- **[standard, high] Billing amounts and prices are binary floats**
  - Area: Data types
  - Rule: conventions "Data": "Money as integer minor units plus a currency code, or as decimal strings. Never binary floats." SKILL: "Never floats."
  - Evidence: `#/components/schemas/bill-subs_amount` `{"type":"number","example":20.99}` (billing history); `#/components/schemas/billable-usage-api_cost_and_usage_data/properties/BilledCost` and `/ListUnitPrice` `type: number` (example 5e-06); `bill-subs_component_value.price` `number`. Spec stats: `money_like_number_fields: 79`. High: stored billing records and unit prices.
  - Inferred: no (contract evidence)

- **[standard, high] Creating POSTs don't accept `Idempotency-Key`**
  - Area: Retries and idempotency
  - Rule: conventions: "Creating POSTs accept `Idempotency-Key`."
  - Evidence: spec stats `watched_headers_documented: request:idempotency-key: 7` against 893 POSTs and 146 `201` creates; 4 POSTs declare it inline. Creates include resources that cost money (registrar registrations, AI Gateway top-ups). High per rules ("a create with no idempotency key" on contract evidence alone).
  - Inferred: yes (spec only; live behaviour needs a token)

- **[standard, medium] Missing credentials get 403 or 400, never 401, with three error shapes**
  - Area: Errors
  - Rule: conventions "Errors": "401 not authenticated. 403 authenticated but not allowed."
  - Evidence: 08 `GET /zones` → 403 `[{code 9106 "Missing X-Auth-Email header"},{code 9107 "Missing X-Auth-Key header"}]`; 16, 23, 26 → 400 `{code 9106 "Missing X-Auth-Key, X-Auth-Email or Authorization headers"}`; 22 `GET /user/tokens/verify` → 400 `{code 1001 "Missing \"Authorization\" header"}`. Code 9106 carries two different messages and two statuses. No `WWW-Authenticate`.
  - Inferred: no

- **[standard, medium] Unknown methods get 503 from the edge; wrong methods get 400 or 405 without `Allow`**
  - Area: Errors (and Production behaviour)
  - Rule: conventions: "405 with `Allow`." and "429 and 503 with `Retry-After` where a wait helps."
  - Evidence: 12, 13 `QUERY` → 503 `{code 7010 "Service unavailable"}`, no `api-version` or `cf-auditlog-id` header (edge layer), no `Retry-After`. 15 `OPTIONS /zones` → 400 code 7001 "Method OPTIONS not available for that URI."; 17 `OPTIONS /versions/calendar` → 405 code 7001 "OPTIONS not supported for requested URI.", no `Allow`. A 503 tells clients to retry a permanent condition.
  - Inferred: edge attribution inferred from missing headers

- **[standard, medium] Errors are not RFC 9457 and carry no request id**
  - Area: Errors
  - Rule: SKILL "Errors": "one problem-details shape (RFC 9457) for every error, with a stable `type`, a `request_id`, and field-level errors."
  - Evidence: every error body is `application/json` `{success, errors:[{code, message}], messages, result}` (08-17, 22, 23, 26). The envelope is documented and used consistently, so it scores as a documented alternative convention (medium). But spec stats show 151 named failure schemas and 2,153 inline ones, and `error_chain` appears only on header errors (09, 10).
  - Inferred: no

- **[standard, medium] Version header changes the response but isn't in `Vary`, on publicly cacheable responses**
  - Area: Caching and concurrency
  - Rule: conventions: "Send `Vary` for every request header that changes the response."
  - Evidence: 02 `api-version: 2026-11-01.epoch` → response `api-version: 2026-11-01.epoch`; 27 `.rolling` → `api-version: 2026-12-01.rolling`; 01 none → `2026-10-01.epoch`. All three: `cache-control: public, max-age=300`, no `Vary`. A shared cache can serve one version's response to another version's client. Medium; high if versioned bodies diverge on cached routes.
  - Inferred: no

- **[standard, medium] Invalid and future `api-version` values silently fall back to the oldest release**
  - Area: Versioning and naming
  - Rule: SKILL Versioning: "Breaking changes do [need a new version]"; explore.md "a 200 with an empty result where an error was due is worse than a 400" (silent failure). The spec parameter has `pattern: ^\d{4}-\d{2}-\d{2}(\.[a-z]+)?$`.
  - Evidence: 03 `api-version: not-a-date` → 200, `api-version: 2026-10-01.epoch`; 25 `api-version: 2030-01-01.epoch` (matches the pattern) → 200, `2026-10-01.epoch`, not the newest release. A typo pins a client to the oldest behaviour with no error. Also a Contract finding: the live API doesn't enforce its documented pattern.
  - Inferred: no

- **[standard, medium] `If-None-Match` ignored where an ETag is sent; no ETag on other reads**
  - Area: Caching and concurrency
  - Rule: conventions: "Reads send an `ETag` and honour `If-None-Match` with 304."
  - Evidence: 05 `GET /ips` → `etag: W/"38f7…"`; 06 same tag in `If-None-Match` → 200 full body; 07 strong form, uncompressed → 200. 01 `/versions/calendar` → no ETag. Spec: `response:etag` documented 25 times in 4,159 ops. Compression turns the strong tag weak (05 vs 07), the case `production.md` warns about.
  - Inferred: no

- **[standard, medium] 937 operations require all three auth schemes at once**
  - Area: Contract and docs (and Auth)
  - Rule: openapi-docs "Every operation": "`security`: The scheme and scopes this operation needs." In OpenAPI, schemes in one requirement object are AND-ed.
  - Evidence: e.g. `paths./accounts/{account_id}/billing/history.get.security = [{"api_email":[],"api_key":[],"api_token":[]}]` — 937 ops with a three-scheme object. Docs say a token alone is enough. Generated clients may demand all three. 108 more list the same pair twice.
  - Inferred: no

- **[standard, medium] Scopes not declared per operation in `security`**
  - Area: Auth
  - Rule: conventions "Auth": "Declare scopes per operation in the contract, and enforce them from the contract." openapi-docs: if the scheme can't express scopes, "pick one extension field ... put it on every operation, and state the rule once in `info.description`."
  - Evidence: all `security` scope arrays are empty. `x-api-token-group` is on 3,662 of 4,159 ops (497 without), and `x-cfPermissionsRequired` on 815; `info.description` doesn't explain either. Wrong-scope enforcement not checked (no token).
  - Inferred: partly (enforcement not tested)

- **[standard, medium] Contract gaps: undocumented 401/403, missing examples, loose bodies, undefined tags**
  - Area: Contract and docs
  - Rule: openapi-docs: responses cover "401, 403, 404, 409, 422, 429 where they apply"; "Request bodies set `additionalProperties: false`"; "One realistic example for each request body and success response"; tags "each with a one-line description".
  - Evidence (spec stats): `secured_ops_without_401_or_403: 860` (even counting `4XX`); `request_bodies_strict: 142` of 1,443; `request_bodies_with_example: 110`; `success_responses_with_example: 207` of 4,188; `tags_used_but_not_defined: 621`; 674 descriptions under 40 characters, 58 that repeat the summary. Error media type `text/plain` on 50 responses.
  - Inferred: no

- **[standard, medium] Spec and live disagree: undocumented ETag, wrong error example, unenforced pattern**
  - Area: Contract and docs
  - Rule: openapi-docs checklist: "Nothing in the document describes behaviour the server doesn't have."
  - Evidence: `/ips` 200 documents no headers, live sends `etag` (05). `zones_api-response-common-failure` example `{"code":7003,"message":"No route for the URI"}`; live unknown route → `{"code":10404,"message":"No route for that URI"}` (11, 20). `api-version` pattern not enforced (03). `api-version` header declared on 3 refs only, though every response carries it (all probes except 12, 13, 21).
  - Inferred: no

- **[standard, medium] Deprecations aren't machine-readable on the wire**
  - Area: Versioning and naming
  - Rule: conventions: "Mark it with a Deprecation header (RFC 9745), a Sunset header if the date is known, and a `Link` with `rel=\"successor-version\"`."
  - Evidence: 388 deprecated ops; 0 document `Deprecation` or `Sunset` response headers; 35 carry `x-sunset`; 109 name no replacement. 26 (deprecated `browser-isolation/watermarks`, sunset 2027-02-01): auth error has no `Deprecation` header (a 200 couldn't be checked).
  - Inferred: partly

- **[standard, medium] `201` creates without `Location`**
  - Area: Contract and docs
  - Rule: conventions: "`201 Created` with a `Location` header for creation."
  - Evidence: spec stats `creates_201_without_location: 142` of 146. Most creates return 200 with the object in `result`.
  - Inferred: yes (spec only)

- **[standard, medium] Offset paging, mixed styles, no next link**
  - Area: Lists
  - Rule: conventions "Lists": "Cursor pagination: a `data` array, a `page` object with `limit` and `next_cursor`, and a `Link` header with `rel=\"next\"`."
  - Evidence: spec stats `paging_offset: 332`, `paging_cursor: 60`, `paging_both: 101`; parameter names `per_page` (361), `limit` (178), `page_size` (20), `continuation_token` (1). `zones_result_info` has `page`, `per_page`, `count`, `total_count`, `total_pages`. Mixed styles mean this doesn't qualify as one documented alternative convention.
  - Inferred: no

- **[standard, medium] No rate-limit headers seen, though docs promise them**
  - Area: Limits
  - Rule: conventions "Limits": "Send `RateLimit-*` headers." Rules: "Docs promise more than the spec": score from docs, plus a Contract finding.
  - Evidence: limits page: "`Ratelimit`: lists the limit name, remaining quota ... `Ratelimit-Policy`". None of 27 responses carried either. Spec documents `x-ratelimit-*` on 2 ops and `Ratelimit` on 0. Medium; it may only appear on authenticated calls (untested).
  - Inferred: partly

- **[standard, medium] Client request id not accepted; ids missing from error bodies**
  - Area: Observability
  - Rule: conventions "Observability": "`X-Request-Id` on every response. Accept a client-supplied id only if it matches a strict pattern."
  - Evidence: 02 sent `X-Request-Id: audit-probe-0002` and a `traceparent`; neither echoed. `cf-ray` is on every response and `cf-auditlog-id` on 25 of 27, so an id exists under another name (documented alternative), but no error body contains it.
  - Inferred: no

- **[standard, medium] POST used for reads where QUERY fits**
  - Area: QUERY fit
  - Rule: conventions "Resources and methods": "POST creates or triggers."
  - Evidence: `POST /accounts/{id}/billable/usage` ("It is a read-only operation ... POST is used so that filter criteria can be supplied in a request body"); `POST /accounts/{id}/cloudforce-one/events` ("Lists events, with filters sent in a JSON request body"); `POST .../registrar/domain-check` ("uses POST to accept a list of domains"); `POST .../vectorize/v2/indexes/{name}/query`. QUERY is blocked at the edge today (12, 13).
  - Inferred: no

- **[standard, low] Group roots don't list their routes**
  - Area: Contract and docs
  - Rule: conventions: "Every group of routes has a root that lists its routes and doc links."
  - Evidence: 20 `GET /client/v4/` → 404 code 10404; 21 `GET /` → 301 to developers.cloudflare.com/api/ (a docs link, which helps).
  - Inferred: no

## Opinions

- **[opinion, low] Unknown and out-of-set query values silently ignored**
  - Why: `networks` isn't an enum in the spec, so not a contract breach, but `networks=bogus` returning the default list hides typos.
  - Evidence: 18 → 200, same ETag as 05.
- **[opinion, low] `Accept: application/xml` answered with JSON**
  - Why: 406 would be stricter; harmless for most clients.
  - Evidence: 24 → 200 `application/json`.
- **[opinion, medium] Legacy-key-first auth message**
  - Why: the `/zones` missing-auth error names only `X-Auth-Email`/`X-Auth-Key`, steering callers to the scheme `info.description` calls "less secure than API tokens".
  - Evidence: 08.
- **[opinion, low] Two response-header profiles show two stacks**
  - Why: the older layer sends HSTS, `nosniff`, `X-Frame-Options`, `pragma` and a 1981 `expires`; the newer layer sends none of the security headers. Not exploitable on JSON, but inconsistent.
  - Evidence: 08 vs 16, 23.
- **[opinion, low] A state-changing GET is public**
  - Why: `GET .../email/unsubscribe` with `security: []` changes subscription state through a link; GET should be safe. Probably deliberate for email links.
  - Evidence: spec `paths./accounts/{account_id}/alerting/v3/policies/{policy_id}/email/unsubscribe.get`.

## Ambiguous

- **[ambiguous] No CORS at all**
  - Rules: SKILL step 2 says probe CORS; conventions only say "`Access-Control-Allow-Origin: *` only for public APIs without credentials". The standard doesn't say an API must support browsers.
  - Evidence: 15 → 400, 17 → 405, no `Access-Control-*` headers. Arguably a safe choice for a credentialed admin API.
- **[ambiguous] Format validation on credentials before checking them**
  - Rules: rules.md "If the API rejects it as malformed before checking it, record that"; conventions want 401 for bad credentials. Standard is silent on whether 400 for a malformed credential is right.
  - Evidence: 09 `Bearer invalid` → 400 code 6003/6111; 10 → 400 code 6003/6103.

## Agent readiness

Checklist from the IETF individual draft (draft-gaikwad-agent-friendly-http-api-profile-01), a draft, not a standard.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | 4,159 unique operationIds, 0 missing; some are generated (`post-accounts-account_id-logpush-transformers-preview`). |
| 2 | Descriptions say when to use, when not, side effects | no | All present, but 674 under 40 characters. Good examples exist (`registrar-domain-discovery-check` has a workflow section). |
| 3 | Strict inputs: enums, unknown fields rejected | no | 142 of 1,443 bodies strict; `networks=bogus` accepted (18); `api-version` pattern not enforced (03). |
| 4 | Small responses, field selection, list default and max | no | Defaults and maxima on many lists (`/zones` per_page 20/50); no general field selection. |
| 5 | Cursor pagination with next step | no | Mostly page/offset (332 vs 60 cursor). |
| 6 | Stable, documented order for every list | no | `order`/`direction` on 80/119 ops; most lists document no default order. |
| 7 | Conditional reads | no | `If-None-Match` ignored on `/ips` (06, 07). |
| 8 | Stable error codes and retry advice | no | Stable numeric codes, but no retryable flag, and edge 503 for unknown methods invites wrong retries (12). |
| 9 | Idempotency keys on every write with an effect | no | 7 documented uses across 2,130 writes. |
| 10 | Risky writes previewable or confirmed, marked in machine-readable form | yes | `x-forge-require-confirmation` on 289 ops (215 of 536 DELETEs) with text such as "This action cannot be undone"; some previews (`load_balancers/pools/{id}/preview`). Docs only. |
| 11 | Machine-readable limits and wait advice | not checked | Docs promise `Ratelimit`, `Ratelimit-Policy`, `retry-after`; none seen unauthenticated, 429 not reached. |
| 12 | Deprecations machine-readable and named | yes | `deprecated: true` on 388 ops, `x-sunset` on 35, `x-stainless-deprecation-message` on 206. Docs only; no wire header (26). |
| 13 | Correlation id accepted, passed through, logged | no | Own `cf-ray` only; client `X-Request-Id`/`traceparent` ignored (02). |
| 14 | Returned content marked as data | not checked | Needs authenticated responses holding user text. |

Counts: yes 3, no 9, n/a 0, not checked 2. Some no → `gap`, medium.

## Insights

- **Strengths:**
  - One envelope everywhere: success and error bodies across both backend stacks and the edge share `{success, errors, messages, result}` (01, 08, 12). Clients parse one shape.
  - Routing before auth for unknown paths (11) and id-format validation (14 → 7003 "perhaps your object identifier is invalid?") give helpful, safe errors without leaking whether resources exist.
  - Confirmation metadata on destructive operations (`x-forge-require-confirmation`, 289 ops) is a machine-readable risk marker other APIs could copy.
  - Registrar prices are decimal strings with a stated reason ("to preserve decimal precision"), and `registrar-domain-discovery-check` documents limits, a workflow, and when to call the neighbouring operation: a model agent-facing description.
  - Date-based versioning with a public, cacheable release calendar (`/versions/calendar`) and an `api-version` echo on every response is a clean design.
- **Patterns:**
  - **Many teams, one generator, no shared layer.** 151 failure schemas plus 2,153 inline, page/offset/cursor mixed, 937 AND-ed security objects, and money typed both as strings (registrar) and floats (billing) all point to per-team spec fragments merged without cross-group lint. The scorecard's Contract, Lists, Data and Auth gaps share this cause.
  - **Layer seams show.** Missing-auth handling (403 vs 400, codes 9106/9107/1001), OPTIONS handling (400 vs 405) and security headers differ by backend stack (08 vs 16 vs 22). The edge answers anything unknown with 503 (12).
  - **The new versioning layer is lenient where it should be strict:** no `Vary`, silent fallback on bad input (02, 03, 25).
- **Surprises:**
  - A well-formed future version (`2030-01-01.epoch`) resolves to the *oldest* release, not the newest on or before that date (25).
  - QUERY gets "Service unavailable" (503), which reads like an outage (12, 13).
  - `/ips` advertises an ETag, includes it in the body (`result.etag`), and still ignores it in `If-None-Match` (05-07).

## Not checked

- All authenticated behaviour: happy paths, list limits (`per_page` max+1), sort enforcement, wrong scope, another caller's resource, live idempotency, `If-Match`, 401 vs 403 with a valid token — no token provided.
- Wrong-credential check: fake values rejected as malformed before validation (09, 10).
- 405 via QUERY: edge blocked it (12, 13); GET on a POST-only route was auth-first (16).
- QUERY behaviour tests (400/415/422/304/`Content-Location`): QUERY not routed and blocked at edge; no further QUERY sent per rules.
- Rate-limit headers and 429 behaviour: not seen unauthenticated; budget kept far below limits.
- Oversized bodies: no documented global body cap, and no POSTs sent.
- URL-fetching POSTs (webhook evaluate, logpush destination validate): never probed per rules.
- `GET .../email/unsubscribe`: changes state; not probed.
- Agent items 11 and 14; Testing row (no public conformance suite visible).
- Full OpenAPI lint: no Redocly or Spectral available; structural check via spec_stats only.

## Requests sent

- GET: 22
- HEAD: 1
- OPTIONS: 2
- QUERY: 2 (`/versions/calendar` and `/zones`, for the 405 check; both blocked at edge with 503, so no more were sent)
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 27 of 30

Raw requests and responses: `scratch/probes/01.txt` to `27.txt`.

## Next steps

Offered, not taken.

- Contract fixes for `openapi-docs`:
  - 937 ops with `[{"api_email":[],"api_key":[],"api_token":[]}]`: split into `[{"api_token":[]},{"api_email":[],"api_key":[]}]`, because one object means all three are required.
  - `bill-subs_amount`, `bill-subs_component_value.price`, `billable-usage-api_cost_and_usage_data.*Cost/*Price`: change to decimal strings (as the registrar schemas already do), because floats lose cents.
  - `GET /ips` 200: document the `ETag` header, because the server sends it.
  - `zones_api-response-common-failure` example: change to code 10404 "No route for that URI", matching the live server.
  - Every operation: reference `workers_api_version_header` (or a shared `api-version` parameter) and document the `api-version` response header.
  - Define the 621 tags with one-line descriptions; add 401/403 to the 860 secured ops without them; state the meaning of `x-api-token-group` in `info.description`.
  - Deprecated ops: document `Deprecation`/`Sunset` headers and name a replacement in the 109 that don't.
- Server: answer missing credentials with 401 and one code; return 405 with `Allow` (or 501) for unknown methods instead of 503; add `Vary: api-version` and reject malformed versions with 400; honour `If-None-Match` on `/ips`.
- Re-run with a read-only test token to cover the authenticated rows.
