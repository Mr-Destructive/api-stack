# Verification of meetgor.md (apis.meetgor.com audit)

Checked against the installed `api-audit` skill (~/.claude/skills) and the `api-design` and `openapi-docs` references it cites. Spec re-downloaded (209,947 bytes, OpenAPI 3.2.0) and re-run through `spec_stats.py`: 81 operations, 67 paths, 60 GET / 13 QUERY / 7 POST / 1 DELETE, 58 missing descriptions, 0/80 success examples, 10/19 strict bodies, 5 money-like numbers, 12 of 13 tags without description. All match the report. Probe files are under `probes/`. Scratch work is in `verify/`. I sent 2 live GETs: `/v1/doclet/capabilities` and `/problems/invalid-parameters`. I also read the provider's public repo (`Mr-Destructive/apis.meetgor.com`) through the GitHub API, which sends no traffic to the target.

| Item | Verdict | Evidence | Note |
|---|---|---|---|
| F1 [high] Money as binary floats in Tokenomics | confirmed | Spec `TokenomicsPricing.*_per_1m` and `image.*` are `["number","null"]`. `TokenomicsEstimate.total_cost`, `breakdown[].price_per_1m` and `.cost` are `number`. `listPricedModels.max_input_price`/`max_output_price` are `number`. Probe 30 returns `"total_cost":0,"price_per_1m":0,"currency":"USD"`. | Both quotes are verbatim (conventions.md Data, openapi-docs). These are stored prices and client-set caps, which the skill counts as money impact, so high is correct. |
| F2 [medium] `/v1/my/blogs` live but missing from contract and index | confirmed | Probe 08: 200, `accept-query`, paged. Spec has 0 occurrences of `my/blogs`. The `MyPostQuery` schema is never referenced. The My index (10) lists no blogs route. The 07 successor link and the 38 detail both point at `/v1/my/blogs`. | Quotes exist with that meaning. |
| F3 [medium] Most operations lack descriptions | confirmed | spec_stats `missing_description: 58`. Only `queryLinks` and `queryBlogs` among the 13 QUERY operations have a description. `createSession` and `deleteSession` have none. | |
| F4 [medium] Server responses and headers missing from contract | partly right | 0 operations list 405 or 429. `MethodNotAllowed` and `RateLimited` are referenced 0 times. RateLimit-\*, X-Request-Id and Content-Trust never appear as headers. | The ETag figure is wrong. The report says ETag is documented on "8 responses across 60 GETs". The spec documents it on 11 responses, of which 6 are GET 200s (`/v1`, my/links, my/newsletter, the game session, flights/positions and tech-blog/posts), 3 are QUERY and 2 are POST. The conclusion still holds. |
| F5 [medium] 415 and `Content-Location` declared on 4 GETs | confirmed | `scoreQuiz`, `estimateCost`, `compareCosts` and `cheapestModels` (GET) each list 415 and a `Content-Location` header. Probe 34 has no `content-location`. | |
| F6 [medium] Guide, spec and parameter descriptions disagree | partly right | `listPositions` has `maximum: 500` and the live server says "must be <= 500" (46). The `from` parameter says "or a full date-time" but declares `format: date`. 18 comma-separated parameters have no `style`/`explode` (recounted: 18). | `listAirports` is wrong. Its `limit` is `maximum: 100, default: 50`. Only `listPositions` allows 500. |
| F7 [medium] Fixed sets are prose, and the server doesn't enforce them | partly right | `type` lists its values (llm, multimodal) only in prose. `status` and `family` are bare strings with no description. Probe 16: `status=bogus` returns 200 with an empty list. | The cited rules.md line covers a *documented* enum that isn't enforced. `status` is not a documented enum, so a bogus value returning an empty result matches its spec. The valid part is "Fixed sets are enums, not prose" for `type`. The enforcement claim is misapplied. |
| F8 [medium] Request bodies not strict | confirmed | Recomputed. The 9 non-strict bodies are `createSession`, `makeMove`, `inspectDocument` (both media types), `operateDocument`, `mergeDocuments`, `applyJsonPatch`, `estimateCostQuery`, `compareCostsQuery` and `cheapestModelsQuery`. Probe 27 shows the Llamaline QUERY rejecting `bogus_field`. | |
| F9 [medium] No success examples | confirmed | spec_stats `success_responses_with_example: 0` of 80, and `request_bodies_with_example: 15` of 19. | |
| F10 [medium] Deprecated `listThoughts` has no machine-readable deprecation | confirmed | Spec: `deprecated: true` with the description "The blog publishes no thoughts feed. Always 503." Probe 38: 503 with no `deprecation` or `link` header. Legacy probes 03/07/09 send `deprecation: @1797033600`, which is 2026-12-12. | |
| F11 [medium] `Cache-Control` missing on legacy responses and the preflight | confirmed | No `cache-control` on 03, 07, 09 or 22. Every other probe has one. | "every response" is strong wording with no security, data or money impact, so medium is correct. |
| F12 [medium] Creating POST has no `Idempotency-Key` | confirmed | `createSession` returns 201 and declares no key. "idempot" occurs 0 times in the spec. Probe 37 says sessions expire after 24 h. | Medium with a stated impact reason is allowed. |
| F13 [medium] Body caps not documented | partly right | The 413 responses on the Doclet routes give no size. No cap is stated for QUERY bodies or `applyJsonPatch`. | "No body cap documented anywhere" and "a spec search for … bytes finds nothing" are false. The spec defines `max_upload_bytes` on `getDocletCapabilities`, and `GET /v1/doclet/capabilities` returns `"max_upload_bytes":20971520` (20 MiB, re-sent live). The Doclet cap is published, just not next to the 413s. |
| F14 [medium] Rate-limit counters per instance | confirmed | Probe headers: 05 reads 112/6, then 06 reads 119/60. 14 reads 117/31, 15 reads 119/60 and 16 reads 115/30. Remaining never dropped below 112 over about 76 requests in 4 minutes, including the D01–D26 downloads. | Now confirmed from source as well, so it no longer needs to be marked inferred. `src/lib/middleware.ts` in the public repo says: "The counter lives in isolate memory, so it is per edge location … it is not a global quota." The public guide still promises "120 requests a minute", so the finding stands. |
| F15 [medium] No post-deploy contract run | confirmed | `.github/workflows/ci.yml` has lint-specs, typecheck, test and a wrangler dry run. Nothing targets production. `test/api.test.mjs` line 7: "strictly: undocumented properties fail". | |
| F16 [low] Item read by query parameter (`getEssay`) | confirmed | Spec: `GET /v1/myths-blog/essay` takes a `path` query parameter, next to `listEssays`. | Low is correct. |
| O1 QUERY on routes whose input fits a URL | confirmed | 23 vs 29 return the same ETag `W/"6ba571a1…"`. The Content-Location URLs in 30 and 31 are under 100 characters. | One caveat: `queryPositions` accepts nested `near`/`bbox` objects. It is still fine as an opinion because the GET twin takes the same values as strings. |
| O2 Cursors are base64 offsets | confirmed | `bzoy` decodes to `o:2` and `bzoyMA` to `o:20`. | |
| O3 Permanent 503 | confirmed | Probe 38: 503 with `retryable:false` and "nothing to list". | |
| O4 HTML entities inside JSON strings | confirmed | 08: `Mumbai&#39;s`. 07: `&#xA;` and `&#34;`. | |
| O5 Unsupported `Accept` gets 200 | confirmed | Probe 42: `Accept: application/xml` returns 200 JSON. | |
| O6 Parser artefact in an error | confirmed | Probe 35: "entry garbage:undefined is not question-id:option-index". | |
| O7 Scoring reveals the whole answer key | confirmed | Probe 34 returns `correct_answer` for all 10 questions, including the 8 with `given:null`. | |
| O8 Document `Content-Trust` | confirmed | The header is on 07/08/31/45. "content-trust" occurs 0 times in the spec. | This overlaps with F4. |
| A1 Flights `page.total` vs `snapshot.total_flights` | confirmed | Probe 45: `total:500`, `total_flights:6124`, and `on_ground:true` at `altitude_m:20421.6`, `velocity_ms:243.72`. | |
| A2 Calculator routes named as words | confirmed | Spec has GET `estimate`, `compare` and `cheapest`. | Correctly filed as ambiguous. |
| A3 Auth on the one secured operation | confirmed | `refreshNewsletter` has `security: Mybearer` and responses 200/401/403/502. It is a POST, so it was not probed. | |
| Insight: strength, error model agents can act on | confirmed | 05/06: `code` equals the last segment of `type`, and `type` resolves. 32 reports two errors in one 422. 15/47/48 name the allowed values. | `/problems/invalid-parameters` also resolves (re-sent live). |
| Insight: strength, QUERY done by the book | confirmed | 22–29: 400 (24), 415 (25), 400 (26), 422 (27), 304 (28), 204 preflight with QUERY allowed, and Content-Location twin with the same ETag. | |
| Insight: strength, migration hygiene and discovery | confirmed | 03/07/09 headers. D01–D26 all return 200. 50 is llms.txt. | |
| Insight: strength, request id validation and Content-Trust | confirmed | 40 echoes the client id and 43 replaces an invalid one. The source regex is `^[A-Za-z0-9._:-]{1,128}$`. | |
| Insight: pattern, runtime ahead of spec | confirmed | Same evidence as F4: unused `MethodNotAllowed`/`RateLimited` components. | |
| Insight: pattern, GET/QUERY template copying | confirmed | Same evidence as F3 and F5. | |
| Insight: pattern, drift after a route move | confirmed | Same evidence as F2. | |
| Insight: surprise, rate-limit jumps | confirmed | Same evidence as F14. | |
| Insight: surprise, flights total and on-ground aircraft | confirmed | Probe 45. | |
| Insight: surprise, quiz answer key | confirmed | Probe 34. | |
| Insight: surprise, HTML-escaped summaries | confirmed | Probe 08. | |
| Scorecard: Contract and docs (gap, medium) | confirmed | Every count in the row recomputes: 58/81, 18, 9 of 19, 0 of 80, 0 broken refs, 0 duplicate operationIds. | The `listAirports` and ETag errors are in F4 and F6, not in this row. |
| Scorecard: Versioning and naming (gap, medium) | confirmed | 03/07/09 send the headers and 38 doesn't. Spec shows `getEssay`. | |
| Scorecard: Data types (gap, high) | confirmed | See F1. Dates in 08/45 are ISO 8601 UTC. | |
| Scorecard: Errors (pass) | confirmed | Every 4xx/5xx probe is `application/problem+json` with `request_id`. Field errors use `{name, reason}`, matching the spec's `FieldError`. 20/21 carry `Allow`. | |
| Scorecard: Lists (pass) | confirmed | 11–18 and 46–47. | |
| Scorecard: Caching and concurrency (gap, medium) | confirmed | 19, 28 and F11. | |
| Scorecard: Retries and idempotency (gap, medium) | confirmed | See F12. | |
| Scorecard: Limits (gap, medium) | partly right | 13/46 show the list caps enforced. | Same error as F13: the Doclet upload cap (20 MiB) is published through `/v1/doclet/capabilities`. |
| Scorecard: Production behaviour (gap, medium) | confirmed | See F14. Source confirms the counter is per isolate. | |
| Scorecard: Observability (pass) | confirmed | `x-request-id` is on all 50 probes. The generated id is the `cf-ray` value. | |
| Scorecard: Testing (gap, medium) | confirmed | Public CI and test files, checked through the GitHub API. | |
| Scorecard: Clients (pass) | confirmed | `cli/client/` contains `client.go`, `client_test.go` and `resources.go`. | |
| Scorecard: Agent readiness (gap, medium) | confirmed | The tallies of 7 yes, 6 no and 1 n/a recompute from the table. | Item 6's count is off. 11 of the 22 cursor lists have no `sort` parameter, and 2 of those (`listProjects`, `listEssays`) state an order, so 9 have neither, not 10. The "no" still stands. |
| Scorecard: QUERY fit (pass) | confirmed | 22–31, and every QUERY verdict follows the skill's rules. | |

