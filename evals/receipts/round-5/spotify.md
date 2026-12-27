# API audit report

## Summary

- **API:** Spotify Web API, base URL `https://api.spotify.com/v1`. Contract: `https://developer.spotify.com/reference/web-api/open-api-schema.yaml` (OpenAPI 3.0.3, byte-identical to the "Personal tier" spec `open-api-schema-personal.yaml` linked from `developer.spotify.com/llms.txt`). Human docs: developer.spotify.com concept pages (API Calls, Quotas & Rate Limits, Access tiers).
- **Scope:** 55 operations in the graded spec (37 GET, 11 PUT, 5 POST, 2 DELETE; 46 paths; from `spec_stats.py`). Sibling spec: `open-api-schema-business.yaml` (96 operations, 34 marked deprecated). It is listed here but not graded. No credential was provided, so every live probe ran unauthenticated. The API answers 401 before it validates the route's input or method (probes 08, 14, 15), so one probe per distinct behaviour was enough. 26 requests were sent: the album item route as the representative GET (happy path, fake credential, HEAD, CORS, Accept, trailing slash, case, token-in-URL, cookie, plain HTTP), `/search` (missing params, URL length, QUERY), one POST-only route (method check), the root and unknown routes, and four routes that the Personal spec dropped but the Business spec still lists. Depth areas: (1) the auth and edge layer (CORS, error shape, routing order), (2) where the docs and the spec disagree (headers, limits, errors, scopes), (3) the Personal and Business split and the retired routes, (4) search and lists (paging, limits, URL length and QUERY fit). Everything behind a token was only read in the contract and docs.
- **Graded against:** the `api-design` standard, not the provider's own guidelines
- **Overall:** The contract is complete in coverage. Every operation has an id, a summary, a description, OAuth scopes and 401/403/429 responses, and the edge does useful things: RFC 6750 `WWW-Authenticate` error codes, HSTS, `nosniff`, tokens accepted only in the header. The weak points are what the spec leaves out and what the edge does at its limits. Behaviour that the human docs promise (ETag, Cache-Control, Retry-After, the `reason` error field) isn't in the spec. Limits and enums live in prose, and one contradicts its schema. Request bodies are explicitly open (`additionalProperties: true`). Paging is mostly offset-based. Creating POSTs have no idempotency key. No response carries a request id or rate-limit headers. The CORS layer reflects any origin with credentials allowed and doesn't send `Vary: Origin`. An over-long URL gets a plain-text Envoy 503 "upstream connect error", which the docs tell clients to retry. **Fix first:** make the spec carry what the docs already promise (headers, limits as schema keywords, the error `reason` field), because agents and generators read only the spec.
- **Top three findings:**
  - high: creating POSTs (`create-playlist`, `add-items-to-playlist`, `add-to-queue`, skip next/previous) accept no `Idempotency-Key`. The docs tell clients not to retry them instead (inferred from the contract).
  - medium: credentialed CORS reflects any origin, with no `Vary: Origin` (probes 12, 13, 16).
  - medium: the edge's own limit leaks out: a 16 KB URL gets `503 text/plain` "upstream connect error or disconnect/reset before headers", not a 414 problem response (probe 20; an 8 KB URL is fine, probe 23).

