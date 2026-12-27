# Verification of `meetgor.md`

Judged against the installed skill at `~/.claude/skills/api-audit` and the api-design, openapi-docs and agent-api references it cites. Evidence: the auditor's probes in `scratch/probes/`, a fresh copy of the spec (byte-identical to the auditor's, 209,947 bytes), `spec_stats.py`, ad-hoc spec scripts, and 1 live GET of my own (`/v1/doclet/capabilities`). Scratch: `scratch/verify/`. A verification file from an earlier run of this audit was already at this path. It is backed up at `verify/previous-meetgor.verify.md.bak`.

All spec_stats numbers the report cites match a re-run: 81 ops, 67 paths, 60/13/7/1, missing_description 58, request_bodies_strict 10/19, tags_without_description 12, schema_keywords_set_to_null 2, date_named_fields_without_format 3, money_like 5, ETag documented on 11 responses, 0 broken refs, 0 duplicate ids. The method tally (36 GET, 1 HEAD, 1 OPTIONS, 11 QUERY = 49) matches the probe files.

| Item | Verdict | Evidence | Note |
|---|---|---|---|
| F1 Rate-limit counters per instance (medium) | confirmed | #13 115/reset 25 at 10:27:05, #14 118/reset 11 at :06, #15 114/22, #16 116/7, #17 117/2. Lowest seen is 113 (#23). Rule is in production.md:17 | The windows end at different times (:30 vs :17), so these are separate counters. One small slip: #16 and #17 are 6 s apart, not 1 s. Medium with a stated condition follows the skill. |
| F2 58/81 without description; 11/13 QUERY ops undocumented (medium) | partly right | spec_stats 58; only `queryLinks` and `queryBlogs` have descriptions | Counts are right. Wrong: "Only `queryBlogs` documents the full QUERY contract". Its description names the GET twin and says unknown members get 422, but it doesn't name the 400/415 split or the accepted media types. |
| F3 `/v1/my/blogs` live but missing from spec and index (medium) | confirmed | #35 200 with `accept-query`; no spec path contains `/v1/my/blogs`; #43 resources list has no blogs; #32 detail says "Use /v1/my/blogs" | Both rules exist as quoted. The legacy index (#03) also lists `/my/blogs`. |
| F4 Contract leaves out headers and status codes (medium) | confirmed | `MethodNotAllowed`, `RateLimited` and `CacheControl` are defined but never referenced; no op documents 304, 405 or 429; `If-None-Match` appears only in prose; `RateLimit`, `X-Request-Id` and `content-trust` aren't declared as headers anywhere | The rules are in openapi-docs §Headers and the checklist. |
| F5 Spec under-declares strictness (medium) | confirmed | estimate/compare/cheapest QUERY bodies, `createSession` and `makeMove` have no `additionalProperties`; `TokenomicsModelQuery.sort` and `FlightsPositionQuery.sort` are plain strings; #27 and #13 show the server enforcing both | `inspectDocument` (JSON) and `applyJsonPatch` bodies aren't strict either. The report didn't list them, but that doesn't make it wrong. |
| F6 `listThoughts` deprecated in spec, no header, no replacement named (medium) | confirmed | spec has `deprecated: true` and the description "The blog publishes no thoughts feed. Always 503."; #32 has no `Deprecation` or `Link`; #03 and #34 have both | |
| F7 Money as binary floats (medium) | confirmed | #24 `total_cost: 26.66665`; #40 `input_per_1m: 0.1`; rule in conventions.md:31 and api-design SKILL.md:78 | These are reference figures, so there's no money impact and medium is correct. |
| F8 No `Idempotency-Key` on `createSession` (medium, inferred) | confirmed | Spec: the op has no parameters (only the path-level `game`); "Idempotency" occurs 0 times | Contract-only evidence and marked inferred, as rules.md allows. No data or money impact, so medium. |
| F9 No request-body cap documented (medium) | partly right | `GET /v1/doclet/capabilities` (my probe, `verify/live/v1.body`) returns `"max_upload_bytes":20971520`, and the spec declares that field | The Doclet upload cap is published in machine-readable form (20 MiB), so "413 on Doclet documented without a limit" and "no byte values" are wrong. No cap is documented for JSON or QUERY bodies, so that part stands. |
| F10 `Cache-Control` missing on legacy aliases and preflight (medium) | confirmed | #03, #34 and #04 have none; the other 46 of 49 do (grep) | |
| F11 Docs disagree on limit and offset, and `from` format (low) | misgraded | `info.description` says "up to 100" while `listPositions` max is 500 (#29); llms.txt says "limit and offset (or a cursor)" while #36 rejects offset; `from` is `format: date` but its description says "or a full date-time" (#46) | The facts are right. The quoted rule says the description and schema "must agree", a flat rule with no impact. That makes it medium, not low. Low covers naming, style, identifier format and status-code choice. |
| F12 Broken schema keywords (low) | partly right | `GamesSessionOptions.opponent` has `"chess": null`; `FlightsPositionQuery.near.oneOf[0]` has `"lon": null` | The facts are right. The quoted rule ("Describe every parameter") covers parameters, and both of these are schema properties. |
| F13 Date fields without `format: date` (low) | confirmed | `TokenomicsPricing.effective_on`, `TokenomicsModel.released_on` and `.deprecated_on` have no format; `LlamalineModel.released_on` has `format: date` | Borderline on severity: it's a flat rule, but low is defensible as schema-format style. |
| F14 GET ops document 400/415, `listTimeline` documents 404 (low) | misgraded | `scoreQuiz`, `estimateCost` and `compareCosts` declare 400/404/415/422 and `cheapestModels` declares 400/415/422; `listTimeline` declares 404 | The facts are right. The quoted rule is "Nothing in the document describes behaviour the server doesn't have", a flat rule about contract accuracy, not a status-code choice. That makes it medium. |
| F15 Comma-separated params as plain strings (low) | misgraded | All the params named in the report are `type: string` with no style or explode | The quoted rule says "must agree … set `style: form` and `explode: false`", which is medium under the severity rules. The report also undercounts: `scoreQuiz.answers`, `listBlogs.in/tag/fields`, `listLlamalineModels.provider/type/tag`, `compareCosts.models`, `cheapestModels.provider`, `listBooks.shelf` and the timeline `type` params have the same problem. |
| F16 Item addressed by `?path=` (low) | confirmed | `getEssay` is `/v1/myths-blog/essay` with a query param `path`; the collection is `/v1/myths-blog/essays` | Naming, so low. |
| O1 11/13 QUERY routes flat (low) | confirmed | The body schemas are flat; #07 `content-location` is a short URL | |
| O2 Cursor is an encoded offset, reusable across filters (medium) | confirmed | `bzoy` decodes to `o:2`, `bzoyMA` to `o:20`, `bzotNQ` to `o:-5` (#17 rejected); #40 uses the same cursor on another filter and gets 200 | |
| O3 Permanent absence answered 503 (low) | confirmed | #32 has `retryable: false`; spec says "Always 503" | |
| O4 `Accept: application/xml` ignored (low) | confirmed | #37 returns 200 JSON | |
| O5 502 `retryable: true` for a not-yet-imported source (low) | confirmed | #44 has `retryable: true` and no `Retry-After` | |
| O6 Trailing slash served as duplicate (low) | confirmed | #39 returns 200 with `Link </v1/tokenomics/models/?cursor=bzoyMA>` | |
| A1 Field-error member names (`name`/`reason` vs `field`/`message`) | confirmed | conventions.md:47 has the example only; `FieldError` requires `name` and `reason`; #11 and #26 | The standard really is silent on this. |
| A2 `public` cache on QUERY responses | confirmed | #07 `cache-control: public, max-age=3600`; query-method.md:44 | |
| AR1 Stable op names: yes | confirmed | 0 missing, 0 duplicate operationIds | |
| AR2 Descriptions: no | confirmed | 58/81 | |
| AR3 Strict inputs: yes | confirmed | #11, #18, #27, #36, #14, #41 | rules.md "Live versus spec" is applied correctly. |
| AR4 Small responses / field selection: no | confirmed | `fields` exists only on `listLinks`, `listPositions` and `listBlogs`; #39 body is 15,303 bytes | |
| AR5 Cursor next step: yes | confirmed | #05, #28, #30 | |
| AR6 Documented order for every list: no | partly right | The script found 11 of 22 paged GETs without a `sort` param | The verdict "no" stands, but `listProjects` ("Ordered as registered.") and `listEssays` ("Newest first") do document their order, so it's 9 lists, not 11. `listPositions` has a `sort` param with no default and no stated order, and the report didn't count it. |
| AR7 Conditional reads: yes | confirmed | #06 and #12 return 304 | |
| AR8 Error codes and retry advice: yes | confirmed | Every problem body has `code`, `retryable` and `next_step` | |
| AR9 Idempotency keys: no | confirmed | `createSession` | |
| AR10 Risky writes: n/a | confirmed | Sessions expire (#31); transforms store nothing | |
| AR11 Machine-readable limits: no | confirmed | Live counters contradict "how many you have left" (#13–#17) | Follows "live behaviour beats docs". |
| AR12 Deprecations: no | confirmed | #32 vs #03 and #34 | |
| AR13 Correlation id: yes | confirmed | #01 echoes `audit-trace-0001`; #47 replaces the malformed id | Logging can't be seen from outside, and the report says so. |
| AR14 Content marked as data: yes | confirmed | `content-trust: untrusted` on #05, #28, #30, #35, #39, #40 | |
| Agent readiness count 7/6/1/0 | confirmed | Recounted | Still a gap after the AR6 correction. |
| S1 Errors built for recovery | confirmed | #18, #36, #19 | |
| S2 Complete QUERY implementation | confirmed | #04, #08–#12, #20; `cmp` shows #05.body and #07.body identical with the same ETag; #28 flattens `near.radius_km` | |
| S3 One shared layer; expose-headers "lists every header a client must read" | partly right | #04 (OPTIONS) has no `Cache-Control`; the `Access-Control-Expose-Headers` value is the same on all 49 responses and leaves out `Content-Trust` | It contradicts F10, and the expose list misses the trust header that llms.txt tells agents to read. |
| S4 llms.txt honest about gaps | confirmed | #33 line 42 says "/v1/my/thoughts answers 503" | |
| S5 Clean migration path | confirmed | #03 and #34 have `deprecation` and `link rel="successor-version"` | |
| P1 Server ahead of its contract | confirmed | F4, F5 | The stated cause ("built by hand, spec wasn't regenerated") is a guess and isn't marked inferred. |
| P2 Docs drift from combined spec | confirmed | F11, F3 | |
| SU1 `RateLimit-Remaining` rises | confirmed | #15 114, #16 116, #17 117 | |
| SU2 Flights snapshot 5 h old with `max-age=60` | confirmed | #28 `generated_at 05:15:28Z`, `date 10:28:02 GMT` | |
| SU3 Llamaline newest event 2025-06-01 | confirmed | #49 (default sort `-occurred_on`); #46 and #48 return empty | |
| SU4 Legacy aliases use camelCase and `items` | confirmed | #34 vs #05 | |
| Scorecard: Contract and docs gap medium | confirmed | F2–F5 | |
| Scorecard: Versioning and naming gap medium | confirmed | F6 | |
| Scorecard: Data types gap medium | confirmed | F7 | |
| Scorecard: Errors pass | partly right | #44 | The facts listed are right, but an upstream outage returns 502 where conventions.md:25 says 503 (see false negative 3). That makes the row a low gap, not a pass. |
| Scorecard: Lists pass | confirmed | #05, #15, #16, #14, #17, #39 (default 20, `o:20`) | |
| Scorecard: Caching and concurrency gap medium | confirmed | F10 | |
| Scorecard: Retries and idempotency gap medium | confirmed | F8 | |
| Scorecard: Limits gap medium | partly right | `/v1/doclet/capabilities` | "No documented request-body cap for any JSON or upload body" and "413 on Doclet documented without a limit" are wrong: the upload cap is 20 MiB. The row stays a gap for JSON and QUERY bodies. |
| Scorecard: Production behaviour gap medium | confirmed | F1 | |
| Scorecard: Observability pass | confirmed | 49/49 have `x-request-id`; #01, #47 | |
| Scorecard: Agent readiness gap medium | confirmed | | |
| Scorecard: QUERY fit pass | confirmed | | |
| Operations: "Counts by group" | partly right | Spec tags give Quiz 5, Llamaline 13, Tokenomics 13 | The report says 6, 14 and 15, and its group counts add up to 85, not 81. The other groups are right. |

Not counted, because the row is "not checked": Auth. rules.md says "Public by design: … score Auth `pass` or `ambiguous`". The spec says "No sign-up and no API keys", so `not checked` breaks that rule.

## False negatives

1. **`Content-Trust` isn't in `Access-Control-Expose-Headers`.** Rule, production.md: "Expose custom headers to browsers explicitly." Evidence: all 49 probes carry the same expose list (`ETag, Link, Location, Content-Location, Accept-Query, Allow, Retry-After, RateLimit-*, X-Request-Id, Deprecation`). Responses that carry `content-trust: untrusted` (#05, #28, #30, #35) don't expose it, so browser clients can't read the header llms.txt (#33) tells agents to honour. The report instead praised the list as complete (S3). Production behaviour, medium.
2. **No success response has an example.** Rule, openapi-docs §Examples: "One realistic example for each request body and success response." Checklist: "Each operation has a request and success example." Evidence: spec_stats `success_responses_with_example: 0` of 80, and `request_bodies_with_example: 15` of 19. The skill says every non-zero problem count must become a finding, an opinion or a stated reason, and the report never mentions this one. Contract and docs, medium.
3. **An upstream outage returns 502, not 503.** Rule, conventions.md: "A dependency that is down returns a clear 503 problem." Evidence: #44 `GET /v1/my/books` returns 502 `upstream-unavailable` because Goodreads can't be read. The spec's `UpstreamUnavailable` response is used for this case on the upstream-backed reads. Errors, low (rules.md: when the standard names one code, the other is low). The Errors row should be a gap, not a pass.

Totals: confirmed 50, partly right 8, false positive 0, unsupported 0, misgraded 3, false negatives 3
