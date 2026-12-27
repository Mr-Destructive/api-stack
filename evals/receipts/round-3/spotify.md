# API audit report

## Summary

- **API:** Spotify Web API (Personal tier), base URL `https://api.spotify.com/v1`. Contract: `https://developer.spotify.com/reference/web-api/open-api-schema.yaml` (OpenAPI 3.0.3, `info.version` 1.0.0). Saved copy: `scratch/spec/spotify.yaml`.
- **Scope:** 55 operations on 46 paths (37 GET, 11 PUT, 5 POST, 2 DELETE), counted by `spec_stats.py`. No OAuth token was provided, and every operation declares `oauth_2_0`. Every known route I called answered with the same edge 401 before it checked the route, the method or the parameters (probes 01, 02, 04, 05, 08, 10, 15, 18). So I sent one probe per distinct behaviour rather than one per main group: catalog item (01, 02, 05), search (08, 18), user (10), unknown route (03, 14, 17, 19), API root (07), host root (09), plain HTTP (16), CORS preflight (06), bare OPTIONS (15), the 405 check (04), and routes found only in the Business-tier docs (11, 12, 13, 20). In total I sent 20 requests out of the 30 allowed, with no 429. Every authenticated behaviour (bodies, paging, `ETag`, field selection, write validation) was checked only by reading the spec and Spotify's docs. Sibling contract: Spotify also publishes a **Business-tier** reference (`https://developer.spotify.com/business/documentation/web-api`), which adds Categories, Genres, Markets, Recommendations, Audio features and `users/{id}`. It isn't the contract under audit, so routes found only there are not findings.
- **Graded against:** the `api-design` standard, not Spotify's own guidelines.
- **Overall:** The contract is broad and consistent. Every operation has an id, a summary and a description, and declares its OAuth scopes. List sizes have documented defaults and maximums. Transport basics are in place: HSTS, `nosniff`, and an HTTP-to-HTTPS redirect. Most gaps are documented Spotify conventions that differ from the standard: an `{error:{status,message}}` envelope instead of RFC 9457, offset paging with a `next` URL instead of cursors, and only `Retry-After` for rate limits. Those score `gap` at medium, not as violations of the API's own rules. **Fix first:** CORS reflects any `Origin` together with `Access-Control-Allow-Credentials: true`, and the response doesn't vary on `Origin` (probes 06, 08). Whether this can be exploited depends on whether `api.spotify.com` ever honours cookies. I could not show that, so it is medium here, and it would be high if cookies are honoured. The response-header contract also needs work. The spec documents no response headers at all, although the docs promise `ETag`, `Cache-Control` and `Retry-After`.
- **Top three findings:**
  - medium: arbitrary `Origin` reflected with `Access-Control-Allow-Credentials: true`, and no `Vary: Origin` (Auth and Caching rows).
  - medium: no request id on any response, and client `X-Request-Id` and `traceparent` aren't echoed (Observability).
  - medium: the contract documents no response headers and leaves out the error `reason` field, both of which the docs promise (Contract and docs).

## Scorecard

