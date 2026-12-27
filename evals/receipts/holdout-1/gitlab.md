# API audit report

## Summary

- **API:** GitLab REST API v4, `https://gitlab.com/api/v4`. Contract graded: `openapi_v2.yaml` (Swagger 2.0) from `https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/api/openapi/openapi_v2.yaml`. Its own header says: "DEPRECATED: This OpenAPI 2.0 (Swagger) file is deprecated and no longer receives updates … Use the OpenAPI 3.0 specification in `doc/api/openapi/openapi_v3.yaml` instead." The sibling `openapi_v3.yaml` (OpenAPI 3.0.0, `info.version: '19.8'`, generated from Grape) was downloaded and used only as a comparison (see Scope).
- **Scope:** the graded spec has 1,146 operations on 893 paths (507 GET, 263 PUT, 239 POST, 125 DELETE, 9 PATCH, 3 HEAD). The v3 sibling has 1,987 operations on 1,458 paths. I sent 30 requests, without credentials, to a sample: projects (list, item, by path), repository tree and files, issues, releases, search, user, version, GLQL, markdown, plus discovery, CORS, HEAD, 405 and QUERY checks. Four areas got depth: (1) project listing, paging and filter validation, (2) keyset cursors on the repository tree, (3) conditional reads and caching headers, (4) GLQL, the API's one query-language read, which is the QUERY candidate. Auth-gated behaviour, writes and cross-user checks were only read from the spec and docs. `spec_stats.py` assumes OpenAPI 3: on this Swagger 2.0 file it reports `request_bodies: 0` and `security_scheme_types: []`, which are wrong. I recounted those with my own script (414 `in: body` and 357 `in: formData` parameters on 424 operations; 2 `securityDefinitions`). No OpenAPI linter was available, so a full lint did not run. A structural check ran: 0 unresolved refs, 0 duplicate operationIds.
- **Graded against:** the `api-design` standard (and `openapi-docs` for the contract), not GitLab's own guidelines. Some rules were written for smaller systems than GitLab. They are applied as written.
- **Overall:** The live API is solid and consistent where most clients spend their time. It validates enums and types strictly on GET (400s in probes 12–14, 16, 28), returns weak ETags with working 304s (3–4), sends `Link rel="next"` paging plus keyset cursors that reject tampering with 422 (15, 17–18), sends `RateLimit-*` headers, and sends a request id on 29 of 30 responses. The weak points are the contract and the error model. The graded spec is frozen and stale: it misses routes and parameters the server serves, declares no error bodies and applies no security. Errors come in two JSON shapes (`error` vs `message`) with no machine code. Creating POSTs have no idempotency key. Fix first: retire or redirect the deprecated v2 file, and publish one shared error schema with a stable `code` across both shapes.
- **Top three findings:**
  - high: no `Idempotency-Key` on any of the 178 documented `201` creates (spec only, inferred).
  - medium: the graded contract is deprecated and drifts from the server. It is missing `/api/v4/user`, the `pagination` parameter on `/projects`, and the 422/401/403/404 responses the server returns.
  - medium: two error body shapes (`{"error": …}` and `{"message": …}`), plus a `text/plain` edge 405, with no stable code and no error schema in the spec.

