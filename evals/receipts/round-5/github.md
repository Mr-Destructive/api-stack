# API audit report

## Summary

- **API:** GitHub REST API. Base URL `https://api.github.com`. Contract: `github/rest-api-description`, `descriptions/api.github.com/api.github.com.json` (OpenAPI 3.0.3, `info.version` 1.1.4), downloaded 2026-12-27. Provider guides read: API versions, rate limits, pagination (docs.github.com).
- **Scope:** 1,307 operations on 858 paths (spec stats: 675 GET, 207 POST, 200 DELETE, 144 PUT, 81 PATCH). Above 50 operations, so a sample was probed, unauthenticated: core resources (`GET /`, `/repos/{owner}/{repo}`, `/users/{username}`, `/meta`), one list in depth (`/repos/{owner}/{repo}/issues`), search (`/search/repositories`), one read-only transform POST (`/markdown`), one closing-down route (`/repos/{owner}/{repo}/dependency-graph/sbom`), one closed route (`/classrooms`), auth-gated `/user`, legacy paths from the root index, and the error paths. Depth areas: (1) lists and paging, (2) versioning and deprecation, (3) caching and conditional requests, (4) input strictness and error shapes, (5) reads sent as POST (QUERY fit). Writes, credentialed checks and every auth-gated operation were only read in the spec. 40 API requests were sent (budget 40). The core quota went from 60 to 29 (probes 01, 40), so it never fell below a tenth, and no 429 was seen.
- **Graded against:** the `api-design` standard (plus `openapi-docs` for Contract and docs), not GitHub's own guidelines. Several rules are written for a smaller system than GitHub's; they are applied as written.
- **Overall:** The runtime is mature and consistent where it matters most for reads: weak ETags with working 304s on both `If-None-Match` and `If-Modified-Since`, HEAD parity, wide CORS with exposed headers on errors too, rate-limit headers per resource category, Deprecation and Sunset headers on a retired route, and a tampered cursor rejected with a field-level 422. The main weaknesses are (a) the contract leaves out most of the shared-layer behaviour: auth schemes, scopes, the version header, ETag, rate-limit headers, 304, 401, 415 and the cursor parameter are missing or wrong, and some route states contradict the server; (b) the API accepts loose input without complaint (unknown `sort`, out-of-range `per_page`, unknown body fields); (c) there is no idempotency key for creating POSTs; (d) billing amounts are binary floats. Fix first: model the shared layer in the spec (security schemes and scopes, `X-GitHub-Api-Version`, ETag/304, rate-limit headers, 401 on secured routes). Most Contract and docs findings come from that one gap.
- **Top three findings:**
  - high: Creating POSTs have no `Idempotency-Key` anywhere in the contract (0 mentions across 207 POSTs, 124 documented 201 creates). Inferred from the spec.
  - high: Billing usage amounts (`grossAmount`, `netAmount`, `pricePerUnit`) are `type: number`, which means binary floats, in 8 billing schemas.
  - medium: The spec declares no security schemes and no scopes, although many operations need auth (probes 18, 37) and the descriptions name scopes in prose.

