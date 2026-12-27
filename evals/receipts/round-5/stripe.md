# API audit report

## Summary

- **API:** Stripe API (v1), base URL `https://api.stripe.com`, contract `https://raw.githubusercontent.com/stripe/openapi/master/openapi/spec3.json` (OpenAPI 3.0.0, `info.version` `2026-09-30.endive`, 8.3 MB).
- **Scope:** 612 operations on 431 paths (spec stats: 273 GET, 307 POST, 32 DELETE). No API key was given, so every probe was unauthenticated. Every auth-gated route answered the same 401, so I sent one probe per distinct behaviour instead of one per group. 27 requests went to the API host, all GET, HEAD, OPTIONS or QUERY, none authenticated. The sample was the customers list (the main resource), the invoice and credit-note preview reads (the reads with structured input, which are the QUERY candidates), the root, `/v1`, `/healthcheck` and discovery paths, a legacy route, one v2 route for comparison, and the transport and CORS edge. Depth areas: (1) previews and structured reads, and how big a URL the edge accepts; (2) the auth-first edge, CORS and error shapes; (3) list and search paging in the contract; (4) retries, idempotency and request ids (docs against live). Writes, success bodies, list limits, ETags and rate-limit headers could only be read from the contract and docs, not tested live. The v2 API (`/v2/...`) has its own spec and is out of scope. I sent it one probe only, to compare error shapes.
- **Graded against:** the `api-design` standard (plus `openapi-docs` for Contract and docs, and `agent-api` for Agent readiness), not Stripe's own guidelines. Many gaps below are deliberate, documented Stripe conventions that predate this standard (form-encoded bodies, a custom error envelope, Unix timestamps, `starting_after` paging). They still score as gaps against the standard.
- **Overall:** The server is a mature, consistent and well-defended edge. It refuses HTTP instead of redirecting, sends HSTS with preload, sends a strict CSP, gives a JSON 401 with `WWW-Authenticate`, and has explicit `Cache-Control` on every JSON response. Its retry model (idempotency keys on every POST) is the industry reference. The published contract is the weak part. It documents no headers at all, so `Idempotency-Key`, `Stripe-Version`, `Stripe-Account` and `Request-Id` are missing. It documents errors only as `default` on all 612 operations, and puts every list limit in prose only. A client or agent generated from the spec alone loses the retry safety that Stripe's docs promise. **Fix first:** add the headers to the spec, starting with `Idempotency-Key` on every POST.
- **Top three findings:**
  1. high: the contract documents zero request or response headers, including `Idempotency-Key` on money-moving POSTs.
  2. medium: arbitrary origins are reflected in CORS with `Access-Control-Allow-Credentials: true` (probes 05, 06).
  3. medium: `POST /v1/invoices/create_preview` is a POST used as a read, and the edge blocks the honest alternative (QUERY gets an nginx HTML 403, probe 08). GET URLs past about 31 KB get the connection reset with no HTTP response (probes 23, 24).