## Scorecard

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | Spec header marks it deprecated. `/api/v4/user` is missing (probe 20 served). `pagination` is missing on `GET /projects` (15). 2,698/2,698 error responses have no schema. Security is never applied. 2 of 151 `per_page` params declare a maximum (11). Undocumented 401/403/404/422/304 (4, 7, 18, 27, 29). HEAD differs from GET (3 vs 5). |
| Versioning, naming and methods | gap | medium | 178/178 `201` creates have no `Location` (spec stats). Deprecated `/version` has `deprecated` unset and no Deprecation header (spec; 21). `POST /markdown` returns 201 for a render. Deep nesting (`/projects/{id}/repository/files/{file_path}/blame`). |
| Data types (dates, money) | gap | low | Timestamps are ISO 8601 UTC `*_at` (3, 22). GLQL fields are camelCase (`endCursor`, `webUrl`) while the rest is snake_case (25–26). Ids are integers (3). Calendar dates are named `due_date`, not `*_on`. No money fields (`money_like_number_fields: 0`). |
| Errors | gap | medium | Two shapes: `error` (1, 9, 10, 12–14, 16, 28) vs `message` (7, 18–21, 27, 29). Plain-text edge 405 without `Allow` (8). Unknown method on a POST-only route gives 404, not 405 (10). 403 to an unauthenticated caller (29). Validation errors are 400, not 422 (12). |
| Lists | gap | medium | REST lists: `Link rel="next"`, default 20, clamp at 100, sort/order_by allowlisted, tampered cursor gives 422 (2, 11, 13, 15, 17, 18, 28). GLQL uses a second paging shape in the body (`pageInfo.endCursor`) (26). |
| Caching and concurrency | gap | medium | ETag + `If-None-Match` → 304 works (3–4). `Cache-Control` was set on all 30 responses. `Vary` is only `Origin`, even on the 11 `br`-compressed responses and auth-dependent bodies (2, 3, 11, 15, 17, 22–26, 30). `If-Match` is not documented anywhere in the spec (spec only). |
| Retries and idempotency | gap | high | No `Idempotency-Key` header is documented on any operation (`all_headers_documented` lists only `symbolchecksum`). 178 creates (spec only, inferred). |
| Limits | gap | medium | `per_page` capped at 100 live (11). Rate limit by client IP with `RateLimit-*` headers (1–30, except 6 and 8). The graded spec documents no request-body cap. The GLQL 10,000-byte limit appears only in v3 tag prose. |
| Auth | gap | medium | Public projects are readable by design (3, 17, 22). Secured routes answer 401 (20, 21, 27). There are three machine schemes, one of them a token in the query string (`access_token_query`, `private_token`). Cross-caller checks were not checked (no credential). |
| Security risks | not checked | - | Every check that could be high needs credentials. Seen: `nosniff`, `CSP default-src 'none'`, `X-Frame-Options` (1). `Access-Control-Allow-Origin: *` without credentials (7). A tampered `page_token` is echoed (JSON-escaped) in the error (18). |
| Production behaviour | gap | low | The QUERY 405 comes from the edge: `text/plain`, no request id, no rate-limit headers (8). The QUERY preflight returns 200 with no CORS headers (6). |
| Observability | gap | medium | `x-request-id` (Cloudflare ray) on 29/30 responses, missing on 8. A client-supplied `X-Request-Id` and `traceparent` were ignored (22). |
| Testing | not checked | - | No access. I found no public contract suite run against production in this audit. |
| Clients | not checked | - | No access. The official CLI (`glab`) was not reviewed. |
| Agent readiness | gap | medium | 5 yes, 9 no, 0 n/a, 0 not checked (see table). |
| QUERY fit | gap | medium | `POST /glql` is a query-language read sent as POST. QUERY is blocked at the edge (8) and missing from the CORS methods list (6, 7). |

## Operations