## Scorecard

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | No security schemes; documented enums not enforced (probes 10, 23); `per_page` maximum only in prose; responses the server sends that the spec omits (probes 05, 17, 26, 38); undocumented `after` cursor (06); the spec contradicts the live state of `/classrooms` (37) and `.../sbom` (36); root index lists routes that 404 (29, 30); ETag/If-None-Match nearly undocumented; 279 date fields without `format`; 28 operations without a description; 337 of 379 request bodies not strict. No linter was available: a structural check only (0 broken refs, 0 duplicate operationIds). |
| Versioning and naming | gap | medium | Deprecation header in HTTP-date form, not RFC 9745, and successor linked as `rel="alternate"` (36). Mixed field naming: camelCase billing fields among snake_case. The single scheme (date header `X-GitHub-Api-Version`) is sound, but the spec never mentions it (Contract note). |
| Data types (dates, money) | gap | high | Billing usage `grossAmount`, `netAmount` and `pricePerUnit` are `type: number` (`#/components/schemas/billing-usage-report/...` and 7 sibling schemas). Timestamps are ISO 8601 UTC and named `*_at` (03, 33). |
| Errors | gap | medium | `application/json` with `{message, documentation_url, status}` plus an optional `errors[]`, not RFC 9457. More than one shape (12 has no `errors`, 13 is pretty-printed). No request id in the body. QUERY gets an HTML 403 from the edge, not a 405 with `Allow` (15). |
| Lists | gap | medium | Page-number paging on most lists (spec: 227 offset, 4 cursor, 58 both); bare array body (06) or `{total_count, items}` (22), never `data` plus `page`. Search stops at 1,000 results (25). Strengths: default 30, maximum 100 (06, 07), and a tampered cursor gets 422 (09). |
| Caching and concurrency | gap | medium | ETag and 304 on core reads (05, 38). No `Cache-Control` on any core-route error (09, 11–14, 17, 18, 20, 26, 27, 29, 30, 32, 35, 37). Search sends no ETag (22, 23), although the spec documents 304 for it. `Vary` leaves out `X-GitHub-Api-Version`, which changes the body (03 vs 21). `If-Match`: not checked (writes). |
| Retries and idempotency | missing | high | 0 mentions of `Idempotency-Key` in the spec. The CORS preflight does allow the header (16). Inferred from the contract. |
| Limits | gap | medium | Sends the documented alternative `X-RateLimit-*` (with `-Resource` and `-Used`), not `RateLimit-*`. No default request-body cap in the spec. The 401 for a bad credential has no rate-limit headers (17). The cap on results is enforced (07, 25). |
| Auth | gap | medium | Public reads by design; auth-gated routes answer 401 (18, 37); a fake bearer gets 401 (17). Scopes are not declared per operation (no security schemes; prose only, e.g. `POST /markdown`). Wrong scope and another caller's resource: not checked (no credentials). |
| Security risks | not checked | - | Every check that could be high needs credentials. Seen: `Access-Control-Allow-Origin: *` with no credential flag (correct for header auth), HSTS, `nosniff`, `CSP default-src 'none'`, no internals leaked in errors (13, 14, 17, 32). |
| Production behaviour | pass | - | Public evidence: status page, changelog, deprecation headers with dates (36). The edge blocks unknown methods with an HTML page (15); scored under Errors. |
| Observability | gap | medium | `X-GitHub-Request-Id` on every API response (all probes except the edge block, 15), but under a provider name rather than `X-Request-Id`, and a client `X-Request-Id` is neither echoed nor used (02). No request id in error bodies. |
| Testing | not checked | - | No access. No public contract suite found; the published OpenAPI description is the only public artefact. |
| Clients | pass | - | Docs only: official Octokit SDKs and the `gh` CLI, typed clients generated from the published description. |
| Agent readiness | gap | medium | 4 yes, 10 no, 0 n/a, 0 not checked (draft checklist). |
| QUERY fit | gap | medium | `POST .../attestations/bulk-list` (user and org) and `POST /applications/{client_id}/token` are reads sent as POST. The edge blocks QUERY (15) and the CORS preflight leaves it out (16): `QUERY blocked by GitHub edge`. |

## Operations

Sample plus counts. Of 1,307 operations, 675 are GET reads and 632 are writes (POST, PUT, PATCH, DELETE). The writes get `n/a (write)` except the read-only POSTs listed below.

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET | `/` | public | read | yes (`meta/root`) | 02 | keep GET |
| GET | `/rate_limit` | public | read | yes | 01, 40 | keep GET |
| GET, HEAD | `/repos/{owner}/{repo}` | public for public repos | read | yes (`repos/get`) | 03, 04, 05, 17, 19, 21, 26, 27, 28 | keep GET |
| GET | `/repos/{owner}/{repo}/issues` | public for public repos | read | yes; `after` param not in contract | 06–12, 39 | keep GET (flat filters) |
| GET | `/users/{username}` | public | read | yes | 33, 38 | keep GET |
| GET | `/meta` | public | read | yes | 34 | keep GET |
| GET | `/search/repositories` | public (10/min) | read | yes | 22–25 | keep GET (`q` is a short DSL string) |
| GET | `/repos/{owner}/{repo}/dependency-graph/sbom` | public for public repos | read | yes, `deprecated`, "not accessible after November 13, 2026" | 36 | keep GET |
| GET | `/classrooms` | required | read | yes, `deprecated`, only 410 documented | 37 | keep GET |
| GET | `/user` | required | read | yes | 18 | keep GET |
| POST | `/markdown` | public | read (renders, stores nothing: "Render a Markdown document") | yes | 31, 32; GET → 404 (20) | keep POST (upload or transform) |
| POST | `/markdown/raw` | public | read (render) | yes | spec only | keep POST (upload or transform) |
| POST | `/users/{username}/attestations/bulk-list` | optional / filtered by permission | read ("List a collection of artifact attestations") | yes | spec only (`subject_digests` up to 1,024 items) | QUERY blocked by GitHub edge (15) |
| POST | `/orgs/{org}/attestations/bulk-list` | required | read | yes | spec only | QUERY blocked by GitHub edge (15) |
| POST | `/applications/{client_id}/token` | app Basic auth | read ("checking OAuth token validity"); token in body | yes | spec only | QUERY blocked by GitHub edge (15) |
| POST | `/repos/{owner}/{repo}/secret-scanning/custom-patterns/dry-runs` | required | write ("Starts a dry run", 202) | yes | spec only | n/a (write) |
| GET | `/authorizations` | - | - | no (listed in root index) | 29 → 404 | - |
| GET | `/hub` | - | - | no (listed in root index) | 30 → 404 | - |
| GET | `/this-route-does-not-exist` | - | - | no | 13, 35 (HEAD) → 404 | - |

