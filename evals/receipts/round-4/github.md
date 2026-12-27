# API audit report

## Summary

- **API:** GitHub REST API. Base URL `https://api.github.com`. Contract: `github/rest-api-description`, file `descriptions/api.github.com/api.github.com.json` (OpenAPI 3.0.3, info.version 1.1.4), downloaded 2026-12-27.
- **Scope:** spec stats: 858 paths, **1307 operations** (675 GET, 207 POST, 200 DELETE, 144 PUT, 81 PATCH). This is a large API, so I probed a sample without credentials: discovery (`/`, `/rate_limit`), the core repository read (`repos/get`) for happy path, HEAD, conditional GET, CORS, Accept and version headers, one list in depth (`issues/list-for-repo`: limits, enums, formats, cursor), search (`search/repos`), since-paging (`users/list`), public events, gists, commits, deprecated routes (`dependency-graph/export-sbom`, `teams/get-legacy`, `classrooms`), one read-only render POST (`markdown/render`, invalid bodies only), auth-gated `/user`, and unknown routes. Depth areas: (1) core repo resource and versioning, (2) lists and paging, (3) search, (4) deprecation, (5) the contract against the live surface. All other operations were only read in the spec. 39 requests sent (probe files `01`–`39` in `scratch/probes/`). The core quota went from 60 to 28 remaining, and I never hit a 429.
- **Graded against:** the `api-design` standard (plus `openapi-docs` for Contract and docs), not GitHub's own guidelines. Several rows fail because GitHub uses its own documented conventions (error envelope, `X-RateLimit-*`, page-number paging). Under the skill's rules, those count as gaps at medium.
- **Overall:** The runtime is mature and consistent where it matters most to clients. Every response carries rate-limit headers that name their bucket, a request id, `ETag` and `304` work, CORS is deliberate, deprecations send `Deprecation` and `Sunset` headers, and a tampered cursor gets a 422 instead of a silent empty page. The contract is the weak side. It declares **no security schemes at all** and **no header parameters** (so `X-GitHub-Api-Version` is missing), it misses a live route and a paging parameter the server itself puts in `Link` headers, it declares an enum the server doesn't enforce, and it types billing amounts as binary floats. Fix the contract's header and auth metadata first. Right after that, add `X-GitHub-Api-Version` to `Vary`: version-dependent bodies are currently served as `Cache-Control: public` without it.
- **Top three findings:**
  1. high: billing and budget money fields are `type: number` (floats) with no currency code (inferred from the contract; the routes need auth).
  2. high: none of the 124 `201` creates documents an `Idempotency-Key`. The spec mentions idempotency on 1 of 1307 operations (inferred from the contract).
  3. medium: `X-GitHub-Api-Version` changes the body and `ETag` of a `Cache-Control: public` response, but is missing from `Vary` (probes 03, 25, 26).