| Area | Result | Severity if gap or missing | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | Spec documents 0 response headers (`headers_documented: {}`). Docs promise `ETag`, 304, `Cache-Control` and `Retry-After`. `ErrorObject` (spec line 3335) has no `reason` field, although the docs describe one. `/v1` index returns 410 (probe 07). Only 1 of 57 success responses has an example. 0 of 12 tags have descriptions. `QueryLimit` text says "Minimum: 1" but its schema has `minimum: 0` (line 5619). |
| Versioning and naming | gap | low | `/v1` prefix, plural collections, snake_case fields: pass. Calendar dates are named `release_date`, not `*_on`. |
| Data types (dates, money) | gap | medium | Saved-item `added_at` is ISO 8601 UTC (pass). `recently-played` `after`/`before` take Unix-ms integers (line 2050). The docs say playback `timestamp` is Unix ms. No money fields in this tier. |
| Errors | gap | medium | Documented Spotify envelope `{"error":{"status","message"}}` sent as `application/json`, not RFC 9457 (probes 01–03). Unknown routes return 410 with an empty message instead of 404 (probe 03, low). The 405 check is `not checked` because auth runs first (probe 04). |
| Lists | gap | medium | Documented offset paging (`PagingObject`, line 4034) with a `next` URL, no cursor and no `Link` header. Defaults and maximums are declared on all 15 `limit` parameters. Live paging not checked (no token). |
| Caching and concurrency | gap | medium | No `Cache-Control` on any response seen, whether 401, 410 or 301 (probes 01, 03, 09). `Access-Control-Allow-Origin` changes with `Origin`, but `Vary` lists only `Accept-Encoding` (probe 01 vs 08). `ETag` and 304 are promised by the docs but not checked (no token). |
| Retries and idempotency | gap | medium | No `Idempotency-Key` on creating POSTs (`create-playlist`, line 1087; `add-items-to-playlist`). The spec has 0 matches for "idempot". |
| Limits | gap | medium | No `RateLimit-*` headers on any response (all probes). The docs name only `Retry-After`. Body caps not checked (writes not allowed). A 9,000-character `q` got a 401 before validation (probe 18). |
| Auth | gap | medium | OAuth 2.0 bearer tokens with scopes declared per operation (pass). Missing and invalid tokens both get 401 with RFC 6750 `WWW-Authenticate` (probes 01, 02). Fails on CORS: any origin is reflected with credentials (probes 06, 08). |
| Security risks | pass | | Limited to what an unauthenticated caller sees. HSTS `max-age=31536000` and `nosniff` (probe 01). Errors leak no internals (probes 01–03, 19). `/v1/constructor` returns the unknown-route 410 (probe 19). HTTP redirects to HTTPS (probe 16). |
| Production behaviour | not checked | | No access. I found no public Web API status page. The changelog URL I tried (`/documentation/web-api/references/changes`) returned 404. |
| Observability | gap | medium | No request id header on any response. The client's `X-Request-Id` and `traceparent` are not echoed (probe 10). |
| Testing | not checked | | No access. Spotify publishes no conformance suite. |
| Clients | pass | | The official typed SDK `spotify/spotify-web-api-ts-sdk` is public and not archived (last push 2025-10-15). |
| Agent readiness | gap | medium | 3 yes, 11 no, 0 not checked out of 14 (see the table). The checklist is an IETF individual draft. |
| QUERY fit | pass | | No operation reads with a body, and no parameter is a `deepObject`. Search `q` is one string capped at 250 characters, and id lists are capped at 20–50 comma-separated ids. All fit a GET URL. |

## Operations