## Scorecard

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | Docs promise headers the spec omits (0 headers documented). Limits and enums are prose only, and the QueryLimit text says "Minimum: 1" while its schema says `minimum: 0` (spec L5619-5631). 0 of 7 bodies strict. 1 of 57 success responses has an example. The `Forbidden` description is OAuth 1 boilerplate. `/v1/` is not an index (probe 09). Scope declaration for `/me/library/contains`. No linter was available: structural check only. |
| Versioning and naming | gap | medium | `/v1` prefix is the one scheme (pass). Player actions use PUT (`/me/player/pause`, `/play`, `/seek`, `/repeat`, `/volume`, `/shuffle`). `create-playlist` returns 201 without `Location`. |
| Data types (dates, money) | gap | medium | `added_at`/`played_at` are `date-time` (good). `timestamp` in playback state is Unix milliseconds (spec L3269). `release_date` is a variable-precision string with no format and isn't named `*_on`. No money fields. |
| Errors | gap | medium | Documented envelope `{"error":{"status","message"}}` in `application/json`, not problem+json, and no `type`/`request_id`/field errors (probes 01, 03). Unknown routes return 410 with an empty message (probes 03, 09, 24). The 405 check was not checked (auth runs first). |
| Lists | gap | medium | 13 offset-paged operations against 2 cursor-paged. `limit` has a default and a max (pass). No order is stated for any list. `offset` has no maximum except on `/search`. Live limits: not checked (auth). |
| Caching and concurrency | gap | medium | No `Cache-Control` on any of the 26 responses (401/410/301/503/200 preflight). `Vary` lacks `Origin` although ACAO changes with it (probe 01 vs 13). ETag/304 on success: not checked (auth). Docs only: ETag on some GETs. |
| Retries and idempotency | gap | high | No `Idempotency-Key` on any creating POST (spec L872, L1087, L1777; inferred). Retry safety appears only in the API Calls guide. |
| Limits | gap | medium | No `RateLimit-*` headers on any response. The body cap isn't documented except the cover image's "256 KB" in prose (L1478). A 16 KB URL gets 503 (probe 20), filed under Production behaviour. |
| Auth | gap | medium | OAuth2 bearer with per-operation scopes (good). Token in query string and cookies are ignored (probes 17, 18). CORS reflects arbitrary origins with `Access-Control-Allow-Credentials: true` (probes 12, 13). Wrong scope and another caller's resource: not checked (no credential). |
| Security risks | not checked | - | Access control, injection, SSRF and resource exhaustion all need a credential. Seen: HSTS and `nosniff` on API responses, HTTP gets a 301 to HTTPS (probe 19), and the Envoy internals text on the 503 (probe 20, filed under Production behaviour). |
| Production behaviour | gap | medium | Edge platform error page leaks out (probe 20). CORS preflight omits QUERY from `Access-Control-Allow-Methods` (probe 16). |
| Observability | gap | medium | No request id on any of the 26 responses. A client `X-Request-Id` isn't echoed (probe 13). `server-timing: edge;dur=` is sent with an empty value. |
| Testing | not checked | - | No access. No public conformance suite was found. There is a public changelog (Dec 2026 entry). |
| Clients | ambiguous | - | Official `@spotify/web-api-ts-sdk` exists (npm, latest 1.2.0, published 2024-01-17). It predates the Personal/Business split and the `/me/library` routes, so whether it matches the graded contract is unconfirmed. |
| Agent readiness | gap | medium | 2 yes (both docs only), 12 no, 0 n/a, 0 not checked (draft checklist). |
| QUERY fit | pass | - | Nothing in scope: no GET takes a body, 0 nested GET parameters, and `/search` takes a flat `q` of at most 250 characters. `/search`: keep GET. |

## Operations

Sample shown. Counts for the rest: 37 GETs (all auth: bearer; reads), 18 writes (11 PUT, 5 POST, 2 DELETE; all scoped). All 55 are in the contract. No contract route returned 404 or 410 (where probed). Four routes outside the contract are served (marked *).

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET | /albums/{id} | bearer, no scope | read | yes | probes 01, 02, 11, 13, 17, 18, 21, 22, 26: 401 | keep GET |
| GET | /search | bearer, no scope | read | yes (L592) | probe 08 (no params, 401 not 400), 20 (16 KB URL: 503), 23 (8 KB: 401) | keep GET |
| QUERY | /search | - | read | no | probe 14: 401, same headers as GET (passed the edge, stopped at auth) | keep GET |
| GET | /me/player/next | - | (POST-only route) | POST only | probe 15: 401, not 405 | n/a (write) |
| POST | /me/playlists | playlist-modify-* | write (create) | yes (L1046) | contract only | n/a (write) |
| POST | /playlists/{id}/items | playlist-modify-* | write | yes (L818) | contract only | n/a (write) |
| PUT/DELETE | /playlists/{id}/items | playlist-modify-* | write (DELETE has a body) | yes | contract only | n/a (write) |
| PUT | /me/player/{pause,play,seek,repeat,volume,shuffle} | user-modify-playback-state | write (actions) | yes | contract only | n/a (write) |
| PUT/DELETE | /me/library | per-URI-type scopes | write | yes | contract only | n/a (write) |
| GET | /me/library/contains | 3 scopes ANDed | read | yes (L1239) | contract only | keep GET |
| GET | /playlists/{id}/items | playlist-read-private | read, `fields` selection | yes | contract only | keep GET |
| GET | /markets * | bearer | read | Business spec only | probe 05: 401 (routed) | keep GET |
| GET | /recommendations * | bearer | read | Business spec only (deprecated) | probe 06: 401 (routed) | keep GET |
| GET | /audio-features/{id} * | bearer | read | Business spec only (deprecated) | probe 07: 401 (routed) | keep GET |
| GET | /playlists/{id}/tracks * | bearer | read | Business spec only (deprecated) | probe 04: 401 (routed) | keep GET |
| GET | /v1/ (root) | none | - | no | probe 09: 410 | - |
| GET | / | none | - | no | probe 10: 301 to developer.spotify.com | - |
| GET | /v1/doesnotexist | none | - | no | probes 03, 24: 410, empty message, no CORS headers | - |