## Findings

- **[standard, high] Creating POSTs accept no idempotency key**
  - Area: Retries and idempotency
  - Rule: conventions.md "Retries and idempotency": "Creating POSTs accept `Idempotency-Key`." (flat rule). SKILL §4: "Retries: creating POSTs accept `Idempotency-Key`."
  - Evidence: spec stats: 207 POST operations, 124 documented `201` creates; `grep Idempotency` on the spec: 0. Creates include issues, comments, repositories and `POST /agents/repos/{owner}/{repo}/tasks`, which starts billed agent work measured in AI credits (`usage.amount` in the `GET /agents/tasks/{task_id}` response schema). A retried create after a timeout can duplicate data or spend. The CORS preflight lists `Idempotency-Key` in `Access-Control-Allow-Headers` (16), so support may exist without being in the contract; if so, this becomes a Contract and docs finding instead.
  - Inferred: yes (contract-only)

- **[standard, high] Billing amounts are binary floats**
  - Area: Data types (dates, money)
  - Rule: SKILL §4: "Money as integer minor units plus a currency code. Never floats." conventions.md "Data": "Never binary floats."
  - Evidence: `#/components/schemas/billing-usage-report` (and `billing-usage-report-user`, `billing-usage-summary-report-org/-user`, `billing-premium-request-usage-report-org/-user`, `billing-ai-credit-usage-report-org/-user`): `grossAmount`, `netAmount`, `pricePerUnit` are `{"type": "number"}`. They are billing records (`GET /organizations/{org}/settings/billing/usage`, "a report of the total usage"), so this is money impact. Spec stats flags 31 money-like number fields; these 24 are among them, and agent-task `usage.amount` (`format: double`, billing units) is another.
  - Inferred: no (contract evidence)

- **[standard, medium] No security schemes or per-operation scopes in the contract**
  - Area: Auth (also Contract and docs)
  - Rule: conventions.md "Auth": "Declare scopes per operation in the contract, and enforce them from the contract." rules.md: "If some routes do need auth but the spec declares no security schemes, that's a Contract and docs finding."
  - Evidence: spec stats `security_scheme_types: []`, `global_security: False`, `operation_level_security: 0`. The "secured operations without 401 or 403 = 0" count is therefore 0 by definition. Live: `GET /user` → 401 "Requires authentication" (18), `GET /classrooms` → 401 (37). Scopes appear only in prose (the `POST /markdown` description: "you may need to provide additional token scopes … such as `issues:read`"). An agent can't tell from the contract which calls need a token or which scopes. Medium: the server enforces auth (17, 18), so the gap is in documentation, not access control.
  - Inferred: no

- **[standard, medium] Documented enums not enforced**
  - Area: Contract and docs (also Lists: "`sort` … allowlisted")
  - Rule: rules.md: "A documented enum the API doesn't enforce (`sort=bogus` returns 200) is a Contract and docs finding." openapi-docs: "Fixed sets are enums."
  - Evidence: `GET /repos/octocat/Hello-World/issues?sort=bogus` → 200 with the same ETag `W/"9a5bd254…"` as the default request (10 vs 08); the spec enum is `["created","updated","comments"]`. `GET /search/repositories?q=tetris&sort=bogus` → 200 (23); the enum is `["stars","forks","help-wanted-issues","updated"]`. Yet `state=bogus` → 422 (11), so enforcement is inconsistent.
  - Inferred: no

