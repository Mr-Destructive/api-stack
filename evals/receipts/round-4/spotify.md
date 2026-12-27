# API audit report: Spotify Web API

## Summary

- **API:** Spotify Web API, `https://api.spotify.com/v1`. Contract: `https://developer.spotify.com/reference/web-api/open-api-schema.yaml` (OpenAPI 3.0.3, "Personal tier"). Companion docs read: Concepts › API Calls, Concepts › Quotas & Rate Limits, Access tiers.
- **Scope:** 55 operations in 46 paths (spec_stats: 37 GET, 11 PUT, 5 POST, 2 DELETE). A sibling spec exists for the Business tier (`open-api-schema-business.yaml`, 96 operations, 34 marked `deprecated`). It was listed and diffed but not graded. The 41 operations found only in the Business spec (for example `/audio-features`, `/browse/*`, `/users/{id}`) are not counted as missing. No OAuth token was provided, so every documented route answers 401 before it checks the route, method or parameters (probes 01, 06, 11, 12, 22). Following the "one probe per distinct behaviour" rule, the live sample covered one album read (GET, HEAD, OPTIONS, CORS, fake credential, Accept, trailing slash, case), `/search` (QUERY, missing `q`, URL length), `/me`, a POST-only route under GET, three Business-only routes, and the discovery and unknown routes. Everything that needs a valid token was graded from the contract and docs only. 28 of 30 requests used. No 429 was received.
- **Depth areas:** (1) the edge and gateway layer: CORS, oversized input, unknown routes; (2) errors and rate limits: docs vs spec vs live; (3) lists and paging: spec `limit` bounds vs descriptions, cursor style; (4) Library and Playlist writes: idempotency and retry guidance; (5) contract quality for agents.
- **Graded against:** the `api-design` standard (plus `openapi-docs` for the contract row and `agent-api` for agent readiness), not Spotify's own guidelines. Several rules, such as RFC 9457 errors and `RateLimit-*`, are conventions Spotify never adopted. Those are scored as documented alternatives where the docs describe them.
- **Overall:** The auth layer is clean and consistent. It sends RFC 6750 `WWW-Authenticate` with distinct `missing_token` and `invalid_token` codes, and it enforces auth on every route, including unknown methods. The docs are unusually candid about retries, quotas and timestamp formats. The weak spots are at the edge and in the contract. CORS reflects any origin, including `null`, together with `Access-Control-Allow-Credentials: true`, and does not send `Vary: Origin`. An over-long URL produces an Envoy plain-text 503 that tells clients to retry something that will never succeed. Responses carry no `Cache-Control`, no request id and no machine-readable rate-limit headers. The spec documents no headers at all, leaves request bodies open (`additionalProperties: true`), and omits the `reason` error field and the 404 and 5xx responses that the docs promise. **Fix first:** CORS. Allow an explicit list of origins or drop `Access-Control-Allow-Credentials`, and add `Vary: Origin`.
- **Top three findings:**
  - medium (would be high if any `api.spotify.com` route accepts cookie auth): arbitrary and `null` origins reflected with credentials allowed (probes 04, 07, 26)
  - medium: a URL over the gateway limit returns `503 text/plain` "upstream connect error…" instead of a 414 problem, and the docs tell clients to retry 503s (probes 24, 28, with 27 as the control)
  - medium: the contract documents no response headers and no `reason` field, while the docs rely on `Retry-After`, `ETag`, `Cache-Control` and `error.reason` for retry and quota handling (spec_stats `watched_headers_documented: {}`, spec line 3335)

