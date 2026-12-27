# API audit report

## Summary

- **API:** Wikimedia REST API (RESTBase `rest_v1`), English Wikipedia. Base URL `https://en.wikipedia.org/api/rest_v1`. Contract: `https://en.wikipedia.org/api/rest_v1/?spec` (OpenAPI 3.0.1, 106,848 bytes, downloaded 2026-12-27).
- **Scope:** 49 operations across 46 paths (spec stats: 29 GET, 17 POST, 2 DELETE, 1 PUT). The audit was live and read-only, with 30 requests (probes 01–30). I sampled one or more operations from each tag: Page content (summary, title, html, media-list, lint, mobile-html-offline-resources, the `/page/` index), Talk pages, Math (deprecated), Reading lists (unauthenticated only), Recommendation and Mobile (i18n), plus discovery, error paths, HEAD, CORS, conditional GET and QUERY. Transforms, Math POST, Citation and every Reading-lists write were read from the contract only. No POST was sent.
- **Depth areas:** (1) the page summary and revision reads, the core of the API, across docs, spec and live behaviour; (2) error shapes across route groups; (3) deprecation and removal of endpoints; (4) the auth-gated Reading lists contract; (5) caching and conditional reads.
- **Graded against:** the `api-design` standard (plus `openapi-docs` for Contract and docs), not Wikimedia's own guidelines. Several rules, such as one error shape and `Idempotency-Key` on creates, are written for a single-owner system. This API is a façade over several backends, and the rules were applied as written anyway.
- **Overall:** The core read path is good. Page summary and HTML reads are fast and CDN-cached, with an explicit `Cache-Control`, weak ETags that honour `If-None-Match` with 304 (probe 05), HEAD that matches GET (04, 25), permissive credential-free CORS and a request id on all 30 responses. The contract has drifted badly from the server, though. Two documented route groups are gone (403 HTML pages, probes 20 and 26). The `/page/` index 404s (02). Documented 301/302 redirects never happen (07–09). The revision schema doesn't match the body (13). Of the 10 JSON error responses checked, 9 come as `application/json` in four different shapes, while the spec promises `application/problem+json` for all 105 error responses. **Fix first:** regenerate the served spec from what the backends actually route, and drop or mark the removed endpoints. Most findings below go back to that one gap.
- **Top three findings:**
  1. medium: the served contract documents endpoints that are removed or being decommissioned (403 HTML), plus an index route that 404s (probes 02, 20, 26).
  2. medium: four or more error shapes (plus HTML edge pages) instead of one, and the media type contradicts the spec (probes 02, 06, 10, 12, 14, 21).
  3. medium: no machine-readable rate-limit headers in any of the 30 responses. Limits exist only in prose (200 req/s globally, 25 req/s for transforms, 1 rps for citations).