## Scorecard

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | 0 security schemes; 0 header params; undocumented `/repositories/{id}` (29) and `after` (13, 19); `sort` enum not enforced (17); `/markdown` 400/422 undocumented (34, 35); `per_page` max only in prose; 28 operations without a description; 42 of 379 strict bodies. No linter run, structural check only. |
| Versioning and naming | gap | medium | One version scheme (date header, echoed in `x-github-api-version-selected`, 23–26), which passes. Deprecation header not in RFC 9745 form and no `successor-version` link (33); 95 of 124 creates lack `Location`; mixed field naming (camelCase in billing); operationIds use `repos/get`, not camelCase. |
| Data types (dates, money) | gap | high | Money fields are floats: `budget.consumed_amount`, usage-report `grossAmount`/`netAmount`/`discountAmount`/`pricePerUnit` (`type: number`), with no currency field. 256 `*_at` properties lack `format: date-time`. |
| Errors | gap | medium | GitHub envelope `{message, documentation_url, status:"404"}` as `application/json`, not RFC 9457 (09, 10, 16). Wrong method gets 404, not 405 (08). Wrong request media type gets 400, not 415 (35). |
| Lists | gap | medium | Page numbers on 227 operations, cursors on 4, both on 58; bare arrays with paging in `Link` (13, 30, 37, 39). `sort=bogus` accepted (17). Default 30 and max 100, enforced by silent clamp (14, 15). Tampered cursor gets 422 (19), which passes. |
| Caching and concurrency | gap | medium | ETag and 304 work (03, 04). Errors carry no `Cache-Control` (08–12, 16, 34, 36). `Vary` misses `X-GitHub-Api-Version` (25, 26). `If-Match`: not checked (writes). |
| Retries and idempotency | gap | high | `Idempotency-Key` documented on 1 of 1307 operations, none of them the 124 creates (spec). The CORS preflight allows an `Idempotency-Key` header (06), but nothing in the spec says it is honoured. Inferred. |
| Limits | gap | medium | Rate-limit headers are present on every counted response (01–39), but named `X-RateLimit-*`, not `RateLimit-*`. Page cap 100 (14). Search depth capped at 1000 results with a clear 422 (22). Body caps: not checked (undocumented). |
| Auth | gap | medium | 401 without and with a fake bearer (11, 12). Scopes aren't declared per operation (no `securitySchemes`, no `security`). Cross-caller and wrong-scope checks: not checked (no test credential). |
| Security risks | not checked | - | Cross-caller access needs a credential. Observed only good signs: `ACAO: *` with no credentials (06), `nosniff`, CSP `default-src 'none'`, HSTS (02). No 500 provoked. |
| Production behaviour | not checked | - | No access. Observed: the edge answers QUERY with an HTML 403 before the API sees it (07); a route past its `Sunset` date still answers 200 (33). |
| Observability | gap | low | `x-github-request-id` on every response, errors included (all probes). The header is named differently from `X-Request-Id`, and a client `X-Request-Id` or `traceparent` is neither echoed nor used (26). |
| Testing | not checked | - | No access to GitHub's test suites. No public conformance suite was checked. |
| Clients | not checked | - | Official SDKs were not verified in this session. |
| Agent readiness | gap | medium | 5 yes, 9 no, 0 n/a, 0 not checked (see the table below). |
| QUERY fit | pass | - | Spec stats: 0 GETs with nested query parameters. The only read-with-body in the sample is `markdown/render`, a transform, so keep POST. The edge blocks QUERY anyway (07). |

## Operations

The table lists the probed sample (about 20 documented operations, plus discovery and negative paths). All other operations were read in the spec only (1307 in total: 675 GET, 207 POST, 200 DELETE, 144 PUT, 81 PATCH).

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET | `/` | none | read | yes (`meta/root`) | 02 | keep GET |
| GET | `/rate_limit` | none | read | yes | 01 | keep GET |
| GET | `/repos/{owner}/{repo}` | optional | read | yes (`repos/get`) | 03, 04, 25, 26, 36 | keep GET |
| HEAD | `/repos/{owner}/{repo}` | optional | read | implicit | 05 | keep GET |
| OPTIONS | `/repos/{owner}/{repo}` | none | read | no (CORS) | 06 | n/a |
| GET | `/repositories/{repository_id}` | optional | read | **no** | 29; target of the `Link` headers in 13 and 39 | keep GET |
| GET | `/repos/{owner}/{repo}/issues` | optional | read | yes (`issues/list-for-repo`) | 13–19 | keep GET |
| GET | `/repos/{owner}/{repo}/commits` | optional | read | yes | 39 | keep GET |
| GET | `/search/repositories` | optional | read | yes (`search/repos`) | 20–22 | keep GET (the `q` DSL is capped short by GitHub, so it fits a URL) |
| GET | `/users` | optional | read | yes (`users/list`) | 30 | keep GET |
| GET | `/events` | optional | read | yes | 37 | keep GET |
| GET | `/gists/public` | optional | read | yes | 38 | keep GET |
| GET | `/zen` | none | read | yes | 23, 24 | keep GET |
| GET | `/user` | required | read | yes | 11, 12 | keep GET |
| GET | `/teams/{team_id}` | required | read | yes (deprecated) | 31 | keep GET |
| GET | `/classrooms` | required | read | yes (deprecated, "no longer available as of August 28, 2026") | 32: 401, auth checked first | keep GET |
| GET | `/repos/{owner}/{repo}/dependency-graph/sbom` | optional | read | yes (deprecated) | 33 | keep GET |
| POST | `/markdown` | optional | read (render) | yes (`markdown/render`) | 34, 35 | keep POST (upload or transform) |
| GET | `/markdown` | - | - | no (POST only) | 08: 404 | - |
| QUERY | `/repos/{owner}/{repo}` | - | - | no | 07: edge HTML 403 | QUERY blocked by GitHub edge (HTML 403 "Access to this site has been restricted") |
| GET | `/no-such-route-zz9`, trailing slash, upper-case path | - | - | no | 10, 27, 28: 404 | - |
| — | 1285 other operations (writes and auth-gated reads) | mostly required | 632 writes | yes | spec only | writes: n/a (write) |