## Scorecard

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | spec_stats: 0/7 strict request bodies (10 explicit `additionalProperties: true`), 1/57 success examples, 0 documented headers, 12/12 tags without descriptions, 404 on 2/55 operations, no 5xx; `limit` minimum 0 vs "Minimum: 1" in 13 operations; `ErrorObject` lacks `reason`; 3 bare-`ErrorObject` 400s. Full lint did not run (structural check only: 0 unresolved refs, 0 duplicate operationIds) |
| Versioning and naming | gap | medium | 2/2 `201` creates without `Location` (spec_stats); operationIds are kebab-case, not camelCase; `/v1` in the path, unknown `/v2` returns 410 (19) |
| Data types (dates, money) | gap | medium | playback `timestamp` and recently-played `before`/`after` are Unix ms integers (spec 3269, 2019ff); `release_date` is `YYYY`, `YYYY-MM` or `YYYY-MM-DD`, named `*_date`; `added_at` and `played_at` are ISO 8601 (pass). No money fields (spec_stats `money_like_number_fields: 0`; the 9 floats are audio metrics) |
| Errors | gap | medium | documented alternative envelope `{"error":{"status","message"}}` (01) instead of RFC 9457; unknown routes return 410 with an empty `message` (08, 10, 19, 21); 405 not checked (auth first) |
| Lists | gap | medium | 13 offset-paged operations vs 2 cursor-paged (spec_stats); the recently-played "cursor" is a raw Unix ms timestamp, not opaque; `next` URL in body (strength); live limits not checked |
| Caching and concurrency | gap | medium | no `Cache-Control` on any response (01–28); ETag documented only in the prose guide, not in the spec; 304 and `Vary: Authorization` on 200 not checked |
| Retries and idempotency | gap | medium | no `Idempotency-Key` on `create-playlist` (line 1087) or `add-items-to-playlist` (872); docs say "don't retry them automatically" |
| Limits | gap | medium | no `RateLimit-*` headers, and `Retry-After` not exposed to browsers (no `Access-Control-Expose-Headers`, probe 07); documented caps on ids (20/50), `q` (`maxLength: 250`) and search offset+limit ≤ 1000 are strengths; body cap not documented |
| Auth | gap | medium | OAuth 2.0 bearer with per-operation scopes (strength); CORS reflects any origin, including `null`, with credentials (04, 05, 07, 26). Wrong-scope and cross-user checks not checked: no token |
| Security risks | gap | low | 503 body leaks proxy internals: "upstream connect error or disconnect/reset before headers. reset reason: remote reset" (24, 28); HSTS and `nosniff` present (01) |
| Production behaviour | gap | medium | gateway URL limit surfaces as a platform 503 page, not a clean problem (24, 28 vs 27); no status page or changelog review beyond docs nav |
| Observability | gap | medium | no request id on any response; client `X-Request-Id` and `traceparent` not echoed (07) |
| Testing | not checked | - | no access; no public conformance suite found |
| Clients | not checked | - | no official Web API client library was verified in this session (the docs list playback SDKs only) |
| Agent readiness | gap | medium | 2 yes, 12 no, 0 n/a, 0 not checked (see table) |
| QUERY fit | pass | - | no reads with a body; 0 nested GET parameters (spec_stats); `/search` input is flat and capped at 250 characters. QUERY reached the auth layer (06), so the edge doesn't block it |

## Operations

Sample plus counts. Every documented operation needs OAuth (`security: oauth_2_0` on 55/55). Unauthenticated, every one returns 401 (probes 01, 06, 11, 12, 20, 22).

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET | /albums/{id} | oauth2 | read | yes | 01, 02, 07, 17, 18, 23 → 401 | keep GET |
| HEAD | /albums/{id} | oauth2 | read | implicit | 03 → 401, same headers, no body | keep GET |
| OPTIONS | /albums/{id} | none for preflight | read | no | 04 → 200 preflight; 22 (no Origin) → 401 | n/a |
| GET | /search | oauth2 | read | yes | 11, 27 → 401; 24, 28 → 503 | keep GET |
| QUERY | /search | oauth2 | read | no | 06 → 401 (auth first; 405 not checked) | keep GET |
| GET | /me | oauth2 | read | yes | 20 → 401 `invalid_token`; 26 preflight | keep GET |
| GET | /me/player/next | oauth2 | (POST-only route) | POST only | 12 → 401, not 405 | n/a (write) |
| GET | /audio-features/{id}, /browse/new-releases, /users/{id} | oauth2 | read | Business spec only | 13, 14, 15 → 401 (routed, unlike unknown paths) | keep GET |
| GET | /v1/ , /v1/no-such-route-audit, /v2/albums/{id} | none | – | no | 08, 10, 19, 25 → 410; HEAD 21 → 410 | – |
| GET | / | none | – | no | 09 → 301 to developer.spotify.com | – |
| GET (http) | http://…/v1/albums/{id} | none | – | – | 16 → 301 to https | – |
| 36 other GETs | catalog, library, player, playlists | oauth2 | read | yes | spec only | keep GET (flat id lists and scalars) |
| 11 PUT, 5 POST, 2 DELETE | playlists, library, player | oauth2 | write | yes | spec only, not probed | n/a (write) |