## Findings

- **[standard, high] Creating POSTs accept no idempotency key**
  - Area: Retries and idempotency
  - Rule: api-design SKILL §4 "Retries: creating POSTs accept `Idempotency-Key`. Other writes where a retry could repeat an effect do too. Say whether a retry is safe." conventions.md: "Creating POSTs accept `Idempotency-Key`."
  - Evidence: `create-playlist` (L1087), `add-items-to-playlist` (L872), `add-to-queue`, `skip-users-playback-to-next-track` (L1777) and `skip-…-previous` declare no such header (spec stats: 0 headers documented anywhere). The API Calls guide confirms the effect: "Actions like Skip to Next, Skip to Previous or Add Items to Playlist can run twice if the first attempt reached Spotify, so don't retry them automatically." Impact: duplicate playlists (capped at "11000 playlists" per user, L1046 description) and duplicate playlist items after a network failure.
  - Inferred: yes (contract and docs; writes were not probed)

- **[standard, medium] Credentialed CORS reflects any origin**
  - Area: Auth (Caching row also affected: missing `Vary: Origin`)
  - Rule: conventions.md Auth: "`Access-Control-Allow-Origin: *` only for public APIs without credentials. Never reflect arbitrary origins together with credentials."
  - Evidence: probe 12, preflight from `https://made-up-origin.example`: `200`, `access-control-allow-origin: https://made-up-origin.example`, `access-control-allow-credentials: true`. Probe 13, the actual GET with that Origin, reflects it the same way. Without Origin (probe 01) the API sends `access-control-allow-origin: *` together with `access-control-allow-credentials: true`. Browsers refuse that combination, so it adds nothing. Severity is medium, not high, per rules.md "conditional on the host honouring a cookie": probe 18 sent cookies and got `error="missing_token"`, so no cookie was read. It becomes high if any cookie or ambient credential is ever accepted on this host.
  - Inferred: no

- **[standard, medium] Edge platform error leaks out on long URLs**
  - Area: Production behaviour (also Errors and Limits)
  - Rule: production.md: "Set your own limits below the platform's, so callers get a clean problem response rather than a platform error page." conventions.md Errors: "Never echo stack traces, queries, file paths, upstream URLs or config."
  - Evidence: probe 20, `GET /v1/search?type=track&q=<16000 chars>` → `HTTP/2 503`, `content-type: text/plain`, body `upstream connect error or disconnect/reset before headers. reset reason: remote reset`, with none of the API's usual headers (no HSTS, no `nosniff`, no CORS). Probe 23 (8 KB) gets the normal 401. The fitting status is 414. The docs' status table says of 503 "Temporarily overloaded. Retry with backoff", so a conforming client will retry a request that can never succeed. `q` has `maxLength: 250` (L592ff), so a normal client never gets near this size.
  - Inferred: no

- **[standard, medium] Spec omits headers the docs promise**
  - Area: Contract and docs
  - Rule: openapi-docs "Headers that matter: Document these wherever they apply: `ETag` and `If-None-Match` on reads … `Retry-After` and `RateLimit-*`". Errors: "Document headers where they apply: `Retry-After` on 429 and 503."
  - Evidence: spec stats `all_headers_documented: {}`. `components/responses/TooManyRequests` (L2270) has no `headers`. The API Calls guide lists `Retry-After` (429), `ETag` and `Cache-Control` ("Most GET responses") and describes `If-None-Match` → 304. The Rate Limits guide says "The response also includes a Retry-After header." Per rules.md "Docs promise more than the spec", that is a second finding on top of the feature itself.
  - Inferred: no

