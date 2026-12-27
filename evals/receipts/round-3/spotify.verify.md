# Verification of `spotify.md`

I checked the report against the saved probes (`scratch/probes/01–20.txt`), against a fresh download of the spec, and against the `api-design` references. The fresh download (`curl -L`, saved under `verify/spec/`) is byte-identical to the auditor's copy. `spec_stats.py` on it gives: 55 operations, 46 paths, 37 GET / 11 PUT / 5 POST / 2 DELETE, 57 success responses (1 with an example), 0 strict bodies, `headers_documented: {}`, 12 tags, none with a description, and 13 unresolved refs. The tables below also use two docs pages, which I fetched: `concepts/api-calls` and `concepts/rate-limits`. **I sent no live requests to `api.spotify.com`;** the saved probes were enough. The SDK repo state was checked with `gh api`.

| Item | Verdict | Evidence | Note |
|---|---|---|---|
| F1 CORS reflects any origin with credentials (standard, medium) | confirmed | Probe 06 is a preflight with `Origin: https://audit-origin.example`. It got 200 with `access-control-allow-origin: https://audit-origin.example` and `access-control-allow-credentials: true`. Probe 08 echoed the origin on a GET too. Probe 01 sends `*` together with `credentials: true`. Rule in conventions.md:94. | Medium is allowed by the skill. The wording is strong ("Never"), but cookie impact isn't shown, and the report says it would rise to high if cookies are honoured. |
| F2 No request id; client ids ignored (standard, medium) | confirmed | Probe 10 sent `X-Request-Id` and `traceparent`; neither came back. None of the 20 probes has a request-id header, and no error body has `request_id`. Rule in conventions.md:98. | |
| F3 No `Cache-Control` (standard, medium) | confirmed | No `cache-control` header in probes 01, 03 or 09, or in any other probe. Rule in conventions.md:65. | 2xx responses correctly marked not checked. |
| F4 `Origin` changes response, not in `Vary` (standard, medium) | confirmed | Probe 01 got `ACAO: *`; probe 08 got the echoed origin. Both send only `vary: Accept-Encoding`, and so does probe 06. Rule in conventions.md:68. | Probes 01 and 08 hit different routes, but they share one edge config. |
| F5 Error format is Spotify's envelope, not RFC 9457 (standard, medium) | confirmed | Probes 01–03 return `application/json` with `{"error":{"status","message"}}`. `ErrorObject` is at spec line 3335. The `concepts/api-calls` docs describe this envelope and a `reason` such as `QUOTA_EXCEEDED`. | Documented alternative convention, so gap/medium is correct. |
| F6 Offset paging, no `Link` (standard, medium) | confirmed | `PagingObject` (spec line 4034) has offset/next. `CursorPagingObject` (line 3988) is used only by `/me/following` and recently-played (lines 2401, 2408). Rule in conventions.md:58. | The finding doesn't link a Spotify paging docs page, although the skill asks for that link with an alternative convention. Grade unaffected. |
| F7 No `Idempotency-Key` (standard, medium) | confirmed | `create-playlist` is at line 1087. `grep -i idempot` finds 0 matches. SKILL.md:82 covers creating POSTs and also other writes where a retry could repeat an effect, so add-items and add-to-queue are in scope. | |
| F8 No `RateLimit-*` (standard, medium) | confirmed | No probe has rate-limit headers. The rate-limits docs name only `Retry-After` and say limits "are not published". Rule in conventions.md:84. | |
| F9 Contract omits documented headers and `reason`; no route index (standard, medium) | confirmed | `headers_documented: {}`. `TooManyRequests` (line 2270) has no header. `ErrorObject` has only status and message. Probe 07 shows `/v1` returns 410. Only 1 of 57 success responses has an example, and 0 of 12 tags have a description. `QueryLimit` (line 5619) says "Minimum: 1" in its text but has `minimum: 0` (line 5630). `policies.yaml` returns 200 `text/yaml`. | Every sub-claim checks out. |
| F10 Unix-ms timestamps (standard, medium) | confirmed | Recently-played `after`/`before` are described as "Unix timestamp in milliseconds" (lines 2056, 2067). The docs say playback `timestamp` is Unix ms. Rule in SKILL.md:78. | The playback `timestamp` is also in the spec itself (line 3269), not only in the docs. |
| F11 Unknown routes return 410 instead of 404 (standard, low) | confirmed | Probes 03, 07, 14, 17 and 19 return 410 with `"message":""`. Probe 09 returns 301 with a JSON error envelope. Rule in conventions.md:52. | Low is correct for a status-code choice. |
| F12 Calendar dates not named `*_on` (standard, low) | partly right | Example values: `release_date: '1981-12-15'` (line 4852) and `'1981-12'` (line 5212). | The rule (conventions.md:30) also requires the `YYYY-MM-DD` format. `release_date` values `YYYY-MM` and `YYYY` break that clause too, but the report calls the format "reasonable" and says "only the name violates the rule". Low is still the right severity. |
| O1 Plain HTTP redirected, not refused (opinion, medium) | confirmed | Probe 16: 301 to `https://api.spotify.com/v1/me`. | No written rule in api-design, so `opinion` is right. |
| O2 410 with empty message (opinion, low) | confirmed | Probes 03, 07, 14, 17, 19. | |
| O3 Bare OPTIONS returns 401; methods list is global and includes PATCH (opinion, low) | confirmed | Probe 15 returns 401. Probe 06 lists PATCH, and spec_stats shows 0 PATCH operations. | |
| A1 Route existence visible before auth (ambiguous) | confirmed | Unknown routes get 410 (probe 03); known routes get 401 (probes 11–13, 20). I found no rule about matching order. | |
| A2 `/v1/me/tracks/contains` live but not in the contract (ambiguous) | confirmed | Probe 20 returns 401, unlike the 410 for unknown routes. The path is absent from the spec's paths list. | Ambiguous is reasonable: the report says what would settle it (checking the Business reference). |
| Scorecard: Contract and docs (gap, medium) | confirmed | As F9. | Misses the undocumented 404/400 responses (FN1). The row result is unchanged. |
| Scorecard: Versioning and naming (gap, low) | confirmed | As F12. | |
| Scorecard: Data types (gap, medium) | confirmed | As F10. `added_at` is ISO 8601 according to the docs. | |
| Scorecard: Errors (gap, medium) | confirmed | As F5 and F11. Probe 04 shows QUERY got 401, so the 405 check was correctly marked not checked. | |
| Scorecard: Lists (gap, medium) | confirmed | 15 `limit` parameters, all with a default and a maximum (my count from the spec). | |
| Scorecard: Caching and concurrency (gap, medium) | confirmed | As F3 and F4. | |
| Scorecard: Retries and idempotency (gap, medium) | confirmed | As F7. | |
| Scorecard: Limits (gap, medium) | partly right | `RateLimit-*` is missing, as stated. | The report says "Body caps not checked (writes not allowed)". The documentation half of the rule could be checked from the spec, and it fails (FN3). |
| Scorecard: Auth (gap, medium) | confirmed | Probe 01 has `error="missing_token"` and probe 02 has `error="invalid_token"`, both in RFC 6750 form. Spec_stats shows `operation_level_security: 55`. | |
| Scorecard: Security risks (pass) | confirmed | Probe 01 has HSTS and `nosniff`. Error bodies are generic. Probe 16 redirects to HTTPS. | The CORS problem is scored under Auth, so pass here is consistent. |
| Scorecard: Observability (gap, medium) | confirmed | As F2. | |
| Scorecard: Clients (pass) | confirmed | `gh api repos/spotify/spotify-web-api-ts-sdk` returns `archived:false` and `pushed_at 2025-10-15`. | |
| Scorecard: Agent readiness (gap, medium) | confirmed | The yes items are 1, 7 and 12, so 3 yes and 11 no. 0 of 7 bodies are strict, `additionalProperties: true` appears at lines 786 and others, `fields` appears only at lines 736 and 835, search `type` is an enum, `include_groups` is a free string, and 16 fields are `deprecated: true`. | Item 7 is scored from the docs, which the skill allows. |
| Scorecard: QUERY fit (pass) | partly right | Search `q` has `maxLength: 250`. There are no `deepObject` parameters and no reads with a body. | Says id lists are "capped at 20–50". `GET /tracks` allows 100 IDs (line 541), and the playlist-items routes allow 100 URIs. The verdict (keep GET) still holds. |