## Findings

- **[standard, high] Billing money fields are binary floats with no currency**
  - Area: Data types
  - Rule: `conventions.md` Data: "Money as integer minor units plus a currency code, or as decimal strings. Never binary floats." The impact is on stored billing records and budgets.
  - Evidence: `#/components/schemas/budget/properties/consumed_amount` is `type: number`. `#/components/schemas/billing-usage-report/properties/usageItems/items/properties/{pricePerUnit,grossAmount,discountAmount,netAmount}` are `type: number`, and so are the same fields in 7 sibling report schemas. Spec stats: `money_like_number_fields: 31`. `budget/properties/budget_amount` is an integer with no unit or currency field. `/agents/.../tasks/{task_id}` `usage.amount` is `format: double` (it may be usage units rather than money, so I treat it as an opinion).
  - Inferred: yes (contract only; billing routes need auth)

- **[standard, high] Creating POSTs don't document `Idempotency-Key`**
  - Area: Retries and idempotency
  - Rule: `conventions.md` Retries: "Creating POSTs accept `Idempotency-Key`." The `api-design` shared rules say "Say whether a retry is safe." Under `rules.md` ("a create with no idempotency key"), contract-only evidence can make this high. A retried `issues/create` duplicates an issue and its notifications (its description says "This endpoint triggers notifications").
  - Evidence: spec: 124 operations return `201`; only `agent-automations/create-repo-automation-tag` mentions idempotency. Live: the CORS preflight lists `Idempotency-Key` in `access-control-allow-headers` (06), so some support may exist undocumented.
  - Inferred: yes

- **[standard, medium] `Vary` omits `X-GitHub-Api-Version` on cacheable, version-dependent responses**
  - Area: Caching and concurrency
  - Rule: `conventions.md` Caching: "Send `Vary` for every request header that changes the response."
  - Evidence: `GET /repos/octocat/Hello-World` with version 2022-11-28 gives a body of 5107 bytes, `ETag W/"f0902…"` (25). With version 2026-03-10 it gives 5085 bytes, `ETag W/"ad13c…"` (26). Both send `cache-control: public, max-age=60, s-maxage=60` and `vary: Accept,Accept-Encoding, Accept, X-Requested-With`. This becomes high if a shared cache sits between clients that send different versions: it would serve one version's body to the other.
  - Inferred: no

- **[standard, medium] Contract declares no security schemes or per-operation scopes**
  - Area: Contract and docs (also Auth)
  - Rule: `openapi-docs` "Every operation": "`security` | The scheme and scopes this operation needs." `conventions.md` Auth: "Declare scopes per operation in the contract." `rules.md`: some routes need auth but the spec declares no schemes.
  - Evidence: spec stats `security_scheme_types: []`, `global_security: False`, `operation_level_security: 0`. Live: `GET /user` gives 401 "Requires authentication" (11), and 401 "Bad credentials" with `Bearer invalid` (12). Side effect: spec stats reports `secured_ops_without_401_or_403: 0` only because nothing is marked as secured (214 operations do document 401).
  - Inferred: no