- **[standard, medium] Responses the server sends are missing from the contract**
  - Area: Contract and docs
  - Rule: openapi-docs "Every operation": `responses`: "Every success, and every documented failure: 401, 403, 404, 409, 422, 429 where they apply." "A documented response the server never returns, or a returned response that isn't documented, is a finding."
  - Evidence: `repos/get` documents `200, 403, 404, 301`; the server returned 304 (05), 401 (17) and 415 (26). `users/get-by-username` documents `200, 404`; the server returned 304 (38). Spec-wide: 415 is documented 0 times; 304 on 105 of 675 GETs. The reverse also happens: the spec documents 304 for `search/repos`, but search sends no ETag or Last-Modified (22, 23), so a 304 can't be reached through a validator.
  - Inferred: no

- **[standard, medium] Spec contradicts the live state of retired routes**
  - Area: Contract and docs
  - Rule: openapi-docs checklist: "Nothing in the document describes behaviour the server doesn't have."
  - Evidence: `GET /classrooms` is documented with only `410` ("no longer available as of August 28, 2026"); live → 401 "Requires authentication" (37). `GET /repos/{owner}/{repo}/dependency-graph/sbom`: "will not be accessible after November 13, 2026"; live on 2026-12-27 → 200 with a full SBOM and `sunset: Fri, 13 Nov 2026 00:00:00 GMT` (36). The spec also still lists `GET /orgs/{org}/security-managers`, which "will be removed starting January 1, 2026" (not probed).
  - Inferred: no

- **[standard, medium] Root index lists routes that 404**
  - Area: Contract and docs (discovery)
  - Rule: conventions.md "Contract and docs": "Every group of routes has a root that lists its routes and doc links. Nothing in that list may 404."
  - Evidence: `GET /` (02) lists `authorizations_url: https://api.github.com/authorizations` and `hub_url: https://api.github.com/hub`; both → 404 (29, 30). Neither path is in the spec.
  - Inferred: no

- **[standard, medium] Page-size limit stated only in prose; cursor parameter undocumented**
  - Area: Contract and docs (also Lists)
  - Rule: openapi-docs "Parameters and schemas": "If it says up to 100, set `maximum: 100`." explore.md: "A limit stated only in prose is a Contract and docs finding."
  - Evidence: `per_page` is `{"type":"integer","default":30}`, description "(max 100)", no `maximum` (`#/components/parameters/per-page`, used by issues, search, attestations). Live: 101 is clamped to 100 (07, same ETag as 06). The `rel="next"` link for issues carries `after=Y3Vyc29y…&page=2` (06), and `after` is validated (09), but `issues/list-for-repo` documents only `page`.
  - Inferred: no

- **[standard, medium] Version header, ETag and rate-limit headers not modelled in the spec**
  - Area: Contract and docs (also Versioning)
  - Rule: openapi-docs "Headers that matter": "Document these wherever they apply: `ETag` and `If-None-Match` on reads … `Retry-After` and `RateLimit-*` … `Deprecation`, `Sunset`, and `Link` with `rel="successor-version"`."
  - Evidence: spec text: `X-GitHub-Api-Version` 0 mentions (but the server selects versions by it: 19, 21); `ETag` 1 mention (in prose), `If-None-Match` 0; `x-ratelimit-*` documented on 1 operation (`/rate_limit`), though every core and search response sends them (02–40, apart from 15–17); `Deprecation`/`Sunset` 0 response-header entries, though `.../sbom` sends both (36).
  - Inferred: no

- **[standard, medium] Errors are not problem details, and use more than one shape**
  - Area: Errors
  - Rule: conventions.md "Errors": "Use RFC 9457 `application/problem+json` for every error", with stable `type` and `request_id`.
  - Evidence: `content-type: application/json` on every error (09, 13, 17, 26). Bodies: `{"message","errors":[{"value","resource","field","code"}],"documentation_url","status":"422"}` (09); without `errors` (12, 25); pretty-printed `{"message":"Not Found",…}` on unknown routes (13) and compact on known ones (14). No `type` URI and no request id in any body. The `errors[].code` vocabulary (`invalid`, `missing`) is documented by GitHub, but the shapes vary, so the documented-alternative exemption doesn't apply (rules.md: "a second error shape don't qualify").
  - Inferred: no

- **[standard, medium] Lists use page numbers and a bare-array body**
  - Area: Lists
  - Rule: conventions.md "Lists": "Cursor pagination: a `data` array, a `page` object with `limit` and `next_cursor`, and a `Link` header with `rel="next"`."
  - Evidence: spec stats `paging_offset: 227, paging_cursor: 4, paging_both: 58`. Issues list: bare JSON array plus `Link` (06). Search: `{"total_count","incomplete_results","items"}` with `page=` links and `rel="last"` (22), and a hard 1,000-result window (25: 422 "Only the first 1000 search results are available"). The `Link` header itself is consistent and documented, and a strength.
  - Inferred: no