- **[standard, medium] Error `reason` code is in the docs but not the schema**
  - Area: Contract and docs
  - Rule: openapi-docs Errors: "Document the fields an agent acts on: … any recovery field your API uses."
  - Evidence: `ErrorObject` (L3335) has only `status` and `message`. The Rate Limits guide tells clients to branch on `"reason": "QUOTA_EXCEEDED"`, and the API Calls guide says "Branch on the structured fields: the HTTP status, reason …".
  - Inferred: no

- **[standard, medium] Limits and enums stated only in prose; one contradicts its schema**
  - Area: Contract and docs
  - Rule: openapi-docs: "The description and the schema must agree … If it says up to 100, set `maximum: 100`." "Fixed sets are enums, not prose." "if the text says comma-separated, set `style: form` and `explode: false`."
  - Evidence: `QueryLimit` (L5619-5631) description "Minimum: 1" against schema `minimum: 0`. `QueryAlbumIds` "Maximum: 20 IDs" and the track, artist and episode ids "Maximum: 50 IDs" (L130, L309, L5674, L5716) are `type: string` with no array, no `maxItems` and no `explode: false`. `QueryIncludeGroups` (L5750) lists `album|single|appears_on|compilation` in prose with no enum. Search "The sum of offset and limit cannot exceed 1000" (L665) is prose. Cover image "maximum payload size is 256 KB" (L1478) is prose. By contrast `/search` `type` is a proper enum array with `explode: false`.
  - Inferred: no (live enforcement not checked: auth runs first)

- **[standard, medium] Request bodies are explicitly open**
  - Area: Contract and docs
  - Rule: openapi-docs: "Request bodies set `additionalProperties: false`. A typo should fail, not get ignored."
  - Evidence: spec stats `request_bodies_strict: 0` of 7. `additionalProperties: true` at L786, L903, L962, L1103, L1595, L1609, L1705, L1713, L1727, L1731.
  - Inferred: no

- **[standard, medium] Almost no response examples**
  - Area: Contract and docs
  - Rule: openapi-docs Examples: "One realistic example for each request body and success response." "A failure example for each operation's main error."
  - Evidence: spec stats `success_responses_with_example: 1` of 57, `request_bodies_with_example: 5` of 7. No error examples.
  - Inferred: no

- **[standard, medium] Descriptions miss when-not-to-use, side effects and retry safety**
  - Area: Contract and docs (also Agent readiness item 2)
  - Rule: openapi-docs: "`description` | In this order: when to use it, when not to (and what to use instead), what it changes, and whether a retry is safe."
  - Evidence: `/me` "Get detailed profile information about the current user (including the current user's username)." `add-items-to-playlist` "Add one or more items to a user's playlist." Neither has a retry note, although the guide says it isn't safe. Good counter-example in the same spec: `/me/library` names per-type scopes, and `/me/player/pause` warns "The order of execution is not guaranteed".
  - Inferred: no

- **[standard, medium] `Forbidden` response describes a different protocol**
  - Area: Contract and docs
  - Rule: openapi-docs Checklist: "Nothing in the document describes behaviour the server doesn't have."
  - Evidence: `components/responses/Forbidden` (L2230): "Bad OAuth request (wrong consumer key, bad nonce, expired timestamp...)" is OAuth 1.0 wording, used by all 55 operations. The API Calls guide says 403 means "Valid token, but it lacks the required scope, or the action isn't allowed."
  - Inferred: no

- **[standard, medium] `/me/library/contains` declares all three scopes as required**
  - Area: Contract and docs (Auth)
  - Rule: conventions.md Auth: "Declare scopes per operation in the contract, and enforce them from the contract."
  - Evidence: L1239: `security: [{oauth_2_0: [user-library-read, user-follow-read, playlist-read-private]}]` means one requirement in which all three scopes are needed. The sibling `save-library-items` and `remove-library-items` model per-type alternatives as separate requirements (OR), and their descriptions say "A mixed request requires every scope that applies to its URIs". A generator or agent reading the contract will ask for more scopes than a tracks-only check needs. Live enforcement: not checked.
  - Inferred: yes (live enforcement unknown)

- **[standard, medium] Group root is not an index**
  - Area: Contract and docs
  - Rule: conventions.md: "Every group of routes has a root that lists its routes and doc links."
  - Evidence: probe 09, `GET /v1/` → `410 {"error":{"status":410,"message":""}}`. Probe 10, `GET /` → `301` to `https://developer.spotify.com/` (helpful for humans, but not a route list). Mitigation: `developer.spotify.com/llms.txt` links both specs.
  - Inferred: no