## Scorecard

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | Removed routes still in the spec (20, 26). `/page/` index 404 (02). Redirect promises unmet (07–09). Revision schema mismatch (13). problem+json declared, application/json served (06, 14). `missing_operationId` 41/49. `request_bodies_with_example` 0/16. `success_responses_with_example` 0/49. `request_bodies_strict` 0/16. `error_responses_default_only` 48/105. `tags_used_but_not_defined` 3. Cookie auth with `security_scheme_types: []`. A full lint did not run; the structural check found 0 unresolved refs and 0 duplicate ids. |
| Versioning, naming and methods | gap | medium | Endpoints removed inside `v1` (20, 26). Math deprecation has no successor `Link` and keeps serving after a past, malformed `Sunset` (21). A GET with `stash=true` stores server-side state (spec only). Creates return 200 without `Location` (spec only). |
| Data types (dates, money) | gap | low | Timestamps are ISO 8601 UTC (`"2026-12-26T22:34:07Z"`, 03, 13) but named `timestamp`, not `*_at`. Field naming mixes snake_case, camelCase and kebab-case (03, 19, spec `continue-from`). No money fields (`money_like_number_fields` 0). |
| Errors | gap | medium | 4+ JSON shapes plus HTML (02, 06, 12, 14, 21; 10, 20, 26). A missing session gets 400 instead of 401 (15). The edge 405 sends a generic `Allow` (10). Good: a route 405 with `Allow: POST` (12), and field-level 400s (14, 28). |
| Lists | gap | medium | Reading-lists paging has a continuation `next` token and a sort enum, but no documented `limit` default or maximum (spec only, auth-gated). Media-list and lint return whole arrays unpaged (19, 23). |
| Caching and concurrency | gap | medium | ETag + 304 on summary (03, 05). ETag on 5 of 7 distinct 200 reads, missing on lint (23) and offline-resources (30). `Cache-Control` missing on 7 of 30 responses (01, 02, 11, 17, 20, 26, 29). Reading-lists `PUT` declares no `If-Match`. |
| Retries and idempotency | gap | medium | No `Idempotency-Key` on the 4 creating POSTs (spec only). List and entry creates are idempotent on a natural key ("On conflict, does nothing and returns the data of an existing list"), which reduces the risk. |
| Limits | gap | medium | No `RateLimit-*`, `X-RateLimit-*` or `Retry-After` in any of the 30 responses. Rate limits are stated only in prose. No documented body cap on the 13 transform/math POSTs that take a body (spec only). |
| Auth | pass | - | Public by design; reads need no credentials (03–30). Reading lists answer anonymous and fake-cookie requests alike (15, 16). Ownership checks are not checked (no credential). |
| Security risks | not checked | - | Reading-lists ownership and CSRF need a session. Seen without one: `ACAO: *` with no `Allow-Credentials` (03, 11), `nosniff`, CSP `default-src 'none'` (03, 22), and the cookies set are analytics or bot-protection cookies, not sessions. Errors echo internal paths (14, 15, 28; opinion). |
| Production behaviour | gap | medium | Edge (Varnish, `x-cache: … int`) HTML error pages stand in for API errors on removed routes (20, 26) and on QUERY (10). |
| Observability | pass | - | `x-request-id` (UUID) on all 30 responses. A client-supplied `X-Request-Id` is replaced, not echoed (22), which the standard allows. |
| Testing | not checked | - | No access. Public evidence: the spec carries `x-monitor`/`x-amples` (14 operations with `x-amples`), so a spec-driven monitor exists. It still flags `/page/talk/{title}` as `x-monitor: true` while that route returns 403 (26), which suggests the monitor isn't gating the served spec (inferred). |
| Clients | not checked | - | No official generated SDK for `rest_v1` was checked. The spec points to the `mediawiki-title` normalisation library only. |
| Agent readiness | gap | medium | 2 yes, 12 no, 0 n/a, 0 not checked (see the table below). |
| QUERY fit | pass | - | No GET has nested parameters (`get_ops_with_nested_query_params` 0). The body-taking reads are transforms (keep POST) or math check, which stores formulas (n/a write). The edge blocks QUERY anyway (10). |

## Operations

The sample probed is listed, plus counts. All 49 operations are in the contract. No undocumented live route was found (01 is the bare root, which redirects to the docs sandbox).

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET | `/` (root) | none | read | no (docs root) | 01: 301 → `/wiki/Special:RestSandbox/wmf-rest` | keep GET |
| GET | `/page/` | none | read | yes | 02: **404** `{"httpCode":404,"httpReason":"Not Found"}` | keep GET |
| GET, HEAD | `/page/summary/{title}` | none | read | yes | 03, 04, 05 (304), 06 (404), 07–09, 18, 24 | keep GET |
| GET | `/page/title/{title}` | none | read | yes | 13 | keep GET |
| GET, HEAD | `/page/html/{title}` | none | read (writes when `stash=true`, spec) | yes | 22, 25 | keep GET |
| GET | `/page/html/{title}/{revision}` | none | read | yes | 14 (400) | keep GET |
| GET | `/page/media-list/{title}` | none | read | yes | 19 | keep GET |
| GET | `/page/lint/{title}` | none | read | yes | 23 | keep GET |
| GET | `/page/mobile-html-offline-resources/{title}` | none | read | yes | 30 | keep GET |
| GET | `/page/talk/{title}` | none | read | yes | 26: **403 HTML** "being decommissioned" | keep GET |
| GET | `/data/recommendation/article/creation/morelike/{seed_article}` | none | read | yes | 20: **403 HTML** "API endpoint is removed" | keep GET |
| GET | `/media/math/formula/{hash}` | none | read (deprecated) | yes | 21: 404 problem+json, `Deprecation`, `Sunset` | keep GET |
| GET | `/data/i18n/{type}` | none | read | yes | 27 | keep GET |
| GET | `/data/lists/` | session cookie (undeclared) | read | yes | 15, 16: 400 anon | keep GET |
| GET | `/data/lists/changes/since/{date}` | session cookie (undeclared) | read | yes | 28: 400 bad timestamp | keep GET |
| POST | `/transform/wikitext/to/html` (and 8 sibling transform routes) | none | read unless `stash: true` | yes | 12 (GET → 405 `Allow: POST`); not sent | keep POST (upload or transform) |
| POST | `/transform/wikitext/to/mobile-html/{title}` | none | read | yes | spec only | keep POST (upload or transform) |
| POST | `/media/math/check/{type}` | none | write (stores the formula for later `formula/{hash}`) | yes | spec only | n/a (write) |
| POST, PUT, DELETE | 9 Reading-lists writes (`setup`, `teardown`, create, batch, update, delete, entries) | session cookie + `csrf_token` | write | yes | spec only | n/a (write) |
| GET | `/data/citation/{format}/{query}` | none | read (fetches a caller-supplied URL upstream) | yes | not sent (rules: no caller-URL fetches) | keep GET |
| GET | other 12 GETs (revision variants, mobile-html, math render, recommendation translation, CSS/JS, list entries and pages) | none or session | read | yes | inferred from siblings | keep GET |