Sample of 1,146 operations (graded spec), plus the routes probed.

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET | /api/v4/ | none | read | no | 01 (404) | keep GET |
| GET | /api/v4/projects | optional | read | yes | 02, 11–16, 28 | keep GET |
| QUERY | /api/v4/projects | – | – | no | 08 (edge 405) | keep GET |
| OPTIONS | /api/v4/projects | none | read | no | 06 | – |
| GET | /api/v4/projects/{id} | optional | read | yes (200 only) | 03, 04, 07, 19, 23, 30 | keep GET |
| HEAD | /api/v4/projects/{id} | optional | read | no (implicit) | 05 | keep GET |
| GET | /api/v4/projects/{id}/repository/tree | optional | read | yes (200/400/404) | 17, 18 | keep GET |
| HEAD | /api/v4/projects/{id}/repository/files/{file_path} | optional | read | yes | 24 | keep GET |
| GET | /api/v4/projects/{id}/issues | optional | read | yes (200 only) | 22 | keep GET |
| GET | /api/v4/projects/{id}/releases | optional | read | yes (200 only) | 29 (403) | keep GET |
| GET | /api/v4/search | required on gitlab.com | read | yes (200 only) | 27 (401) | keep GET |
| GET | /api/v4/user | required | read | no (v3 only) | 20 | keep GET |
| GET | /api/v4/version | required | read (deprecated) | yes | 21 | keep GET |
| POST | /api/v4/glql | optional | read (docs: "search and filter") | yes | 25, 26 | QUERY blocked by edge 405 and CORS `Access-Control-Allow-Methods` |
| POST | /api/v4/markdown | per instance | read (renders, returns HTML) | yes | spec; 10 (GET → 404) | keep POST (upload or transform) |
| POST | /api/v4/projects/{id}/ci/lint | yes | read (validates; `dry_run` simulates) | yes | spec only | keep POST (upload or transform) |
| POST | /api/v4/projects | yes | write | yes | spec only | n/a (write) |
| PUT / DELETE | /api/v4/projects/{id} | yes | write | yes | spec only | n/a (write) |
| — | 239 POST, 263 PUT, 9 PATCH, 125 DELETE in total | | | | spec stats | n/a (write) unless listed above |

## Findings

- **[standard, high] Creating POSTs accept no idempotency key**
  - Area: Retries and idempotency
  - Rule: conventions.md, Retries and idempotency: "Creating POSTs accept `Idempotency-Key`. Store the outcome per caller and key, for a bounded time, and replay it."
  - Evidence: spec stats `creates_201: 178`. `all_headers_documented: {'request:symbolchecksum': 2}`, so no `Idempotency-Key` header appears on any of the 1,146 operations. Creates include issues, pipelines and projects. A retried pipeline create runs CI twice and spends compute minutes, which are billed.
  - Inferred: yes (spec only; writes not probed)

- **[standard, medium] Graded contract is deprecated, frozen, and drifts from the server**
  - Area: Contract and docs
  - Rule: conventions.md, Contract and docs: "One OpenAPI document, served at a stable path". openapi-docs: "Nothing in the document describes behaviour the server doesn't have" and "A documented response the server never returns, or a returned response that isn't documented, is a finding."
  - Evidence: the file header says it "is deprecated and no longer receives updates", yet it is still served at the documented raw URL. `GET /api/v4/user` is served (20) but missing from v2 (present in v3). `GET /projects?pagination=keyset` works (15) but `pagination` is not a parameter of `GET /projects` in v2. Tree returns 422 (18), but v2 documents only 200/400/404 (v3 adds 422). Undocumented live statuses: 404 on `GET /projects/{id}` (7, documents 200 only), 304 on the same route (4), 401 on `GET /search` (27, documents 200 only), and 403 on `GET /projects/{id}/releases` (29, documents 200 only). Two published documents for one host is itself the disagreement.
  - Inferred: no

- **[standard, medium] No error schema anywhere in the contract**
  - Area: Contract and docs
  - Rule: openapi-docs, Errors: "One shared error schema, referenced everywhere."
  - Evidence: `error_responses: 2698`, `error_responses_without_body: 2698`, and v2 `errors with schema 0 / 2698` (own count). The live bodies have two shapes (see Errors finding). The v3 sibling has the same gap (`error_responses_without_body: 6779` of 6779).
  - Inferred: no

- **[standard, medium] Security schemes declared but applied to no operation**
  - Area: Contract and docs (Auth noted)
  - Rule: openapi-docs, Every operation: "`security` | The scheme and scopes this operation needs." rules.md: routes that need auth with no security declared is a Contract and docs finding.
  - Evidence: `securityDefinitions` has `access_token_header` (PRIVATE-TOKEN) and `access_token_query` (`private_token`). There is no top-level `security` and 0 operations set `security` (own count). Live, `/user`, `/version` and `/search` require auth (20, 21, 27). spec stats `secured_ops_without_401_or_403: 0` is 0 by definition here. Separately, 363 operations document neither 401 nor 403 (own count). v3 applies global security, and there 498 secured operations lack 401/403.
  - Inferred: no