- **[standard, medium] Player actions are PUTs**
  - Area: Versioning and naming
  - Rule: api-design SKILL §1: "An action, not data (send, approve, refund) | POST to an action sub-resource | Don't disguise it as a PUT on a field." conventions.md: "POST creates or triggers. PUT replaces."
  - Evidence: `PUT /me/player/pause` (L1744), `PUT /me/player/play` (L1674), `seek`, `repeat`, `volume`, `shuffle`, while `next`, `previous` and `queue` in the same group are POST. Pause, seek and volume are idempotent, so retry semantics are mostly fine. The inconsistency within one group is the finding.
  - Inferred: no

- **[standard, medium] 201 without `Location`**
  - Area: Versioning and naming (resources and methods)
  - Rule: conventions.md: "`201 Created` with a `Location` header for creation."
  - Evidence: spec stats `creates_201_without_location: 2`. `create-playlist` (L1087 → `OnePlaylist`) creates an addressable playlist with no `Location`. `add-items-to-playlist` returns 201 with `PlaylistSnapshotId` but creates no addressable resource, so 200 would be the accurate code (see Ambiguous).
  - Inferred: no

- **[standard, medium] Errors are not problem details**
  - Area: Errors
  - Rule: api-design SKILL §4: "one problem-details shape (RFC 9457) for every error, with a stable `type`, a `request_id`, and field-level errors."
  - Evidence: probe 01 `content-type: application/json`, body `{"error":{"status":401,"message":"Missing/invalid/expired access token"}}`. The shape is documented (API Calls guide, `ErrorObject` L3335) and consistent across 401, 410 and 301 (probes 01, 03, 10), so it scores as a documented alternative convention (gap, medium). But the 503 in probe 20 is a second shape (`text/plain`), and the token endpoint uses a third (RFC 6749, per the guide). Neither has `type` nor `request_id`, and `reason` exists only for quota errors.
  - Inferred: no

- **[standard, low] Unknown routes return 410 Gone with an empty message**
  - Area: Errors
  - Rule: conventions.md: "Use precise status codes … 404 missing".
  - Evidence: probes 03, 09, 24: `410`, `"message": ""`, and no CORS headers even when an Origin is sent (probe 24), so browser code can't read it. 410 tells caches and clients the resource existed and is permanently gone, which is false for a typo. Not listed in the guide's status-code table.
  - Inferred: no

- **[standard, medium] Offset pagination on most lists**
  - Area: Lists (also Agent readiness item 5)
  - Rule: conventions.md Lists: "Cursor pagination: a `data` array, a `page` object with `limit` and `next_cursor`, and a `Link` header with `rel="next"`."
  - Evidence: spec stats `paging_offset: 13`, `paging_cursor: 2` (`get-followed`, `get-recently-played`). Mixed styles don't qualify as a documented alternative. Offset paging over playlists and saved items that change between pages can skip or repeat items. Partial credit: every paged response has a `next` URL, and the guide says to "use it as returned".
  - Inferred: no

- **[standard, medium] No list declares its order; offset is unbounded**
  - Area: Lists
  - Rule: conventions.md Lists: "`limit` has a default and a maximum. `sort` and `fields` are allowlisted." agent-api item 6: "A stable, documented order for every list."
  - Evidence: a search of the spec for "sorted", "ordered by", "chronolog" and "most recent" finds no list ordering statement. `QueryOffset` (L5645) has no `maximum` (only `/search` caps it at 1000). `fields` selection exists on two playlist reads (L736, L835) but has no allowlist schema.
  - Inferred: no

- **[standard, medium] No `Cache-Control` on any observed response; `Vary` misses `Origin`**
  - Area: Caching and concurrency
  - Rule: conventions.md: "Set `Cache-Control` explicitly on every response." "Send `Vary` for every request header that changes the response."
  - Evidence: none of the 26 responses carries `Cache-Control`, including the 401s (01), 410s (03), 301 (10), 503 (20) and preflights (12, 16). All send only `vary: Accept-Encoding`, yet `access-control-allow-origin` is `*` without Origin (01) and the reflected origin with it (13). A shared cache can then hand one origin's CORS grant to another. Success-path ETag/304: not checked (auth).
  - Inferred: no