- **[standard, medium] Live surface the contract doesn't describe**
  - Area: Contract and docs
  - Rule: `openapi-docs` checklist: "Nothing in the document describes behaviour the server doesn't have." `discovery.md`: "A route that exists only in code is a finding." `openapi-docs` headers section: document version and other headers "wherever they apply".
  - Evidence: (a) `GET /repositories/1296269` gives 200 with the same ETag as `repos/get` (29). The spec has only `/repositories` (list), yet `Link` headers send clients to `/repositories/1296269/issues…` (13) and `/repositories/1296269/commits…` (39). (b) `issues/list-for-repo` declares `page` and `per_page` only, while its `Link` uses `after=<cursor>` (13) and the server validates `after` (19: 422 `field: after`). (c) The spec declares 0 header parameters, so `X-GitHub-Api-Version` is missing even though it changes responses (26). (d) The live `Deprecation`/`Sunset` headers (33) and `ETag` (03) are documented 0 times; `X-RateLimit-*` on 1 operation (spec stats).
  - Inferred: no

- **[standard, medium] Declared enum not enforced: `sort=bogus` returns 200**
  - Area: Contract and docs (also Lists)
  - Rule: `rules.md`: "A documented enum the API doesn't enforce (`sort=bogus` returns 200) is a Contract and docs finding." `conventions.md` Lists: "`sort` and `fields` are allowlisted."
  - Evidence: `issues/list-for-repo` declares `sort` enum `[created, updated, comments]`. `?sort=bogus` gives 200 with results, and the `Link` echoes `sort=bogus` (17). On the same route, `state=bogus` is rejected with 422 (16), so validation is per parameter.
  - Inferred: no

- **[standard, medium] Errors use GitHub's own envelope, not problem details**
  - Area: Errors
  - Rule: `conventions.md` Errors: "Use RFC 9457 `application/problem+json` for every error", with a stable `type` and a `request_id`. `rules.md`: a documented alternative convention scores gap at medium.
  - Evidence: 404 `{"message":"Not Found","documentation_url":"https://docs.github.com/rest","status":"404"}` as `application/json` (10); 422 adds `errors:[{resource,field,code,value}]` (16, 19, 20). `status` is a string, and there is no `type` and no request id in the body (the id is header-only). The spec declares `basic-error` and `validation-error`; `basic-error` has no `required` fields. 89 SCIM operations use a second shape, `application/scim+json` (spec stats).
  - Inferred: no

- **[standard, medium] Paging is mostly page numbers, in three styles, with no response envelope**
  - Area: Lists
  - Rule: `conventions.md` Lists: "Cursor pagination: a `data` array, a `page` object with `limit` and `next_cursor`, and a `Link` header with `rel="next"`."
  - Evidence: spec stats `paging_offset: 227, paging_cursor: 4, paging_both: 58`. Live: page-number links (37, 39), `since` id links (30), and hybrid `after=…&page=2` links (13). Bodies are bare arrays (13, 30), and search wraps results in `{total_count, incomplete_results, items}` (21). The mixed styles mean this doesn't qualify as one documented alternative convention. A `Link rel="next"` is always present, and that part passes.
  - Inferred: no

- **[standard, medium] Spec schemas disagree with their own descriptions**
  - Area: Contract and docs
  - Rule: `openapi-docs` Parameters: "If it says up to 100, set `maximum: 100`." "Request bodies set `additionalProperties: false`." "Timestamps use `format: date-time`."
  - Evidence: `#/components/parameters/per-page` says "(max 100)" but has no `maximum`; only 15 of 287 `per_page` uses set one. Spec stats `request_bodies_strict: 42` of 379. 256 `*_at` properties lack `format: date-time` (e.g. 106 `created_at`). `GET /repos/{owner}/{repo}/contents/{path}` (`repos/get-content`) declares a `requestBody` holding only response examples (a copy-paste error; spec stats `request_bodies_on_get_head_delete: 21`, the other 20 are DELETEs).
  - Inferred: no

- **[standard, medium] Undocumented error responses on `markdown/render`**
  - Area: Contract and docs
  - Rule: `openapi-docs` "Every operation": "`responses` | Every success, and every documented failure."
  - Evidence: the spec documents only `200` and `304` for `POST /markdown`. Live: 422 "Missing or invalid 'text' attribute" (34) and 400 "Problems parsing JSON" (35).
  - Inferred: no

- **[standard, medium] Descriptions don't say when not to use an operation; 28 have none**
  - Area: Contract and docs
  - Rule: `openapi-docs`: "`description` | In this order: when to use it, when not to … what it changes, and whether a retry is safe."
  - Evidence: spec stats `missing_description: 28`. Only 49 of 1307 descriptions contain "instead" or "not use". `markdown/render`'s description covers only token scopes, and a summary carries its meaning.
  - Inferred: no