- **[standard, medium] Limits stated in prose, not schema; request bodies not strict**
  - Area: Contract and docs (Limits noted)
  - Rule: openapi-docs, Parameters and schemas: "If it says up to 100, set `maximum: 100`" and "Request bodies set `additionalProperties: false`."
  - Evidence: 151 `per_page` parameters, 2 with `maximum` (own count). Live, `per_page=101` is silently served as `x-per-page: 100` (11). Body schemas: 0 strict (`request_bodies_strict: 0` in v3 for 706 bodies; none of the v2 body definitions inspected set it). Live, `POST /glql` with `"bogus_field": true` returned 200 (26).
  - Inferred: no

- **[standard, medium] No examples on request bodies or success responses**
  - Area: Contract and docs
  - Rule: openapi-docs, Examples: "One realistic example for each request body and success response."
  - Evidence: v2 `success_responses_with_example: 0` of 1,163. Body examples: 0 found. v3: 6 of 2,023 success responses, 0 of 706 bodies.
  - Inferred: no

- **[standard, medium] Descriptions don't say when not to use, side effects, or retry safety**
  - Area: Contract and docs
  - Rule: openapi-docs: description covers "when to use it, when not to … what it changes, and whether a retry is safe."
  - Evidence: `postApiV4Glql` "Executes a GLQL query to search and filter GitLab resources." `postApiV4Markdown` "Renders Markdown content as HTML." `deleteApiV4ProjectsId` "Deletes a specified project." (it returns 202 and is async; the description says neither). Also `missing_summary: 23`.
  - Inferred: no (3 read in full; the rest by sample)

- **[standard, medium] Deprecated operations not machine-marked**
  - Area: Versioning, naming and methods (Contract and docs noted)
  - Rule: conventions.md, Versioning: "Mark it with a Deprecation header (RFC 9745) … and a `Link` with `rel=\"successor-version\"`." openapi-docs: "Mark a retired operation `deprecated: true`."
  - Evidence: `getApiV4Version` description: "deprecated in 15.5. We recommend you instead use the Metadata API." `deprecated` is not set. The v2 spec has 5 operations whose description mentions deprecation without the flag (own count, 1 confirmed). Probe 21 was a 401 with no `Deprecation` header. Whether a 200 carries one is unverified.
  - Inferred: partly (the live header on 200 is inferred absent)

- **[standard, medium] `201 Created` without `Location`**
  - Area: Versioning, naming and methods
  - Rule: conventions.md, Resources and methods: "`201 Created` with a `Location` header for creation."
  - Evidence: spec stats `creates_201: 178`, `creates_201_without_location: 178`. `POST /markdown` also documents 201 for a render that creates nothing (low on its own).
  - Inferred: yes (spec only)

- **[standard, medium] Two error body shapes, no machine code**
  - Area: Errors
  - Rule: conventions.md, Errors: "Use one machine-readable error shape for every error."
  - Evidence: `{"error":"404 Not Found"}` (1, 9, 10), `{"error":"per_page has a value not allowed"}` (12), `{"error":"order_by does not have a valid value"}` (13). Compare `{"message":"404 Project Not Found"}` (7), `{"message":"Invalid page token: …"}` (18), `{"message":"401 Unauthorized"}` (19–21, 27), `{"message":"403 Forbidden"}` (29). The edge 405 is `text/plain` "Method Not Allowed" (8). GitLab's docs describe both keys, but the documented-alternative exemption doesn't cover two shapes with different fields.
  - Inferred: no