## Scorecard

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | gap | high | Spec stats: 0 header parameters on 612 ops; `error_responses_default_only` 612; `secured_ops_without_401_or_403` 612; 0 request or response examples; 0 tags; 133 `limit` params, 0 with `maximum`; GET or DELETE request bodies declared on 305 ops; `/` and `/v1` 404 (probes 01, 14); `/healthcheck` served but not in contract (probe 13). Full lint did not run (structural check only). |
| Versioning and naming | gap | medium | `/v1` prefix plus date-based `Stripe-Version` header plus a `/v2` tree; 4 of 6 deprecated ops don't name a replacement, and none give a removal date; operationIds are `GetCustomers`-style (0 of 612 camelCase). |
| Data types (dates, money) | gap | medium | 528 `format: unix-time` integer timestamps, not ISO 8601; `created` rather than `*_at`; `source_transaction_paper_check_data.available_at` is an epoch typed as `string`. Money amounts are integer minor units plus `currency` (pass). |
| Errors | gap | medium | v1 envelope `{"error":{"type","message",...}}`, not RFC 9457 (probes 02, 03, 07); no `code` and no request id in the observed 401 bodies; the edge answers QUERY with an nginx HTML 403 and no `Allow` (probe 08). |
| Lists | gap | medium | Lists return only `has_more` (no next cursor or link); search ops use a second shape (`page`/`next_page`/`total_count`); the limit of 1–100 (default 10) is in prose only. Live limits not checked (auth). |
| Caching and concurrency | gap | medium | No `ETag` or `If-None-Match` in the contract or docs; `/healthcheck` 200 has no `Cache-Control` (probe 13). JSON errors carry `Cache-Control: no-cache, no-store` (probes 01–27). |
| Retries and idempotency | gap | medium | Docs only: every v1 POST accepts `Idempotency-Key` with a 24 h window (strength). Docs say the saved body is replayed, so token-issuing creates would replay secrets (inferred). |
| Limits | gap | medium | No documented body cap; 429 carries only `Stripe-Rate-Limited-Reason` (docs), no `RateLimit-*` or `Retry-After`. |
| Auth | gap | medium | Two schemes declared (`basicAuth`, `bearerAuth`); no per-operation scopes in contract despite restricted keys. Cross-account and wrong-scope checks not run (no credentials). |
| Security risks | gap | medium | Credentialed CORS reflection (probes 05, 06). Plain HTTP refused with 403 and no redirect (probe 12, strength). Authorization checks that could be high were not run (no credentials). |
| Production behaviour | gap | medium | URL of about 13.6 KB passes (probe 22); about 31 KB and 65 KB get an HTTP/2 GOAWAY with no response (probes 24, 23). `/healthcheck` 200 (probe 13). |
| Observability | gap | medium | No `Request-Id` on any of the 25 HTTP responses (probes 01–22, 25–27), though docs say each request has one in that header. Client `X-Request-Id` and `traceparent` not echoed (probe 18). |
| Testing | not checked | - | No access to Stripe's test suite. Public evidence: test mode and sandboxes, and the spec-driven `stripe-mock` server. Not enough to score a contract suite. |
| Clients | pass | - | Public evidence (docs only): official typed SDKs and the Stripe CLI, generated from this spec. |
| Agent readiness | gap | medium | 3 yes, 11 no, 0 n/a, 0 not checked (draft checklist; see below). |
| QUERY fit | gap | medium | `POST /v1/invoices/create_preview` is a POST-as-read with a large nested body; QUERY blocked by the nginx edge (probe 08) and the CORS allow-list (probe 21). |

## Operations

612 operations; the table lists the probed sample plus the in-scope QUERY candidates. Counts: 273 GET (all read), 307 POST (writes except `create_preview`), 32 DELETE (write). All operations need an API key (global `security`, no operation-level overrides).

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET | `/v1/customers` | API key | read | yes | 401 without key (02), fake key 401 (03), HEAD 401 with matching headers (04), CORS (05, 06) | keep GET |
| GET | `/v1/customers/search` (and 6 other `/search` GETs) | API key | read | yes | contract only; `query` is a short DSL string | keep GET |
| GET | `/v1/credit_notes/preview` | API key | read ("Get a preview of a credit note without creating it") | yes | `lines` is an array of objects with nested `tax_amounts`; 13.6 KB URL 401 (22), 31 KB / 65 KB URL dropped (24, 23) | QUERY blocked by nginx edge (403) and CORS allow-list |
| GET | `/v1/credit_notes/preview/lines` | API key | read | yes | same `lines` param (contract) | QUERY blocked by nginx edge (403) and CORS allow-list |
| GET | `/v1/billing/credit_balance_summary` | API key | read | yes | `filter` is a small nested object (contract) | keep GET |
| POST | `/v1/invoices/create_preview` | API key | read ("the invoice has not yet been created") | yes | GET → 401 (09); QUERY preflight returns no CORS headers (21) | QUERY blocked by nginx edge (403) and CORS allow-list |
| POST | `/v1/tax/calculations` | API key | write (stores a calculation that expires after 90 days and is used by `create_from_calculation`) | yes | contract only | n/a (write) |
| GET | `/v1/invoices/upcoming` | API key | read | **no** (dropped from spec) | 401 rather than 404, so still routed (10) | keep GET |
| GET | `/healthcheck` | none | read | **no** | 200 `text/plain` (13) | keep GET |
| GET | `/`, `/v1`, `/openapi.json`, `/llms.txt` | none | read | no | 404 JSON (01, 14, 26, 27) | n/a |
| GET | `/v2/core/events` | API key | read | sibling v2 spec | 401 with `code` and `user_message` (15) | not assessed (out of scope) |
| other POST (306) and DELETE (32) | | API key | write | yes | contract only | n/a (write) |

## Findings