- **[standard, medium] No rate-limit headers; no documented body cap**
  - Area: Limits
  - Rule: conventions.md Limits: "Send `RateLimit-*` headers." "Set a default body cap and document it."
  - Evidence: no `RateLimit-*` or `X-RateLimit-*` header on any of the 26 responses. The Rate Limits guide describes only `Retry-After` on 429, and the quota is "account-level". No general request-body cap is documented, only the cover image's 256 KB in prose. Whether a cap exists is untested, and it becomes high if writes accept unbounded bodies.
  - Inferred: partly (body cap untested)

- **[standard, medium] Timestamps and dates break the format rules**
  - Area: Data types
  - Rule: conventions.md Data: "Timestamps in ISO 8601 UTC, named `*_at`. Calendar dates as `YYYY-MM-DD`, named `*_on`."
  - Evidence: playback-state `timestamp` is an integer "Unix Millisecond Timestamp" (L3269), which the guide confirms. `release_date` (AlbumBase, ChapterBase, EpisodeFields) is a string with no `format`, documented as `YYYY-MM-DD`, `YYYY-MM` or `YYYY` with a sibling `release_date_precision` (spec stats `date_named_fields_without_format: 4`). The precision field is a reasonable way to model partial dates. The naming (`*_date`, not `*_on`) is low on its own.
  - Inferred: no

- **[standard, medium] No request id on any response**
  - Area: Observability (also Agent readiness item 13)
  - Rule: conventions.md: "`X-Request-Id` on every response. Accept a client-supplied id only if it matches a strict pattern. Otherwise generate one."
  - Evidence: probe 13 sent `X-Request-Id: audit-probe-13` and `traceparent`. Neither came back, and no other id header appeared in any of the 26 responses. `server-timing: edge;dur=` is present but empty. CORS allows `X-Cloud-Trace-Context`, which hints at internal tracing that isn't exposed.
  - Inferred: no

- **[standard, low] Operation ids are kebab-case; tags have no descriptions**
  - Area: Contract and docs
  - Rule: openapi-docs: "`operationId` | Verb and noun, camelCase, unique". "`tags` | One per resource, each with a one-line description."
  - Evidence: `get-multiple-albums`, `create-playlist` (all 55). Spec stats `tags_without_description: 12` of 12. Ids are unique and descriptive, which is what matters for agents.
  - Inferred: no

## Opinions

- **[opinion, medium] DELETE with a request body**
  - Why: `DELETE /playlists/{id}/items` requires a JSON body (`items`; spec stats `request_bodies_on_get_head_delete: 1`). RFC 9110 gives DELETE content no defined semantics, and some proxies and clients drop it.
  - Evidence: spec `/playlists/{playlist_id}/items` delete requestBody.
- **[opinion, low] Plain HTTP is redirected, not refused**
  - Why: a client that sends a bearer token to `http://` has already leaked it before the 301. Refusing plain HTTP (or not listening on it) surfaces the bug.
  - Evidence: probe 19 → `HTTP/1.1 301`, `location: https://…`. HSTS mitigates this for browsers only.
- **[opinion, low] Paths are case-insensitive and accept a trailing slash**
  - Why: lenient routing hides client bugs and doubles the cache key space.
  - Evidence: probes 21 (`/albums/{id}/`) and 22 (`/V1/ALBUMS/{id}`) both reach auth (401) like probe 01.
- **[opinion, low] Plain OPTIONS needs auth**
  - Why: OPTIONS without preflight headers returns 401 with no `Allow` (probe 25), so method discovery is impossible without a token. Preflights do work (probes 12, 16).
- **[opinion, low] The spec isn't standalone**
  - Why: 13 `$ref`s point to `../policies.yaml` via the `x-spotify-policy` extension. It resolves relative to the spec URL (fetched, 200), but tools that load the spec from a local file break. The extension isn't explained in `info.description`.
  - Evidence: spec `components/x-spotify-policy/policies` → `$ref: '../policies.yaml'` (spec stats `refs_through_external_files: 13`).
- **[opinion, low] 11 orphaned response components for removed endpoints**
  - Why: `OneRecommendations`, `ManyAudioFeatures`, `OneAudioAnalysis`, `PagedCategories`, `PagedFeaturedPlaylists` and 6 others aren't referenced by any Personal-tier operation. They are leftovers of the Business spec and noise for generators.

## Ambiguous

- **[ambiguous] `snapshot_id` as a body-level concurrency token**
  - Rules: conventions.md "Updates to versioned resources take `If-Match` and return 412 when stale" against a documented body field (`snapshot_id` in the reorder body and in responses). The standard is silent on body-carried version tokens.
  - Evidence: `/playlists/{id}/items` PUT description: "To reorder items, include `range_start`, `insert_before`, `range_length` and `snapshot_id`". Not tested live.