## Findings

- **[standard, medium] The served contract documents removed and decommissioned endpoints**
  - Area: Contract and docs
  - Rule: `openapi-docs` checklist: "Nothing in the document describes behaviour the server doesn't have. Test it against the running API." `conventions.md`: "Every group of routes has a root that lists its routes and doc links. Nothing in that list may 404."
  - Evidence: `GET /data/recommendation/article/creation/morelike/Earth` → 403 `text/html`, "API endpoint is removed. See https://phabricator.wikimedia.org/T390517" (20). `GET /page/talk/Talk:Earth` → 403 `text/html`, "This API endpoint is being decommissioned. See …/T401895" (26). Neither operation is `deprecated: true` in the spec (`/paths/~1page~1talk~1{title}/get`, `/paths/~1data~1recommendation~1article~1creation~1morelike~1{seed_article}/get`), and talk even has `x-monitor: true`. `GET /page/` is documented as "List page-related API entry points" with a 200 `listing` schema, but returns 404 `{"httpCode":404,"httpReason":"Not Found"}` (02).
  - Inferred: no

- **[standard, medium] Error responses contradict the declared media type and schema**
  - Area: Contract and docs
  - Rule: `openapi-docs`: "Nothing in the document describes behaviour the server doesn't have." Spec stats: `error_response_media_types: {'application/problem+json': 105}`.
  - Evidence: of the 10 JSON error responses, 9 are `application/json` (02, 06, 12, 14, 15, 16, 17, 28, 29); only the math route sends `application/problem+json` (21). The documented 404 for summary (`/paths/~1page~1summary~1{title}/get/responses/404`, `$ref: problem`) arrives as `{"status":404,"type":"Internal error"}` (06): `type` is not a URI, and the value says "Internal error" for a missing page.
  - Inferred: no

- **[standard, medium] Documented redirects never happen**
  - Area: Contract and docs
  - Rule: `openapi-docs`: "Nothing in the document describes behaviour the server doesn't have." `api-audit` rules: "A documented parameter the server ignores … is a Contract and docs finding."
  - Evidence: the spec says redirect pages "return HTTP 302 with a redirect target in `Location`", non-normalised titles return 301, and `redirect=false` is needed "to get a 200 response instead" (`/paths/~1page~1summary~1{title}/get/parameters/1`). Live: `GET /page/summary/UK` → 200 with the body of "United Kingdom" and no `Location` (08). `redirect=false` gives an identical 200 and the same ETag (09). Non-normalised `earth%20science` → 200, not 301 (07). `redirect=bogus` (declared `type: boolean`) → 200 (18).
  - Inferred: no

- **[standard, medium] Revision schema does not match the live body**
  - Area: Contract and docs
  - Rule: `openapi-docs`: "Nothing in the document describes behaviour the server doesn't have."
  - Evidence: `#/components/schemas/revision` requires `count` and `items`, with `items` a single `revisionInfo` object. `GET /page/title/Earth` (13) returns `{"items":[{…}]}`: no `count`, and `items` is an array. The body also carries `"tid":"DUMMY"`, a placeholder value in a field the rest of the API fills with a time-UUID (03, 19).
  - Inferred: no