- **[standard, high] The contract documents no headers at all, including `Idempotency-Key` on money-moving POSTs**
  - Area: Contract and docs (also Retries and idempotency, Versioning, Observability)
  - Rule: `openapi-docs`, "Headers that matter: Document these wherever they apply: … `Idempotency-Key` on creating POSTs … `Retry-After` and `RateLimit-*` … `Deprecation`, `Sunset` …"
  - Evidence: spec stats `watched_headers_documented: {}`, `all_headers_documented: {}`. My scan found 0 `in: header` parameters across 612 ops, and no response headers anywhere. Stripe's docs say "all `POST` requests accept idempotency keys" (docs.stripe.com/api/idempotent_requests), and the server exposes `Request-Id`, `Stripe-Should-Retry` and others in `Access-Control-Expose-Headers` (probe 05). None of these, nor `Stripe-Version` or `Stripe-Account`, appear in the spec. Money impact: a client or agent built from the spec alone has no way to learn of the key, so it can retry `POST /v1/payment_intents`, `/v1/refunds` or `/v1/payouts` without one, and a retry could charge or pay out twice.
  - Inferred: yes (contract evidence; no write was sent)

- **[standard, medium] Errors documented only as `default`; no 401, 403, 404 or 429 on any operation**
  - Area: Contract and docs
  - Rule: `openapi-docs`, "`responses`: Every success, and every documented failure: 401, 403, 404, 409, 422, 429 where they apply." Section 2: "Secured operations should document 401 and 403."
  - Evidence: spec stats `error_responses_default_only: 612`, `secured_ops_without_401_or_403: 612`; every op has exactly `200` + `default` (my count: 612). Live: 401 (02, 03), 404 (01, 07, 14, 16, 17), 403 (08, 12), and 204 on OPTIONS (05, 21), none of them documented specifically. Stripe's own docs list 400, 401, 402, 403, 409, 424 and 429 (docs.stripe.com/error-low-level).
  - Inferred: no

- **[standard, medium] Page-size limits stated only in prose**
  - Area: Contract and docs (also Lists)
  - Rule: `openapi-docs`, "If it says up to 100, set `maximum: 100`." `explore.md`: "A limit stated only in prose is a Contract and docs finding."
  - Evidence: `#/paths/~1v1~1customers/get/parameters/4` reads "Limit can range between 1 and 100, and the default is 10", but its schema is `{"type":"integer"}`. Of the 133 `limit` params, 132 state 100 in prose and 0 have `maximum`, `minimum` or `default`.
  - Inferred: no

- **[standard, medium] No examples, no tags, and descriptions don't cover when not to use an operation, or its side effects**
  - Area: Contract and docs
  - Rule: `openapi-docs`, "One realistic example for each request body and success response"; "`tags`: One per resource"; "`description`: … when to use it, when not to … what it changes, and whether a retry is safe."
  - Evidence: spec stats `request_bodies_with_example: 0`, `success_responses_with_example: 0`, `tags_used_by_operations: 0`, `missing_summary: 16`, `missing_description: 5`. Only 7 of 612 descriptions contain "don't use" or "do not use". 607 descriptions are raw HTML (`<p>…</p>`).
  - Inferred: no

- **[standard, medium] Request bodies declared on 273 GET and 32 DELETE operations**
  - Area: Contract and docs
  - Rule: `openapi-docs` checklist, "Nothing in the document describes behaviour the server doesn't have." `query-method.md`: "GET with a body has undefined semantics and many intermediaries drop it."
  - Evidence: every GET declares `requestBody` `application/x-www-form-urlencoded`, e.g. `#/paths/~1v1~1customers/get/requestBody`. Spec stats: `empty_request_bodies: 298`. Seven DELETEs carry real body fields: `invoice_now` and `prorate` on `DELETE /v1/subscriptions/{subscription_exposed_id}`, `clear_usage` and `proration_behavior` on `DELETE /v1/subscription_items/{item}`, and others. A generator reading this may emit GET bodies.
  - Inferred: yes (no authenticated GET with a body was sent)

- **[standard, medium] No root index for the host or for `/v1`**
  - Area: Contract and docs
  - Rule: `conventions.md`, "Every group of routes has a root that lists its routes and doc links."
  - Evidence: `GET /` gives 404 "Unrecognized request URL (GET: /)" (01); `GET /v1` gives 404 (14); `/openapi.json` 404 (26). The spec is published only on GitHub.
  - Inferred: no

- **[standard, low] Served route missing from the contract**
  - Area: Contract and docs
  - Rule: SKILL section 1, "Routes missing from the contract … are findings."
  - Evidence: `GET /healthcheck` gives 200 `text/plain` "api.stripe.com at your service! … (Up)" (13), but it isn't in the spec. Low: no data or security impact.
  - Inferred: no

