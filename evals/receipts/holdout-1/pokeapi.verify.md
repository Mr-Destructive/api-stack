# Verification of `pokeapi.md`

Checked against the installed `api-audit` skill (`~/.claude/skills/api-audit`) and the `api-design`, `openapi-docs` and `agent-api` references it cites. Spec re-downloaded and re-run through `scripts/spec_stats.py`. Deploy sources read from `PokeAPI/deploy` and the guide from `PokeAPI/pokeapi.co` (`src/content/docs/v2/index.mdx`). Live re-checks: 5 requests (1 GET to the spec's `externalDocs` URL `https://pokeapi.co/v2/`, then `GET /api/v2/pokemon/?limit=-1`, `GET /api/v2/pokemon/1/`, `GET /api/v2/pokemon/?limit=100000`, `GET /api/v2/meta/` with a client `X-Request-Id` and `traceparent`), sent one at a time and at least 1 s apart. Scratch files: `scratch/`.

One correction affects several items. The report cites `functions_v2/src/index.js` as the code that serves production. `firebase.json` in `PokeAPI/deploy` sets `"functions": {"source": "functions_v1"}` and rewrites `/api/**` to `api_v1functions`. The live behaviour matches v1, not v2. Only v1 has the JSON error handler `{"status","message"}` with "Invalid endpoint", `failTtl = 432000` (the 5-day 404 TTL), the `X-PokeAPI-*` headers, CORS `exposedHeaders`, and `path.toLowerCase()`. The paging logic is identical in both files (v1 lines 23–28 and 105), so the behaviour claims still hold, but the cited file and line numbers are wrong.

| Item | Verdict | Evidence | Note |
|---|---|---|---|
| **Scorecard: Contract and docs** (gap, medium) | confirmed | spec_stats: `error_responses: 0`, `success_responses_with_example: 0`, `all_headers_documented: {}`, `tags_used_but_not_defined: 1`, `tags_without_description: 2`, `unresolved_refs: 0`, no duplicate operationIds. Probes 16, 17, 27; no `/api/v2/` path in the spec | Misses one more contract defect (see false negative 1) |
| **Scorecard: Versioning, naming and methods** (gap, low) | confirmed | All 50 paginated list paths are singular. `block-non-GET.txt` lists POST, PURGE, PUT, DELETE, PATCH, QUERY, TRACK and TRACE | |
| **Scorecard: Data types** (gap, low) | confirmed | Probe 21 `"deploy_date":"1797135913"`; spec_stats `date_named_fields_without_format: 1` (`deploy_date`); `money_like_number_fields: 0` | See the deploy-timestamp finding for the severity |
| **Scorecard: Errors** (gap, medium) | confirmed | 11, 12, 13 and 29 are 200; 08 and 24 are 400 `Invalid endpoint`; 09 is a 403 HTML page | |
| **Scorecard: Lists** (gap, medium) | confirmed | Re-fetch of `limit=100000`: `count` 1351, 1351 results, ids ascending and unique. Probe 02 `next` is absolute | |
| **Scorecard: Caching and concurrency** (gap, medium) | confirmed | 08 and 24 have no `Cache-Control`. Every other probe on the API host has one (script over 01–29) | |
| **Scorecard: Retries and idempotency** (pass) | confirmed | Spec is GET only (`operations_by_method: {'get': 102}`); edge rule blocks the rest | |
| **Scorecard: Limits** (pass) | confirmed | No request bodies (`request_bodies: 0`). The guide says "rate limiting has been removed entirely", with a reason | Defensible under `rules.md` › Deliberate deviation. The uncapped rows are filed under Lists. The deployed function sets timeouts (`timeoutSeconds: 30`, got `timeout: 8000`), so the unseen-timeouts gap is covered by public source |
| **Scorecard: Auth** (pass) | confirmed | Guide: "No authentication is required to access this API". Spec has top-level `security: []` and no security schemes | |
| **Scorecard: Security risks** (pass) | partly right | 23 gives 404, but 24 (`/api/v2/constructor/`) gives **400**, not 404 | The row says "The `constructor` key gives 404 (23, 24)". That holds only for 23. The pass itself stands, since the 400 comes from the endpoint allowlist, not a prototype lookup |
| **Scorecard: Production behaviour** (gap, medium) | partly right | 09 and 16 are Cloudflare HTML pages. 26 carries `x-powered-by: Express`, a `function-execution-id`, and the body `Cannot GET /api/v1/` | 26 isn't a "Firebase 404 page". It is the origin function's own Express default 404, because v1 `index.js` has no catch-all route. That makes it a second error shape from the API itself (Errors: "one machine-readable error shape for every error"), not only a platform page |
| **Scorecard: Observability** (gap, low) | misgraded | No `X-Request-Id` in the 30 probes or in my re-checks | "`X-Request-Id` on every response" is a flat rule with no impact, so the skill makes it medium. `cf-ray` is undocumented, so the documented-alternative exception doesn't apply. Also, `x-cloud-trace-context` is replayed from cache: `595dabf7…` appears both in probe 21 and in my later `/meta/` request, and 04 and 05 share `e92abaad…`. It is not a per-request id. Should be gap, medium |
| **Scorecard: Testing** (gap, medium) | confirmed | `.circleci/config.yml`: build runs `scripts/test.sh` (emulator, `curl -f` on `/api/v2/` and `/`), then deploy, then a Cloudflare cache purge. No post-deploy check | Inferred, as the report says |
| **Scorecard: Agent readiness** (gap, medium) | confirmed | 4 yes, 6 no, 4 n/a | |
| **Scorecard: QUERY fit** (pass) | confirmed | `request_bodies: 0`, `get_ops_with_nested_query_params: 0`. `block-non-GET.txt` contains `"QUERY"` | |
| **F1** [medium] Invalid `limit` and `offset` accepted; `limit=-1` drops a record; `offset=-1` gives an empty page | partly right | Re-fetch: `limit=-1` gives `count` 1351 with 1350 results, missing `meowstic-female-mega` (`/pokemon/10326/`), which `limit=100000` includes. 11 and 13 give the default 20. 29 gives `results: []` | The behaviour and the severity are right. The root-cause citation is wrong: production runs `functions_v1/src/index.js` (`paramsOrDefault` at lines 23–28, `slice` at line 105), not `functions_v2` lines 19–24 and 138 |
| **F2** [medium] `limit` has no maximum | confirmed | Re-fetch returns 1351 of 1351. Probe 14: `content-length: 11553`, 93,324 bytes uncompressed. Spec `limit` schema is `{"type": "integer"}` on all 50 | Moving high down one level is allowed by the impact rule, and the report gives its reason |
| **F3** [medium] No error responses in the contract | confirmed | `error_responses: 0`; none of the 284 component schemas is an error schema; live 404 and 400 JSON (06, 08) | |
| **F4** [medium] `q` documented on 44 operations but not served | confirmed | Script: 44 operations declare `q`, described as "Only available locally and not at pokeapi.co". `servers` is `https://pokeapi.co` only. 16 gives 403 HTML; 17 gives 200 with `q` ignored | `rules.md`: "A documented parameter the server ignores … is a Contract and docs finding" |
| **F5** [medium] `limit` and `offset` defaults only in prose | confirmed | All 50 `limit` and 50 `offset` schemas are a bare `type: integer` with no `default` or `minimum`. The guide says "up to 20 resources" | |
| **F6** [medium] No response headers documented | confirmed | `all_headers_documented: {}`. `X-PokeAPI-Hash` is on all 20 of the 200 and 304 responses (script) | |
| **F7** [medium] Guide's edge-policy claims don't match the rules or the live edge | confirmed | `block-symbols.txt` checks only `http.request.uri.path`. `block-malformed-querystring.txt` uses `wildcard "offset=*"` / `"limit=*"`, which is a prefix match. Probes 27 and 17 are 200; 16 is 403 | |
| **F8** [medium] Platform error pages instead of the API error shape | partly right | 09 and 16 are confirmed Cloudflare pages (4545 bytes) | 26 comes from the origin's Express app, not Firebase (see the Production row) |
| **F9** [medium] `Cache-Control` missing on 400s | confirmed | 08 and 24 have no `Cache-Control` but do have an `ETag` | In v1 code, `createError(400)` paths never set `Cache-Control` |
| **F10** [medium] No contract suite against the deployed service | confirmed | `scripts/test.sh` and the CircleCI config, as above | Inferred |
| **F11** [low] Unknown route gives 400, not 404 | confirmed | 08, 24 | |
| **F12** [low] Unsupported method gets 403, not 405 with `Allow` | confirmed | 09; `rules.md` › Edge blocks makes this an Errors finding at low | |
| **F13** [low] Root index not in the contract | misgraded | `/api/v2/` is absent from the spec (script); 01 is live | The fact is right. The quoted `conventions.md` rule ("Every group of routes has a root that lists its routes") is met, not broken, and `api-audit` §1 is the audit procedure, not a standard rule. Under `openapi-docs` (an undocumented live response), a flat rule with no impact is medium, not low. Low is reserved for naming, style, identifier format and status codes |
| **F14** [low] Spec metadata defects | confirmed | Tag `contests` used 6 times but `contest` is defined; `encounters` and `utility` tags have no description; `/tags/7/externalDocs/url` is `…/List_of_locations_by_name` on the `moves` tag; operationIds are snake_case; `PaginatedAbilitySummaryList.next` has a property-level `example` | |
| **F15** [low] Collection names singular | confirmed | Spec path list | |
| **F16** [low] Deploy timestamp is a Unix-seconds string | confirmed | 21; schema `PokeapiMetaResponse.deploy_date` is `["string","null"]`, "Unix timestamp string", with no format | Borderline: a flat rule with no impact is medium by default. The report says why it moved the finding down a level, which the skill allows |
| **F17** [low] No request id header | misgraded | None in 30 probes. My `/meta/` request with `X-Request-Id: verify-test-1` and a `traceparent` got neither echoed back | Should be medium (see the Observability row). The note that `x-cloud-trace-context` is an id "under an undocumented name" is wrong: it is cached with the body |
| **O1** [opinion, medium] 404s cached 5 days | confirmed | 06, 07, 23: `max-age=432000`; 200s have `86400`; v1 `failTtl = 432000` | |
| **O2** [opinion, low] Case-insensitive names, no canonical URL | confirmed | 20 returns `id` 25 `pikachu`; v1 lowercases the path | |
| **O3** [opinion, low] Unsupported `Accept` ignored | confirmed | 25: `Accept: application/xml` gets `application/json` with 200 | |
| **O4** [opinion, low] `ETag` not exposed to CORS | confirmed | `access-control-expose-headers: X-PokeAPI-Hash,X-PokeAPI-Deploy-Date`. `ETag` isn't a CORS-safelisted response header | |
| **O5** [opinion, low] Legacy `/api/v1/` gives an HTML 404 with no pointer | confirmed | 26 | See false negative 3: the deploy config declares a redirect that doesn't happen |
| **O6** [opinion, low] Stack-disclosure headers | confirmed | 01 and 03: `x-powered-by: Express`, `x-country-code`; 03 has `x-orig-accept-language` | |
| **O7** [opinion, low] Encounters path has no trailing slash | confirmed | Only `/api/v2/pokemon/{pokemon_id}/encounters` lacks the slash (script) | |
| **A1** [ambiguous] No rate limiting, yet permanent IP bans | confirmed | Guide text quoted correctly; no `RateLimit-*` or `Retry-After` in 30 probes or my 4 API re-checks | |
| **A2** [ambiguous] Deploy-metadata headers inconsistent | confirmed | Script: 7 distinct `x-pokeapi-hash` values across 20 responses; deploy dates from 2026-07-24 to 2026-12-13; 03 is `89aa167e` and 19 is `8ad64654` with the same ETag | |
| Agent 1 Stable names (yes) | confirmed | Consistent `<resource>_list` and `_retrieve` | |
| Agent 2 Descriptions (no) | confirmed | Script: 50 of 50 list/retrieve pairs share an identical description | The note's last clause is garbled; the verdict is right |
| Agent 3 Strict inputs (no) | confirmed | 11, 13, 17, 29 | |
| Agent 4 Small responses (no) | confirmed | 03: 319,002 bytes; no field selection; 14 | |
| Agent 5 Next step (yes) | confirmed | 02, 18 | |
| Agent 6 Documented order (no) | confirmed | Guide and spec say nothing about order | |
| Agent 7 Conditional reads (yes) | confirmed | 05 is a 304 | |
| Agent 8 Error codes (no) | confirmed | 06 | |
| Agent 9 Idempotency (n/a) | confirmed | GET only | |
| Agent 10 Risky writes (n/a) | confirmed | GET only | |
| Agent 11 Limits (yes, docs only) | confirmed | Guide gives the reason for having no rate limiting | Allowed by §5: "A no counts as yes only when the provider's docs give the reason" |
| Agent 12 Deprecations (n/a) | confirmed | `deprecated: 0` | |
| Agent 13 Correlation id (no) | confirmed | My request: client `X-Request-Id` and `traceparent` not echoed | Now tested, not only inferred |
| Agent 14 Content as data (n/a) | confirmed | Curated data set | |
| Insight: Schema fidelity | partly right | Re-fetched `pokemon/1/` top-level keys equal `PokemonDetail` properties exactly; 25 equals `BerryDetail`; 21 equals `PokeapiMetaResponse` | Top-level only. Inside 22, every `encounter_details` item carries `pokemon_details` (12 times), which `PokemonEncounterDetailResponse` doesn't declare. The Summary's "match the spec's schemas field for field" overstates this. 03 and 22 were truncated at 4 KB in the saved probes, so the claim wasn't fully provable from them |
| Insight: Edge policy published as code | confirmed | Guide links all three rules | |
| Insight: Caching done right | partly right | ETag, 304 and `Vary: Accept-Encoding` confirmed. 03 and 04 have the same `content-length` (7350) and ETag | "HEAD with the same headers": 04 differs from 03 in `x-pokeapi-hash`, `x-pokeapi-deploy-date` and the `Vary` token (`authorization` against `need-authorization`) |
| Insight: Clean CORS everywhere | confirmed | `ACAO: *` on 01, 06, 08, 09, 26; preflight 10 is 204 with `GET,HEAD`, echoes headers, `max-age` 86400 | |
| Insight: Safe key lookup | confirmed | 23 | |
| Insight: Discoverable root | partly right | 01 has 51 keys, set-equal to the spec's 51 first path segments (script) | The standard's root rule says "lists its routes **and doc links**". The root has no doc links (false negative 2) |
| Pattern: Spec describes a different server | confirmed | Inferred, and consistent with the deploy repo | |
| Pattern: One unvalidated helper | partly right | The logic is confirmed | Cites `functions_v2/src/index.js`; production runs `functions_v1/src/index.js` |
| Pattern: Edge rules are prefix and path matches | confirmed | Rule text | |
| Surprise: `limit=-1` off by one | confirmed | Re-fetch: 1350 of 1351 | |
| Surprise: Different deploy hashes per request | confirmed | Script, as A2 | Likely CDN layers caching different deploys, since CI purges only Cloudflare tags (inferred) |
| Surprise: `need-authorization` in `Vary` | confirmed | 02, 03, 22 | |
| Surprise: Parameter order decides blocking | confirmed | 16 against 17; the wildcard rule | |

## False negatives

1. **Undocumented response field in the encounters operation (Contract and docs, medium).** Every `encounter_details[]` item in probe 22 carries `"pokemon_details": null` (12 occurrences). `#/components/schemas/PokemonEncounterDetailResponse` declares only `chance`, `condition_values`, `max_level`, `method` and `min_level`. Rules: `openapi-docs`, "a returned response that isn't documented, is a finding"; `conventions.md` › Testing, "Undocumented fields fail in strict mode". The report instead claims schema fidelity "field for field".
2. **The root index has no doc links (Contract and docs, medium).** `conventions.md` › Contract and docs: "Every group of routes has a root that lists its routes and doc links." Probe 01's full body (2868 bytes, complete in the probe) has 51 keys, all resource-list URLs, with no link to the docs or the OpenAPI document. The report scored the root as good ("so the root itself is good") and listed it as a strength.
3. **The deploy config and live disagree on `/api/v1/`.** `PokeAPI/deploy/firebase.json` declares a redirect `"/api/v1/:splat*"` → `"/api/v2/:splat"` (301). Live, `GET /api/v1/` returns a 404 HTML page from the Express function (26: `Cannot GET /api/v1/`, `x-powered-by: Express`). The report treated v1 only as retired (opinion O5), and never noticed that its own deploy source promises a redirect. Why the redirect doesn't apply is not established. Under the skill ("If sources disagree, the disagreement is the finding") this should have been recorded.

Totals: confirmed 57, partly right 8, false positive 0, unsupported 0, misgraded 3, false negatives 3