- **[standard, medium] Paging shape differs between REST lists and GLQL**
  - Area: Lists
  - Rule: conventions.md, Lists: "One shape, for example a `data` array, a `page` object … and a `Link` header with `rel=\"next\"`."
  - Evidence: REST lists use a bare array plus `Link`/`X-Next-Page` (2, 15, 17, 22). GLQL uses `data.nodes` and `data.pageInfo.endCursor`, with forward-only `after` in the body (26). It is a separate product group, so this is one finding.
  - Inferred: no

- **[standard, medium] `Vary` omits `Accept-Encoding` and auth headers**
  - Area: Caching and concurrency
  - Rule: conventions.md, Caching: "Send `Vary` for every request header that changes the response."
  - Evidence: `content-encoding: br` with `vary: Origin` only, on 11 responses (2, 3, 11, 15, 17, 22–26, 30). `GET /projects` returns "only public projects with a limited subset of attributes" to unauthenticated callers (spec description), yet `PRIVATE-TOKEN`/`Authorization` is not in `Vary`. `Cache-Control: private, must-revalidate` limits the impact to private caches. Impact would rise to high if a shared cache stored these responses; `cf-cache-status: BYPASS` suggests it doesn't.
  - Inferred: no

- **[standard, medium] Conditional updates not offered**
  - Area: Caching and concurrency
  - Rule: conventions.md: "Updates to versioned resources take `If-Match` and return 412 when stale."
  - Evidence: `If-Match` is not documented on any of the 263 PUT or 9 PATCH operations (`all_headers_documented`). v2 documents 412 on 7 responses. Some routes use body fields (e.g. merge `sha`) instead.
  - Inferred: yes (spec only)

- **[standard, medium] No documented request-body cap in the contract**
  - Area: Limits
  - Rule: conventions.md, Limits: "Set a default body cap and document it."
  - Evidence: no `maxLength` or size statement for request bodies in v2. The only per-route cap seen is GLQL's "maximum size of 10,000 bytes", in v3 tag prose only. I did not search GitLab's application-limits docs exhaustively.
  - Inferred: yes (spec only)

- **[standard, medium] Several machine auth schemes, including a token in the query string**
  - Area: Auth (Security risks noted)
  - Rule: conventions.md, Auth: "One scheme for machines, typically bearer tokens."
  - Evidence: `securityDefinitions` has a `PRIVATE-TOKEN` header and a `private_token` query parameter. v3 adds `http` (bearer) and `oauth2`. Tokens in URLs land in proxy and server logs, which is a security impact, so this stays at medium.
  - Inferred: no

- **[standard, medium] Request id missing on the edge response; client id ignored**
  - Area: Observability
  - Rule: conventions.md, Observability: "`X-Request-Id` on every response."
  - Evidence: present on 29 of 30 responses and absent on 8 (edge 405). On 22, the client sent `X-Request-Id: audit-client-req-0001`, and the response returned a Cloudflare ray id (`a7080bf5…-BOM`). Generating a fresh id is allowed by the standard. Ignoring the client's id matters for agent item 13.
  - Inferred: no

- **[standard, medium] POST used as a read for GLQL**
  - Area: QUERY fit (Versioning, naming and methods noted)
  - Rule: conventions.md: "GET reads. QUERY reads with a body. POST creates or triggers."
  - Evidence: `postApiV4Glql` "Executes a GLQL query to search and filter GitLab resources". It returned work items with an ETag (25, 26). The input is a query language up to 10,000 bytes.
  - Inferred: no

- **[standard, medium] HEAD differs from GET on the project route**
  - Area: Contract and docs
  - Rule: api-audit HEAD check: same status and headers as GET.
  - Evidence: GET (3) has `cache-control: max-age=0, private, must-revalidate` and an `etag`. HEAD (5) has `cache-control: no-cache` and no `etag`. HEAD on the documented files route (24) does carry `etag`. `HEAD /projects/{id}` is not in the spec (only 3 HEAD operations are).
  - Inferred: no