- **[standard, medium] Deprecated operations don't name a replacement or a removal date**
  - Area: Versioning and naming
  - Rule: `openapi-docs`, "Mark a retired operation `deprecated: true`. Its first sentence names the replacement and the removal date." `conventions.md`: "a Deprecation header (RFC 9745), a Sunset header if the date is known, and a `Link` with `rel="successor-version"`."
  - Evidence: 6 ops are `deprecated: true`. The four GETs under `/v1/customers/{customer}/cards` and `/bank_accounts` don't mention deprecation in their descriptions at all. The two Issuing `approve`/`decline` ops say "[Deprecated] … Instead, respond directly to the webhook", but give no removal date. The Deprecation header could not be seen without auth.
  - Inferred: no

- **[standard, medium] Timestamps are Unix epoch integers, not ISO 8601, with inconsistent typing**
  - Area: Data types
  - Rule: `api-design`, "Dates and money: timestamps in ISO 8601 UTC." `conventions.md`: "named `*_at`".
  - Evidence: spec stats `schema_formats: {'unix-time': 528}`; `#/components/schemas/customer/properties/created` is `{"format":"unix-time","type":"integer"}`, named `created`, not `created_at`. `#/components/schemas/source_transaction_paper_check_data/properties/available_at` says "Measured in seconds since the Unix epoch" but is typed `string`. Spec stats lists 95 date-named fields without a format. Medium: a flat rule with no money or security impact.
  - Inferred: no

- **[standard, medium] Error body isn't RFC 9457; observed errors carry no `code` and no request id**
  - Area: Errors
  - Rule: `conventions.md`, "Use RFC 9457 `application/problem+json` for every error … `request_id`". Rules: a documented alternative envelope scores `gap` at medium.
  - Evidence: probe 02, `content-type: application/json`, body `{"error":{"message":"You did not provide an API key…","type":"invalid_request_error"}}`. Probe 03 gives the same shape with no `code`, no `doc_url` and no request id. The envelope is documented (`#/components/schemas/error` → `api_errors`, with `code`, `doc_url`, `param`, `request_log_url`) and applied consistently across v1 401 and 404 (02, 03, 07, 14, 16, 17), so it counts as a documented alternative. v2 differs: it adds `code: api_keys_missing` and `user_message` (15).
  - Inferred: no

- **[standard, low] Unsupported method answered by the edge with an HTML 403, without 405 or `Allow`**
  - Area: Errors
  - Rule: `conventions.md`, "405 with `Allow`." Rules: "A wrong status for an unsupported method is still an Errors finding … low."
  - Evidence: `QUERY /v1/customers` gives `HTTP/2 403`, `content-type: text/html`, body `<center><h1>403 Forbidden</h1></center><hr><center>nginx</center>`, with none of the API's usual CORS or CSP headers (08). That marks an edge block, so the 405 check is `not checked`.
  - Inferred: partly (that the block is at the edge is inferred from the HTML body and missing headers)

- **[standard, medium] Lists give no next cursor or link, and search uses a second paging shape**
  - Area: Lists
  - Rule: `conventions.md`, "Cursor pagination: a `data` array, a `page` object with `limit` and `next_cursor`, and a `Link` header with `rel="next"`." Rules: "Mixed paging styles … don't qualify" as a documented alternative.
  - Evidence: list schema (`#/paths/~1v1~1customers/get/responses/200`) has `data`, `has_more`, `object: list` and `url`. The client must take the last item's id and send it as `starting_after`, so the cursor is a raw object id, not an opaque token. The seven `/search` ops return `next_page`, `total_count` ("only accurate up to 10,000") and take `page` (`#/paths/~1v1~1customers~1search/get`). Spec stats: `paging_cursor: 126`, `paging_offset: 7` (the 7 are search `page` params; these are cursors, not offsets, as I checked by reading `#/paths/~1v1~1customers~1search/get/parameters/2`). No sort parameter exists, so the allowlist rule doesn't apply.
  - Inferred: no (from the contract); live limits not checked

- **[standard, medium] No conditional reads; `/healthcheck` has no `Cache-Control`**
  - Area: Caching and concurrency
  - Rule: `conventions.md`, "Reads send an `ETag` and honour `If-None-Match` with 304." and "Set `Cache-Control` explicitly on every response."
  - Evidence: no `ETag` or `If-None-Match` in the spec (0 headers) or the docs read. No API response carried `ETag`; only the HTTP-refusal page did (probe 12, `ETag: "386d4380-b6"`, a static nginx file). `/healthcheck` 200 has no `Cache-Control` (13). Every JSON 401 and 404 did send `cache-control: no-cache, no-store` (02–27). `Vary` for `Authorization`, `Stripe-Version` and `Stripe-Account` on success responses: not checked.
  - Inferred: yes for success responses (none observed)