- **[standard, medium] `Cache-Control` missing on errors; no ETag on search**
  - Area: Caching and concurrency
  - Rule: conventions.md "Caching and concurrency": "Set `Cache-Control` explicitly on every response." "Reads send an `ETag` and honour `If-None-Match` with 304."
  - Evidence: no `Cache-Control` on core-route 4xx responses: 09, 11, 12, 13, 14, 17, 18, 20, 26, 27, 29, 30, 32, 35, 37 (search errors do send `no-cache`: 24, 25). Search 200s carry `cache-control: no-cache` and no ETag (22, 23). Core reads send weak ETags and honour both validators (05: 304 on `If-None-Match`; 38: 304 on `If-Modified-Since`).
  - Inferred: no

- **[standard, medium] `Vary` leaves out the version header that changes a publicly cached body**
  - Area: Caching and concurrency
  - Rule: conventions.md: "Send `Vary` for every request header that changes the response."
  - Evidence: `GET /repos/octocat/Hello-World` default: `etag W/"cfd252b8…"`, `content-length: 5107`, `x-github-api-version-selected: 2022-11-28` (03). With `X-GitHub-Api-Version: 2026-03-10`: `etag W/"0224df8b…"`, `content-length: 5085`, selected `2026-03-10` (21). Both send `cache-control: public, max-age=60, s-maxage=60` and `vary: Accept,Accept-Encoding, Accept, X-Requested-With`. A shared cache may serve one version's body to a client that asked for the other. Medium; high if a shared cache in front of browsers is shown to mix them (not tested).
  - Inferred: no (header evidence); the cache mix-up is inferred

- **[standard, medium] Reads sent as POST**
  - Area: QUERY fit
  - Rule: conventions.md: "GET reads. QUERY reads with a body. POST creates or triggers."
  - Evidence: `POST /users/{username}/attestations/bulk-list` and `POST /orgs/{org}/attestations/bulk-list` ("List a collection of artifact attestations…"; body `subject_digests` with `maxItems: 1024`, documented responses only `200`). `POST /applications/{client_id}/token` ("checking OAuth token validity"; token in the body). None changes state, and each input is too large or too sensitive for a URL. QUERY is the honest method, but the edge blocks it (15) and the preflight doesn't allow it (16).
  - Inferred: yes (from the contract; not probed: no credentials, and the skill sends no further QUERY probes after an edge block)

- **[standard, medium] Deprecation signalling is not RFC 9745 and has no successor-version link**
  - Area: Versioning and naming
  - Rule: SKILL §4: "Retired routes keep working, with a Deprecation header (RFC 9745) and a link to the successor." conventions.md: "a `Link` with `rel="successor-version"`."
  - Evidence: probe 36: `deprecation: Tue, 12 May 2026 00:00:00 GMT` (an HTTP-date; RFC 9745 defines a structured-field date, `@<epoch>`), and `link: <…/dependency-graph/sbom/generate-report>; rel="alternate"` (not `successor-version`). The route does keep working and sends `Sunset` and a `rel="deprecation"` changelog link, which is good practice.
  - Inferred: no

- **[standard, medium] Rate-limit headers use the provider's names**
  - Area: Limits
  - Rule: conventions.md "Limits": "Send `RateLimit-*` headers." rules.md: a documented alternative "scores `gap` at medium".
  - Evidence: `x-ratelimit-limit/-remaining/-used/-resource/-reset` on core and search responses (02, 22), documented in the provider's rate-limit guide. Missing on the 401 for a bad credential (17). No default request-body cap is documented in the spec ("Set a default body cap and document it."); oversized bodies were not sent.
  - Inferred: no

- **[standard, medium] Request id under a provider name, client id not accepted**
  - Area: Observability
  - Rule: conventions.md "Observability": "`X-Request-Id` on every response. Accept a client-supplied id only if it matches a strict pattern. Otherwise generate one." Errors: a `request_id` in the problem body.
  - Evidence: `x-github-request-id` on every API response, exposed to browsers via `Access-Control-Expose-Headers`. Probe 02 sent `X-Request-Id: audit-corr-123` and a `traceparent`; neither was echoed. No request id in error bodies (09, 13). Missing entirely on the edge 403 (15).
  - Inferred: no

