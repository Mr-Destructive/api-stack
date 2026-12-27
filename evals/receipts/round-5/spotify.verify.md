# Verification of evals/out/spotify.md

Checked against the installed `api-audit` skill (`~/.claude/skills/api-audit`) and the `api-design`, `openapi-docs` and `agent-api` references it cites. Spec re-downloaded with `curl -L` (byte-identical to the auditor's copy and to `open-api-schema-personal.yaml`), and `spec_stats.py` re-run on it. All 26 probe files read. Docs pages the auditor saved (API Calls, Rate Limits, Access tiers, llms.txt) searched for every quoted sentence. No new requests were sent to the API. Npm registry was queried once for the SDK claim. Line numbers refer to the downloaded spec.

| Item | Verdict | Evidence | Note |
|---|---|---|---|
| Scorecard: Contract and docs (gap, medium) | confirmed | spec_stats: 0 headers, 0/7 strict bodies, 1/57 success examples, 12/12 tags without description; QueryLimit L5627 vs L5630 | One evidence item (scopes on `/me/library/contains`) is misgraded, see below. Row also misses the 404/400 gap (false negatives). |
| Scorecard: Versioning and naming (gap, medium) | confirmed | `creates_201_without_location: 2`; PUT player routes L1674, L1744 | The 201-without-`Location` finding alone carries the gap. The player-PUT part is only partly right. |
| Scorecard: Data types (gap, medium) | confirmed | `timestamp` integer L3269-3271; `release_date` 4 fields without format; `date-time` x6 | |
| Scorecard: Errors (gap, medium) | confirmed | probes 01, 03, 10, 20 | |
| Scorecard: Lists (gap, medium) | confirmed | `paging_offset: 13`, `paging_cursor: 2`; QueryOffset has no maximum | |
| Scorecard: Caching and concurrency (gap, medium) | confirmed | `grep -il cache-control probes/*` matches nothing; every probe sends only `vary: Accept-Encoding` | |
| Scorecard: Retries and idempotency (gap, high) | confirmed | no `in: header` parameter anywhere in the spec | |
| Scorecard: Limits (gap, medium) | confirmed | no `ratelimit` header in any probe; cover image "256 KB" only in prose, L1478 | |
| Scorecard: Auth (gap, medium) | confirmed | probes 12, 13 (reflected origin + `access-control-allow-credentials: true`), 17, 18 | |
| Scorecard: Production behaviour (gap, medium) | partly right | probe 20 (503 text/plain) is right | The second evidence item, "CORS preflight omits QUERY", isn't a production gap: no route uses QUERY and the report scores QUERY fit `pass`. Missing QUERY in the CORS methods only matters if QUERY is adopted. |
| Scorecard: Observability (gap, medium) | confirmed | probe 13 sent `X-Request-Id` and `traceparent`; neither came back; no id header in any probe; `server-timing: edge;dur=` empty | |
| Scorecard: Clients (ambiguous) | confirmed | registry.npmjs.org: `@spotify/web-api-ts-sdk` latest 1.2.0, published 2024-01-17T19:05Z | |
| Scorecard: Agent readiness (gap, medium; 2 yes, 12 no) | confirmed | arithmetic matches the 14 rows | Item 12's note is partly wrong (see row 12). The verdict doesn't change. |
| Scorecard: QUERY fit (pass) | confirmed | `get_ops_with_nested_query_params: 0`; `/search` `q` `maxLength: 250` (L610) | |
| F1 [high] No idempotency key on creating POSTs | confirmed | spec has no header params; API Calls guide: "Skip to Next, Skip to Previous or Add Items to Playlist can run twice … don't retry them automatically" | The 11000-playlist cap is at L1093, not L1046. Skip/queue aren't "creating" POSTs, but the next sentence of the rule covers them ("Other writes where a retry could repeat an effect do too"). High fits rules.md's "create with no idempotency key" example plus the data impact (duplicate playlists and items). |
| F2 [medium] Credentialed CORS reflects any origin | confirmed | probe 12/13: `access-control-allow-origin: https://made-up-origin.example`, `allow-credentials: true`; probe 01: `*` + credentials | Medium matches rules.md "conditional on the host honouring a cookie". Probe 18 shows cookies are ignored. |
| F3 [medium] Edge error leaks on long URLs | confirmed | probe 20: 16,036-char request line → `503`, `text/plain`, "upstream connect error … remote reset", no HSTS/CORS; probe 23 (≈8 KB) → normal 401. Docs: "503 … Temporarily overloaded. Retry with backoff if the request is safe to repeat" | The production.md rule fits. The second quote ("never echo … upstream URLs or config") is a stretch: the body names no URL or config. Whether the edge or the backend reset the connection is inferred, though the report marks it `Inferred: no`. |
| F4 [medium] Spec omits headers the docs promise | confirmed | `TooManyRequests` has only `description` and `content`; API Calls guide header table lists Retry-After, ETag and Cache-Control ("Most GET responses"); Rate Limits: "The response also includes a Retry-After header" | |
| F5 [medium] `reason` not in schema | confirmed | `ErrorObject` properties = `status`, `message`; docs show `"reason": "QUOTA_EXCEEDED"` and say "Branch on the structured fields: the HTTP status, reason …" | |
| F6 [medium] Limits/enums in prose; QueryLimit contradiction | partly right | QueryLimit text "Minimum: 1" vs `minimum: 0` confirmed (L5626-5630); `include_groups` is `type: string`, no enum; ids are `type: string` | Citations are loose. L5716 is the audiobook ids, not track ids (tracks are at ~L5747). The `/search` offset at L667 does have `maximum: 1000` in the schema, so only the offset+limit sum is prose. The substance holds. |
| F7 [medium] Request bodies open | confirmed | `request_bodies_strict: 0` of 7; `additionalProperties: true` at L786, L903, L962, L1103, L1595 | Some of the cited lines (L1609, L1713, L1727, L1731) are on property schemas, not bodies. The count is still correct. |
| F8 [medium] Almost no examples | confirmed | `success_responses_with_example: 1`/57, `request_bodies_with_example: 5`/7 | |
| F9 [medium] Descriptions miss when-not / retry safety | confirmed | `get-current-users-profile` L708-710; `add-items-to-playlist` description is the single line quoted | |
| F10 [medium] `Forbidden` is OAuth 1 boilerplate | confirmed | L2231-2233 "wrong consumer key, bad nonce, expired timestamp"; 55 refs; guide: "Valid token, but it lacks the required scope" | |
| F11 [medium] `/me/library/contains` ANDs three scopes | misgraded | security at L1284-1288 is one requirement with three scopes, while `/me/library` PUT/DELETE use three alternatives (confirmed) | The quoted rule ("Declare scopes per operation in the contract, and enforce them from the contract") is met: scopes are declared. The `contains` description says nothing about mixed-scope rules, and server enforcement is unknown, so no written rule is shown to be broken. It belongs in Opinions or Ambiguous, not Findings. |
| F12 [medium] Group root is not an index | confirmed | probe 09: `GET /v1/` → 410 `{"status":410,"message":""}`; probe 10: `/` → 301 developer.spotify.com; conventions.md "Every group of routes has a root that lists its routes" | |
| F13 [medium] Player actions are PUTs | partly right | `PUT /me/player/pause` L1744, `/play` L1674; next/previous/queue are POST | Pause, play and seek are actions, so the SKILL §1 row applies to them. Volume, repeat and shuffle set state, so PUT is defensible there. The report says "the inconsistency within one group is the finding", but no rule covers inconsistency. |
| F14 [medium] 201 without `Location` | confirmed | `creates_201_without_location: 2`; `create-playlist` L1087 | |
| F15 [medium] Errors not problem details | confirmed | probe 01 `application/json` `{"error":{…}}`; probe 20 `text/plain`; docs describe RFC 6749 token-endpoint shape | Medium is correct either way: under the documented-alternative rule, or by wording ("every") with no impact. |
| F16 [low] Unknown routes → 410, empty message, no CORS | confirmed | probes 03, 09, 24 (Origin sent, no ACAO); "410" doesn't appear in the API Calls guide | |
| F17 [medium] Offset pagination | confirmed | `paging_offset: 13`, `paging_cursor: 2` | |
| F18 [medium] No list order; offset unbounded | partly right | no order statement in the spec (grep for sorted/ordered by/chronolog/most recent finds none about lists); QueryOffset has no `maximum`; `fields` (L835ff) is a free-form string | The quoted rule ("`limit` has a default and a maximum. `sort` and `fields` are allowlisted") covers only the `fields` part. A documented list order isn't in the api-design references: it is agent-api item 6, which is already scored as row 6. An offset cap would need conventions.md Limits "Cap anything a caller can multiply", which the report doesn't quote. |
| F19 [medium] No Cache-Control; Vary misses Origin | confirmed | all 26 probes; ACAO is `*` (01) vs reflected (13) with only `vary: Accept-Encoding` | |
| F20 [medium] No rate-limit headers; no documented body cap | confirmed | no `ratelimit` header in any probe; Rate Limits guide names only Retry-After | Live evidence comes only from 401/410/301/503 responses. The docs agree that no such header exists. |
| F21 [medium] Timestamps/dates break format rules | confirmed | L3269-3271 Unix ms; `release_date` without `format` (4 fields); API Calls guide confirms both | |
| F22 [medium] No request id | confirmed | probe 13 and all others | |
| F23 [low] kebab-case operationIds; tags without descriptions | confirmed | `get-multiple-albums`, `create-playlist`; `tags_without_description: 12` | |
| O1 [opinion] DELETE with a body | confirmed | `request_bodies_on_get_head_delete: 1`; delete body schema `required: [items]` | |
| O2 [opinion] Plain HTTP redirected | confirmed | probe 19: `HTTP/1.1 301`, `location: https://…`, no HSTS | |
| O3 [opinion] Case-insensitive, trailing slash | confirmed | probes 21, 22 → 401, while unknown routes return 410 before auth (03) | So the 401 does show the route matched. |
| O4 [opinion] Plain OPTIONS needs auth | confirmed | probe 25 → 401, no `Allow` | |
| O5 [opinion] Spec not standalone | confirmed | `refs_through_external_files: 13`; `info` doesn't mention `x-spotify` | |
| O6 [opinion] 11 orphaned responses | confirmed | script: 11 component responses with no ref (PagedAlbums, PagedFeaturedPlaylists, PagedCategories, ManyAudioFeatures, ManyGenres, OnePublicUser, OneCategory, OneAudioFeatures, OneAudioAnalysis, OneRecommendations, SingletonArrayOfBoolean); all are referenced in business.yaml | |
| A1 [ambiguous] `snapshot_id` body token | confirmed | L937 | |
| A2 [ambiguous] 201 for adding items | confirmed | `add-items-to-playlist` → 201 `PlaylistSnapshotId` | |
| A3 [ambiguous] Auth before validation | confirmed | probes 08, 15 → 401 | |
| AR1 Stable names: yes (docs only) | confirmed | unique ids | The evidence comes from the spec, so the "docs only" label is inaccurate. Harmless. |
| AR2 Descriptions: no | confirmed | F9 | |
| AR3 Strict inputs: no | confirmed | F6, F7 | |
| AR4 Small responses / field selection: no | confirmed | `fields` only on 2 playlist reads | |
| AR5 Cursor pagination: no | confirmed | 13 of 15 offset | |
| AR6 Documented order: no | confirmed | grep | |
| AR7 Conditional reads: yes (docs only) | confirmed | API Calls guide (ETag, If-None-Match); no success response observed | Matches the skill's "only when you have no live evidence at all". |
| AR8 Stable error codes / retry answer: no | confirmed | only `reason` for quota | |
| AR9 Idempotency keys: no | confirmed | F1 | |
| AR10 Risky writes previewable: no | confirmed | L939 "will overwrite its existing items" | |
| AR11 RateLimit + Retry-After: no | confirmed | no `RateLimit-*` documented or sent | |
| AR12 Machine-readable deprecations: no | partly right | `spec_stats` `deprecated: 0` counts operations only. The spec has 16 field-level `deprecated: true` markers (e.g. L3207, L3884, L4465, L4537) | The report says "The graded spec has 0 `deprecated`", which is wrong. The `no` verdict still holds: retired routes (probes 04-07) are unmarked. |
| AR13 Correlation id: no | confirmed | probe 13 | |
| AR14 Content marked as data: no | confirmed | plain `description`/`display_name` fields | |
| I-S1 RFC 6750 `WWW-Authenticate` codes | confirmed | probe 01 `error="missing_token"`, probe 02 `error="invalid_token"` | |
| I-S2 Token only in header | confirmed | probe 17 (`?access_token=invalid` → `missing_token`), probe 18 (cookie → `missing_token`) | |
| I-S3 HSTS and nosniff | confirmed | probes 01-18, 21-26 | Absent on the 503 (20) and the HTTP 301 (19), as the report says elsewhere. |
| I-S4 `/search` `type` enum array with `explode: false` | confirmed | spec `/search` `type` param | |
| I-S5 llms.txt, Markdown docs, per-tier spec index | confirmed | docs/llms.txt | |
| I-S6 "use `next` as returned" | confirmed | API Calls guide | |
| I-P1 Prose ahead of spec | partly right | the docs-vs-spec divergence is shown (F4, F5, F10) | "The human guides were recently rewritten (Dec 2026 changelog)" is unsupported: the saved pages only show a "December 2026" changelog link in the nav, with no content on what changed. |
| I-P2 Personal spec made by deleting from Business | partly right | orphaned responses are all used in business.yaml (supports the inference) | business.yaml has `/me/library/contains` with the identical ANDed scope list, so that list is not a product of the deletion. The pattern is inferred and not marked as such. |
| I-P3 No shared response layer at the edge | confirmed | no request id, Cache-Control or rate-limit headers in any probe; `server: envoy`, `via: … google` | |
| I-U1 410 for unknown routes reveals route existence | confirmed | probes 03 vs 04-07 | |
| I-U2 CORS methods list PATCH, omit HEAD and QUERY | confirmed | probes 12, 16 | |
| I-U3 QUERY reaches auth | confirmed | probe 14 → 401 with the same headers as GET | |
| I-U4 Docs say retry 503; only 503 seen is permanent | confirmed | probe 20 + API Calls status table | |

## False negatives

1. **No `Access-Control-Expose-Headers` on any response** (Production behaviour / CORS). None of the probes with Origin (13, 24), nor any other probe, carries `access-control-expose-headers`. The docs tell clients to read `Retry-After` (429) and `ETag`, and neither is a CORS-safelisted response header, so browser code can't read them even when they are sent. production.md: "Check `Location`, `Content-Location`, `Link`, CORS and custom headers. Expose custom headers to browsers explicitly." The audit skill's header checklist names `Access-Control-Expose-Headers` explicitly, and the report never mentions it. Related oddity: `Retry-After` appears in `access-control-allow-headers` (probe 01), a request-header list, which suggests the expose and allow lists were confused. Medium (flat rule, no security impact).
2. **404 (and 400) missing from most operations in the spec** (Contract and docs). Only 2 of 55 operations document 404 (`/audiobooks/{id}`, `/playlists/{id}/items`) and 12 document 400. Item reads such as `GET /albums/{id}`, `/artists/{id}`, `/tracks/{id}` and `/playlists/{playlist_id}` document only 200/401/403/429. The API Calls guide lists "404 Not Found: The resource doesn't exist" and 400 as general responses. openapi-docs: "`responses` | Every success, and every documented failure: 401, 403, 404, 409, 422, 429 where they apply." The report treats error coverage as complete ("Every operation has … 401/403/429 responses").
3. **Unaddressed non-zero spec-stats count: `error_responses_without_body: 1`.** `GET /playlists/{playlist_id}/items` → `404` has only `description: Playlist not found or owned by Spotify.` and no content, unlike every other error that references `ErrorObject`. The audit skill requires every non-zero problem count to become a finding, an opinion or a stated reason, and the report says nothing about it. openapi-docs: "One shared problem schema … referenced everywhere." Low to medium.

confirmed 65, partly right 7, false positive 0, unsupported 0, misgraded 1, false negatives 3