- **[standard, medium] Date fields without format**
  - Area: Contract and docs (Data types noted)
  - Rule: openapi-docs: "Timestamps use `format: date-time` (UTC). Calendar dates use `format: date`."
  - Evidence: `date_named_fields_without_format: 42` (e.g. `created_at`, `expires_at`, `due_date`). `GET /projects` `updated_after` is `type: string` with no format, but the server validates it as a date: `updated_after is invalid` (16).
  - Inferred: no

- **[standard, low] Field naming not uniform; integer ids; `*_date` for dates**
  - Area: Data types
  - Rule: conventions.md, Data: "One field-naming style everywhere", "Calendar dates as `YYYY-MM-DD`, named `*_on`", "Ids are opaque strings."
  - Evidence: GLQL returns `titleHtml`, `webUrl`, `endCursor`, `hasNextPage` (25, 26), while REST is snake_case (3). `"id":278964` (3). `due_date` (spec stats examples).
  - Inferred: no

- **[standard, low] Wrong status codes on a few error paths**
  - Area: Errors
  - Rule: conventions.md, Errors: "401 not authenticated. 403 authenticated but not allowed … 405 with `Allow` … 422 well-formed but invalid."
  - Evidence: unauthenticated `GET /projects/278964/releases` returns 403 (29). `GET /markdown` (POST-only) returns 404, not 405 (10). The edge 405 has no `Allow` (8). `per_page=0` returns 400 rather than 422 (12). The tree's tampered cursor correctly returns 422 (18), so the 400/422 split isn't applied consistently.
  - Inferred: no

- **[standard, low] Sub-resources nested more than one level**
  - Area: Versioning, naming and methods
  - Rule: conventions.md: "Sub-resources nest at most one level."
  - Evidence: `/api/v4/projects/{id}/repository/files/{file_path}/blame`, `/api/v4/projects/{id}/merge_requests/{merge_request_iid}/approvals`, and the conan paths. The rule is written for smaller systems.
  - Inferred: no

- **[standard, low] Edge returns a platform error instead of the API shape**
  - Area: Production behaviour
  - Rule: production.md: "so callers get a clean problem response rather than a platform error page."
  - Evidence: QUERY gets `text/plain` "Method Not Allowed" with no `x-request-id`, `vary` or rate-limit headers (8). The QUERY preflight gets a bare 200 with no CORS headers (6). This drops to low because it affects only unsupported methods.
  - Inferred: the layer identity (Cloudflare or the Workhorse front) is inferred

## Opinions

- **[opinion, low] Silent clamp of `per_page`**
  - Why: `per_page=101` returns 100 items without an error, while `per_page=0` gets 400. A caller asking for more than the maximum isn't told.
  - Evidence: 11, 12
- **[opinion, low] Invalid cursor echoed in the error**
  - Why: reflecting input into errors is a habit that becomes injection in other contexts. Here it is JSON-escaped and harmless.
  - Evidence: `{"message":"Invalid page token: tampered'\"zzz"}` (18)
- **[opinion, low] Cursors are base64 JSON, not opaque**
  - Why: `page_token` decodes to `{"file_name":".ai","tree_oid":"…"}` (17), and the GLQL cursor decodes to `{"created_at":…,"id":…}` (26). They are validated (18), but clients can start to depend on the structure.
  - Evidence: 17, 18, 26
- **[opinion, low] `Accept: application/xml` gets JSON 200, not 406**
  - Evidence: 23
- **[opinion, low] No `WWW-Authenticate` on 401**
  - Evidence: 19–21, 27
- **[opinion, low] `RateLimit-*` not in `Access-Control-Expose-Headers`**
  - Why: browser clients can read `Link` and `X-Next-Page`, but not the rate-limit headers.
  - Evidence: 7
- **[opinion, low] Mixed absolute and relative URLs in one body**
  - Evidence: project `avatar_url` is absolute, and `namespace.avatar_url` is `/uploads/-/system/group/avatar/…` (3)

## Ambiguous