- **[standard, medium] Contract quality gaps across operations**
  - Area: Contract and docs
  - Rule: `openapi-docs`: "Every operation has an `operationId`…", "One realistic example for each request body and success response", "Request bodies set `additionalProperties: false`", "Fixed sets are enums, not prose", "Timestamps use `format: date-time`", "Mark a retired operation `deprecated: true`", "Describe every parameter: … default, maximum".
  - Evidence: spec stats `missing_operationId` 41/49; `request_bodies_with_example` 0/16 and `success_responses_with_example` 0/49 (14 operations use the non-standard `x-amples` instead); `request_bodies_strict` 0/16; `error_responses_default_only` 48/105; `tags_used_but_not_defined` 3 (`offline`, `Talk pages`, `Mobile`). `#/components/schemas/summary/properties/timestamp` has no `format` and an `example` of `[]` (an array for a string). Spec stats reported `date_named_fields_without_format: 0` because the field isn't date-named. `POST /data/lists/` and `POST /data/lists/{id}/entries/` say "This endpoint is deprecated and might be removed without warning" in prose, but have no `deprecated: true`. Media-type keys pin old profiles (`Summary/1.4.2`, `HTML/2.1.0`) while the server sends `Summary/1.5.0` (03) and `HTML/2.8.0` (22). Many descriptions are only a stability link (`/page/`, `/page/html/{title}/{revision}`).
  - Inferred: no

- **[standard, medium] Auth-gated routes with no declared security scheme**
  - Area: Contract and docs (Auth row noted)
  - Rule: `api-audit` rules: "If some routes do need auth but the spec declares no security schemes, that's a Contract and docs finding." `openapi-docs`: "`security`: The scheme and scopes this operation needs."
  - Evidence: spec stats `security_scheme_types: []`, `global_security: False`, `operation_level_security` 0. All 13 Reading-lists operations say "Request must be authenticated with a MediaWiki session cookie", and live ones reject anonymous callers (15).
  - Inferred: no

- **[standard, medium] Rate limits stated only in prose, with no machine-readable headers**
  - Area: Limits
  - Rule: `conventions.md` Limits: "Send machine-readable rate-limit headers: the IETF `RateLimit` fields, or a documented equivalent." `explore.md`: "A limit stated only in prose is a Contract and docs finding."
  - Evidence: `info.description`: "Limit your clients to no more than 200 requests/s". Transforms: "Rate limit: 25 req/s (5 req/s when `stash: true`)". Citation: "1 request per second". No `RateLimit*`, `X-RateLimit-*` or `Retry-After` header in any of the 30 responses (grep across probes 01–30).
  - Inferred: no

- **[standard, medium] No documented request-body cap on POSTs that take bodies**
  - Area: Limits
  - Rule: `conventions.md` Limits: "Set a default body cap and document it."
  - Evidence: 9 transform POSTs plus `transformWikitextToMobileHtml` and math check take `multipart/form-data` or JSON bodies (`wikitext`, `html`, `q`) with no `maxLength` or documented size (spec stats `request_bodies` 16). Not probed: oversized bodies are sent only when a limit is documented. This would be high if the backend has no cap, but the transforms are Parsoid behind production infrastructure, which very likely has one (inferred).
  - Inferred: yes (spec only)

- **[standard, medium] More than one error shape, plus HTML edge pages**
  - Area: Errors
  - Rule: `conventions.md` Errors: "Use one machine-readable error shape for every error."
  - Evidence: (a) `{"httpCode","httpReason"}` (02, 17, 29); (b) `{"status":404,"type":"Internal error"}` (06); (c) the MediaWiki REST shape `{type,title,method,detail,uri,errorKey,messageTranslations,httpCode,httpReason}` (14, 15, 28), and a reduced form with only `messageTranslations,httpCode,httpReason` (12); (d) HyperSwitch problem+json `{type: URI,title,method,uri}` (21); (e) Varnish HTML pages (10, 20, 26). The shapes split by backend: router 404s, the summary service, MediaWiki `rest.php` and legacy RESTBase.
  - Inferred: no (the backend attribution is inferred from the `uri` and `server` values)

- **[standard, medium] Production edge serves HTML error pages instead of API errors**
  - Area: Production behaviour
  - Rule: `api-audit` rules: "A platform error page instead of the API's own error shape goes under Production behaviour." `production.md`: "callers get a clean problem response rather than a platform error page."
  - Evidence: removed routes answer with a 3.4 KB `text/html` "Wikimedia Error" page from `x-cache: cp5027 int` (20, 26). QUERY gets `text/html` "405 Method Not Allowed" from the edge (10). No `x-request-id` correlation fields appear in a machine-readable body.
  - Inferred: no

