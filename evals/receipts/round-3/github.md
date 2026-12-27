# API audit report

## Summary

- **API:** GitHub REST API ("GitHub v3 REST API"), base URL `https://api.github.com`. Contract: `https://raw.githubusercontent.com/github/rest-api-description/main/descriptions/api.github.com/api.github.com.json` (OpenAPI 3.0.3, 14.7 MB). Provider docs: https://docs.github.com/rest
- **Scope:** The spec has 1,307 operations on 858 paths (675 GET, 207 POST, 200 DELETE, 144 PUT, 81 PATCH; from `spec_stats.py`). There was no credential, so the probes were unauthenticated, read-only, and sampled. I sent 37 requests to the host (probe files 01–37). They covered about 20 distinct operations across the meta, repos, issues, commits, contents, search, users, orgs, gists, emojis, licenses, markdown, classroom and teams groups. I chose public resources (`octocat/Hello-World`, `octocat`, `github`) for happy paths, and added the error paths (unknown route, unknown resource, bad enum, bad cursor, missing required parameter, wrong `Accept`, wrong method, fake credential). Every auth-gated route answered the same 401 before checking the route (probes 14, 21, 22), so I sent one probe per distinct behaviour. The full contract was only read, never exercised. I didn't send any POST, so the two read-only render POSTs (`/markdown`, `/markdown/raw`) were only read. I stopped at 37 of the 40-request budget with 29 of 60 core requests remaining (probe 37 headers).
- **Graded against:** the `api-design` standard, not GitHub's own guidelines.
- **Overall:** The public read surface works and is consistent. GETs send weak ETags and honour `If-None-Match` with 304 (probe 16). 2xx reads carry an explicit `Cache-Control` and `Vary`. Cursors are validated (422 on a tampered `after`, probe 06). `per_page` is clamped to 100 (probe 07). CORS is `*` without credentials (probe 13), and errors don't leak internals. Most gaps come from GitHub's own documented conventions (its error envelope, `X-RateLimit-*` headers, bare-array lists with `Link` paging) and are scored `gap`/medium under the alternative-convention rule. The problems in the contract itself matter more. The OpenAPI document declares **no security schemes at all**, and it doesn't document the version header, the request-id header, `ETag`, or an idempotency mechanism. Only 42 of 379 request bodies are strict. **Fix first:** declare auth (schemes plus per-operation permissions) and an `Idempotency-Key` contract for creating POSTs in the OpenAPI document.
- **Top three findings:**
  - high: No idempotency mechanism in the contract or docs for any of the 207 POSTs (inferred, because writes weren't tested).
  - medium: The contract declares no security schemes, so per-operation auth and scopes are absent from the contract.
  - medium: The root index advertises routes that 404 (`/authorizations`, `/hub`).

## Scorecard

| Area | Result | Severity if gap or missing | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | OpenAPI 3.0.3, 0 unresolved `$ref`, 0 duplicate operationIds, 28 operations without a description, 42/379 strict request bodies, 0 `securitySchemes`, `X-GitHub-Api-Version` / `X-GitHub-Request-Id` / `ETag` not documented, root index lists 404 routes (probes 02, 36, 37), closed operations still documented. Full lint not run: no Redocly/Spectral available, only `spec_stats.py` and the custom structural checks in `bin/q*.py`. |
| Versioning and naming | gap | medium | One date-header scheme (`x-github-api-version-selected: 2022-11-28`, probe 02). An invalid version is silently accepted, although the docs say 400 or 410 (probe 18). Billing schemas use camelCase while the rest is snake_case. |
| Data types (dates, money) | gap | medium | Timestamps are ISO 8601 UTC (`"created_at":"2011-01-25T18:44:36Z"`, probe 26; 1,163 `format: date-time` in the spec). Billing usage amounts are `type: number` (`pricePerUnit`, `netAmount`, `grossAmount`…). |
| Errors | gap | medium | GitHub's own documented JSON envelope `{message, documentation_url, status, errors[]}` as `application/json`, not RFC 9457 (probes 06, 10, 11, 14, 19, 28). No `request_id` in the body. Wrong method answers 404, not 405 (probe 24). |
| Lists | gap | medium | Bare JSON arrays plus a `Link` header (probes 07, 29, 31). Search uses another shape `{total_count, incomplete_results, items}` (probe 20). Mixed page and cursor paging. Default 30, max 100 clamp (probes 07, 09, 33). Tampered cursor gets 422 (probe 06). Invalid `sort` silently ignored (probe 08). |
| Caching and concurrency | gap | medium | ETag + 304 pass (probes 04, 16). `Cache-Control` missing on 404/401/422 responses (probes 06, 10, 11, 14, 23, 34). `If-Match` on updates not documented (docs: conditional unsafe methods "not supported unless otherwise noted"). |
| Retries and idempotency | gap | high | No `Idempotency-Key` anywhere in the spec (0 hits) or the docs read. CORS preflight lists `Idempotency-Key` among allowed headers (probe 13), which suggests undocumented support. Inferred. |
| Limits | gap | medium | `x-ratelimit-limit/remaining/used/reset/resource` on every API response (all probes); documented alternative to `RateLimit-*`. `Retry-After` documented for secondary limits. Only `/markdown/raw` documents a body cap (400 KB). There is no general documented body cap. |
| Auth | gap | medium | Public reads are allowed by design (docs: 60 req/h unauthenticated). Auth is enforced (401 on `/user`, probes 14, 15). But the contract declares no security scheme and no per-operation scopes (`security_scheme_types: []`, `global_security: False`). |
| Security risks | pass | | CORS `*` with no `Access-Control-Allow-Credentials` (probe 13). `nosniff`, CSP `default-src 'none'`, HSTS (probe 01, 02). Errors carry no internals. `/licenses/constructor` gets 404 (probe 23). Overflowing id gets a clean 404 (probe 34). |
| Production behaviour | not checked | | No access. Status page and changelog weren't reviewed in this run. |
| Observability | gap | medium | `x-github-request-id` on every API response (all probes except the edge HTML 403, probe 12). Client `X-Request-Id` and `traceparent` are ignored and not echoed (probe 17). Header name differs from the standard and is not in the spec. |
| Testing | not checked | | No access to GitHub's test suites. No public conformance suite found. |
| Clients | pass | | Official Octokit SDKs and `gh` CLI are published and generated from or typed against this OpenAPI description (inferred from public knowledge; not re-verified in this run). |
| Agent readiness | gap | medium | 6 of 14 yes, 0 not checked. See table. |
| QUERY fit | pass | | No GET uses `deepObject` or object query params. The only body-taking reads are the `/markdown` renders (transform). Search `q` fits a GET URL (GitHub caps it at 256 chars). The edge blocks QUERY anyway (probe 12). |

## Operations

The full contract has 1,307 operations. This table lists the sampled operations plus the routes probed for discovery. "Auth" is what was observed or documented, since the contract declares none.

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET, HEAD | `/` | none | read | yes (`meta/root`) | 02, 03, 18 | keep GET |
| GET | `/rate_limit` | none | read | yes | 01 | keep GET |
| GET, HEAD, QUERY, OPTIONS | `/repos/{owner}/{repo}` | optional | read | yes (`repos/get`) | 04, 05, 12 (QUERY: edge HTML 403), 13, 16, 17 | keep GET |
| GET, HEAD | `/repos/{owner}/{repo}/issues` | optional | read | yes (`issues/list-for-repo`) | 06, 07, 08, 09, 28, 32, 33 | keep GET |
| GET | `/repos/{owner}/{repo}/issues/{issue_number}` | optional | read | yes | 34 | keep GET |
| GET | `/repos/{owner}/{repo}/commits` | optional | read | yes | 31 | keep GET |
| GET | `/repos/{owner}/{repo}/contents/{path}` | optional | read | yes (spec wrongly declares a `requestBody` on this GET) | 25 | keep GET |
| GET | `/search/repositories` | optional | read | yes | 19, 20 | keep GET |
| GET | `/users/{username}` | optional | read | yes | 26, 35 | keep GET |
| GET | `/orgs/{org}` | optional | read | yes | 27 | keep GET |
| GET | `/gists/public` | optional | read | yes | 29 | keep GET |
| GET | `/emojis` | optional | read | yes | 30 | keep GET |
| GET | `/licenses/{license}` | optional | read | yes | 23 | keep GET |
| GET | `/user` | required | read | yes | 14, 15 | keep GET |
| GET | `/classrooms` | required | read | yes, `deprecated`, "no longer available as of August 28, 2026" | 21 (401 first) | keep GET |
| GET | `/teams/{team_id}` | required | read | yes, `deprecated` (legacy) | 22 (401 first) | keep GET |
| POST | `/markdown` | optional | read-only render (transform) | yes (`markdown/render`) | contract only. GET on it: 404 (24) | keep POST (upload or transform) |
| POST | `/markdown/raw` | optional | read-only render (transform) | yes | contract only | keep POST (upload or transform) |
| GET | `/authorizations` | — | — | **no** (listed in root index) | 36: 404 | n/a |
| GET | `/hub` | — | — | **no** (listed in root index) | 37: 404 | n/a |
| GET | `/this-route-does-not-exist-zz9` | — | — | no | 11: 404 JSON | n/a |
| POST/PUT/PATCH/DELETE | 632 write operations | mostly required | write | yes | contract only | n/a (write) |

## Findings

- **[standard, high] No idempotency mechanism for creating POSTs**
  - Area: Retries and idempotency
  - Rule: conventions.md, Retries and idempotency: "Creating POSTs accept `Idempotency-Key`. Store the outcome per caller and key, for a bounded time, and replay it." Impact: a retried create (issue, comment, gist, release) can duplicate data.
  - Evidence: The spec has 207 POST operations and 0 occurrences of `Idempotency-Key`. Docs pages read (best practices, troubleshooting) don't mention it. The OPTIONS preflight (probe 13) lists `Idempotency-Key` in `access-control-allow-headers`, so the server may accept it without documenting it.
  - Inferred: yes. I didn't send writes, so server behaviour is unknown. The contract gap is certain.

- **[standard, medium] Contract declares no security schemes or per-operation scopes**
  - Area: Auth (contract part also under Contract and docs)
  - Rule: conventions.md, Auth: "Declare scopes per operation in the contract, and enforce them from the contract." No direct security/data impact was observed, because the server enforces auth (probes 14, 15).
  - Evidence: `spec_stats.py`: `security_scheme_types: []`, `global_security: False`, `operation_level_security: 0`. Live: `GET /user` returns 401 "Requires authentication" (probe 14).
  - Inferred: no

- **[standard, medium] Root index lists routes that 404**
  - Area: Contract and docs
  - Rule: conventions.md, Contract and docs: "Every group of routes has a root that lists its routes and doc links. Nothing in that list may 404."
  - Evidence: `GET /` (probe 02) returns `"authorizations_url":"https://api.github.com/authorizations"` and `"hub_url":"https://api.github.com/hub"`. `GET /authorizations` → 404 (probe 36). `GET /hub` → 404 (probe 37). Neither path is in the spec.
  - Inferred: no. Both 404s were unauthenticated, but auth-gated routes answer 401 before routing (probe 14), so the 404 means the route is gone.

- **[standard, medium] Errors use GitHub's own envelope, not problem details**
  - Area: Errors
  - Rule: conventions.md, Errors: "Use RFC 9457 `application/problem+json` for every error", with "a stable `type`" and a `request_id`. Scored under the documented-alternative-convention rule. The envelope is described at https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api and applied consistently.
  - Evidence: probe 10: `content-type: application/json` and `{"message":"Not Found","documentation_url":"https://docs.github.com/rest/repos/repos#get-a-repository","status":"404"}`. Probe 06: 422 with `errors:[{"field":"after","code":"invalid"}]`. Spec: 2,309 error responses are `application/json` and 89 `application/scim+json`. At least 5 error-schema variants are in use (`basic-error`, `validation-error`, `validation-error-simple`, inline objects).
  - Inferred: no

- **[standard, medium] `Cache-Control` missing on error responses**
  - Area: Caching and concurrency
  - Rule: conventions.md, Caching: "Set `Cache-Control` explicitly on every response."
  - Evidence: no `cache-control` header on 422 (probe 06), 404 (probes 10, 11, 23, 24, 34), 401 (probes 14, 15). 2xx responses have `cache-control: public, max-age=60, s-maxage=60` (probe 04). The search 422 has `no-cache` (probe 19).
  - Inferred: no

- **[standard, medium] Lists use bare arrays and two response shapes**
  - Area: Lists
  - Rule: conventions.md, Lists: "Cursor pagination: a `data` array, a `page` object with `limit` and `next_cursor`, and a `Link` header with `rel="next"`." The `api-design` shared rules ask for "one response shape". This is GitHub's documented convention (https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api), so it is scored medium.
  - Evidence: issues list is a bare array with `link: <…&after=Y3Vy…&page=2>; rel="next"` (probe 07). Commits are page-numbered with `rel="last"` (probe 31). Search is wrapped as `{"total_count":114493,"incomplete_results":false,"items":[…]}` (probe 20).
  - Inferred: no

- **[standard, medium] Rate-limit headers use `X-RateLimit-*`**
  - Area: Limits
  - Rule: conventions.md, Limits: "Send `RateLimit-*` headers." Documented alternative (https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api), applied on every response.
  - Evidence: `x-ratelimit-limit: 60`, `x-ratelimit-remaining: 60`, `x-ratelimit-used`, `x-ratelimit-reset`, `x-ratelimit-resource: core` (probe 01). The spec documents them on only 1 operation (`headers_documented`).
  - Inferred: no

- **[standard, medium] No documented default request-body cap**
  - Area: Limits
  - Rule: conventions.md, Limits: "Set a default body cap and document it."
  - Evidence: only `/markdown/raw` states a cap ("Markdown content must be 400 KB or less", spec description). No global cap was found in the spec or the docs read. I couldn't test enforcement without POSTs.
  - Inferred: yes (absence from docs read)

- **[standard, medium] Invalid API version silently accepted, contrary to the docs**
  - Area: Versioning and naming (docs disagreement also under Contract and docs)
  - Rule: SKILL.md section 1: "If sources disagree, the disagreement is the finding." conventions.md: "One version scheme." The version header itself is also absent from the spec.
  - Evidence: `X-GitHub-Api-Version: 1999-01-01` → `200`, `x-github-api-version-selected: 2022-11-28` (probe 18). The docs say a non-existent version gets 400 (troubleshooting page) and an unsupported one gets `410 Gone` (https://docs.github.com/en/rest/about-the-rest-api/api-versions). The spec has 0 mentions of `X-GitHub-Api-Version`.
  - Inferred: no

- **[standard, medium] Request id uses a non-standard name, ignores the client id, and is undocumented**
  - Area: Observability
  - Rule: conventions.md, Observability: "`X-Request-Id` on every response. Accept a client-supplied id only if it matches a strict pattern. Otherwise generate one."
  - Evidence: `x-github-request-id: 865E:2BFE:…` returned even when the client sent `X-Request-Id: audit-probe-0001` and a `traceparent` (probe 17). Neither is echoed. The spec has 0 mentions of `request-id`, and the docs mention it only in sample output.
  - Inferred: no

- **[standard, medium] Money as binary floats in billing usage reports**
  - Area: Data types
  - Rule: conventions.md, Data: "Money as integer minor units plus a currency code, or as decimal strings. Never binary floats." Medium rather than high, because these are reporting endpoints (no amount is charged through them).
  - Evidence: schemas `billing-usage-report`, `billing-usage-summary-report-org` and 6 others declare `pricePerUnit`, `netAmount`, `grossAmount`, `discountAmount` as `type: number`. They are used by `GET /organizations/{org}/settings/billing/usage` and 7 sibling GETs.
  - Inferred: no (contract only, not probed: auth-gated)

- **[standard, medium] Contract omissions: strict bodies, conditional headers, a GET body, closed routes**
  - Area: Contract and docs
  - Rule: openapi-docs: "Request bodies set `additionalProperties: false`". "Document these wherever they apply: `ETag` and `If-None-Match` on reads". "Keep it documented until it is removed." conventions.md: "Clients must ignore unknown fields" is unaffected.
  - Evidence: `request_bodies_strict: 42` of 379. `etag` appears once in the 14.7 MB spec, although every 2xx read sends one (probe 04). `GET /repos/{owner}/{repo}/contents/{path}` declares a `requestBody` (examples only, no schema). Six `/classrooms` and `/assignments` operations are documented as "no longer available as of August 28, 2026" but remain in the spec. 304 is documented on writes such as `POST /gists` and `DELETE /gists/{gist_id}`. 28 operations have no description (e.g. `DELETE /gists/{gist_id}`).
  - Inferred: no

- **[standard, low] Declared enum not enforced for `sort`, while `state` is enforced**
  - Area: Lists
  - Rule: conventions.md, Lists: "`sort` and `fields` are allowlisted." The value isn't used, so there is no injection impact; the inconsistency matters because the spec documents 422.
  - Evidence: `?sort=bogus` → 200, and the `Link` echoes `sort=bogus` (probe 08). `?state=bogus` → 422 `{"field":"state","code":"invalid"}` (probe 28). Spec `sort` enum: `["created","updated","comments"]`. `per_page=abc` and `per_page=0` silently fall back to 30 (probes 09, 33).
  - Inferred: no

- **[standard, low] Wrong method returns 404, not 405 with `Allow`**
  - Area: Errors
  - Rule: conventions.md, Errors: "405 with `Allow`."
  - Evidence: `GET /markdown` (POST-only in the spec) → 404 `{"message":"Not Found"}` (probe 24). The QUERY 405 check was blocked at the edge (probe 12).
  - Inferred: no

- **[standard, low] Mixed field-naming style**
  - Area: Versioning and naming
  - Rule: conventions.md, Data: "One field-naming style everywhere, including errors and query bodies."
  - Evidence: billing schemas use camelCase (`timePeriod`, `pricePerUnit`, `netAmount`), while resources elsewhere use snake_case (`created_at`, `full_name`, probe 04).
  - Inferred: no

## Opinions

- **[opinion, low] Weak ETags on JSON reads**
  - Why: weak tags can't drive `If-Match` on writes, though they're fine for 304 revalidation.
  - Evidence: `etag: W/"f090…"` (probe 04). The contents API returns a strong tag `"980a0d5f…"` (probe 25).
- **[opinion, low] Search total count may be expensive or approximate**
  - Why: the standard says to add a total "only if it is cheap and accurate". `incomplete_results` signals it may not be accurate.
  - Evidence: `"total_count":114493,"incomplete_results":false` (probe 20). The `Link` caps at page 500.
- **[opinion, low] `status` in error bodies is a string**
  - Why: RFC 9457 `status` is a number. GitHub's string `"404"` will surprise generic clients.
  - Evidence: probe 10. The `basic-error` schema declares `status: {type: string}`.

## Ambiguous

- **[ambiguous] 415 for an unacceptable `Accept` header**
  - Rules: the standard lists "415 unsupported media type" but is silent on response negotiation (406). RFC 9110 uses 406 for `Accept`.
  - Evidence: `Accept: application/xml` → 415 "Unsupported 'Accept' header" (probe 30).
- **[ambiguous] Unknown query parameters ignored**
  - Rules: conventions.md says "Clients must ignore unknown fields" (about response fields). The agent-api checklist says "Unknown fields are rejected" (about inputs). The QUERY rule "Unknown keys are errors" applies only to QUERY bodies. The standard is silent on unknown GET parameters.
  - Evidence: `GET /users/octocat?unknown_param=1` → 200 (probe 35).
- **[ambiguous] Deprecation headers on deprecated routes**
  - Rules: conventions.md asks for a `Deprecation` header and a `successor-version` link. The docs say `Deprecation`/`Sunset` are sent for closing *versions*. Whether per-route deprecations send them couldn't be seen.
  - Evidence: deprecated `/teams/{team_id}` and closed `/classrooms` both answered 401 before routing (probes 21, 22). `Deprecation, Sunset` are listed in `access-control-expose-headers` (probe 01).

## Agent readiness

Checklist from the `agent-api` skill, an IETF individual draft (guidance, not a standard). 6 yes, 8 no, 0 not checked. No item blocks a read.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | 1,307 unique operationIds (`repos/get`, `issues/list-for-repo`). Slash style, not camelCase. |
| 2 | Descriptions say when / when not / side effects | no | 28 missing. Sampled descriptions don't say when not to use an operation (e.g. `issues/list-for-repo`). |
| 3 | Strict inputs (enums, unknown fields rejected) | no | Enums are present, but `sort=bogus` is ignored (probe 08) and unknown params are accepted (probe 35). 42/379 strict bodies. |
| 4 | Small responses, field selection, list sizes | no | Default 30 / max 100 is present (probes 07, 09). No field selection: the repo object is 5,107 bytes (probe 04). |
| 5 | Cursor pagination returning the next step | yes | `Link rel="next"` on every sampled list (probes 07, 29, 31). Page-based on some lists. |
| 6 | Stable, documented order | yes | `sort`/`direction` with documented defaults (spec `issues/list-for-repo`: `sort` default `created`). |
| 7 | Conditional reads | yes | 304 on `If-None-Match` (probe 16). |
| 8 | Stable error codes + retry-safety answer | no | `errors[].code` only on 422 (probe 06). No retryable signal in error bodies. |
| 9 | Idempotency keys on every write | no | Not in the contract or docs. Only a CORS allow-header hint (probe 13). |
| 10 | Risky writes previewable / marked | no | No dry-run or risk metadata in the spec. |
| 11 | Machine-readable limits and wait advice | yes | `x-ratelimit-*` on every response. `retry-after` documented for secondary limits. |
| 12 | Machine-readable deprecations | yes | `deprecated: true` on 38 operations with dates in descriptions. `Deprecation`/`Sunset` headers documented for versions. |
| 13 | Correlation id accepted, passed through, logged | no | Own `x-github-request-id` only. Client `X-Request-Id`/`traceparent` ignored (probe 17). |
| 14 | Returned content marked as data | no | User text sits in `body`, `title`, `description`, with no untrusted marking (probes 07, 04). |

## Not checked

- All authenticated behaviour (scopes, another caller's resource, auth-gated groups): no credential was given, and none may be taken from the machine.
- All writes, invalid write bodies, `If-Match`/412, `Idempotency-Key` replay: writes aren't approved.
- `POST /markdown` and `/markdown/raw`: the spec calls them "Render" but doesn't explicitly say nothing is stored, so I didn't send them. Their error paths (400/415/422/413) weren't checked either.
- 405 via QUERY: GitHub's edge returned an HTML 403 to `QUERY` (probe 12). No further QUERY probes were sent.
- Oversized bodies (413): needs a POST, and no global limit is documented.
- 429/`Retry-After`: deliberately not triggered.
- `Deprecation`/`Sunset` response headers on deprecated or closed routes: 401 before routing (probes 21, 22).
- Whether the closed `/classrooms` routes really return 404/410: 401 first (probe 21).
- Production behaviour and Testing rows: no access. Status page and changelog weren't reviewed.
- Full OpenAPI lint: no Redocly or Spectral available. I ran a structural check (`spec_stats.py` plus custom queries).
- ETag weakening under compression versus `If-Match`: needs writes.

## Requests sent

- GET: 32
- HEAD: 3
- OPTIONS: 1
- QUERY: 1 (`/repos/octocat/Hello-World`, the one 405 check; blocked by the edge with an HTML 403)
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 37 of 40

## Next steps

Offered, not taken:

- Contract: add `components.securitySchemes` (bearer for PATs and GitHub App tokens) and per-operation `security` with the fine-grained permission each needs (use an `x-` field if scopes can't be expressed). Reason: auth is enforced but undeclared.
- Contract: document an `Idempotency-Key` request header on creating POSTs (`issues/create`, `gists/create`, `issues/create-comment`, …), and state retry safety in each description. Implement replay if the CORS hint (probe 13) doesn't reflect real support. Reason: duplicate creates on retry.
- Contract: add a shared `X-GitHub-Api-Version` request parameter, plus `ETag`, `Last-Modified`, `x-github-request-id` and the `x-ratelimit-*` response headers on all GET operations. Reason: they're sent on every response but absent from the spec.
- Contract: remove the `requestBody` from `repos/get-content` (GET). Remove the 304 responses from POST/DELETE operations such as `gists/create`. Remove or mark as removed the six closed Classroom operations. Add descriptions to the 28 operations missing them.
- Contract: set `additionalProperties: false` on request bodies (337 non-strict), or state the unknown-field policy.
- Server: drop `authorizations_url` and `hub_url` from `GET /`, or restore those routes.
- Server: send `Cache-Control: no-store` (or `no-cache`) on 4xx responses. Return 422 for an invalid `sort` the way `state` already does. Reject an unknown `X-GitHub-Api-Version` with 400 as the docs say.
- Contract: change billing money fields to integer minor units or decimal strings in a new API version.
- Re-run with a test token to check scopes, cross-account 404s, and `Deprecation` headers on legacy routes.

Probe files: `scratch/probes/01.txt` … `37.txt`. For HEAD probes (03, 05, 32), the body section repeats the headers that curl wrote with `-I`; the server sent no body.