## Findings

- **[standard, medium] Any origin, including `null`, is reflected with `Access-Control-Allow-Credentials: true`**
  - Area: Auth
  - Rule: conventions.md › Auth: "CORS: `Access-Control-Allow-Origin: *` only for public APIs without credentials. Never reflect arbitrary origins together with credentials."
  - Evidence: 04 (preflight, `Origin: https://audit-probe.example`) → `access-control-allow-origin: https://audit-probe.example`, `access-control-allow-credentials: true`. 07 (actual GET) reflects the same origin. 26 (`Origin: null` on `/me`) → `access-control-allow-origin: null` with credentials allowed. Requests without Origin get `*` plus `credentials: true` (01), a combination browsers reject.
  - Severity: "Never" is strong wording. Auth is a bearer token that page script must attach itself, so a hostile origin gains nothing unless `api.spotify.com` also accepts ambient credentials such as cookies, and that couldn't be tested. That makes it medium, and it would be high if any route authenticates from cookies.
  - Inferred: no (behaviour); impact inferred

- **[standard, medium] Origin changes the response but `Vary: Origin` is missing**
  - Area: Caching and concurrency
  - Rule: conventions.md › Caching: "Send `Vary` for every request header that changes the response."
  - Evidence: 01 (no Origin) → `access-control-allow-origin: *`. 07 (with Origin) → the reflected origin. Both send only `vary: Accept-Encoding`. With no `Cache-Control` either, a shared cache may serve one origin's CORS headers to another.
  - Inferred: no

- **[standard, medium] An oversized URL returns an Envoy plain-text 503 instead of a clean 414 problem**
  - Area: Production behaviour
  - Rule: production.md: "Set your own limits below the platform's, so callers get a clean problem response rather than a platform error page." conventions.md › Errors: "413 too large… 429 and 503 with `Retry-After` where a wait helps."
  - Evidence: 24 and 28 (`/search?type=album&q=` + 16,000 characters) → `HTTP/2 503`, `content-type: text/plain`, body `upstream connect error or disconnect/reset before headers. reset reason: remote reset`, only `via: 1.1 google`, no `Retry-After`. Reproduced twice. The 8,000-character control (27) → normal 401 JSON. The API Calls guide says of 503: "Retry with backoff if the request is safe to repeat", and GET is, so clients will retry a request that can never succeed. The spec caps `q` at `maxLength: 250`, but that cap is never reached because the gateway fails first.
  - Inferred: no (the limit lies between 8 KB and 16 KB; exact threshold not measured)

- **[standard, medium] The spec documents no response headers and no `reason` field, though the docs rely on them**
  - Area: Contract and docs
  - Rule: openapi-docs › Headers that matter: "Document these wherever they apply: `ETag` and `If-None-Match` on reads… `Retry-After` and `RateLimit-*`". openapi-docs › Errors: "Document the fields an agent acts on… and any recovery field your API uses." rules.md: "Docs promise more than the spec: … raise a second finding under Contract and docs."
  - Evidence: spec_stats `watched_headers_documented: {}`, `all_headers_documented: {}`. `ErrorObject` (spec line 3335) has only `status` and `message`. The Quotas & Rate Limits page tells clients to branch on `"reason": "QUOTA_EXCEEDED"` and to read `Retry-After`. API Calls lists `ETag`, `Cache-Control` and `Retry-After` as response headers. The `TooManyRequests` response (line 2270) declares neither.
  - Inferred: no