- **[standard, medium] Endpoints removed inside v1 without a new version or alias**
  - Area: Versioning, naming and methods
  - Rule: `conventions.md`: "Breaking changes need a new version." "When replacing a route, keep the old one working as an alias. Mark it with a Deprecation header…, a Sunset header if the date is known, and a `Link` with `rel="successor-version"`."
  - Evidence: the talk and recommendation routes return 403 with no `Deprecation`, `Sunset` or `Link` headers (20, 26), and the spec still lists them as stable or experimental.
  - Inferred: no

- **[standard, medium] Deprecation headers lack a successor link, and Sunset is past and malformed**
  - Area: Versioning, naming and methods (agent item 12 noted)
  - Rule: `conventions.md`: "Mark it with a Deprecation header (RFC 9745), a Sunset header if the date is known, and a `Link` with `rel="successor-version"`."
  - Evidence: `GET /media/math/formula/{hash}` (21) sends `deprecation: @1788134400` (2026-08-31, valid RFC 9745 form) and `sunset: Mon, 28 September 2026 00:00:00 UTC`. That date is three months past on the audit date and the route still answers. The value is also not an HTTP-date (it should be `Mon, 28 Sep 2026 00:00:00 GMT`), so parsers may reject it. No `Link` header. The spec description names the replacement ("the identical endpoint of the (canonical) Math API on the `wikimedia.org` domain") in prose only.
  - Inferred: no

- **[standard, medium] A GET that stores server-side state**
  - Area: Versioning, naming and methods
  - Rule: `conventions.md` Resources and methods: "GET reads."
  - Evidence: `/paths/~1page~1html~1{title}/get/parameters` `stash`: "Whether to temporary stash data-parsoid metadata in order to support transforming the modified content later… rate-limited on a per-client basis". Not sent.
  - Inferred: yes (spec only)

- **[standard, medium] Responses missing `Cache-Control`, and reads missing `ETag`**
  - Area: Caching and concurrency
  - Rule: `conventions.md`: "Set `Cache-Control` explicitly on every response." "Reads send an `ETag` and honour `If-None-Match` with 304."
  - Evidence: no `Cache-Control` on 7 of 30 responses: 01, 02, 17, 29 (router 404/301), 11 (OPTIONS), 20, 26 (edge 403). No `ETag` on 200 reads `/page/lint/Earth` (23) and `/page/mobile-html-offline-resources/Earth` (30). ETag + 304 does work on summary (05).
  - Inferred: no

- **[standard, medium] Versioned update without `If-Match`**
  - Area: Caching and concurrency
  - Rule: `conventions.md`: "Updates to versioned resources take `If-Match` and return 412 when stale."
  - Evidence: `PUT /data/lists/{id}` declares only `id` and `csrf_token`, with no `If-Match` and no 412 (`/paths/~1data~1lists~1{id}/put`). Spec stats `request:if-match` 3 shows `If-Match` exists elsewhere (transforms), not on list updates. Whether lists are "versioned" can't be confirmed without a session.
  - Inferred: yes (spec only)

- **[standard, medium] Creating POSTs accept no `Idempotency-Key`**
  - Area: Retries and idempotency
  - Rule: `conventions.md`: "Creating POSTs accept `Idempotency-Key`."
  - Evidence: `POST /data/lists/`, `/data/lists/batch`, `/data/lists/{id}/entries/` and `/data/lists/{id}/entries/batch` declare only `csrf_token` (and `id`). Mitigation: list and entry creates are idempotent on a natural key ("On conflict, does nothing and returns the data of an existing list"). That leaves retries safe for these creates, so I rated it medium rather than high.
  - Inferred: yes (spec only)

- **[standard, medium] Lists have no documented page-size default or maximum**
  - Area: Lists
  - Rule: `conventions.md` Lists: "`limit` has a default and a maximum."
  - Evidence: `GET /data/lists/`, `/data/lists/{id}/entries/` and `/data/lists/changes/since/{date}` offer `next` and `sort` but no `limit`, and the descriptions say only "Might be truncated". Live paging was not checked (auth-gated, 15).
  - Inferred: yes (spec only)

- **[standard, low] Missing session answered with 400, not 401**
  - Area: Errors
  - Rule: `conventions.md` Errors: "401 not authenticated."
  - Evidence: `GET /data/lists/` with no cookie → 400 `"title":"rest-permission-denied-anon"`, "Not accessible by anonymous user" (15). A fake cookie gives the same (16). The spec documents only 200 and `default`.
  - Inferred: no