- **[standard, medium] Deprecation signals are not in the standard's form**
  - Area: Versioning and naming
  - Rule: `conventions.md` Versioning: "Mark it with a Deprecation header (RFC 9745), a Sunset header if the date is known, and a `Link` with `rel="successor-version"`."
  - Evidence: `deprecation: Tue, 12 May 2026 00:00:00 GMT`. RFC 9745 defines a structured date (`@<epoch>`), not an HTTP-date. The `Link` has `rel="deprecation"` and `rel="alternate"` for the replacement, not `successor-version` (33).
  - Inferred: no

- **[standard, medium] Errors carry no `Cache-Control`**
  - Area: Caching and concurrency
  - Rule: `conventions.md` Caching: "Set `Cache-Control` explicitly on every response."
  - Evidence: no `cache-control` on 404 (08, 09, 10), 401 (11, 12), 422 (16, 34) or 415 (36). Successes send it (03, 13), and so does the search 422 (20).
  - Inferred: no

- **[standard, medium] Rate-limit headers use the `X-RateLimit-*` names**
  - Area: Limits
  - Rule: `conventions.md` Limits: "Send `RateLimit-*` headers." This is a documented, consistent alternative, so gap at medium.
  - Evidence: `x-ratelimit-limit/remaining/used/resource/reset` on every counted response (01–39). Not sent on the bad-credential 401 (12). `Retry-After` documented on 8 operations; not observed live (no 429 was hit).
  - Inferred: no

- **[standard, medium] Creates without `Location`**
  - Area: Versioning and naming (resources and methods)
  - Rule: `conventions.md` Resources: "`201 Created` with a `Location` header for creation."
  - Evidence: spec stats `creates_201: 124, creates_201_without_location: 95`.
  - Inferred: yes (contract only; no writes sent)

- **[standard, low] Wrong method returns 404, not 405 with `Allow`**
  - Area: Errors
  - Rule: `conventions.md` Errors: "405 with `Allow`."
  - Evidence: `GET /markdown` (a POST-only route) gives 404 "Not Found" (08). QUERY never reached the API (07), so this GET was the fallback check from `rules.md`.
  - Inferred: no

- **[standard, low] Wrong request media type returns 400, not 415**
  - Area: Errors
  - Rule: `conventions.md` Errors: "415 unsupported media type."
  - Evidence: `POST /markdown` with `Content-Type: text/plain` gives 400 "Problems parsing JSON" (35).
  - Inferred: no

- **[standard, low] Mixed field naming and non-standard operationIds**
  - Area: Versioning and naming
  - Rule: `conventions.md` Data: "One field-naming style everywhere." `openapi-docs`: "`operationId` | Verb and noun, camelCase."
  - Evidence: billing schemas use camelCase (`usageItems`, `grossAmount`, `pricePerUnit`); the rest use snake_case (`consumed_amount` in the same domain). All 1307 operationIds use `group/kebab-name` (e.g. `repos/get`); 0 are camelCase.
  - Inferred: no

- **[standard, low] Request id header name differs from the standard**
  - Area: Observability
  - Rule: `conventions.md` Observability: "`X-Request-Id` on every response."
  - Evidence: `x-github-request-id` on every response (all probes); `X-Request-Id: audit-corr-0001` sent in 26 was not echoed.
  - Inferred: no

## Opinions

- **[opinion, medium] An invalid API version is silently replaced by the default**
  - Why: a client that typos the version gets the wrong contract with a 200. GitHub's docs promise `410 Gone` only for versions "no longer supported" and are silent on values that never existed.
  - Evidence: `X-GitHub-Api-Version: 1999-01-01` gives 200 with `x-github-api-version-selected: 2022-11-28` (23, 25).
- **[opinion, low] `per_page` out of range is clamped silently**
  - Why: GitHub documents it ("GitHub does not return an error"), but a 422 would tell the caller.
  - Evidence: `per_page=101` gives the same ETag as `per_page=100` (13, 14); `per_page=0` gives the default 30 (15, the `Link` shows `per_page=30`).
