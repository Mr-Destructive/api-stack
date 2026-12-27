# Verification of wikimedia.md

Checked against the installed `api-audit` skill (`local/`), the `api-design` references (`conventions.md`, `production.md`), `openapi-docs` and `agent-api`. Probes: `scratch/`. Spec re-downloaded (`curl -L`, 106,848 bytes, byte-identical to the auditor's copy) and re-run through `spec_stats.py`; every count the report cites matches. One extra request sent by the verifier: `v01` = OPTIONS preflight to `/transform/wikitext/to/lint` (saved under `verify/v01.headers`).

| Item | Verdict | Evidence | Note |
|---|---|---|---|
| F1 Served contract documents removed/decommissioned endpoints; `/page/` 404 | confirmed | 20, 26 (403 text/html "removed"/"decommissioned"); 02 (404 `{"httpCode":404,...}`); spec: neither op `deprecated`, talk `x-monitor: true`, `/page/` summary "List page-related API entry points", 200 `listing` | Rule quotes exist (openapi-docs checklist line, conventions "Nothing in that list may 404"). |
| F2 Error responses contradict declared media type and schema | confirmed | 02, 06, 12, 14, 15, 16, 17, 28, 29 are `application/json`; 21 is `application/problem+json`; spec_stats `error_response_media_types {'application/problem+json': 105}`; summary 404 `$ref problem`; 06 body `{"status":404,"type":"Internal error"}` | |
| F3 Documented redirects never happen | confirmed | spec summary `redirect` param: "return HTTP 302 … supply `false` … to get a 200"; 301 for non-normalised titles; 07, 08, 09 all 200, 08/09 same ETag; 18 `redirect=bogus` 200 | |
| F4 Revision schema does not match live body | confirmed | `#/components/schemas/revision` required `[count, items]`, `items` = single `revisionInfo` ref; 13 body `{"items":[{…"tid":"DUMMY"…}]}` | |
| F5 Contract quality gaps | confirmed | spec_stats: missing_operationId 41, request_bodies_with_example 0/16, success_responses_with_example 0/49, request_bodies_strict 0, error_responses_default_only 48/105, tags_used_but_not_defined 3 (offline, Talk pages, Mobile); `summary.timestamp` no format, `example: []`; profiles Summary/1.4.2 and HTML/2.1.0 in spec vs 1.5.0 (03) and 2.8.0 (22); both list creates say "deprecated and might be removed" in prose, `deprecated` count is 3 (all Math) | |
| F6 Auth-gated routes with no security scheme | confirmed | spec_stats `security_scheme_types: []`, `global_security: False`; 15 anon → 400 `rest-permission-denied-anon` | Minor: 11 of 13 Reading-lists descriptions state the cookie requirement; the two batch ops say only "See `POST /lists/`". |
| F7 Rate limits in prose only, no headers | confirmed | `info.description` "no more than 200 requests/s"; transforms "Rate limit: 25 req/s (5 req/s when `stash: true`)"; citation "1 request per second"; grep of all 30 raw probes for `ratelimit`/`retry-after`: 0 hits | Quotes the explore.md "prose only is a Contract and docs finding" line but files under Limits; the headers rule it also quotes is a Limits rule, so filing is acceptable. |
| F8 No documented request-body cap | confirmed | 11 transform/math POSTs carry `multipart/form-data` (lint also `application/json`) bodies, no size documented | Medium with a stated condition for high matches skill section 3. |
| F9 More than one error shape plus HTML | confirmed | (a) 02/17/29, (b) 06, (c) 14/15/16/28 and reduced 12, (d) 21, (e) 10/20/26 | |
| F10 Production edge serves HTML error pages | confirmed | 20, 26 `server: Varnish`, `x-cache: cp5027 int`, 3457/3493-byte HTML; 10 HTML 405 | 10 comes from `server: HAProxy`, not Varnish as the scorecard row implies; immaterial. |
| F11 Endpoints removed inside v1 without new version or alias | partly right | 20, 26 carry no Deprecation/Sunset/Link | The claim "the spec still lists them as stable or experimental" is half wrong: talk is `experimental`, but morelike is documented `unstable`. Removing an `unstable` route is arguably not a breaking-change violation. |
| F12 Deprecation headers lack successor Link; Sunset past and malformed | confirmed | 21: `deprecation: @1788134400` (= 2026-08-31 00:00 UTC), `sunset: Mon, 28 September 2026 00:00:00 UTC` (full month name and "UTC" are not IMF-fixdate), no `Link` | |
| F13 GET that stores server-side state (`stash`) | confirmed | spec `/page/html/{title}` param `stash`: "temporary stash data-parsoid metadata … rate-limited … max 5 requests per second per client" | Spec only, marked inferred. Medium is right for a flat rule without impact. |
| F14 Missing Cache-Control; reads missing ETag | confirmed | no `cache-control` in 01, 02, 11, 17, 20, 26, 29 (7/30); no `etag` in 23, 30; 05 is 304 | |
| F15 Versioned update without If-Match | confirmed | `PUT /data/lists/{id}` params only `id`, `csrf_token`; responses 200/default | Report correctly says "versioned" can't be confirmed. |
| F16 Creating POSTs accept no Idempotency-Key | confirmed | 4 creates declare only `csrf_token` (+`id`); list create "On name conflict, does nothing…", entry create "On conflict, does nothing…" | Report quotes the entry wording for the list create; both exist. |
| F17 Lists have no documented limit default/max | confirmed | `GET /data/lists/`, `/{id}/entries/`, `/changes/since/{date}` params are only `next`, `sort`/`date`; "Might be truncated" | |
| F18 Missing session → 400 not 401 | confirmed | 15, 16 → 400; spec 200/default only | Low is right ("two valid codes"/status choice). |
| F19 Edge 405 generic Allow | confirmed | 10 `allow: DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT`; 11 `allow: GET,HEAD`; 12 `allow: POST` | Low per rules.md edge-block rule. |
| F20 Removed endpoints answer 403 | confirmed | 20, 26; spec uses 410 on transforms | |
| F21 Timestamps not named `*_at` | confirmed | 03, 13 `"timestamp":"2026-12-26T22:34:07Z"` | |
| F22 Field naming mixes styles | confirmed | 03 `wikibase_item`; 19 `leadImage`, `showInGallery`; 14 `messageTranslations`, `errorKey`; spec `continue-from`; 03 `"revision":"1393442971"` vs 13 `"rev":1393442971` | |
| F23 Creates return 200 without Location | confirmed | spec_stats `creates_201: 0`; both list creates document 200/default | |
| O1 Errors echo internal backend paths | confirmed | 14 `"uri":"/w/rest.php/v1/revision/notanumber/html"`, `"name":"id"`; 15, 28 `/w/rest.php/readinglists/v0/…` | |
| O2 Unacceptable Accept ignored | confirmed | 24 `Accept: application/xml` → 200 JSON | |
| O3 Unknown and invalid query values silently accepted | partly right | 18 `redirect=bogus` → 200 | No unknown parameter was ever sent, so "no query parameter is validated strictly" is an overgeneralisation from one invalid value. |
| O4 Validation runs before authentication | confirmed | 28 anon → 400 `badtimestamp`; 15 anon → 400 `rest-permission-denied-anon` | |
| O5 Inconsistent `Vary: Accept-Language` | confirmed | 03, 18, 24 include it; 07, 08 don't | |
| O6 Unbounded single responses | confirmed | 22 1,540,717 bytes; 19 36,858 bytes | |
| A1 ETag and body `tid` disagree | confirmed | 03 ETag `…/6321ba40-01e5-…` vs body `"tid":"760c5bae-017c-…"`; 19 ETag and tid both `760c59db-017c-…`; spec 200 header "Syntax: \"{revision}/{tid}\"" (strong); live weak | |
| A2 Natural-key dedup vs Idempotency-Key | confirmed | spec wording as above | |
| Insight: CDN-first caching, 304, HEAD = GET | confirmed | 03 `s-maxage=1209600, max-age=300`; 05 304 with full headers; 04 vs 03, 25 vs 22 same status/ETag | |
| Insight: versioned content profiles | confirmed | 03 profile Summary/1.5.0; spec 1.4.2 | |
| Insight: CORS right incl. on errors (06, 14) | partly right | 06, 14, 11 have CORS | CORS is absent on the router 404s (02, 17, 29), edge 405 (10) and edge 403s (20, 26), six of the 14 error responses. The strength is overstated (see false negatives). |
| Insight: field-level validation errors | confirmed | 14, 28 `name`, `value`, `failureCode`, `messageTranslations` | |
| Insight: RFC 9745 Deprecation form exists | confirmed | 21 | |
| Pattern: one façade, many backends (inferred) | confirmed | `server: envoy` (02), `production-tls` (03), `mw-api-ext…` (12–16, 22), `restbase1032` (21); `uri` values | Marked inferred, as required. |
| Pattern: spec is a frozen RESTBase artefact | confirmed | old profiles, `x-amples` (14 ops), talk `x-monitor: true`, revision schema | Inferred, plausible. |
| Surprise: `redirect=false` and `redirect=true` behave the same | partly right | 08 (no param), 09 (`false`) identical | `redirect=true` was never sent; the comparison is default vs false. |
| Surprise: `"tid":"DUMMY"` | confirmed | 13 | |
| Surprise: route past its Sunset still serves | confirmed | 21 answers via restbase with problem+json | |
| Surprise: router 404s lack Cache-Control and CORS | confirmed | 02, 29 | |
| Scorecard: Contract and docs gap/medium | confirmed | as F1–F6 | |
| Scorecard: Versioning, naming and methods gap/medium | confirmed | F11–F13, F23 | |
| Scorecard: Data types gap/low | confirmed | F21, F22; `money_like_number_fields 0` | |
| Scorecard: Errors gap/medium | confirmed | F9, F18–F20 | |
| Scorecard: Lists gap/medium | confirmed | F17; 19, 23 | |
| Scorecard: Caching and concurrency gap/medium | confirmed | F14, F15 | |
| Scorecard: Retries and idempotency gap/medium | confirmed | F16 | |
| Scorecard: Limits gap/medium | partly right | F7, F8 | Says "13 transform/math POSTs that take a body"; the spec has 11 (10 transforms + math check). The 16 request bodies minus 5 Reading-lists bodies = 11, which F8 itself implies. |
| Scorecard: Auth pass | confirmed | 15, 16; rules.md public-by-design rule overrides "can't be pass", ownership listed under Not checked | |
| Scorecard: Production behaviour gap/medium | confirmed | F10 | |
| Scorecard: Observability pass | confirmed | `x-request-id` in all 30 probes (grep -L found none missing); 22 client id `audit-probe-23` replaced, which conventions allow | |
| Scorecard: Agent readiness gap/medium (2 yes, 12 no) | confirmed | Rechecked all 14 rows: item 5 "docs only" yes per skill section 5; item 7 yes with non-core exceptions; item 13 no per the explicit "sends its own id but ignores the client's" rule | |
| Scorecard: QUERY fit pass | confirmed | `get_ops_with_nested_query_params 0`; math check stores formulas ("previously-stored formula via `/media/math/check`") | |

## False negatives

1. **Lint and offline-resources success schemas contradict the live body.** Spec `GET /page/lint/{title}` 200 schema is `{"type":"object"}`, but 23 returns a JSON array (`[{"type":"duplicate-ids",…}]`). Spec `GET /page/mobile-html-offline-resources/{title}` 200 schema is `{"type":"string"}`, but 30 returns an array of URLs. Same "Nothing in the document describes behaviour the server doesn't have" rule as F4. The audit probed both routes and missed both mismatches.
2. **Summary body carries fields the schema doesn't declare.** 03 live keys include `type`, `revision`, `tid`, `wikibase_item`, `content_urls`, `namespace`, `description_source`, none of them in `#/components/schemas/summary/properties` (which has `coordinates`, absent live). Skill section 2 Conformance: "responses match the contract". `type` (standard/disambiguation) is a field clients branch on.
3. **Custom headers clients need are not exposed to browsers.** Every CORS response sends only `access-control-expose-headers: etag` (03, 21, 22, v01). `x-request-id`, `deprecation`, `sunset` (21) and `content-revision-id` (22) are unreadable from browser JS. `production.md`: "Expose custom headers to browsers explicitly." The skill's header checklist names `Access-Control-Expose-Headers` explicitly.
4. **Six of the 14 error responses carry no CORS headers.** Router 404s 02, 17, 29, edge 405 10 and edge 403s 20, 26 have no `access-control-allow-origin`, so browser clients can't read the status or body. The skill's CORS check: "CORS headers on error responses too". The report mentioned 02/29 only as a surprise, scored nothing, and listed CORS-on-errors as a strength.
5. **CORS preflight blocks POSTs to POST-only routes.** v01: `OPTIONS /transform/wikitext/to/lint` with `Access-Control-Request-Method: POST` → 204 with `access-control-allow-methods: GET,HEAD`. 12 (GET on a POST-only route) also advertises `GET,HEAD`. The spec accepts `application/json` on that route, and a JSON POST needs a preflight, so browsers will refuse cross-origin JSON calls. This is an opinion or production-behaviour item (`production.md`: check "CORS preflights"), not a quoted standard violation.

confirmed 50, partly right 5, false positive 0, unsupported 0, misgraded 0, false negatives 5