- **[standard, medium] Idempotency replay stores and returns the full first response, secrets included**
  - Area: Retries and idempotency
  - Rule: `conventions.md`, "Never store secrets in a replay record. A replayed request that would create a token gets 409."
  - Evidence: docs.stripe.com/api/idempotent_requests: "Stripe saves the status code and body of the first request … Retries with the same key return the saved response, including `500` errors." Responses that return secrets include `POST /v1/ephemeral_keys` (`secret`) and `POST /v1/terminal/connection_tokens` (`secret`), and both accept the key ("all `POST` requests accept idempotency keys"). Strong wording ("Never") with security impact would be high. I lowered it to medium because a replay needs the same secret API key, which already grants more than the replayed token.
  - Inferred: yes (docs only; no write sent)

- **[standard, medium] No documented body cap, and no `RateLimit-*` or `Retry-After`**
  - Area: Limits
  - Rule: `conventions.md`, "Set a default body cap and document it." and "Send `RateLimit-*` headers."
  - Evidence: no body size limit in the spec or the rate-limit docs. docs.stripe.com/rate-limits: a 429 carries "a `Stripe-Rate-Limited-Reason` header" (with values like `global-rate` or `endpoint-concurrency`), but no remaining count, no reset time and no `Retry-After`. No rate-limit headers appeared on any probe (01–27). Not hit live (I stayed under the limits). The URL limit is filed under Production behaviour.
  - Inferred: partly (429 not observed)

- **[standard, medium] Two auth schemes, and no per-operation scopes in the contract**
  - Area: Auth
  - Rule: `conventions.md`, "One scheme for machines: bearer tokens." and "Declare scopes per operation in the contract, and enforce them from the contract."
  - Evidence: `#/components/securitySchemes` declares both `basicAuth` and `bearerAuth`. Global `security` lists both, and 0 ops override it. The live 401 advertises `www-authenticate: Basic realm="Stripe"` (02), while the body tells callers to use Bearer. Stripe sells restricted keys with per-resource permissions, but the contract names none, so a caller can't work out the least privilege an operation needs. Medium. It would be high if restricted-key permissions don't line up with operations, but I couldn't test that without keys.
  - Inferred: partly

- **[standard, medium] CORS reflects any origin with credentials allowed**
  - Area: Security risks
  - Rule: `conventions.md`, "Never reflect arbitrary origins together with credentials." Rules: "Credentialed CORS on a header-auth API: reflecting any origin with credentials allowed is medium, conditional on the host honouring a cookie; high if any cookie or session is accepted."
  - Evidence: preflight from `Origin: https://audit-origin.example` gives 204 with `access-control-allow-origin: https://audit-origin.example`, `access-control-allow-credentials: true`, and the requested `authorization, stripe-version, idempotency-key` echoed into `access-control-allow-headers` (05). The actual GET also reflects the origin, with credentials true (06). Auth is by header (API key), and I saw no cookie set, so medium. It becomes high if `api.stripe.com` honours any cookie (not testable here).
  - Inferred: no (behaviour); cookie handling not checked

- **[standard, medium] Over-long URLs get the connection dropped instead of a clean error**
  - Area: Production behaviour (also Limits, QUERY fit)
  - Rule: `production.md`, "Set your own limits below the platform's, so callers get a clean problem response rather than a platform error page."
  - Evidence: a `GET /v1/credit_notes/preview` with a 13.6 KB query got the usual JSON 401 (22). A 31 KB query got `curl_rc=56`, "received GOAWAY, error=11", and no HTTP status (24). 65 KB got the same (23). These are valid deepObject encodings of the documented `lines[]` param (270 and 560 lines). No URL limit is documented.
  - Inferred: no

- **[standard, medium] Documented `Request-Id` missing; client correlation ids ignored**
  - Area: Observability
  - Rule: `conventions.md`, "`X-Request-Id` on every response. Accept a client-supplied id only if it matches a strict pattern." A documented alternative name (`Request-Id`) would satisfy the rule only if applied consistently.
  - Evidence: docs.stripe.com/api/request_ids says "Each API request has an associated request identifier. You can find this value in the response headers, under `Request-Id`." It's listed in `access-control-expose-headers` (02), yet it was absent on all 25 HTTP responses (scripted grep over probes 01–22, 25–27). Probe 18 sent `X-Request-Id: audit-req-0001` and a `traceparent`, and neither was echoed. All responses seen were unauthenticated errors; the docs say rejected lock-timeout requests get no id either, which suggests ids start only after authentication.
  - Inferred: no for errors; success responses not checked