- **[ambiguous] 201 for adding items to a playlist**
  - Rules: "201 Created with a Location header for creation" against the fact that adding items creates no addressable resource (it returns a new `snapshot_id`).
  - Evidence: `add-items-to-playlist` → `201 PlaylistSnapshotId`.
- **[ambiguous] Auth before validation**
  - Rules: the standard is silent on ordering. Answering 401 before 400 or 405 (probes 08, 15) hides route behaviour from anonymous callers, which is good for security, but it means the Errors checks can't be verified without a token.

## Agent readiness

Checklist from the IETF individual draft (draft-gaikwad-agent-friendly-http-api-profile-01). It is a draft, not a standard.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes (docs only) | Unique, descriptive ids. Retired routes were dropped, not renamed. |
| 2 | Descriptions: when to use, when not, side effects | no | See the descriptions finding. |
| 3 | Strict inputs: enums, unknown fields rejected | no | Bodies `additionalProperties: true`. Enums in prose (`include_groups`). |
| 4 | Small responses, field selection, list default/max | no | Default and max `limit` exist, but `fields` exists on only 2 operations. |
| 5 | Cursor pagination with next step | no | `next` URL yes, but offset-based on 13 of 15 paged operations. |
| 6 | Stable, documented order for every list | no | No list states its order. |
| 7 | Conditional reads (ETag, If-None-Match) | yes (docs only) | API Calls guide. No live evidence (auth), not in the spec. |
| 8 | Stable error codes, clear retry answer | no | Only `reason: QUOTA_EXCEEDED`. Retry guidance is per status in prose, and the 503 in probe 20 would mislead it. |
| 9 | Idempotency keys on every write with an effect | no | None. |
| 10 | Risky writes previewable, marked risky | no | `reorder-or-replace-playlists-items` "will overwrite its existing items" with no preview and no risk extension. |
| 11 | `RateLimit-*` and `Retry-After` | no | `Retry-After` is documented on 429. No `RateLimit-*` header was seen or documented. |
| 12 | Machine-readable deprecations | no | The graded spec has 0 `deprecated`. Retired routes are still served (probes 04-07) but appear nowhere in it. |
| 13 | Correlation id accepted, passed through, logged | no | Probe 13. |
| 14 | Returned content marked as data | no | User-written playlist `description` and `display_name` sit in plain fields. |

Count: 2 yes, 12 no, 0 n/a, 0 not checked → gap, medium. No item blocks an agent outright. `llms.txt` and a "Build with Agents" guide exist, which helps discovery but isn't one of the 14 items.

## Insights

- **Strengths:**
  - RFC 6750 `WWW-Authenticate` with machine-readable `error="missing_token"` and `error="invalid_token"` (probes 01, 02) lets a client tell "send a token" from "refresh the token" without parsing prose.
  - Tokens are accepted only in the header: `?access_token=` and cookies are ignored (probes 17, 18), which keeps them out of URLs and logs.
  - HSTS and `nosniff` are sent on API responses.
  - `/search` `type` is modelled correctly as an enum array with `explode: false`. That shows the team knows how to do this, and could apply it to the `ids` and `include_groups` parameters.
  - `llms.txt` plus "View as Markdown" docs and a per-tier spec index is good agent discovery.
  - The guide's rule "use `next` as returned instead of calculating an offset" makes the offset paging forward-compatible.