- **[standard, low] Edge 405 sends a generic `Allow` header**
  - Area: Errors
  - Rule: `conventions.md` Errors: "405 with `Allow`." `api-audit` rules: edge blocks are an Errors finding, low.
  - Evidence: `QUERY /page/summary/Earth` → 405 `text/html` with `allow: DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT` (10). The route itself allows only `GET,HEAD` (11). Compare the API-level 405 on a POST route, which correctly says `allow: POST` (12).
  - Inferred: no

- **[standard, low] Removed endpoints answer 403**
  - Area: Errors
  - Rule: `conventions.md` Errors: "Use precise status codes… 404 missing."
  - Evidence: 20, 26 → 403 "endpoint is removed". 404 (or 410 Gone, which the spec already uses on transforms) would say what happened; 403 suggests a permission problem.
  - Inferred: no

- **[standard, low] Timestamp fields are not named `*_at`**
  - Area: Data types
  - Rule: `conventions.md` Data: "Timestamps in ISO 8601 UTC, named `*_at`."
  - Evidence: `"timestamp":"2026-12-26T22:34:07Z"` (03, 13). The value format passes.
  - Inferred: no

- **[standard, low] Field naming mixes styles**
  - Area: Data types
  - Rule: `conventions.md` Data: "One field-naming style everywhere, including errors and query bodies."
  - Evidence: snake_case `wikibase_item`, `extract_html`, `page_id` (03, 13); camelCase `leadImage`, `showInGallery` (19), `messageTranslations`, `errorKey`, `httpCode` (14); kebab-case `continue-from` (spec, `GET /data/lists/`). The same concept also changes type: `"revision":"1393442971"` (string, 03) versus `"rev":1393442971` (integer, 13).
  - Inferred: no

- **[standard, low] Creates return 200 without `Location`**
  - Area: Versioning, naming and methods
  - Rule: `conventions.md`: "`201 Created` with a `Location` header for creation."
  - Evidence: `POST /data/lists/` and `POST /data/lists/{id}/entries/` document only `200` and `default` (spec stats `creates_201` 0). Natural-key dedup returning an existing list justifies 200 on a replay, but not on a first create.
  - Inferred: yes (spec only)

## Opinions

- **[opinion, low] Errors echo internal backend paths**
  - Why: the standard bans upstream URLs only in 500s. Here 400s carry `"uri":"/w/rest.php/v1/revision/notanumber/html"` (14) and `/w/rest.php/readinglists/v0/lists/` (15, 28), revealing the internal routing. They also name the parameter `id` while the public route calls it `revision`, which confuses callers.
  - Evidence: 14, 15, 28.
- **[opinion, low] An unacceptable `Accept` is ignored**
  - Why: `Accept: application/xml` on summary returns 200 JSON (24) rather than 406. This is common and harmless, but it's a silent contract.
  - Evidence: 24.
- **[opinion, low] Unknown and invalid query values are silently accepted**
  - Why: `redirect=bogus` → 200 (18). The rule for a documented boolean is already raised under Contract and docs; the wider point is that no query parameter is validated strictly.
  - Evidence: 18.
- **[opinion, low] Validation runs before authentication on Reading lists**
  - Why: an anonymous caller with a bad date gets a validation 400 (28) rather than the auth error (15), so unauthenticated callers can probe parameter rules. It's harmless here, but the order is inconsistent.
  - Evidence: 15, 28.
- **[opinion, low] `Vary: Accept-Language` appears on some summary responses and not others**
  - Why: the Earth summary sends `vary: Accept-Language, x-restbase-compat, Accept-Encoding` (03, 18, 24), while other titles send `vary: x-restbase-compat, Accept-Encoding` (07, 08). The spec says `Accept-Language` changes the response on variant wikis. Inconsistent `Vary` risks cache mixing on wikis with LanguageConverter (en has none, so no impact here).
  - Evidence: 03, 07, 08.
- **[opinion, low] Unbounded single responses**
  - Why: `GET /page/html/Earth` returns 1,540,717 bytes in one response (22), and media-list returns 36,858 bytes unpaged (19). That is fine for a page renderer, but costly for an agent's context.
  - Evidence: 19, 22.

## Ambiguous

- **[ambiguous] ETag and body `tid` disagree**
  - Rules: the spec describes the summary ETag as `"{revision}/{tid}"`. The standard is silent on whether an ETag must match a body field.
  - Evidence: summary ETag `W/"1393442971/6321ba40-…"` while the body has `"tid":"760c5bae-…"` (03). Media-list's ETag and body `tid` do match (19). The spec documents a strong form; live tags are weak (`W/`).