- **[standard, medium] Request bodies explicitly allow unknown fields**
  - Area: Contract and docs
  - Rule: openapi-docs › Parameters and schemas: "Request bodies set `additionalProperties: false`. A typo should fail, not get ignored."
  - Evidence: spec_stats `request_bodies_strict: 0` of 7. `additionalProperties: true` appears 10 times (lines 786, 903, 962, 1103, 1595, 1609, 1705, 1713, 1727, 1731: change-playlist-details, add-items-to-playlist, reorder-or-replace, create-playlist, transfer-playback, start-playback). Live behaviour not checked (writes).
  - Inferred: no (contract)

- **[standard, medium] Spec `limit` bounds contradict their own descriptions**
  - Area: Contract and docs
  - Rule: openapi-docs: "The description and the schema must agree… If it says up to 100, set `maximum: 100`."
  - Evidence: `QueryLimit` (line 5619) has description "Default: 20. Minimum: 1. Maximum: 50." but `minimum: 0`. The same mismatch appears in 13 operations (scripted count over all `limit` parameters, for example get-an-albums-tracks, get-recently-played and get-an-artists-albums, which says "Minimum: 1. Maximum: 10" with `minimum: 0`). Live behaviour for `limit=0` not checked (auth first).
  - Inferred: no

- **[standard, medium] Error responses are under-documented and use two shapes**
  - Area: Contract and docs
  - Rule: openapi-docs › Every operation: "`responses`: Every success, and every documented failure: 401, 403, 404, 409, 422, 429 where they apply." openapi-docs › Errors: "One shared problem schema… referenced everywhere."
  - Evidence: only 2 of 55 operations document 404 (get-an-audiobook, get-playlists-items). The API Calls status table promises 404 ("The resource doesn't exist") and 500/502/503, none of which appear in the spec. save-library-items, remove-library-items and check-library-contains (lines 1140, 1191, 1243) declare `400` as a bare `ErrorObject`, while every shared response and the live body (01) wrap it in `{"error": …}`.
  - Inferred: no

- **[standard, medium] Descriptions don't say when not to use an operation, what it changes, or whether a retry is safe**
  - Area: Contract and docs
  - Rule: openapi-docs › Every operation: "`description`: In this order: when to use it, when not to…, what it changes, and whether a retry is safe."
  - Evidence: a scripted search finds 0 of 55 descriptions that mention retry, idempotency or "safe to". For example, get-an-album: "Get Spotify catalog information for a single album." The retry guidance exists only in the API Calls guide ("Skip to Next, Skip to Previous or Add Items to Playlist can run twice… don't retry them automatically"). Success examples: 1 of 57 (spec_stats). Tags: 12 of 12 without descriptions. Fixed sets in prose: `time_range` (line 1413) lists `long_term`, `medium_term` and `short_term` with no `enum`.
  - Inferred: no

- **[standard, medium] Creating POSTs accept no `Idempotency-Key`**
  - Area: Retries and idempotency
  - Rule: conventions.md › Retries: "Creating POSTs accept `Idempotency-Key`."
  - Evidence: create-playlist (line 1087) and add-items-to-playlist (line 872) declare no idempotency header. The docs concede that Add Items "can run twice if the first attempt reached Spotify". A flat rule with data impact would be high. It is lowered one level because the effect is a visible, user-reversible duplicate in the user's own library, with no money or security impact.
  - Inferred: yes (contract only)