## False negatives

1. **The contract leaves out most error responses** (Contract and docs, medium).
   - 404 is documented on only 2 of 55 operations (`/audiobooks/{id}` and `GET /playlists/{playlist_id}/items`). 18 of the 20 operations with a path id have none, for example `GET /albums/{id}`, which documents only `['200','401','403','429']`.
   - 400 is documented on only 12 of 55 operations, although lookups such as `/search` take validated input.
   - The one documented 404 on `GET /playlists/{playlist_id}/items` has no `content`: spec_stats counts 179 error responses but only 178 with a media type.
   - Rules: api-audit §2 ("Undocumented responses are findings") and conventions.md:104 ("Error paths per route: 400, … 404 …, wherever they apply").
2. **No `Access-Control-Expose-Headers` on any response** (Auth/CORS, medium).
   - None of the 20 probes has it.
   - The docs tell clients to read `Retry-After` and `ETag`, and neither is a CORS-safelisted response header, so browser JS can't read them.
   - `Retry-After` appears in `access-control-allow-headers` (probe 01), which is a request-header list, instead of in an expose list.
   - Rule: production.md:9, "Expose custom headers to browsers explicitly."
   - Caveat: only non-2xx responses were observable without a token.
3. **No documented default body cap** (Limits, medium).
   - The only size limit in the spec is "maximum payload size is 256 KB" on the playlist cover upload (line 1478).
   - The JSON bodies on the other 6 write operations declare only item counts (for example "maximum of 100 items", lines 894, 907, 951 and 1020), not a byte cap.
   - Rule: conventions.md:77, "Set a default body cap and document it."

Not counted, because I found no written rule for it: `DELETE /playlists/{playlist_id}/items` takes a request body (spec_stats `request_bodies_on_get_head_delete: 1`).

Totals: confirmed 28, partly right 3, false positive 0, unsupported 0, misgraded 0, false negatives 3.