- **[ambiguous] Is natural-key dedup an acceptable stand-in for `Idempotency-Key`?**
  - Rules: "Creating POSTs accept `Idempotency-Key`" versus the documented-alternative rule, which covers named defaults such as error shape or paging but not idempotency explicitly.
  - Evidence: "On conflict, does nothing and returns the data of an existing list" (`POST /data/lists/`). Scored as a medium finding, with the mitigation noted.

## Agent readiness

The checklist comes from an IETF individual draft (draft-gaikwad-agent-friendly-http-api-profile-01), not a standard.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | no | 41 of 49 operations have no `operationId` (spec stats). Some that exist are not verb-noun (`getContent-media-list`). |
| 2 | Descriptions say when to use, when not to, side effects | no | Many descriptions are only a stability link (`/page/`, `/page/html/{title}/{revision}`). Side effects (`stash`) are documented on the parameter, not the operation. |
| 3 | Strict inputs, enums, unknown fields rejected | no | `redirect=bogus` accepted (18). Request bodies are not strict (0/16). Integer and timestamp path params are validated (14, 28). |
| 4 | Small responses, field selection, list default and maximum sizes | no | No field selection. 1.5 MB HTML (22). No documented list limits. |
| 5 | Pagination with a ready-to-use next step | yes | Docs only: Reading lists return a `next` continuation token (auth-gated, so no live evidence). |
| 6 | Stable, documented order for every list | no | Reading lists document the `sort` order. Media-list (19) and lint (23) arrays have no documented order. |
| 7 | Conditional reads | yes | ETag + 304 on summary (05). ETags on title, html, media-list and i18n (13, 22, 19, 27). Exceptions: lint (23) and offline-resources (30), neither a core route. |
| 8 | Stable error codes and retry advice | no | Only the MediaWiki REST shape has `errorKey` (14, 15, 28). Others have no code (02, 06). There is no retry indication anywhere. |
| 9 | Idempotency keys on writes with an effect | no | None declared on the 4 creating POSTs. Natural-key dedup is documented, but the provider gives no reason for the missing key. |
| 10 | Risky writes previewable or confirmable, and marked | no | `DELETE /data/lists/{id}` has no preview and no risk metadata. A CSRF token is not a confirmation step. |
| 11 | Machine-readable limits and wait advice | no | No rate-limit headers or `Retry-After` in 30 responses. Limits are prose only. |
| 12 | Machine-readable deprecations named in the description | no | Math is marked (21, `deprecated: true`), but list creates are deprecated in prose only, and removed routes are not marked at all (20, 26). |
| 13 | Correlation id accepted, passed through, logged | no | `x-request-id` is always sent, but the client's `X-Request-Id` was replaced (22). No echo of `traceparent` is visible. |
| 14 | Returned content marked as data | no | Editor-supplied HTML and text (`extract_html`, `displaytitle`, revision `comment`) sit beside control fields with no untrusted marking (03, 13). |

Totals: 2 yes, 12 no, 0 n/a, 0 not checked → `gap`, medium. No item blocks a read-only agent task outright.

## Insights

- **Strengths:**
  - CDN-first read design that others could copy. Summary sets explicit split TTLs (`cache-control: s-maxage=1209600, max-age=300`, 03), purged on edit. Weak ETags encode `revision/render-id`, and `If-None-Match` gives a clean 304 that carries the full header set (05). HEAD matches GET exactly, headers and ETag included (04 vs 03, 25 vs 22).
  - Versioned content profiles in `Content-Type` (`profile="…/Specs/Summary/1.5.0"`, 03) tell clients which schema revision they got without breaking the URL version. The spec just hasn't kept up (it pins 1.4.2).
  - CORS is right for a public read API: `ACAO: *`, no credentials, a preflight answered with a precise `Allow: GET,HEAD` (11), and CORS headers on error responses too (06, 14).
  - Field-level validation errors on `rest.php`-backed routes are good: `name`, `value`, `failureCode` and a translated message (14, 28).
  - The one deprecated group uses the RFC 9745 structured `Deprecation: @epoch` form (21), so the machinery exists. It just isn't applied to the routes actually being removed.