- **[standard, medium] No request id on any response**
  - Area: Observability
  - Rule: conventions.md › Observability: "`X-Request-Id` on every response. Accept a client-supplied id only if it matches a strict pattern. Otherwise generate one."
  - Evidence: no request-id header on 401, 410, 200 preflight or 503 (01–28). 07 sent `X-Request-Id: audit-probe-0001` and a `traceparent`, and neither came back. `X-Cloud-Trace-Context` is in `access-control-allow-headers`, but nothing echoes it.
  - Inferred: no

- **[standard, medium] `Cache-Control` is never set**
  - Area: Caching and concurrency
  - Rule: conventions.md › Caching: "Set `Cache-Control` explicitly on every response. Use `no-store` for private or changing data."
  - Evidence: no `cache-control` header in any of probes 01–28, including 401s that carry `www-authenticate`. 200 responses were not observable. The docs say `Cache-Control` appears on "Most GET responses", so 200s may differ.
  - Inferred: partly (200s not observed)

- **[standard, medium] No `RateLimit-*` headers, and `Retry-After` is unreadable from browsers**
  - Area: Limits
  - Rule: conventions.md › Limits: "Send `RateLimit-*` headers." production.md: "Expose custom headers to browsers explicitly."
  - Evidence: the docs describe only `Retry-After` on 429. No `RateLimit-*` appears on any probe. No response carries `Access-Control-Expose-Headers` (01, 07), and `Retry-After` is not a CORS-safelisted response header, so browser apps (the API sets `access-control-allow-origin`) can't read the wait time the docs tell them to honour. `Retry-After` is instead listed as an allowed *request* header. The documented Retry-After convention is scored as a documented alternative (medium).
  - Inferred: 429 itself not observed (no rate limit hit)

- **[standard, medium] Errors use a custom envelope, not RFC 9457, and some errors break it**
  - Area: Errors
  - Rule: conventions.md › Errors: "Use RFC 9457 `application/problem+json` for every error."
  - Evidence: 01 → `content-type: application/json`, body `{"error":{"status":401,"message":"Missing/invalid/expired access token"}}`. The API Calls page documents this envelope, so it counts as a documented alternative, at medium. It is not applied consistently: 410s carry `"message": ""` (08, 10), 503 is `text/plain` (24), and `GET /` returns a 301 dressed as `{"error":{"status":301,…}}` (09).
  - Inferred: no

- **[standard, medium] Paging mixes offset and cursor, and the cursor is not opaque**
  - Area: Lists
  - Rule: conventions.md › Lists: "Cursor pagination: a `data` array, a `page` object with `limit` and `next_cursor`… Cursors are opaque and validated."
  - Evidence: spec_stats `paging_offset: 13`, `paging_cursor: 2`. get-recently-played (line 2019) takes `after` and `before` as "A Unix timestamp in milliseconds". `CursorPagingObject` (line 3988) gives `next` no `nullable`, while its description says "( `null` if none)". Each page carries `next` and `previous` URLs, which is good.
  - Inferred: no

- **[standard, medium] Timestamps and dates don't follow one format**
  - Area: Data types
  - Rule: conventions.md › Data: "Timestamps in ISO 8601 UTC, named `*_at`. Calendar dates as `YYYY-MM-DD`, named `*_on`."
  - Evidence: `CurrentlyPlayingContextObject.timestamp` (line 3269) is an integer "Unix Millisecond Timestamp". Recently-played `after` and `before` are Unix ms. `release_date` is `"1981"`, `"1981-12"` or `"1981-12-15"`, with `release_date_precision`. The API Calls page documents all three formats, but a documented mix doesn't qualify as an alternative convention.
  - Inferred: no

- **[standard, medium] Creates return 201 without `Location`**
  - Area: Versioning and naming
  - Rule: conventions.md › Resources and methods: "`201 Created` with a `Location` header for creation."
  - Evidence: spec_stats `creates_201_without_location: 2` (create-playlist line 1087, add-items-to-playlist line 872).
  - Inferred: yes (contract only)

