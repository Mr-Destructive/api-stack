# Verification: Spotify Web API audit (`evals/out/spotify.md`)

How I checked: I reopened all 28 saved probes in `scratch/probes/`. I downloaded the spec again (byte-identical to the auditor's copy) and ran `spec_stats.py`, whose output matches every count in the report. I parsed the spec with scripts for the line and count claims, fetched the Concepts › API Calls and Rate Limits pages to check the quoted docs text, and grepped `api-design`, `openapi-docs`, `agent-api` and `api-audit/references/rules.md` for every quoted rule. I re-sent 2 live GETs, one at a time and 2 s apart (v01: the 16,000-character `/search` with an `Origin` header; v02: an unknown route with an `Origin` header). Scratch files are in `scratch/verify/`.

| Item | Verdict | Evidence | Note |
|---|---|---|---|
| F: Any origin, including `null`, reflected with credentials (Auth, medium) | confirmed | 04, 07 reflect `https://audit-probe.example`; 26 reflects `null`; all with `access-control-allow-credentials: true`. Rule at conventions.md:94 | Medium with a stated condition for high matches SKILL §3 |
| F: `Vary: Origin` missing (medium) | confirmed | 01 `*` vs 07 reflected origin; both `vary: Accept-Encoding` only. Rule at conventions.md:68 | |
| F: Oversized URL gives an Envoy plain-text 503 (Production, medium) | confirmed | 24, 28, and v01 again today: `503 text/plain`, "upstream connect error…", no `Retry-After`; 27 (8 KB) gives 401 JSON. The API Calls docs say of 503: "Retry with backoff if the request is safe to repeat". Rules at production.md:14 and conventions.md:52 | |
| F: Spec documents no headers and no `reason` (Contract, medium) | confirmed | spec_stats `watched_headers_documented: {}`; `ErrorObject` has only `status` and `message`; `TooManyRequests` has no headers. Docs: "Branch on… reason (for example QUOTA_EXCEEDED)", and the headers table lists Retry-After, ETag, Cache-Control. The rules exist (openapi-docs Headers/Errors, rules.md:29) | |
| F: Request bodies allow unknown fields (medium) | confirmed | `request_bodies_strict: 0`; `additionalProperties: true` at the 10 cited lines, across the 6 named operations | Some of the 10 are nested objects, not separate bodies. Next steps says "10 request bodies", but there are 7 |
| F: `limit` bounds contradict their descriptions (medium) | confirmed | Script: 13 `limit` params say "Minimum: 1" with `minimum: 0`; `QueryLimit` as quoted | |
| F: Error responses under-documented, two shapes (medium) | confirmed | 404 only on get-an-audiobook and get-playlists-items; 0 operations with 5xx; save/remove/check-library 400 = bare `$ref ErrorObject` | Missed that the get-playlists-items 404 has no body schema at all (see false negatives) |
| F: Descriptions lack when-not, effects, retry safety (medium) | confirmed | Regex: 0/55 descriptions mention retry, idempotency or "safe to"; get-an-album text as quoted; `time_range` has no `enum`; 1/57 examples; 12/12 tags without descriptions | |
| F: Creating POSTs accept no `Idempotency-Key` (medium) | confirmed | create-playlist and add-items-to-playlist params: none, or `position`/`uris` only. The docs quote "can run twice… don't retry them automatically" is verbatim. Rule at conventions.md:74 | Lowering high → medium for user-reversible duplicates is allowed by "Impact can move a finding one level; say why" |
| F: No request id (medium) | confirmed | No id header in any probe; 07's `X-Request-Id` and `traceparent` are not echoed. Rule at conventions.md:98 | |
| F: `Cache-Control` never set (medium) | confirmed | Absent in 01–28, v01, v02. Docs say "Cache-Control: Most GET responses" | Correctly marked partly inferred, because no 200s were seen |
| F: No `RateLimit-*`; `Retry-After` not exposed to browsers (medium) | confirmed | No `access-control-expose-headers` in 01 or 07; `Retry-After` appears only in `allow-headers`; it is not a CORS-safelisted response header | |
| F: Custom error envelope, not RFC 9457 (Errors, medium) | partly right | 01 envelope, 08/10 empty `message`, 09 301 with an error body, 24 `text/plain` | The severity is right on wording ("for every error", no data impact). But the report calls it a "documented alternative" while listing its inconsistencies, and rules.md says an alternative "counts only if… the API applies it consistently… a second error shape don't qualify. Score… one finding per distinct shape." |
| F: Paging mixes offset and cursor; cursor not opaque (medium) | confirmed | `paging_offset 13`, `paging_cursor 2`; recently-played `after`/`before` are integer "Unix timestamp in milliseconds"; `CursorPagingObject.next` lacks `nullable` while saying "`null` if none" | |
| F: Timestamps and dates not one format (medium) | confirmed | `timestamp` is an integer "Unix Millisecond Timestamp" (spec ~3270); docs list all three formats verbatim. Rule at conventions.md:30 | |
| F: 201 without `Location` (medium) | confirmed | `creates_201_without_location: 2`; the 201 responses carry `$ref` only | |
| F: 503 body leaks gateway internals (low) | confirmed | Body text in 24, 28, v01. Rules at security.md:40 and conventions.md:53 | Low with a stated reason is acceptable |
| F: Unknown routes return 410, not 404 (low) | confirmed | 08, 10, 19, 21, 25, v02 → 410 with empty `message`; 09 → 301 to developer.spotify.com | Low fits a status-code choice |
| F: operationIds are kebab-case (low) | confirmed | `get-an-album`, `get-information-about-the-users-current-playback`; 0 duplicates. Rule is in the openapi-docs operationId row | |
| O: Case-insensitive paths, trailing slash accepted | confirmed | 17, 18 → 401 (routed); unknown paths → 410 | No rule in the references, so opinion is right |
| O: HTTP redirects with 301 | confirmed | 16 `HTTP/1.1 301` with `location` set to https | No HTTPS-only rule in the references |
| O: DELETE with a body | confirmed | remove-items-playlist `delete` has a JSON `requestBody`; `request_bodies_on_get_head_delete: 1` | |
| O: `allow-methods` lists PATCH | confirmed | 01, 04; spec has 0 PATCH operations | |
| O: Auth before method and route validation | confirmed | 06, 12, 22 → 401 | |
| A: `*` with `Access-Control-Allow-Credentials: true` | misgraded | 01, 23: `access-control-allow-origin: *` and `access-control-allow-credentials: true` | The standard isn't silent. conventions.md:94 says "`*` only for public APIs without credentials", and this is a non-public API sending `*` with credentials. It should be a standard finding under Auth, low because browsers refuse the pair |
| A: Variable-precision `release_date` | partly right | `release_date_precision` enum `[year, month, day]` | A reasonable ambiguity, but the report also uses `release_date` as evidence for the Timestamps finding (and the Data row), so the same fact is scored both as a violation and as ambiguous |
| I: Precise, standard auth failures (RFC 6750) | partly right | 01 `error="missing_token"`, 02/20 `error="invalid_token"`; identical 401 body in 06, 12, 22 | `missing_token` is not an RFC 6750 error code. RFC 6750 §3.1 defines only `invalid_request`, `invalid_token` and `insufficient_scope`, and says a request with no auth info should get no error code. It is distinct, but not "standard" |
| I: Per-operation scopes, 19 scopes, mixed-request rule | confirmed | `oauth_2_0` has 19 scopes; quote at spec lines 1144 and 1195 | |
| I: Batch reads return one slot per id, `null` for unavailable | confirmed | `ManyAlbums` description: "One item per requested ID, in request order… `null` in its original slot" | |
| I: Documented caps (ids ≤ 20 or 50, `q` 250, offset+limit ≤ 1000) | partly right | `q maxLength: 250`, `offset maximum: 1000` confirmed | get-several-tracks allows 100 ids, library `uris` allows 40, and playlist `uris` allows 100. All id caps are prose only, with no `maxItems` (see false negatives) |
| I: Docs separate quota vs rate limit, name unsafe writes | confirmed | Rate Limits page: "Quota exceeded — the response body includes \"reason\": \"QUOTA_EXCEEDED\""; API Calls "don't retry them automatically" | |
| I: Library consolidation into `/me/library` | partly right | Business spec: `/me/{tracks,albums,following,shows,episodes,audiobooks}` PUT/DELETE and `*/contains` are deprecated | The GET list routes (`/me/tracks` and so on) were not replaced. They are still in the Personal spec and are not deprecated in Business. Only save, remove and contains were consolidated |
| I: Pattern: the prose guide is the real contract | confirmed | Supported by the headers, `reason`, 404/5xx and retry evidence above | |
| I: Pattern: the edge layer owns undefined behaviour | confirmed | `server: envoy`, `via: HTTP/2 edgeproxy, 1.1 google` on 01–28; 503 has only `via: 1.1 google` | Attributing the 410s to the edge is inference |
| I: Pattern: copied parameter definitions | confirmed | 13 identical `limit` mismatches; 10 `additionalProperties: true` | |
| I: Surprise: 410 for unknown paths, 301 with an error body | confirmed | 10, 09 | |
| I: Surprise: Business-only routes still routed | confirmed | 13, 14, 15 → 401 vs 10 → 410 | |
| I: Surprise: Player writes say execution order is not guaranteed | confirmed | 10/10 `/me/player` PUT/POST descriptions contain the sentence | |
| I: Surprise: over-long `q` never reaches `maxLength` validation | confirmed | 24, 28, v01 | |
| Scorecard: Contract and docs (gap, medium) | confirmed | All counts match spec_stats and the scripts | |
| Scorecard: Versioning and naming (gap, medium) | confirmed | 201/Location, kebab-case, 19 `/v2` → 410 | |
| Scorecard: Data types (gap, medium) | confirmed | 6 `date-time` fields; ms integers; 0 money fields | |
| Scorecard: Errors (gap, medium) | confirmed | See the envelope finding | |
| Scorecard: Lists (gap, medium) | confirmed | 13 offset vs 2 cursor | |
| Scorecard: Caching and concurrency (gap, medium) | confirmed | | |
| Scorecard: Retries and idempotency (gap, medium) | confirmed | | |
| Scorecard: Limits (gap, medium) | partly right | No `RateLimit-*` and no expose-headers confirmed | "Caps on ids (20/50)" is wrong (tracks 100). "Body cap not documented" violates "Set a default body cap and document it" (conventions.md:78) but has no finding and no condition for high (see false negatives) |
| Scorecard: Auth (gap, medium) | confirmed | 04, 05, 07, 26 | |
| Scorecard: Security risks (gap, low) | confirmed | 24, 28; HSTS and `nosniff` on 01 | |
| Scorecard: Production behaviour (gap, medium) | confirmed | 24, 28 vs 27; v01 | |
| Scorecard: Observability (gap, medium) | confirmed | 07 | |
| Scorecard: Agent readiness (gap, medium; 2 yes / 12 no) | confirmed | Items match the 14 in agent-api; #12 related-artists is deprecated and its description names no replacement; #4 `fields` only on get-playlist and get-playlists-items | |
| Scorecard: QUERY fit (pass) | partly right | Pass is right: 0 nested GET params, no reads with a body | "QUERY reached the auth layer, so the edge doesn't block it" overclaims. Probe 05 (preflight with `Access-Control-Request-Method: QUERY`) answers `access-control-allow-methods: GET,POST,OPTIONS,PUT,DELETE,PATCH`, without QUERY, so browsers would block QUERY. SKILL §4 step 5 says "Check CORS" |

The report's request count (21 GET, 2 HEAD, 4 OPTIONS, 1 QUERY = 28) matches the probe files.

## False negatives

1. **Error responses from the edge carry no CORS headers.** Probe 25 and v02 (unknown route, with `Origin: https://audit-probe.example`) → 410 with no `access-control-allow-origin`. v01 (oversized URL with `Origin`) → 503 with no CORS headers either. Browser apps get an opaque network error instead of the status, so they can't tell "route gone" or "URL too long" from an outage. The report's CORS analysis covers only 401 and preflight responses. The rule basis is thin: production.md:9 says "Headers get dropped or merged. Check… CORS". This is probably opinion-grade, low or medium.
2. **Body cap not documented, and no finding filed.** conventions.md:78 says "Set a default body cap and document it." The Limits row notes "body cap not documented" but files no finding. SKILL §3 says a missing body cap is high, and when impact can't be tested the finding should be medium with the condition stated. The report did neither.
3. **Prose maximums with no schema constraint on `uris` arrays.** add-items-to-playlist body `uris` (spec ~905–910) says "A maximum of 100 items can be added in one request" but is `type: array` with no `maxItems`. The only `maxItems` in the whole spec is at line 2706. The same applies to the reorder-or-replace body. The `ids` query strings (Maximum 20, 40, 50 or 100) state caps in prose only. This breaks openapi-docs: "The description and the schema must agree… If it says up to 100, set `maximum: 100`." It is a Contract and docs finding, medium, of the same kind as the `limit` finding the report did file.
4. **The get-playlists-items 404 has no body schema.** Spec line 858: `404: {description: "Playlist not found or owned by Spotify."}` with no `content`. This is why spec_stats shows 179 error responses but 178 with a media type. One of only two documented 404s doesn't reference the error schema, against openapi-docs "One shared problem schema… referenced everywhere." This belongs in the existing error-docs finding.

confirmed 45, partly right 7, false positive 0, unsupported 0, misgraded 1, false negatives 4