- **Patterns:**
  - **One façade, many backends, no shared edge contract (inferred).** The `uri` values (`/w/rest.php/v1/…`, `/w/rest.php/readinglists/v0/…`), `server: mw-api-ext…` on html (22) and HyperSwitch on math (21) show `rest_v1` routes now proxied to several services. Each brings its own error shape, cache policy (`max-age=5` on html and title versus 14 days on summary), naming style and ETag habit. That one cause explains the error-shape, naming, ETag and Cache-Control findings.
  - **The spec is a frozen RESTBase artefact.** Old media-type profiles, `x-amples` for a monitoring tool, `x-monitor: true` on a decommissioned route, the 301/302 redirect semantics of the old RESTBase storage layer, and a revision schema that doesn't match the new backend all point to a spec nobody regenerates as routes migrate.
- **Surprises:**
  - `redirect=false` and `redirect=true` behave the same. Redirect titles silently resolve to the target with 200 (08, 09). Clients that rely on the documented 302 to detect redirects will never see one. The only hint is `titles.canonical` differing from the requested title.
  - `/page/title/{title}` returns `"tid":"DUMMY"` (13).
  - A route past its own `Sunset` date still serves (21).
  - The `/page/` "entry points" index (02) and an empty title (29) fall to a bare router 404 with no `Cache-Control` and no CORS headers, unlike every routed response.

## Not checked

- Reading-lists behaviour with a session: ownership (another user's list), paging limits, sort enforcement, CSRF and update concurrency. No test credential was provided.
- All POST, PUT and DELETE operations (transforms, math check, Reading-lists writes): forbidden by the brief. Body caps, 415/422 handling and `stash` behaviour were scored from the spec.
- `GET /data/citation/{format}/{query}`: it makes the server fetch a caller-supplied URL or identifier upstream (skill rule).
- Oversized-body (413) checks: no documented limit.
- Rate-limit behaviour under load (429, `Retry-After`): would need exceeding 200 req/s.
- Live `Accept-Language` variant behaviour: English Wikipedia has no LanguageConverter variants.
- Whether `traceparent` is propagated and logged server-side: not visible from outside.
- Full OpenAPI lint (Redocly or Spectral): not run. Structural check only, via spec stats.
- Clients and Testing rows: no access to official SDKs or the CI suite.

## Requests sent

- GET: 26
- HEAD: 2
- OPTIONS: 1
- QUERY: 1 (`/page/summary/{title}`, the 405 check; the edge blocked it, so no more QUERY probes)
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- No response: 0
- Total: 30 of 30

Evidence files: `scratch/` to `scratch/`. Spec copy: `scratch/`.

## Next steps

Offered, not taken.

- **Contract fixes (for `openapi-docs`):**
  - `GET /page/talk/{title}`, `GET /page/talk/{title}/{revision}`, the three `/data/recommendation/…` GETs: set `deprecated: true` now and state the removal ticket and date, or remove them from the served spec. Reason: they return 403 (20, 26).
  - `GET /page/`: remove it, or restore the listing. Reason: it 404s (02).
  - All error responses: change the media type to `application/json`, or make the backends send `application/problem+json`, and document the actual shape(s). Reason: 9 of 10 JSON errors contradict the declared `problem` schema.
  - `/page/summary/{title}` and the other `/page/*` GETs: replace the 301/302 and `redirect` descriptions with the actual resolve-and-200 behaviour, or restore the redirects. Reason: 07–09.
  - `#/components/schemas/revision`: make `items` an array and drop the `count` requirement. Reason: 13.
  - `summary.timestamp`: add `format: date-time` and fix `example: []`. Reason: wrong-type example.
  - Add a `securitySchemes` entry (`apiKey` in cookie) and `security` on the 13 Reading-lists operations, with 401 responses. Reason: undeclared auth.
  - Add `operationId` to the 41 operations without one; convert `x-amples` into standard `examples`; define the `offline`, `Talk pages` and `Mobile` tags; add `deprecated: true` to `POST /data/lists/` and `POST /data/lists/{id}/entries/`; update media-type profiles to the live versions.
  - Document rate limits as headers (`RateLimit`/`RateLimit-Policy`) and add `maxLength` or documented caps to transform request bodies.
- **Server fixes:** send `Deprecation`, `Sunset` (a valid HTTP-date) and `Link: rel="successor-version"` on routes being retired, and return 410 with a JSON body instead of an edge HTML 403. Unify errors at the edge into one shape. Add `Cache-Control` to router 404s. Return 401 for missing sessions on Reading lists. Fix the `Sunset` value on the math routes.
- **Re-audit with a test session** to score Reading-lists ownership, paging and CSRF.