- **[standard, low] The 503 body leaks gateway internals**
  - Area: Security risks
  - Rule: security.md › Output handling: "Errors contain no internals or secrets." conventions.md › Errors: "Never echo… upstream URLs or config."
  - Evidence: 24 and 28 body: `upstream connect error or disconnect/reset before headers. reset reason: remote reset`, the Envoy upstream failure text. It is low because no host, path or secret is exposed.
  - Inferred: no

- **[standard, low] Unknown routes and versions return 410 Gone, not 404**
  - Area: Errors
  - Rule: conventions.md › Errors: "404 missing, and also another caller's resource."
  - Evidence: `GET /v1/` (08), `/v1/no-such-route-audit` (10, 25), `/v2/albums/{id}` (19) and HEAD (21) → `410`, `{"error":{"status":410,"message":""}}`. 410 claims the resource once existed and never will again, which is false for a typo. The root also has no index of routes ("Every group of routes has a root that lists its routes"), and `GET /` redirects to developer.spotify.com (09).
  - Inferred: no

- **[standard, low] operationIds are kebab-case, not camelCase**
  - Area: Versioning and naming
  - Rule: openapi-docs: "`operationId`: Verb and noun, camelCase, unique, never renamed after release."
  - Evidence: `get-an-album` (line 60), `get-information-about-the-users-current-playback` (line 1553). They are unique (0 duplicates), and the inconsistency is only stylistic.
  - Inferred: no

## Opinions

- **[opinion, low] Paths are case-insensitive and accept a trailing slash**
  - Why: two URLs for one resource can split caches and confuse logs. A redirect or 404 is more predictable.
  - Evidence: `/v1/ALBUMS/{id}` (18) and `/v1/albums/{id}/` (17) are routed (401, not 410).
- **[opinion, low] Plain HTTP redirects with 301 instead of failing**
  - Why: a 301 invites clients to keep sending tokens over HTTP first, and turns POST into GET in some clients. A 308, or refusing port 80 for the API host, is safer.
  - Evidence: 16 → `HTTP/1.1 301`, `location: https://api.spotify.com/v1/albums/…`.
- **[opinion, low] DELETE with a request body**
  - Why: many intermediaries drop DELETE bodies.
  - Evidence: remove-items-playlist (line 1001) takes a JSON `items` body (spec_stats `request_bodies_on_get_head_delete: 1`).
- **[opinion, low] `access-control-allow-methods` lists PATCH, which no operation uses**
  - Evidence: 01, 04. The spec has 0 PATCH operations.
- **[opinion, low] Auth runs before method and route validation, so a wrong method answers 401**
  - Why: this hides 405 and `Allow` from unauthenticated clients, which is defensible, but an authenticated wrong method could not be checked.
  - Evidence: GET on POST-only `/me/player/next` (12) → 401, QUERY `/search` (06) → 401, plain OPTIONS (22) → 401.

## Ambiguous

- **[ambiguous] `*` with `Access-Control-Allow-Credentials: true` on non-preflight responses**
  - Rules: the standard's CORS line covers `*` "only for public APIs without credentials" and forbids reflecting origins with credentials. It is silent on the invalid `*`+credentials pair, which browsers simply refuse.
  - Evidence: 01, 23 (no Origin sent).
- **[ambiguous] Variable-precision `release_date`**
  - Rules: "Calendar dates as `YYYY-MM-DD`" against the reality that a release date may be known only to the year. The explicit `release_date_precision` enum is a reasoned design, but the standard has no rule for partial dates.
  - Evidence: `AlbumBase.release_date`, `release_date_precision` enum `[year, month, day]`.

## Agent readiness