- **[standard, medium] Spec hygiene: date formats, descriptions, strict bodies, `Location`, a misplaced request body**
  - Area: Contract and docs
  - Rule: openapi-docs: "Timestamps use `format: date-time` (UTC)."; "Every operation has … a description"; "Request bodies set `additionalProperties: false`." conventions.md: "`201 Created` with a `Location` header for creation."
  - Evidence: spec stats: 279 date-named fields without `format` (e.g. `#/components/schemas/simple-user/properties/starred_at`: `{"type":"string","example":"\"2020-07-09T00:17:55Z\""}`, where the example also carries stray quotes); 28 operations without a description; 42 of 379 request bodies strict; 95 of 124 `201` creates without a documented `Location` header (e.g. `agent-tasks/create-task-in-repo`; spec-only evidence, writes not probed). 21 request bodies on GET or DELETE, including `GET /repos/{owner}/{repo}/contents/{path}`, whose `requestBody` holds only response-example names ("Content is a file…"), a copy-paste error.
  - Inferred: no

- **[standard, low] Unknown method gets an HTML 403 from the edge, not 405 with `Allow`**
  - Area: Errors
  - Rule: conventions.md "Errors": "405 with `Allow`." rules.md "Edge blocks": "A wrong status for an unsupported method is still an Errors finding … low."
  - Evidence: `QUERY /repos/octocat/Hello-World` → `HTTP/2 403`, `content-type: text/html`, "Access to this site has been restricted.", no CORS, rate-limit or request-id headers (15). The fallback `GET /markdown` (a POST-only route) → 404 JSON, not 405 (20). The 405 check on the API itself is `not checked`.
  - Inferred: yes (edge, not API, inferred from the HTML body and missing headers)

- **[standard, low] Mixed field-naming styles**
  - Area: Versioning and naming
  - Rule: conventions.md "Data": "One field-naming style everywhere, including errors and query bodies."
  - Evidence: snake_case across the API (`created_at`, `full_name`: 03), but camelCase in billing schemas (`grossAmount`, `netAmount`, `pricePerUnit`: `#/components/schemas/billing-usage-report`).
  - Inferred: no

## Opinions

- **[opinion, medium] Out-of-range and malformed page sizes are silently replaced**
  - Why: an agent asking for 101 or 0 items gets 100 or 30 with no signal. GitHub documents the clamp ("automatically reduced to the maximum"), but not the 0 or non-numeric cases.
  - Evidence: `per_page=101` → same ETag as `per_page=100` (07 vs 06); `per_page=0` → default page (08); `per_page=abc` → 200 default page, same ETag as 08 (39).
- **[opinion, low] Unknown body fields ignored on a read-only POST**
  - Why: a typo goes unnoticed; GitHub doesn't promise strict input here.
  - Evidence: `POST /markdown {"text":"Hello **world**","bogus_field":1}` → 200 rendered HTML (31).
- **[opinion, low] An invalid API version silently falls back to the default**
  - Why: `X-GitHub-Api-Version: 1999-01-01` is answered as `2022-11-28` (19). The docs promise 410 only for retired versions and are silent on invalid values (rules.md "Version headers").
- **[opinion, low] 415 for an unacceptable `Accept`**
  - Why: 406 is the HTTP code for content negotiation failures; 415 is about the request body. The message is clear, though.
  - Evidence: `Accept: application/xml` → 415 "Unsupported 'Accept' header" (26).
- **[opinion, low] Error `documentation_url` mixes current and legacy links**
  - Why: same route, two link styles; the legacy ones redirect (302/301 to `/en/rest/...`, checked on docs.github.com).
  - Evidence: `…/rest/issues/issues#list-repository-issues` (09) vs `…/v3/issues/#list-issues` (11); search uses `/v3/search` (24, 25).
- **[opinion, low] A POST rendering response is marked publicly cacheable**
  - Why: `cache-control: public, max-age=60` and an ETag on `POST /markdown` (31). Shared caches generally don't key on POST bodies, so the header promises caching that can't happen. The spec even documents a 304 for this POST. This is the read-with-body caching that QUERY is designed for.
- **[opinion, low] The 401 for a bad credential omits rate-limit headers**
  - Why: a client can't see its remaining quota after a credential mistake (17 vs 18).

## Ambiguous

- **[ambiguous] 422 for a malformed date parameter**
  - Rules: conventions.md "400 malformed" vs "422 well-formed but invalid". A non-date string in a `date-time` parameter could be either.
  - Evidence: `since=not-a-date` → 422 "needs to be in ISO 8601 format" (12).