- **[ambiguous] Silently ignored unknown GET parameters**
  - Rules: rules.md treats ignored unknown parameters as an opinion unless strict input is promised. Agent item 3 wants unknown fields rejected.
  - Evidence: not isolated. Both probes that included `bogus_param` failed first on another parameter (16, 28). Recorded under Not checked.
- **[ambiguous] 400 for "project not found" in GLQL**
  - Rules: the v3 GLQL docs say a missing or inaccessible project returns `400`. conventions.md says "404 missing, and also another caller's resource". The docs give the reason (query validation), but the standard is silent on errors inside a query language.
  - Evidence: v3 `tags[GLQL].description`. Not probed.

## Agent readiness

The checklist is from an IETF individual draft, not a standard.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | Generated `getApiV4ProjectsId`-style ids, 0 missing, 0 duplicates. Mechanical but stable for v4. |
| 2 | Descriptions say when/when not/side effects | no | e.g. `postApiV4Glql`, `deleteApiV4ProjectsId` |
| 3 | Strict inputs, enums, unknown fields rejected | no | Enums enforced (13, 28), but GLQL accepted `bogus_field` (26) |
| 4 | Small responses + field selection; list default and max | no | Default 20 and max 100 (11), and `simple=true` on projects, but no general field selection. 100-item GLQL default returned 37 KB (25). |
| 5 | Ready-to-use next step | yes | `Link rel="next"` (2, 15, 17, 22). GLQL `endCursor` (26). |
| 6 | Stable, documented order | yes | `order_by`/`sort` with documented defaults (spec; 2, 22). Tree order is undocumented (exception). |
| 7 | Conditional reads | yes | ETag and 304 (3, 4) |
| 8 | Errors with stable codes and retry advice | no | Message strings only (1, 7, 12, 18) |
| 9 | Idempotency keys on writes | no | None documented (spec) |
| 10 | Risky writes previewable and marked | no | `ci/lint dry_run` exists, but no preview or risk metadata on deletes (spec) |
| 11 | `RateLimit-*` and `Retry-After` | yes | `ratelimit-limit/remaining/reset` on 28 of 30 responses. `Retry-After` on 429 is from the docs only (no 429 seen). |
| 12 | Machine-readable deprecations | no | `/version` deprecated in prose only (spec; 21) |
| 13 | Correlation id accepted and passed through | no | Client `X-Request-Id` and `traceparent` ignored (22) |
| 14 | Returned content marked as data | no | User-written issue `description` sits next to control fields (22) |

Totals: 5 yes, 9 no, 0 n/a, 0 not checked. Result: gap, medium.

## Insights

- **Strengths:**
  - Validation on GET is strict and specific. Bad enum, type, date and range values each get a named 400 (12–14, 16, 28).
  - Keyset cursors are validated, and tampering returns 422 (18), which matches the standard exactly.
  - The paging `Link` header carries every effective default parameter, so a next link is fully self-describing (2, 15).
  - `RateLimit-*` headers include `ratelimit-name` (`throttle_unauthenticated_api`) and `ratelimit-observed`, so a client knows which limiter it is spending against (1–30).
  - Rich CORS `Access-Control-Expose-Headers` for paging and file metadata, and `*` without credentials (7).
  - File HEAD returns blob id, commit id, size and SHA-256 as headers without a body (24). This is a good model for cheap existence and integrity checks.
  - The v3 sibling fixes several v2 gaps (it documents 422 on tree, `/user`, global security, 51 `per_page` maximums). The fix is the generator, not hand edits.