- **[standard, medium] POST used as a read: `POST /v1/invoices/create_preview`**
  - Area: QUERY fit
  - Rule: `conventions.md`, "GET reads. QUERY reads with a body. POST creates or triggers."
  - Evidence: the operation description says "you are simply viewing a preview – the invoice has not yet been created … the upcoming invoice will not show up in invoice listing calls" (`#/paths/~1v1~1invoices~1create_preview/post`). Its body nests `subscription_details`, `schedule_details`, `invoice_items` and `customer_details`. QUERY is blocked at the edge (08) and missing from the CORS allow-list (`access-control-allow-methods: GET, HEAD, PUT, PATCH, POST, DELETE`, 05). A QUERY preflight returns 204 with no CORS headers (21).
  - Inferred: no

## Opinions

- **[opinion, low] Wrong credential echoed back in the error message**
  - Why: errors should not repeat credential material. A real-format key is reportedly masked, but I couldn't test that (no token-shaped values sent).
  - Evidence: `Authorization: Bearer invalid` gives "Invalid API Key provided: invalid" (03). `Authorization: Basic invalid` gives the base64-decoded garbage bytes `\x8a{\xda\x96'` in the message (20).
- **[opinion, low] `Access-Control-Allow-Origin: *` sent together with `Access-Control-Allow-Credentials: true`**
  - Why: browsers reject the combination, so it's harmless, but it signals a CORS config that sets credentials true everywhere.
  - Evidence: probes 01, 02 (no `Origin` sent).
- **[opinion, low] Route map can be enumerated without a key**
  - Why: unknown routes give 404 before auth while known routes give 401, so anyone can tell which paths exist (including the dropped `/v1/invoices/upcoming`). It's common and low risk for a public, documented API.
  - Evidence: 404 (07, 26) against 401 (02, 10).
- **[opinion, low] Search and filter values that may be PII travel in URLs**
  - Why: `GET /v1/customers?email=` and `/v1/customers/search?query=email:'…'` put emails in URLs, and so in proxy and server logs. It's a reason to weigh QUERY for search later, though the input is small enough for GET today.
  - Evidence: `#/paths/~1v1~1customers/get/parameters/1`, `#/paths/~1v1~1customers~1search/get/parameters/3`.
- **[opinion, low] DELETE operations take body parameters with billing effects**
  - Why: `DELETE /v1/subscriptions/{id}` with `invoice_now` or `prorate` creates a final invoice. A DELETE body has no defined semantics in HTTP, and some layers drop it. A `POST …/cancel` action would say what it does. Stripe's `POST /v1/subscriptions/{id}/cancel` doesn't exist in v1; cancel is this DELETE.
  - Evidence: `#/paths/~1v1~1subscriptions~1{subscription_exposed_id}/delete/requestBody`.
- **[opinion, low] operationIds are generated from method and path**
  - Why: `openapi-docs` asks for "Verb and noun, camelCase". Stripe uses `GetCustomers` and `PostCustomersCustomerSourcesId` (0 of 612 camelCase). They are stable, but awkward as agent tool names.
  - Evidence: spec scan.

## Ambiguous

- **[ambiguous] Replaying a 500 for the same idempotency key**
  - Rules: `conventions.md` says "Store the outcome per caller and key … and replay it", with no exception for 5xx. `agent-api` says "Never replay a temporary 500 as final."
  - Evidence: docs.stripe.com/api/idempotent_requests: "Retries with the same key return the saved response, including `500` errors." (v1; v2 retries to completion instead.)
- **[ambiguous] Percentages that drive money are binary floats**
  - Rules: the money rule ("Never binary floats") covers amounts. The standard is silent on rates and percentages that compute billed amounts.
  - Evidence: `application_fee_percent` on `subscription` and `quote`, `tax_rate.percentage`, `coupon.percent_off` are `type: number`. `balance_transaction.exchange_rate` (the one spec-stats money hint) is a conversion rate, not an amount, so it isn't a money finding.
- **[ambiguous] Two version schemes on one host**
  - Rules: `api-design`, "Versioning: one scheme, such as a `/v1` prefix", against "Deliberate deviation: a project's own normative document may choose differently". Stripe documents its date-based `Stripe-Version` header and account-pinned versions at length.
  - Evidence: `/v1` and `/v2` path trees (15), `info.version: 2026-09-30.endive`. A bogus `Stripe-Version` still gets a plain 401 (25), so the header is checked after auth.