- **[opinion, low] 401 without `WWW-Authenticate`**
  - Why: RFC 9110 expects the challenge. Generic clients can't learn the scheme.
  - Evidence: 11, 12.
- **[opinion, low] A route past its `Sunset` date still serves 200**
  - Why: harmless for clients, but `Sunset: Fri, 13 Nov 2026` is six weeks past, so the header no longer predicts behaviour.
  - Evidence: 33.
- **[opinion, low] `documentation_url` values point at legacy `/v3/...` doc paths on some routes**
  - Why: inconsistent links weaken the envelope's only "type-like" field. I didn't check whether they still resolve.
  - Evidence: 16 (`/v3/issues/#list-issues`), 20, 22, 38, against current paths in 18, 19, 34.
- **[opinion, low] `Link rel="first"` is a URI template**
  - Why: `<https://api.github.com/users{?since}>` isn't a dereferenceable link.
  - Evidence: 30.
- **[opinion, low] Possible float usage figure in agent task usage**
  - Why: `usage.amount` is `format: double`. If it is money, it belongs with the high finding.
  - Evidence: `#/paths/~1agents~1tasks~1{task_id}/get/responses/200/.../usage/properties/amount`.

## Ambiguous

- **[ambiguous] Unacceptable `Accept` gets 415, not 406**
  - Rules: `conventions.md` names 415 for unsupported media types. The standard is silent on response negotiation, and RFC 9110 uses 406 there.
  - Evidence: `Accept: application/xml` gives 415 "Unsupported 'Accept' header" (36).
- **[ambiguous] `/user` is a singular path**
  - Rules: "Collections are plural nouns". `/user` is the caller's singleton, not a collection. The standard is silent on singletons.
  - Evidence: 11.
- **[ambiguous] Date-based header versioning**
  - Rules: "One version scheme, such as a `/v1` prefix." The header scheme is one scheme and is echoed back (24), so I scored it as passing. The example suggests a path prefix.
  - Evidence: 23–26.

## Agent readiness

The checklist comes from an IETF individual draft, not a standard.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | 1307 unique operationIds, 0 duplicates (spec stats). Docs only for stability. |
| 2 | Descriptions say when to use, when not, side effects | no | 28 missing; 49 of 1307 mention an alternative. |
| 3 | Strict inputs, enums, unknown fields rejected | no | `sort=bogus` accepted (17); 42 of 379 strict bodies. |
| 4 | Small responses, field selection, list default and max | no | Default 30 and max 100 (14, 15), but no field selection; the repo object is about 5 KB (03). |
| 5 | Cursor pagination returning the next step | no | `Link rel=next` everywhere, but page numbers on 227 operations (spec stats). |
| 6 | Stable, documented order for every list | yes | Sampled lists document order (issues `sort` default `created`, `users` "in the order that they signed up", contributors by commits). Docs, sample only. |
| 7 | Conditional reads | yes | 304 on `If-None-Match` (04). |
| 8 | Stable error codes and retry advice | no | Only validation errors carry `code` (16, 19, 20); no retryable signal. |
| 9 | Idempotency keys on every write with an effect | no | 1 of 1307 operations (spec). |
| 10 | Risky writes previewable and marked | no | No dry-run or risk extension in the spec (`x-github` holds category metadata only). |
| 11 | Machine-readable limits and wait advice | yes | `x-ratelimit-*` with resource and reset on every counted response (01–39). `Retry-After` docs only (8 operations). |
| 12 | Machine-readable deprecations named in the description | yes | `Deprecation`/`Sunset` headers (33); 38 operations `deprecated: true` with notices. |
| 13 | Correlation id accepted, passed through, logged | no | GitHub sends its own id and ignores the client's (26). |
| 14 | Returned content marked as data | no | User-written text (`title`, `body`) is in plain fields (13). |

Totals: 5 yes, 9 no, 0 n/a, 0 not checked, so the row is a gap at medium.

## Insights