- **[ambiguous] Version selected by header, not path**
  - Rules: SKILL §4 "One scheme, such as a `/v1` prefix" (an example, not a requirement). The standard is silent on date-based header versions. Scored as one consistent scheme; the gap is that the spec omits it.
  - Evidence: `x-github-api-version-selected` on every success (03, 21).
- **[ambiguous] Search pagination window**
  - Rules: "`limit` has a default and a maximum" covers page size; the standard is silent on capping the total reachable offset.
  - Evidence: `page=11&per_page=100` → 422 (25); `rel="last"` stops at page 1000 for `per_page=1` (23).

## Agent readiness

Checklist from the `agent-api` skill (an IETF individual draft, not a standard).

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | 1,307 unique `operationId`s (`repos/get`, `issues/list-for-repo`), 0 missing, 0 duplicates. Stability is docs only. |
| 2 | Descriptions say when to use, when not, side effects | no | 28 operations have no description; `POST /markdown` says only which scopes may be needed. |
| 3 | Strict inputs: enums, unknown fields rejected | no | `sort=bogus` accepted (10, 23), `per_page=abc` accepted (39), unknown body field accepted (31). |
| 4 | Small responses, field selection, list default and max | no | Lists have 30/100 (06, 07), but there is no field selection; `/meta` returns 227 KB (34), a repo 5 KB (03). |
| 5 | Cursor pagination returning the next step | no | `rel="next"` is always returned (06, 22), but search and most lists page by number (22; 227 offset-paged operations). |
| 6 | Stable, documented order for every list | yes | Sampled lists document their defaults (issues `sort=created`, `direction=desc`; search "best match"). Docs only beyond the sample. |
| 7 | Conditional reads | no | Core reads yes (05, 38), but search sends no ETag though the spec documents 304 (22, 23); live contradicts docs. |
| 8 | Stable error codes and retry guidance | no | `errors[].code` only on validation errors (09); 401/404 carry only `message` (13, 17); no retry field. |
| 9 | Idempotency keys on every write with an effect | no | Not in the contract (0 mentions). |
| 10 | Risky writes previewable and marked | no | No machine-readable risk marking; `x-github` carries category metadata only. |
| 11 | Machine-readable limits and wait advice | yes | `x-ratelimit-*` sent (02, 22) and documented as GitHub's alternative; `retry-after` on secondary limits per docs (not observed: no 429). |
| 12 | Machine-readable deprecations, named in descriptions | yes | `deprecated: true` on 38 operations with notices; `Deprecation`/`Sunset` headers live (36). Format issues are filed under Versioning. |
| 13 | Correlation id accepted, passed through, logged | no | Own id only; client `X-Request-Id` and `traceparent` ignored (02). |
| 14 | Returned content marked as data | no | User-written fields (`body`, `title`, `description`) sit beside control fields, unmarked (06, 03). |

Totals: 4 yes, 10 no, 0 n/a, 0 not checked. Result `gap`, medium: no item stops a read-only agent from finishing a task, but items 3, 7 and 9 cause silent wrong results or unsafe retries.

## Insights

- **Strengths:**
  - Cursor validation: a tampered `after` gets 422 with `{"field":"after","code":"invalid"}` (09), as the standard asks.
  - Conditional reads work with both validators and return the matching ETag on the 304 (05, 38). HEAD matches GET exactly: same status, ETag and `content-length: 5107`, empty body (03 vs 04; 13 vs 35 for 404).
  - CORS is complete for a header-auth API: `*` without credentials, a 24-hour `max-age`, and `Access-Control-Expose-Headers` listing ETag, Link, the rate-limit headers, Deprecation and Sunset, on errors too (14, 16).
  - Rate limits are per category with `x-ratelimit-resource` (`core` vs `search`, 02 vs 22), and `/rate_limit` reports every bucket without spending quota (01, 40).
  - Retirement is signalled at runtime: `Deprecation`, `Sunset`, a changelog `rel="deprecation"` and a pointer to the replacement (36).
  - Error `documentation_url` often points at the exact operation (09, 14, 32).
- **Patterns:**
  - Shared-layer behaviour is missing from the spec. Auth, scopes, the version header, ETag/304, rate-limit headers, 401 and 415 are all applied by GitHub's shared layer (seen on every route sampled) but almost never appear per operation in the generated description. Fixing the generator, not 1,307 operations, closes most Contract findings.
  - Leniency by default: unknown `sort` falls back, `per_page` is clamped or defaulted, unknown body fields are ignored (10, 23, 39, 07, 31). Only some inputs (`state`, `since`, `after`) are validated (11, 12, 09). The inconsistency is the agent-readiness problem more than the leniency itself.
  - Spec drift on lifecycle: the spec describes routes as closed or inaccessible while the server answers differently (36, 37).