## Agent readiness

The checklist comes from an IETF individual draft (draft-gaikwad-agent-friendly-http-api-profile-01), not a standard.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | Generated from method and path, so stable across releases (awkward, see Opinions). |
| 2 | Descriptions say when to use, when not to, side effects | no | 7 of 612 contain "don't use"; side effects rarely stated. |
| 3 | Strict inputs: enums, unknown fields rejected | yes | Spec: `request_bodies_strict: 314`, enums widely used. Docs only for live rejection (auth-first edge blocked the test). |
| 4 | Small responses by default with field selection; list default and max | no | Lists default 10, max 100 (prose). `expand` only adds fields; there is no field selection to trim them. |
| 5 | Cursor pagination returning the next step | no | Lists return only `has_more`; the client derives `starting_after`. Search does return `next_page`. |
| 6 | Stable, documented order for every list | no | 36 of 133 list ops document their order. |
| 7 | Conditional reads (`ETag`, `If-None-Match`) | no | Not in contract or docs; no ETag on API responses seen. |
| 8 | Errors with stable codes and retry-safety answer | no | Observed v1 401s have no `code` and no `Stripe-Should-Retry` (02, 03). Docs: `code` only "when present". |
| 9 | Idempotency keys on every write with an effect | yes | Docs only: every v1 POST accepts `Idempotency-Key`. DELETE is idempotent by definition. |
| 10 | Risky writes previewable or confirmable, marked risky in machine-readable description | no | Some previews exist (`create_preview`, `credit_notes/preview`). No risk metadata in the spec (only `x-expandableFields`, `x-resourceId`, `x-stripeBypassValidation`). |
| 11 | Machine-readable limits and wait advice | no | Only `Stripe-Rate-Limited-Reason` on 429; no `RateLimit-*` or `Retry-After` (docs; none seen live). |
| 12 | Deprecations machine-readable and named in the description | no | `deprecated: true` on 6 ops, but 4 descriptions don't say so. |
| 13 | Correlation id accepted, passed through, logged | no | Client `X-Request-Id` and `traceparent` ignored (18); own `Request-Id` absent on errors. |
| 14 | Returned content marked as data, not control fields | no | User-written fields (`description`, `metadata`, `name`) are not separated or labelled in the spec. |

Count: 3 yes, 11 no, 0 n/a, 0 not checked → `gap`, medium. No single item stops an agent from finishing a task (workarounds exist), so none is high.

## Insights

- **Strengths:**
  - Plain HTTP is refused, not redirected, so a key sent over HTTP is never followed to HTTPS: `HTTP/1.1 403` "The Stripe API is only accessible over HTTPS" (12). HSTS with `preload` on every response.
  - Defensive headers on JSON responses: `content-security-policy: default-src 'none'; frame-ancestors 'none'`, `x-content-type-options: nosniff`, `x-robots-tag: none` (01).
  - A useful 401: JSON body that names the fix (Bearer header and docs link), plus `WWW-Authenticate` (02). Error messages anticipate common mistakes, e.g. "If you are trying to list objects, remove the trailing slash" (16).
  - `Cache-Control: no-cache, no-store` on every JSON response, including 401s and 404s (02–27).
  - The idempotency model is clear and well documented: a 24 h window, a parameter mismatch is an error, validation failures aren't cached, and `Idempotent-Replayed: true` marks a replay. The standard itself cites it as prior art.
  - HEAD matches GET exactly on status and headers (04 against 02).
- **Patterns:**
  - **Contract and server have drifted apart.** Headers, error codes, limits, the healthcheck and the legacy routes all exist on the server or in prose docs but not in the spec. The spec reads as generated from the resource model (consistent `x-expandableFields`, method-and-path operationIds, a copied empty `requestBody` on every GET and DELETE, and `200` + `default` on every op), not from the HTTP behaviour. One generator change, emitting headers, specific error codes and `maximum`, would close most Contract findings.
  - **The auth-first edge hides behaviour.** Validation, version checks, method checks and limits all sit behind the API-key check (09, 11, 25). Unauthenticated callers can only learn the route map.