- **Patterns:**
  - *The prose is ahead of the spec.* The human guides were recently rewritten (Dec 2026 changelog): status table, headers, `reason`, retry safety. The OpenAPI document still carries older wording (OAuth 1 `Forbidden`, no headers, limits in descriptions). Most Contract findings share this one cause, and so do agent-readiness items 2, 7 and 8.
  - *The Personal spec was made by deleting from the Business spec.* That left 11 orphaned components and an ANDed scope list on the new `/me/library/contains`, and retired routes are still live but invisible to Personal-tier readers.
  - *There is no shared response layer at the edge:* no request id, no Cache-Control and no rate-limit headers on any response. The edge (Envoy behind Google's LB) passes its own errors through raw.
- **Surprises:**
  - Unknown routes return **410 Gone** with an empty message and no CORS headers (probes 03, 24), while known routes return 401. Route existence is therefore visible to anonymous callers: `/markets`, `/recommendations`, `/audio-features/{id}` and `/playlists/{id}/tracks` are all still routed (probes 04-07) though absent from the graded spec.
  - The CORS `Access-Control-Allow-Methods` list advertises `PATCH`, which no operation uses, and omits `HEAD` and `QUERY` (probes 12, 16).
  - A QUERY request passes the edge and reaches the auth layer (probe 14). The remaining blocker for browsers is only the CORS allow-list.
  - The docs tell clients to retry 503 with backoff, but the only 503 seen was a permanent client error (URL too long, probe 20).

## Not checked

- Every authenticated behaviour: happy-path status, content type and body, ETag/304, `Cache-Control` on success, live `limit`/`offset`/ids maxima, enum enforcement, missing, wrong-type and unknown fields, wrong scope, another caller's resource, rate-limit header behaviour on 200s. No credential was provided, and the API answers 401 before validating (probe 08).
- 405 with `Allow`: auth runs first (probe 15 returned 401 for GET on a POST-only route). Per the skill's auth-first rule this is not checked.
- Deprecation headers on retired routes (probes 04-07 stop at 401).
- All writes (PUT, PATCH, DELETE, state-changing POST): forbidden by the brief.
- Oversized request bodies: needs writes. The only documented limit (256 KB) is on a PUT.
- Full OpenAPI lint: no Redocly, Spectral or openapi-spec-validator installed. Only the structural check from `spec_stats.py` ran (0 unresolved internal refs, 0 duplicate operationIds, 13 external refs).
- Testing and production evidence beyond the public changelog: no access.
- Whether `@spotify/web-api-ts-sdk` matches the current contract.
- Agent evals: no running build to evaluate against.

## Requests sent

- GET: 21
- HEAD: 1
- OPTIONS: 3
- QUERY: 1 (`/v1/search`, to see whether the edge passes the method; it reached auth: 401)
- POST: 0 (none)
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 26 of 30

Probe files: `scratch/probes/01.txt` … `26.txt`. One request was never sent: a shell glob error stopped it before curl ran, so nothing reached the host and the numbering was compacted.

## Next steps

Offered, not taken.

- **Contract fixes (for `openapi-docs`):**
  - `components/responses/TooManyRequests`: add `headers.Retry-After` (integer seconds), and add `reason` (enum incl. `QUOTA_EXCEEDED`) to `ErrorObject`. Reason: both are documented in the guides and clients branch on them.
  - All cacheable GET 200s: add `ETag` and `Cache-Control` response headers and an `If-None-Match` parameter, and add a 304 response. Reason: the API Calls guide promises them.
  - `QueryLimit`: set `minimum: 1` to match the text. The `ids` parameters: change to `type: array`, `style: form`, `explode: false`, `maxItems: 20|50`. `QueryIncludeGroups`: array of an enum. `/search` offset: state the offset+limit rule in the schema description and add a 400 example. Cover image: `maxLength` on the base64 body. Reason: the description and the schema must agree.
  - `components/responses/Forbidden`: replace the OAuth 1 text with the guide's wording (missing scope, or action not allowed).
  - `/me/library/contains`: split `security` into three alternative requirements (OR), like `save-library-items`. Reason: the current form requires all three scopes.
  - All request bodies: `additionalProperties: false` (or document why extra fields are tolerated).
  - Descriptions of `create-playlist`, `add-items-to-playlist`, `add-to-queue`, skip next/previous: add "Not safe to retry automatically" (from the guide).
  - Add a success example per operation. Add descriptions to the 12 tags. Inline or bundle `policies.yaml`. Remove the 11 orphaned responses.
- **Server and edge:** stop reflecting arbitrary origins with credentials (an allow-list, or `*` without credentials, since auth is header-only), and add `Vary: Origin`. Turn the Envoy 503 on long URLs into a 414 JSON error. Return 404 (not 410) for unknown routes, with CORS headers. Add `X-Request-Id` and `RateLimit-*` to every response. Add `QUERY` and `HEAD` to the CORS allow-list only if QUERY is ever adopted (no route needs it today).
- **Design:** accept `Idempotency-Key` on creating POSTs. Plan cursor paging for playlist items and saved-item lists. Return `Location` on `create-playlist`.
- **Re-audit with a test token** (Personal tier) to check the auth-gated rows: success headers, live limits, enum enforcement, scope enforcement on `/me/library/contains`, and what Personal tokens get from the four retired routes.