- **Surprises:**
  - The issues `rel="next"` link carries both an opaque cursor and `page=2` (06): cursor paging under a page-number contract.
  - `.../dependency-graph/sbom` still returns 200 six weeks after its `Sunset` date and the spec's "not accessible after November 13, 2026" (36).
  - The CORS preflight allows an `Idempotency-Key` request header that no operation documents (16).
  - The version header changes the body and ETag, yet the response is `public, s-maxage=60` without `Vary` on it (03 vs 21).
  - The search bucket read 10 remaining at probe 01 but 8 after the first search (22). Either the counter differs between instances, or something else spent one in between (inferred; not repeated, to save budget).
  - Path matching is case-insensitive (`/repos/OCTOCAT/HELLO-WORLD` → same ETag, 28), as the parameter descriptions say, but a trailing slash is a 404 (27).

## Not checked

- Writes, `If-Match`/412, live idempotency behaviour: the brief allows read-only probes only.
- Wrong scope, another caller's resource, token handling: no test credential.
- `POST /applications/{client_id}/token` and the attestation `bulk-list` routes: need app Basic auth or a token; their QUERY verdicts are inferred from the contract.
- QUERY happy path, 400/415/422, `Content-Location`: the edge blocks QUERY (15), so no further QUERY probes were sent.
- The API's own 405 behaviour: the edge answers first (15); the fallback GET on a POST-only route gave 404 (20).
- 413 / body caps: no documented limit.
- 429 and `Retry-After`: not reached within budget; documented in the provider guide.
- Whether 304s are free for authenticated callers: needs credentials.
- Server-side request forgery: no URL-fetching operation probed (rules.md).
- Full OpenAPI lint: no Redocly, Spectral or validator installed; a structural check via `spec_stats.py` only.
- Testing row: no public contract suite found.
- Agent evals: no running build of an agent tool surface.

## Requests sent

- GET: 34
- HEAD: 2
- OPTIONS: 1
- QUERY: 1 (`/repos/octocat/Hello-World`, the 405 check; edge-blocked, so no further QUERY probes)
- POST: 2 (`/markdown` ×2; the summary "Render a Markdown document" and the 200 `text/html` response describe a render that stores nothing)
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 40 of 40

Raw requests and responses: `scratch/probes/01.txt` … `40.txt`.

## Next steps

Offered, not taken.

- Contract, all secured operations: add `components.securitySchemes` (bearer, plus Basic for app routes) and per-operation `security` with scopes (or one `x-` scope extension, stated in `info.description`). Reason: auth is invisible to clients and agents.
- Contract, all operations: add `X-GitHub-Api-Version` as a shared header parameter (enum of supported versions); add `ETag`, `Last-Modified` and the `x-ratelimit-*` response headers; add 304 to every conditional GET and 401 to every route that can return it. Reason: the server already does this (03, 05, 17, 38).
- Contract, `#/components/parameters/per-page`: add `maximum: 100` (and `minimum: 1`). Reason: the limit lives only in prose (07).
- Contract, `issues/list-for-repo` and other lists whose links carry `after`/`before`: document the cursor parameters. Reason: the next link uses them (06, 09).
- Contract, `GET /classrooms` and the other closed Classroom routes: document 401 or remove the routes; `.../dependency-graph/sbom`: update the notice to match the live behaviour, or enforce the Sunset. Reason: 36, 37.
- Contract, `GET /repos/{owner}/{repo}/contents/{path}`: remove the stray `requestBody`. Reason: response examples copied into a request body.
- Contract, billing schemas: change `grossAmount`, `netAmount`, `pricePerUnit` to decimal strings or integer minor units with a currency code. Reason: binary floats in billing records.
- Runtime: enforce documented `sort` enums with 422 (10, 23); add `X-GitHub-Api-Version` to `Vary` (21); send `Cache-Control` on errors; add an ETag to search responses or drop the documented 304.
- Root index: remove `authorizations_url` and `hub_url`, or serve them (29, 30).
- Design: accept and document `Idempotency-Key` on creating POSTs, starting with billed ones (agent tasks); serve the attestation `bulk-list` reads through QUERY once the edge passes it, keeping the POST as an alias.