- **Patterns:**
  - Most Contract and docs findings share one root cause. The graded document is a frozen Swagger 2.0 export: no error schemas, no security application, no examples, no header docs. The v3 generator inherits some of these (0 error schemas, 0 strict bodies, 337/337 creates without `Location`), so they come from the Grape-to-OpenAPI layer rather than from v2 alone (inferred).
  - The two error shapes line up with two layers: parameter validation (`error`, from Grape's validators) and endpoint and auth errors (`message`) (inferred from 1, 12–14 vs 7, 18–21).
- **Surprises:**
  - A file that calls itself deprecated is still the URL people are pointed at, and it silently lacks routes like `/api/v4/user`.
  - The ETag for an unchanged project changed between probes 3 and 30, because `avatar_url` carries a `?v=` value that moved from `1798370302` to `1798371590` in about 20 minutes. Clients doing conditional GETs will refetch more than they need to (inferred cause).
  - An unauthenticated read of the public `gitlab-org/gitlab` releases returns 403, while issues, tree and files on the same project are readable (22, 24, 29).
  - In GLQL, `fields: title` still returned `titleHtml`, `webUrl`, `reference`, `state` and `widgets` (26).
  - `HEAD /projects/{id}` silently drops the ETag that GET sends (3 vs 5).

## Not checked

- Cross-caller access, wrong scope, and token behaviours: no test credential.
- 405 with `Allow` on a GET route: QUERY was blocked by the edge (8), so further QUERY probes were skipped as the skill requires. The fallback GET to the POST-only `/markdown` returned 404 (10).
- QUERY on `/glql`: not sent after the edge block. The verdict is inferred from 6 and 8.
- `POST /markdown` and `POST /ci/lint` live behaviour: budget.
- Unknown GET parameter handling in isolation: budget (16 and 28 were masked by other errors).
- Oversized bodies: no general cap documented. The GLQL 10,000-byte cap is documented only in v3, so it was skipped to save budget.
- 429 and `Retry-After`: no 429 was reached. The lowest remaining quota seen was 489 of 500 (25).
- Writes, `If-Match` and idempotency replay: forbidden by the brief.
- Testing and Clients rows: no access. `glab` was not reviewed.
- Full OpenAPI lint: no linter available. Only a structural check ran.

## Requests sent

- GET: 24
- HEAD: 2
- OPTIONS: 1
- QUERY: 1 (`/api/v4/projects`, the 405 check; the edge blocked it, so no more were sent)
- POST: 2 (`/api/v4/glql` ×2; v3 tag docs: "execute … queries … to search and filter GitLab resources", and spec 200 returns a result set; nothing is stored)
- PUT: 0
- PATCH: 0
- DELETE: 0
- No response: 0
- Total: 30 of 30

Evidence files: `scratch/` … `30.txt`. Specs and stats are in `scratch/`.

## Next steps

Offered, not taken.

- Contract: replace the content at `doc/api/openapi/openapi_v2.yaml` with a pointer to v3, or stop serving it. Reason: it is deprecated, stale, and misses live routes.
- Contract (v3): add a shared `Error` schema covering both `error` and `message`, and reference it from every 4xx/5xx. Reason: there are 6,779 error responses without bodies.
- Contract: set `maximum: 100` on every `per_page`. Reason: the live clamp is at 100 (11).
- Contract: add `pagination`, `id_after`/`id_before` keyset docs to `getApiV4Projects`. Reason: the server serves them (15).
- Contract: add 404 to `getApiV4ProjectsId`, 401 to `getApiV4Search`, and 403/401 to `getApiV4ProjectsIdReleases`. Reason: observed in 7, 27, 29.
- Contract: set `deprecated: true` on `getApiV4Version`, with "Use `getApiV4Metadata`; removal in API v5" as the first sentence, and send `Deprecation` and `Link rel="successor-version"`.
- Contract: add `format: date-time` to `updated_after`/`updated_before` on `getApiV4Projects` and to the 42 date-named fields.
- API: add `Idempotency-Key` support to creating POSTs, starting with pipelines, issues and merge requests.
- API: unify the error body with a stable `code`, and add `Vary: Accept-Encoding` on compressed responses.
- API: accept a well-formed client `X-Request-Id` or `traceparent` and echo it in `x-gitlab-meta`.
- QUERY: route QUERY for `/api/v4/glql` through the edge, add it to `Access-Control-Allow-Methods`, keep POST as an alias during migration, and document a GET twin for short queries.