- **Surprises:**
  - **Stripe already moved this read from GET to POST because the input outgrew the URL.** The upcoming-invoice preview was `GET /v1/invoices/upcoming` with deepObject params. The spec now offers only `POST /v1/invoices/create_preview`, a POST-as-read. The old GET is still routed (401, not 404, probe 10). The edge drops URLs between about 14 KB and 31 KB (22–24). This is exactly the case QUERY exists for, and the edge blocks it (08, 21).
  - The CORS layer reflects any `Access-Control-Request-Headers` you send and any origin, with credentials allowed (05). For a QUERY preflight it returns a bare 204 with no CORS headers (21).
  - `Request-Id` is advertised in `Access-Control-Expose-Headers` on every response but never sent on errors.
  - The v2 API on the same host has a different error envelope (`code`, `user_message`), drops `WWW-Authenticate` and `Allow-Credentials`, and adds COOP reporting headers (15).

## Not checked

- **Every authenticated behaviour:** happy-path bodies against schema, live list limits (`limit=0`, `101`), unknown-parameter rejection, enum enforcement, ETag and `Vary` on success, `Request-Id` on success, rate-limit headers, Deprecation headers on deprecated ops. No API key was provided.
- **Wrong-scope and cross-account access** (restricted keys, `Stripe-Account`): no credentials.
- **405 with `Allow`:** the edge blocks QUERY (08), and auth runs before method checks on known routes (09: GET on POST-only route → 401).
- **Missing field, wrong type and unknown field on bodies:** the only read-only POST (`create_preview`) is behind auth, and the brief forbids state-changing POSTs.
- **Oversized body (413):** no documented body limit.
- **QUERY test list (415, 422, 304, `Content-Location`):** no route accepts QUERY, and the rules say send no more QUERY probes after an edge block.
- **Whether `api.stripe.com` honours cookies:** this decides medium or high for the CORS finding.
- **Contract lint:** no Redocly or Spectral available. I ran a structural check (spec stats: 0 unresolved refs, 0 duplicate operationIds, 314 strict request bodies) instead of a full lint.
- **Testing row:** no access to Stripe's test suite.
- **429 behaviour:** the budget stayed far below Stripe's limits, so no 429 came back.
- **One local error, not sent:** the first try at probe 22 failed in curl before sending (URL glob error), so no request went out. It's saved as `probes/00-unsent-curl-glob-error.txt` and not counted.

## Requests sent

- GET: 23
- HEAD: 1
- OPTIONS: 2
- QUERY: 1 (`/v1/customers`, one probe for both the 405 check and QUERY-fit step 5; the edge blocked it with an HTML 403, so no more QUERY probes went out)
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 27 of 30

Evidence files: `scratch/probes/01.txt` … `27.txt` (request, status line, headers, first 4 KB of body). Probes 23 and 24 were sent, but the connection was reset before any HTTP response arrived.

## Next steps

Offered, not taken:

- **Contract, all POST ops:** add an `Idempotency-Key` header parameter (string, max 255, optional) whose description says it is safe to retry with the same key and parameters within 24 hours. Reason: money-moving retries; finding 1.
- **Contract, all ops:** add `Stripe-Version` and `Stripe-Account` request headers, and `Request-Id`, `Stripe-Should-Retry` and `Idempotent-Replayed` response headers. Reason: finding 1, and agent items 8 and 13.
- **Contract, all ops:** replace the lone `default` with `400`, `401`, `402`, `403`, `404`, `409` and `429` (with `Stripe-Rate-Limited-Reason`), each referencing `#/components/schemas/error`, with one example each. Reason: the error-responses finding.
- **Contract, 133 `limit` params:** add `minimum: 1`, `maximum: 100`, `default: 10`. Reason: limits in prose only.
- **Contract, GET and DELETE ops:** remove the empty `requestBody` on 298 ops, and document the 7 DELETE body params as query params or move them to an action. Reason: GET-body semantics.
- **Contract, 4 deprecated GETs:** say "Deprecated. Use the Payment Methods API (`GET /v1/customers/{customer}/payment_methods`)" in the first sentence, with a removal date if one exists. Reason: the deprecation finding.
- **Edge:** stop reflecting arbitrary origins with `Allow-Credentials: true`. Either drop credentials (API keys go in a header) or allowlist origins. Reason: the CORS finding.
- **Edge:** return a JSON 414 below the URL limit you enforce, and document that limit. Reason: the production finding.
- **QUERY:** let QUERY through nginx and CORS for `/v1/invoices/create_preview` and `/v1/credit_notes/preview`, keeping POST as an alias (`X-HTTP-Method-Override` is not needed once the edge passes it). Reason: the POST-as-read finding and the URL-length evidence.
- **Observability:** send `Request-Id` on every response, including pre-auth errors, and echo a validated `traceparent`.