- **Strengths:**
  - Rate-limit headers name their bucket (`x-ratelimit-resource: core` or `search`, 01 and 22). `/rate_limit` reports every bucket and doesn't count against the quota (01).
  - Every response, errors included, carries a request id, and the CORS expose list includes it and the rate-limit headers (02, 06).
  - The server echoes the version it used in `x-github-api-version-selected` (24), so clients can detect fallback.
  - Cursors are validated: a tampered `after` gets 422 naming the field (19), not an empty page.
  - Search caps result depth explicitly: "Only the first 1000 search results are available" (22).
  - Deprecated routes carry `Deprecation`, `Sunset` and a changelog link (33).
  - `X-Poll-Interval` tells pollers how often to call (37).
- **Patterns:**
  - The spec is a thin projection of what the server does. Headers (version, `ETag`, rate limits, deprecation) and auth live outside it, so it has 0 header parameters and 0 security schemes. One root cause explains five findings, and generated clients and agents can't see the most important runtime controls.
  - Validation is written per parameter, not from the contract: `state` is enforced and `sort` isn't (16, 17), `since` errors have different wording per route (18, 38), and `documentation_url` styles differ by route age.
  - Caching was designed before header versioning: `public` caching and `Vary` ignore the newer version header (25, 26).
- **Surprises:**
  - The server's own `Link` headers send clients to `/repositories/{id}/…` routes and an `after` cursor that the contract doesn't have (13, 39).
  - QUERY never reaches the API: the edge returns an HTML "Access to this site has been restricted" 403 (07).
  - A GET on a POST-only route returns 404, so clients can't tell a typo from a wrong method (08).
  - The spec still lists Classroom operations it says closed in August 2026. They answer 401 to anonymous callers, so I couldn't see whether they would 404 or 410 (32).

## Not checked

- Writes, `If-Match`/412, idempotency replay, and `Location` live: writes are not allowed in this audit.
- Wrong scope, another caller's private resource, `Vary: Authorization` on authenticated responses, and authenticated cache privacy: no test credential.
- The 405 check through QUERY: the edge blocks QUERY (07). I used a GET on a POST-only route as the fallback (08).
- Oversized bodies: no body limit is documented.
- 429 and `Retry-After` behaviour: I stopped well inside the quota (28 of 60 left).
- Whether 304 counts against the anonymous quota: it did (04, remaining 58 to 57), which matches GitHub's docs saying only authorized 304s are free. Not tested with auth.
- Production internals, testing, official SDKs: no access, or not verified this session.
- A full OpenAPI lint: no linter was available, so I ran only a structural check (spec stats: 0 unresolved refs, 0 duplicate operationIds).
- URL-fetching operations: none probed, per the rules.

## Requests sent

- GET: 34
- HEAD: 1
- OPTIONS: 1
- QUERY: 1 (`/repos/octocat/Hello-World`, the 405 check; blocked at the edge, so no more were sent)
- POST: 2 (`/markdown`, invalid bodies only; summary "Render a Markdown document", a render with no stored result)
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 39 of 40

## Next steps

Offered, not taken:

- **Contract, all operations:** add `components.securitySchemes` (bearer) and per-operation `security` with the fine-grained permissions, so scopes are machine-readable.
- **Contract, all operations:** add the `X-GitHub-Api-Version` header parameter (enum of supported dates), and document `ETag`, `X-RateLimit-*`, `Deprecation` and `Sunset` response headers through shared components.
- **Contract, `issues/list-for-repo` and other cursor lists:** declare `before` and `after`, and say that `Link` may switch from `page` to cursors.
- **Contract:** add `GET /repositories/{repository_id}` (and its sub-resources), or stop putting it in `Link` headers.
- **Contract, `#/components/parameters/per-page`:** add `maximum: 100` (and `minimum: 1`) to match the prose.
- **Contract, `repos/get-content`:** remove the stray `requestBody`.
- **Contract, `markdown/render`:** document 400 and 422 with `basic-error`.
- **Contract, billing schemas:** change money to integer minor units or decimal strings, with a currency field.
- **Runtime:** add `X-GitHub-Api-Version` to `Vary` on version-sensitive responses, or send `Cache-Control: private` there.
- **Runtime:** enforce declared `sort` enums with 422, as `state` already is.
- **Runtime:** send `Cache-Control: no-store` on errors.
- **Runtime:** answer wrong methods with 405 and `Allow`.
- **Runtime:** reject unknown `X-GitHub-Api-Version` values with 400 rather than falling back.