The checklist is from an IETF individual draft, so it is guidance, not a standard.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | docs only: unique, descriptive operationIds. Replaced operations stay in the Business spec as `deprecated` rather than being renamed |
| 2 | Descriptions say when / when not / side effects | no | 0/55 mention retry safety, and no "when not" lines |
| 3 | Strict inputs (enums, unknown rejected) | no | `additionalProperties: true` ×10; `time_range` in prose |
| 4 | Small responses, field selection, default and max list sizes | no | defaults and maximums yes, but `fields` exists only on get-playlist and get-playlists-items (lines 736, 835) |
| 5 | Cursor pagination returning the next step | no | 13 offset vs 2 cursor; `next` URL present but offset-based |
| 6 | Stable, documented order for every list | no | no list operation documents its sort order |
| 7 | Conditional reads (`ETag`, `If-None-Match`) | yes | docs only (API Calls › Conditional requests); absent from the spec; not live-checked |
| 8 | Errors with stable codes and retry advice | no | only 429 has a `reason` code; otherwise status plus free-text `message` |
| 9 | Idempotency keys on effectful writes | no | none; the docs advise not retrying |
| 10 | Risky writes previewable or confirmable, marked risky | no | e.g. reorder-or-replace (PUT replaces all items) has no preview or risk metadata |
| 11 | `RateLimit-*` and `Retry-After` | no | `Retry-After` only (docs), no `RateLimit-*` (01–28) |
| 12 | Machine-readable deprecations named in descriptions | no | Business spec uses `deprecated: true`, but e.g. related-artists names no replacement; no `Deprecation` header seen |
| 13 | Correlation id accepted, passed through, logged | no | 07: `X-Request-Id` and `traceparent` not echoed; no own id |
| 14 | Returned content marked as data | no | user-written playlist `name` and `description` are plain fields |

Count: 2 yes, 12 no, 0 n/a, 0 not checked. Result: gap, medium. No single item blocks a read or write task outright.

## Insights