The Auth column is from the contract. Live evidence: every known route returned the same edge 401 without a token (probes 01, 02, 04, 05, 08, 10, 15, 18), so the routes not probed are inferred to behave the same. Writes were never sent.

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET | /albums | token (no scope) | read | yes | inferred edge 401 | keep GET |
| GET | /albums/{id} | token (no scope) | read | yes | 01, 02, 04, 05, 06, 15 | keep GET |
| GET | /albums/{id}/tracks | token (no scope) | read | yes | inferred | keep GET |
| GET | /artists | token (no scope) | read | yes | inferred | keep GET |
| GET | /artists/{id} | token (no scope) | read | yes | inferred | keep GET |
| GET | /artists/{id}/albums | token (no scope) | read | yes | inferred | keep GET |
| GET | /shows | token (no scope) | read | yes | inferred | keep GET |
| GET | /shows/{id} | token (no scope) | read | yes | inferred | keep GET |
| GET | /shows/{id}/episodes | token (no scope) | read | yes | inferred | keep GET |
| GET | /episodes | token (no scope) | read | yes | inferred | keep GET |
| GET | /episodes/{id} | token (no scope) | read | yes | inferred | keep GET |
| GET | /audiobooks | token (no scope) | read | yes | inferred | keep GET |
| GET | /audiobooks/{id} | token (no scope) | read | yes | inferred | keep GET |
| GET | /audiobooks/{id}/chapters | token (no scope) | read | yes | inferred | keep GET |
| GET | /me/audiobooks | user-library-read | read | yes | inferred | keep GET |
| GET | /chapters | token (no scope) | read | yes | inferred | keep GET |
| GET | /chapters/{id} | token (no scope) | read | yes | inferred | keep GET |
| GET | /tracks | token (no scope) | read | yes | inferred | keep GET |
| GET | /tracks/{id} | token (no scope) | read | yes | inferred | keep GET |
| GET | /search | token (no scope) | read | yes | 08, 18 | keep GET |
| GET | /me | token (no scope) | read | yes | 10, 16 | keep GET |
| GET | /playlists/{playlist_id} | token (no scope) | read | yes | inferred | keep GET |
| PUT | /playlists/{playlist_id} | playlist-modify-public/private | write | yes | not sent | n/a (write) |
| GET | /playlists/{playlist_id}/items | playlist-read-private | read | yes | inferred | keep GET |
| POST | /playlists/{playlist_id}/items | playlist-modify-public/private | write | yes | not sent | keep POST (write) |
| PUT | /playlists/{playlist_id}/items | playlist-modify-public/private | write | yes | not sent | n/a (write) |
| DELETE | /playlists/{playlist_id}/items | playlist-modify-public/private | write | yes | not sent | n/a (write) |
| GET | /me/playlists | playlist-read-private | read | yes | inferred | keep GET |
| POST | /me/playlists | playlist-modify-public/private | write | yes | not sent | keep POST (write) |
| PUT | /me/library | user-library-modify / user-follow-modify / playlist-modify-public | write | yes | not sent | n/a (write) |
| DELETE | /me/library | same as above | write | yes | not sent | n/a (write) |
| GET | /me/library/contains | user-library-read, user-follow-read, playlist-read-private | read | yes | inferred | keep GET |
| GET | /me/albums | user-library-read | read | yes | inferred | keep GET |
| GET | /me/tracks | user-library-read | read | yes | inferred | keep GET |
| GET | /me/episodes | user-library-read | read | yes | inferred | keep GET |
| GET | /me/shows | user-library-read | read | yes | inferred | keep GET |
| GET | /me/top/{type} | user-top-read | read | yes | inferred | keep GET |
| GET | /playlists/{playlist_id}/images | token (no scope) | read | yes | inferred | keep GET |
| PUT | /playlists/{playlist_id}/images | ugc-image-upload + playlist-modify-* | write | yes | not sent | n/a (write) |
| GET | /me/following | user-follow-read | read | yes | inferred | keep GET |
| GET | /me/player | user-read-playback-state | read | yes | inferred | keep GET |
| PUT | /me/player | user-modify-playback-state | write | yes | not sent | n/a (write) |
| GET | /me/player/devices | user-read-playback-state | read | yes | inferred | keep GET |
| GET | /me/player/currently-playing | user-read-currently-playing or user-read-playback-state | read | yes | inferred | keep GET |
| PUT | /me/player/play | user-modify-playback-state | write | yes | not sent | n/a (write) |
| PUT | /me/player/pause | user-modify-playback-state | write | yes | not sent | n/a (write) |
| POST | /me/player/next | user-modify-playback-state | write | yes | not sent | keep POST (write) |
| POST | /me/player/previous | user-modify-playback-state | write | yes | not sent | keep POST (write) |
| PUT | /me/player/seek | user-modify-playback-state | write | yes | not sent | n/a (write) |
| PUT | /me/player/repeat | user-modify-playback-state | write | yes | not sent | n/a (write) |
| PUT | /me/player/volume | user-modify-playback-state | write | yes | not sent | n/a (write) |
| PUT | /me/player/shuffle | user-modify-playback-state | write | yes | not sent | n/a (write) |
| GET | /me/player/recently-played | user-read-recently-played | read | yes | inferred | keep GET |
| GET | /me/player/queue | user-read-playback-state | read | yes | inferred | keep GET |
| POST | /me/player/queue | user-modify-playback-state | write | yes | not sent | keep POST (write) |
| GET | /recommendations | token (live) | read | no (Business-tier docs) | 11: 401, so the route exists | keep GET |
| GET | /browse/new-releases | token (live) | read | no (Business-tier docs) | 12: 401 | keep GET |
| GET | /users/{id} | token (live) | read | no (Business-tier docs) | 13: 401 | keep GET |
| GET | /me/tracks/contains | token (live) | read | no (neither tier's reference index checked lists it) | 20: 401 | keep GET |
| GET | /v1 (index) | none | read | no | 07: 410 | n/a |
| GET | / (host root) | none | read | no | 09: 301 to developer.spotify.com | n/a |

## Findings

Standard violations only, most severe first:

- **[standard, medium] CORS reflects any origin with credentials allowed**
  - Area: Auth
  - Rule: `conventions.md` › Auth: "Never reflect arbitrary origins together with credentials."
  - Evidence: Probe 06 was a preflight with `Origin: https://audit-origin.example`. The response was `200` with `access-control-allow-origin: https://audit-origin.example` and `access-control-allow-credentials: true`. Probe 08, a GET to `/v1/search` with the same Origin, echoed that origin with `allow-credentials: true`. Without an Origin header, the server sends `*` together with `allow-credentials: true`, a combination that browsers reject (probe 01).
  - Severity reasoning: the wording is strong ("Never"). The impact depends on whether `api.spotify.com` accepts ambient credentials (cookies). The documented scheme is bearer tokens only, and I sent no cookies, so I could not show any impact. That makes it medium. It would be high if any cookie authenticates requests to this host.
  - Inferred: the reflection is observed, no. The impact is inferred, yes.

- **[standard, medium] No request id on responses; client ids ignored**
  - Area: Observability
  - Rule: `conventions.md` › Observability: "`X-Request-Id` on every response. Accept a client-supplied id only if it matches a strict pattern. Otherwise generate one."
  - Evidence: Probe 10 sent `X-Request-Id: audit-check-001` and a W3C `traceparent`. Neither came back in the response, and no request-id header appeared on any of the 20 responses. Error bodies have no `request_id` (probes 01–03).
  - Inferred: no.

- **[standard, medium] No `Cache-Control` on responses**
  - Area: Caching and concurrency
  - Rule: `conventions.md` › Caching: "Set `Cache-Control` explicitly on every response."
  - Evidence: No `cache-control` header on the 401 (probe 01), the 410 (probe 03) or the 301 (probe 09). Successful responses were not checked, because there was no token. The docs say `Cache-Control` is sent on reads.
  - Inferred: no for error responses. 2xx not checked.

- **[standard, medium] `Origin` changes the response but isn't in `Vary`**
  - Area: Caching and concurrency
  - Rule: `conventions.md` › Caching: "Send `Vary` for every request header that changes the response."
  - Evidence: Probe 01 (no Origin) got `access-control-allow-origin: *`. Probe 08 (`Origin: https://audit-origin.example`) got that origin echoed. Both responses carry only `vary: Accept-Encoding`. A shared cache could serve one origin's CORS headers to another.
  - Inferred: no.

- **[standard, medium] Error format: Spotify's own envelope, not RFC 9457**
  - Area: Errors
  - Rule: `conventions.md` › Errors: "Use RFC 9457 `application/problem+json` for every error", with a stable `type`, a `request_id` and field-level errors. This is scored as a documented alternative convention: Spotify's docs (`/documentation/web-api/concepts/api-calls`) describe `{"error":{"status","message"}}` with an optional `reason`, and the API applies it consistently.
  - Evidence: Probes 01–03 returned `content-type: application/json` with the body `{"error":{"status":401,"message":"Missing/invalid/expired access token"}}`. There is no `type`, `request_id` or `errors[]`. The contract's `ErrorObject` is at spec line 3335.
  - Inferred: no.

- **[standard, medium] Offset paging instead of cursors; no `Link` header**
  - Area: Lists
  - Rule: `conventions.md` › Lists: "Cursor pagination: a `data` array, a `page` object with `limit` and `next_cursor`, and a `Link` header with `rel="next"`." This is scored as a documented alternative convention: `PagingObject` (spec line 4034) has `href`, `items`, `limit`, `offset`, `next`, `previous` and `total`, used consistently. `CursorPagingObject` (line 3988) is used only for `/me/following` and `/me/player/recently-played`.
  - Evidence: spec only. Live paging was not checked (no token).
  - Inferred: yes, from the contract.

- **[standard, medium] No `Idempotency-Key` on creating or repeatable POSTs**
  - Area: Retries and idempotency
  - Rule: `api-design` SKILL › Retries: "creating POSTs accept `Idempotency-Key`. Other writes where a retry could repeat an effect do too."
  - Evidence: `POST /me/playlists` (`create-playlist`, spec line 1087) creates a playlist. `POST /playlists/{playlist_id}/items` appends items, and `POST /me/player/queue` enqueues. The spec has no idempotency header or field (0 matches for "idempot"). Severity stays at medium: a retry duplicates user data, but the duplicate can be undone, and no money is involved.
  - Inferred: yes. Spec only. Writes were not sent.

- **[standard, medium] No `RateLimit-*` headers**
  - Area: Limits
  - Rule: `conventions.md` › Limits: "Send `RateLimit-*` headers."
  - Evidence: none of the 20 responses carry rate-limit headers. The rate-limit docs (`/documentation/web-api/concepts/rate-limits`) name only `Retry-After` on a 429 and say the quotas "are not published".
  - Inferred: no for the responses seen. 2xx was not checked.

- **[standard, medium] Contract leaves out response headers and fields that the docs promise; no route index**
  - Area: Contract and docs
  - Rule: `api-audit` › "Docs that promise more than the spec" raises a contract finding. `conventions.md` › Contract and docs: "Every group of routes has a root that lists its routes and doc links."
  - Evidence:
    - `spec_stats.py` reports `headers_documented: {}`. `TooManyRequests` (line 2270) has no `Retry-After` header, and no read documents `ETag` or `Cache-Control`. The docs describe all three.
    - `ErrorObject` (line 3335) has only `status` and `message`. The docs describe a `reason` field such as `QUOTA_EXCEEDED`.
    - `GET /v1` returns `410` with an empty message (probe 07), so there is no route index.
    - Minor: only 1 of 57 success responses has an example, and none of the 12 tags has a description. `QueryLimit` (line 5619) says "Minimum: 1" in its text but `minimum: 0` in its schema, and so do several other `limit` parameters.
    - Not a finding: `spec_stats` counted 13 "unresolved" `$ref`s. They point into `components.x-spotify-policy.policies`, whose `$ref: '../policies.yaml'` resolves (`https://developer.spotify.com/reference/policies.yaml` returns 200 `text/yaml`). The script doesn't follow external refs.
  - Inferred: no.

- **[standard, medium] Unix-millisecond timestamps**
  - Area: Data types
  - Rule: `api-design` SKILL › Dates and money: "timestamps in ISO 8601 UTC."
  - Evidence: `GET /me/player/recently-played` takes `after` and `before` as "A Unix timestamp in milliseconds" (spec around line 2050). The docs say the playback-state `timestamp` is Unix ms. Severity: strong wording, but no security, data or money impact.
  - Inferred: no.

- **[standard, low] Unknown routes return 410 Gone instead of 404**
  - Area: Errors
  - Rule: `conventions.md` › Errors: "404 missing".
  - Evidence: `/v1/this-route-does-not-exist` (probes 03 and 14), `/v1` (07), `/v1/openapi.json` (17) and `/v1/constructor` (19) all return `410` with `"message": ""`. The host root returns `301` with a JSON error envelope `{"error":{"status":301,"message":""}}` (probe 09).
  - Inferred: no.

- **[standard, low] Calendar-date fields not named `*_on`**
  - Area: Versioning and naming
  - Rule: `conventions.md` › Data: "Calendar dates as `YYYY-MM-DD`, named `*_on`."
  - Evidence: `release_date` with `release_date_precision` on album, show, audiobook and episode schemas (for example spec lines 4850, 5210). The value can also be `YYYY` or `YYYY-MM`, which is a reasonable choice for imprecise dates. Only the name violates the rule.
  - Inferred: no.

## Opinions

- **[opinion, medium] Plain-HTTP requests are redirected instead of refused**
  - Why: a client that mistakenly uses `http://` has already sent its bearer token in cleartext before the 301 arrives. Refusing plaintext outright (or relying only on HSTS preload) avoids training clients to follow the redirect.
  - Evidence: probe 16, `GET http://api.spotify.com/v1/me` returned `301 Location: https://api.spotify.com/v1/me`.
- **[opinion, low] 410 errors carry an empty message**
  - Why: an empty `message` gives a caller or agent nothing to act on.
  - Evidence: probes 03, 07, 14, 17 and 19.
- **[opinion, low] A bare `OPTIONS` returns 401, not the allowed methods**
  - Why: without preflight headers, OPTIONS falls through to auth, so it can't be used to discover the allowed methods. The `access-control-allow-methods` list is also global (it includes `PATCH`, which no operation uses), not per route.
  - Evidence: probe 15 (401), probe 06 (preflight 200).

## Ambiguous

- **[ambiguous] Route existence is visible to unauthenticated callers**
  - Rules: the standard is silent on whether route matching may happen before auth. `conventions.md` only says another caller's *resource* returns 404.
  - Evidence: unknown routes get 410 without a token (probe 03), and known routes get 401 (probes 11, 12, 13, 20). This also meant I couldn't run the 405 check: a QUERY to a known route got 401 (probe 04).
- **[ambiguous] `/v1/me/tracks/contains` is live but not in the Personal contract**
  - Rules: "Routes missing from the contract … are findings" (`api-audit` §1) versus "Routes found only in a sibling spec aren't missing."
  - Evidence: probe 20 returned 401 (so the route exists) where an unknown route returns 410. The Personal spec replaced it with `/me/library/contains`. I didn't confirm whether the Business reference still lists it. Without a token I couldn't see a `Deprecation` header. This would be settled by checking the Business reference, or by an authenticated GET that shows whether a `Deprecation`/`Sunset` header is present.

## Agent readiness

The checklist is an IETF individual draft (draft-gaikwad-agent-friendly-http-api-profile-01), not a standard. Result: 3 yes, 11 no, 0 not checked. Row result: gap, medium. No item blocks a read; item 9 makes retried writes unsafe, but doesn't block them.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | 55/55 have an `operationId`, with no duplicates. |
| 2 | Descriptions say when to use, when not, side effects | no | For example, `get-information-about-the-users-current-playback` and `create-playlist` describe what they do, but neither says when not to use it, and side effects aren't stated in a consistent way. |
| 3 | Strict inputs, enums, unknown fields rejected | no | 0 of 7 request bodies are strict. Bodies declare `additionalProperties: true`. Some fixed sets are enums (search `type`), others are free text (`include_groups`). |
| 4 | Small responses, field selection, list default/max | no | Defaults and maximums are present. Field selection (`fields`) exists only on two playlist routes (spec lines 736, 835). The field-selection half is missing. |
| 5 | Cursor pagination with next step | no | A `next` URL is present, but most lists use offset paging. Cursors appear only on 2 routes. The cursor half is missing. |
| 6 | Stable, documented order for every list | no | The spec states no order for the saved-item, playlist or search lists. |
| 7 | Conditional reads (`ETag`, `If-None-Match`) | yes | From the docs (`concepts/api-calls`: ETag, If-None-Match, 304). Not verified live (no token) and not in the spec. |
| 8 | Stable error codes, retry-safety stated | no | `reason` exists only on some errors and isn't in the spec. There is no `retryable` flag. The status table in the docs gives prose advice. |
| 9 | Idempotency keys on every write with an effect | no | None documented (see Findings). |
| 10 | Risky writes previewable, marked risky | no | Replacing playlist items (`PUT /playlists/{id}/items`) and `DELETE /me/library` have no preview, confirmation or risk metadata. |
| 11 | `RateLimit-*` and `Retry-After` | no | `Retry-After` is in the docs. `RateLimit-*` is missing (all probes). |
| 12 | Deprecations machine-readable and in the description | yes | Deprecated fields have `deprecated: true` and a "**Deprecated:** Use `item` instead" line (for example spec lines 3207, 4465). |
| 13 | Correlation id accepted, passed through, logged | no | Neither `X-Request-Id` nor `traceparent` is echoed (probe 10). |
| 14 | Returned content marked as data | no | User-written text (playlist `name`, `description`) sits in plain fields, with no untrusted marking or agent-facing note. |

## Not checked

- **All 2xx behaviour** (status, schema conformance, `ETag`/304, `Cache-Control` on success, paging, `limit` bounds, sort, field selection, HEAD parity on a 200). No OAuth token was provided, and the API returns 401 before it does anything else (probes 01, 05).
- **The 405 check with `Allow`.** Auth runs first: QUERY to `/v1/albums/{id}` returned 401 (probe 04). No more QUERY was sent.
- **Missing field, wrong type and unknown field on reads.** Parameter validation sits behind auth (a 9,000-character `q` returned 401, probe 18).
- **Wrong scope, and another caller's resource.** These need test credentials (two of them for the cross-user check).
- **All writes** (11 PUT, 5 POST, 2 DELETE): body validation, body-size caps, 201/`Location`, `If-Match`. Writes weren't approved, and they also need a token.
- **Oversized-body limit.** Couldn't be found without a token, and writes weren't allowed.
- **Whether `api.spotify.com` honours cookies.** This decides the impact of the CORS finding. I didn't create sessions or send cookies.
- **Production behaviour and Testing.** No status page, changelog or conformance suite was found. The changelog URL I tried returned 404.
- **Deprecation headers on `/v1/me/tracks/contains` and the Business-only routes.** These need an authenticated 2xx.

## Requests sent

Probe files are under `scratch/probes/` (`01.txt` to `20.txt`). Probe 08 was sent after 09 and 10 because a shell quoting error stopped the first attempt before any request went out. The timestamps in the files show the real order.

- GET: 16 (01, 02, 03, 07, 08, 09, 10, 11, 12, 13, 14, 16, 17, 18, 19, 20)
- HEAD: 1 (05)
- OPTIONS: 2 (06 preflight with a made-up origin, 15 bare)
- QUERY: 1 (04, `/v1/albums/{id}`: the one 405 check allowed per audit. It got 401 because auth runs first, so the check is `not checked`.)
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 20 of 30

## Next steps

These are offered, not taken. Contract fixes are written for `openapi-docs`:

- **All GET operations:** add `ETag`, `Cache-Control` and `Last-Modified` response headers to the 200s, and a `304` response with `If-None-Match` as a parameter. Reason: the docs promise conditional reads, but the contract doesn't declare them, so generated clients can't use them.
- **`components.responses.TooManyRequests`:** add a `Retry-After` header (integer seconds). Reason: the rate-limit docs tell clients to read it.
- **`components.schemas.ErrorObject`:** add an optional `reason` string, with an enum of the documented values (for example `QUOTA_EXCEEDED`). Reason: the docs tell clients to branch on it.
- **`components.parameters.QueryLimit` and the other `limit` parameters:** set `minimum: 1` to match the "Minimum: 1" text. Reason: the schema and the description disagree.
- **Every success response:** add a response example. Every tag: add a description. Reason: only 1 of 57 success responses has an example.
- **Server:** stop reflecting arbitrary origins when `Access-Control-Allow-Credentials: true` is set. Either drop credentials (bearer tokens don't need them) or use an allowlist, and add `Vary: Origin`.
- **Server:** send `X-Request-Id` on every response (accepting a strictly validated client value), and pass `traceparent` through.
- **Server:** return 404 with a non-empty message for unknown routes, and serve a `/v1` index that links the contract and docs.
- **Server and contract:** accept `Idempotency-Key` on `create-playlist`, `add-items-to-playlist` and `add-to-queue`.
- **Re-run with a test OAuth token** (two tokens for the cross-user check) to cover the 2xx, paging, conditional-request and validation rows that are marked not checked.