## False negatives

1. **`Content-Trust` is not exposed to browsers.** Every response's `access-control-expose-headers` lists `ETag, Link, Location, Content-Location, Accept-Query, Allow, Retry-After, RateLimit-*, X-Request-Id, Deprecation` but not `Content-Trust` (probes 07, 08, 31, 45, and `src/lib/middleware.ts` line 11). The guide says "You can call the API from any website in the browser", yet a browser agent can't read the one header that marks content as untrusted. production.md: "Expose custom headers to browsers explicitly." The audit marked CORS "checked and safe" and missed this. Severity: medium.
2. **Corrupted schema text in the spec.** Two descriptions were split by an unquoted comma when the spec was generated:
   - `#/components/schemas/GamesSessionOptions/properties/opponent` has `"description": "tic-tac-toe", "chess": null`.
   - `#/components/schemas/FlightsPositionQuery/properties/near/oneOf/0` has `"description": "Airport code or lat", "lon": null`.

   Each has a stray keyword set to null, and the description is truncated. The flights one tells clients the string form is "Airport code or lat" when it really takes "lat, lon". This breaks openapi-docs "Describe every parameter … The description and the schema must agree". The structural check didn't catch it. Severity: low.
3. **Calendar dates without `format: date`.** `TokenomicsPricing.effective_on`, `TokenomicsModel.released_on` and `TokenomicsModel.deprecated_on` are `["string","null"]` with no format. openapi-docs: "Calendar dates use `format: date`. Name them `*_at` and `*_on`." The audit's Data types row says dates are fine, based on 08 and 45 only. Severity: low to medium.

Checked and found no further misses: the error format (consistent, matches the `Problem`/`FieldError` schemas), auth (public, with the one bearer route unprobeable), caching headers (only the reported gaps), rate-limit headers (present everywhere and exposed), CORS preflight (204, QUERY allowed, `*` with no credentials), request ids (present on all 50 probes, validated, and the fallback is cf-ray), and the spec counts (all match spec_stats).

Totals: confirmed 47, partly right 5, false positive 0, unsupported 0, misgraded 0, false negatives 3