- **Strengths:**
  - Auth failures are precise and standard. RFC 6750 `WWW-Authenticate` distinguishes `error="missing_token"` (01) from `error="invalid_token"` (02, 20), and the 401 body is the same on every route, method and unknown-method combination (06, 12, 22). Clients can branch on the header without parsing text.
  - Scopes are declared per operation in an OAuth 2.0 scheme with 19 named scopes, and multi-scope rules are written into descriptions ("A mixed request requires every scope that applies to its URIs", remove-library-items).
  - Batch reads return one slot per requested id, in request order, with `null` for unavailable items (`ManyAlbums` response). This is exactly the "one result per item" pattern agent-api asks for.
  - Documented, specific caps: ids ≤ 20 or 50, `q` `maxLength: 250`, search `offset`+`limit` ≤ 1000 with `maximum: 1000` in the schema.
  - The docs separate quota errors (`reason: QUOTA_EXCEEDED`, don't retry) from rate limits (retry after `Retry-After`), and name which writes aren't safe to repeat. The guidance is better than the machine contract.
  - Consolidation: the Personal tier replaced per-type library routes (`/me/tracks`, `/me/albums`, `/me/following`…) with one URI-typed `/me/library` (save, remove, contains). The old routes are kept as deprecated in the Business spec rather than removed silently.
- **Patterns:**
  - *The prose guide is the real contract.* Headers, the `reason` code, 404 and 5xx semantics, timestamp formats and retry safety all live in the Concepts pages, not in the OpenAPI file. Every Contract and docs finding and most agent-readiness noes share this root cause. Generated clients and agents reading the spec will miss all of it.
  - *The edge layer (Envoy behind Google's front end) owns behaviour the API never defined:* CORS reflection, missing `Vary`, 410 for unmatched routes, the plain-text 503, and no request id. Those findings all come from the same shared layer.
  - *Copied parameter definitions:* the `limit` minimum mismatch is identical in 13 operations, and there are 10 identical `additionalProperties: true` entries. Both look like one template repeated.
- **Surprises:**
  - Unknown paths answer **410 Gone** with an empty message (10), and `GET /` answers a 301 with a JSON *error* body (09).
  - Routes removed from the Personal spec (`/audio-features`, `/browse/new-releases`, `/users/{id}`) are still routed (13–15 → 401, not 410). A Personal-tier client can't tell from outside whether they will work after login.
  - Every Player write documents "The order of execution is not guaranteed when you use this API with other Player API endpoints", which matters for any agent chaining play, seek and volume.
  - An over-long `q` doesn't reach the documented `maxLength: 250` validation. The gateway resets the connection first and calls it a 503 (24, 28).

## Not checked

- Every response that needs a valid token: 200 bodies, `ETag`/304, `Cache-Control` on 200, `Vary: Authorization`, live list limits (`limit=0`, `51`), enum enforcement (`type=bogus`, `time_range=bogus`), the 400 shape on `/me/library`, 404 for unknown ids, `fields` selection. Reason: no OAuth token was provided, and auth runs first (01, 11).
- Wrong-scope and cross-user access checks. Reason: no token.
- The 405 and `Allow` check. Reason: auth first (06, 12); rules.md says to skip it.
- QUERY happy path and test list. Reason: no route is in scope, and auth runs first.
- 429 behaviour and real `Retry-After` values. Reason: no rate limit was hit in 28 requests, and the budget forbade forcing one.
- Writes (11 PUT, 5 POST, 2 DELETE) and their live unknown-field handling. Reason: read-only audit.
- Oversized request body (413). Reason: no documented body limit.
- Exact gateway URL-length threshold (between 8 KB and 16 KB). Reason: budget.
- A full OpenAPI lint. Reason: no validator installed; a structural check (spec_stats) ran instead.
- Testing and Clients rows. Reason: no public conformance suite, and no official Web API client library was reviewed.
- The external `$ref: '../policies.yaml'` (line 2198) resolves (downloaded from `https://developer.spotify.com/reference/policies.yaml`, 200), but its content was not graded.

## Requests sent

- GET: 21
- HEAD: 2
- OPTIONS: 4
- QUERY: 1 (`/search`, the one 405 check; answered 401 because auth runs first)
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 28 of 30

Raw request and response for each probe: `scratch/probes/01.txt` … `28.txt`.

## Next steps

Offered, not taken.

- **CORS (edge):** replace origin reflection with an allowlist, or keep `*` and drop `Access-Control-Allow-Credentials`. Add `Vary: Origin`. Add `Access-Control-Expose-Headers: Retry-After, ETag` (plus a request id once one exists).
- **Gateway:** reject URLs over a set limit with `414` in the JSON error envelope before the upstream resets the connection, and stop emitting plain-text Envoy 503s.
- **Unknown routes:** return 404, not 410, and serve a route index at `/v1/`.
- **Contract fixes (for `openapi-docs`):**
  - All operations: add a `headers` entry for `Retry-After` on `TooManyRequests`, and for `ETag` and `Cache-Control` on the GET 200s that send them. Reason: the docs promise them.
  - `ErrorObject`: add optional `reason` (string, with `QUOTA_EXCEEDED` among its values). Reason: the docs tell clients to branch on it.
  - save-library-items, remove-library-items, check-library-contains: wrap the `400` schema in `{error: ErrorObject}`. Reason: it doesn't match the live envelope or the shared responses.
  - All item reads: add `404` and a shared `5xx` response. Reason: the docs status table lists them.
  - `QueryLimit` and 12 inline `limit`s: set `minimum: 1`. Reason: the descriptions say "Minimum: 1".
  - get-users-top-artists-and-tracks `time_range`: add `enum: [long_term, medium_term, short_term]`.
  - The 10 request bodies with `additionalProperties: true`: set `false`, if the server rejects unknown fields; otherwise document that it ignores them.
  - create-playlist, add-items-to-playlist: document `Location` on 201, and, if adopted, an `Idempotency-Key` header. Reason: the docs warn that retries duplicate.
  - `CursorPagingObject.next`: add `nullable: true`.
  - Tags: add one-line descriptions. Operation descriptions: add retry safety from the API Calls guide.
- **Observability:** emit a request id on every response, and echo a validated client `X-Request-Id` or `traceparent`.
- **Re-run with a test token** to settle the 200-path checks listed under Not checked.
