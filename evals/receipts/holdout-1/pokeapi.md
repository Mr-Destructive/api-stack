# API audit report

## Summary

- **API:** PokéAPI v2. Base URL `https://pokeapi.co/api/v2`. Contract: `https://raw.githubusercontent.com/PokeAPI/pokeapi/master/openapi.yml` (OpenAPI 3.1.0, `info.version` 2.10.0). Human guide: `pokeapi.co/docs/v2`, read from its source `PokeAPI/pokeapi.co/src/content/docs/v2/index.mdx`. Edge rules: `PokeAPI/deploy/cloudflare/rules/*.txt`. Paging function: `PokeAPI/deploy/functions_v2/src/index.js`. All of these were read from GitHub, not from the API host.
- **Scope:** spec stats count 102 operations, all `GET`: 50 list, 50 retrieve, `meta`, and `pokemon/{pokemon_id}/encounters`. Every operation follows one of four shapes, and live, every list route runs through the same Firebase function. So I sampled by behaviour, not by group. In 30 requests (the brief's budget) I covered: the root index; the `pokemon` list in depth (default, `limit` and `offset` edges, the undocumented `q`, unknown parameters, a symbol in the query string); `pokemon/{id}` (by id, by upper-case name, without the trailing slash, HEAD, a conditional GET, a missing id, the `constructor` key); `pokemon/{id}/encounters`; `berry/{id}` with `Accept: application/xml`; the unnamed `characteristic` list; `pokemon-species` with a negative offset; `meta`; an unknown route; the legacy `/api/v1/`; the spec's `externalDocs` URL; one CORS preflight; one QUERY. Depth areas: (1) paging and `limit` and `offset` handling, (2) the edge policy against the docs, (3) contract against live (schemas, errors, headers), (4) caching and deploy metadata headers.
- **Graded against:** the `api-design` standard (plus `openapi-docs` for the contract row), not PokéAPI's own guidelines. Several rules in the standard (request ids, contract suites, error codes) are written for bigger systems that take writes. I applied them as written, and the severities reflect that this API is static and read-only.
- **Overall:** For a free, read-only, CDN-cached dataset, PokéAPI is solid. Live bodies match the spec's schemas field for field in the 4 bodies compared (probes 03, 21, 22, 25). ETag and 304 work. HEAD matches GET. CORS is clean, error responses included. List pages carry ready-made `next` and `previous` links. The weak spots are the paging function and the contract. `limit` and `offset` are never validated. `limit=-1` returns the whole list **minus its last record**, `offset=-1` returns an empty page, and nothing caps page size (probes 11 to 15, 29). The spec documents no error responses and no headers. It also documents a `q` filter on 44 list routes that production doesn't serve. **Fix first:** validate and clamp `limit` and `offset` in `paramsOrDefault`, returning 400 for bad values and capping `limit`. That one change fixes the silent data loss, the unbounded page and the silent empty page.
- **Top three findings:**
  1. medium: invalid `limit` and `offset` values are accepted without an error. `limit=-1` silently drops the last record and `offset=-1` silently returns an empty page (Errors).
  2. medium: `limit` has no maximum. `limit=-1` and `limit=100000` return the full collection (Lists). The rule wording makes this high. I moved it down one level because the data set is finite and served from cache.
  3. medium: the contract documents no error responses (0 of 102 operations), no response headers, and no `limit` default or maximum. It also documents a `q` parameter that production doesn't support (Contract and docs).

## Scorecard

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | spec stats `error_responses: 0`, `success_responses_with_example: 0`, `all_headers_documented: {}`, `tags_used_but_not_defined: 1`, `tags_without_description: 2`. `q` on 44 list ops is documented but not served (16, 17). The root `/api/v2/` is live (01) but not in the spec. The guide's edge-policy claims contradict live behaviour (17, 27). Full lint not run. Only the `spec_stats.py` structural check ran: 0 unresolved refs, 0 duplicate operationIds |
| Versioning, naming and methods | gap | low | All 50 collection paths are singular (`/pokemon/`, `/berry/`, `/ability/`). Versioned path `/api/v2`. GET only, enforced at the edge (09, `block-non-GET.txt`) |
| Data types (dates, money) | gap | low | `meta.deploy_date` is a Unix-seconds string with no format (21; spec stats `date_named_fields_without_format: 1`). No money fields (`money_like_number_fields: 0`) |
| Errors | gap | medium | Invalid paging values give 200 (11, 12, 13, 29). Unknown route gives 400, not 404 (08, 24). QUERY gives an edge 403, not 405 with `Allow` (09). The origin's one error shape `{"status","message"}` is consistent (06, 07, 08, 23, 24) |
| Lists | gap | medium | No maximum `limit`: 1351 items in one page (14), 1350 with `limit=-1` (12). Ready-to-use `next` and `previous` (02, 18). Accurate `count` (14: 1351 = 1351 results). Stable id order (14) |
| Caching and concurrency | gap | medium | ETag and 304 work (03, 05). `Cache-Control` is missing on the origin's 400 responses (08, 24). Set on all 200, 304 and 404 responses checked (01–07, 11–15, 17–23, 25, 27–29) |
| Retries and idempotency | pass | - | GET, HEAD and OPTIONS only. Non-GET methods are blocked at the edge (09, `block-non-GET.txt`). No writes, so no idempotency keys are needed |
| Limits | pass | - | No request bodies accepted (only GET, HEAD and OPTIONS pass the edge). The guide documents no rate limiting, with a stated reason ("since the move to static hosting… rate limiting has been removed entirely"), which counts as a deliberate deviation. The result-row cap is filed under Lists. Timeouts and concurrency can't be seen from outside |
| Auth | pass | - | Public by design: the guide says "No authentication is required". Spec has `security: []` and `security_scheme_types: []` |
| Security risks | pass | - | No internals in errors (06, 08). The `constructor` key gives 404 (23, 24). HSTS set (01). CORS `*` without credentials (01, 10). Minor header disclosure is under Opinions |
| Production behaviour | gap | medium | Platform HTML pages instead of the API's JSON error: Cloudflare 403 (09, 16) and Firebase 404 for `/api/v1/` (26). Deploy-metadata headers vary from response to response (see Insights) |
| Observability | gap | low | No `X-Request-Id`. `cf-ray` is on all 30 responses, but it isn't documented, and acceptance of a client-sent id wasn't tested |
| Testing | gap | medium | Public evidence only (inferred): the repo has Django unit tests (`pokemon_v2/tests.py`). The deploy repo's `scripts/test.sh` smoke-tests 2 URLs against a local emulator. I found no contract suite run against the deployed service |
| Clients | not checked | - | Official wrappers exist in the PokeAPI org (`pokepy`, `pokebase`, `pokedex-promise-v2`, `pokeapi-js-wrapper`, `pokekotlin`). I didn't review their source within this budget |
| Agent readiness | gap | medium | 4 yes, 6 no, 4 n/a, 0 not checked (see the table below) |
| QUERY fit | pass | - | Nothing in scope: `request_bodies: 0`, `get_ops_with_nested_query_params: 0`. Every input is a flat `limit`, `offset` or path id. QUERY is also blocked at the edge by a published rule (09, `block-non-GET.txt` lists `"QUERY"`) |

## Operations

Sample listed, with counts for the rest. Auth is "none" for all 102 operations.

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET | `/api/v2/` (root index) | none | read | **no** | 01 (51 keys = 50 list routes + `meta`) | keep GET |
| HEAD | `/api/v2/pokemon/{id}/` | none | read | no (implicit) | 04 matches 03 | keep GET |
| GET | `/api/v2/pokemon/` | none | read | yes | 02, 11–18, 27 | keep GET |
| QUERY | `/api/v2/pokemon/` | none | — | no | 09 (Cloudflare 403 HTML) | keep GET |
| OPTIONS | `/api/v2/pokemon/` | none | read | no | 10 (204, `GET,HEAD`) | keep GET |
| GET | `/api/v2/pokemon/{id}/` | none | read | yes | 03, 05, 06, 07, 19, 20, 23 | keep GET |
| GET | `/api/v2/pokemon/{pokemon_id}/encounters` | none | read | yes | 22 | keep GET |
| GET | `/api/v2/berry/{id}/` | none | read | yes | 25 | keep GET |
| GET | `/api/v2/characteristic/` | none | read | yes | 28 | keep GET |
| GET | `/api/v2/pokemon-species/` | none | read | yes | 29 | keep GET |
| GET | `/api/v2/meta/` | none | read | yes | 21 | keep GET |
| GET | `/api/v2/nonexistent/`, `/api/v2/constructor/` | none | read | no (should 404) | 08, 24 (400) | n/a |
| GET | `/api/v1/` (legacy) | none | read | no | 26 (HTML 404) | n/a |
| GET | the other 45 list routes | none | read | yes | not probed: they share the function behind 02 (`functions_v2/src/index.js`) | keep GET |
| GET | the other 48 retrieve routes | none | read | yes | not probed: static JSON, same headers expected (inferred) | keep GET |

## Findings

Standard violations only, most severe first.

- **[standard, medium] Invalid `limit` and `offset` are accepted silently. One value drops a record and another returns an empty page.**
  - Area: Errors (also Lists)
  - Rule: `conventions.md` › Errors: "Use precise status codes. 400 malformed. … 422 well-formed but invalid."
  - Evidence: `?limit=0` (11) and `?limit=abc` (13) silently give the default 20. `?limit=-1` (12) returns `count: 1351` but 1350 results. The missing record is `meowstic-female-mega` (`/pokemon/10326/`), present in the `limit=100000` response (14). `pokemon-species/?limit=2&offset=-1` (29) returns `results: []` with a `next` of `offset=1`. Root cause, from public source: `paramsOrDefault` uses `parseInt(x) || default` and then `json.results.slice(offset, offset + limit)`, with no range checks (`functions_v2/src/index.js` lines 19–24 and 138). `slice(0, -1)` drops the last item, and `slice(-1, 1)` is empty.
  - Severity: medium. The status code alone would be low, but a client that follows this gets incomplete data with a 200, and data impact keeps a finding at medium or above.
  - Inferred: no for the behaviour; yes for the root cause, read from source.

- **[standard, medium] `limit` has no maximum.**
  - Area: Lists (also Limits: "Cap anything a caller can multiply")
  - Rule: `conventions.md` › Lists: "`limit` has a default and a maximum."
  - Evidence: `?limit=100000` (14) returns all 1351 pokemon (93 KB of JSON, about 11.5 KB brotli-compressed). `?limit=-1` (12) returns the whole list too. The spec's `limit` schema is a bare `type: integer` with no `maximum` (all 50 list operations, e.g. `/paths/~1api~1v2~1pokemon~1/get/parameters/0`).
  - Severity: the rule's wording would make an unbounded list high. I moved it down one level because the collections are finite and static (the largest seen is 1351 rows), and responses are cached at the CDN (`x-cache: HIT` on 01–05). It would be high if a collection could grow without bound, or if the origin did per-request work proportional to `limit`. Today the function fetches the full `index.json` whatever the `limit` (inferred from source).
  - Inferred: no.

- **[standard, medium] The contract documents no error responses.**
  - Area: Contract and docs
  - Rule: `openapi-docs` › Every operation: "`responses`: Every success, and every documented failure: 401, 403, 404, 409, 422, 429 where they apply." Also › Errors: "One shared error schema, referenced everywhere."
  - Evidence: spec stats `error_responses: 0`, `success_responses: 102`. Live, retrieve routes return 404 `{"status":404,"message":"Not Found"}` (06, 07, 23), and unknown routes return 400 `{"status":400,"message":"Invalid endpoint"}` (08, 24). No error schema exists among the 284 component schemas.
  - Inferred: no.

- **[standard, medium] `q` is documented on 44 list operations against a server that doesn't support it.**
  - Area: Contract and docs
  - Rule: `openapi-docs` › Checklist: "Nothing in the document describes behaviour the server doesn't have."
  - Evidence: the description of `q` says "Only available locally and not at pokeapi.co", yet `servers` is `https://pokeapi.co` only (`/servers/0/url`). Live, `?q=pika` gives a Cloudflare 403 HTML page (16). `?limit=3&q=pika` gives 200 with `q` silently ignored: it returns bulbasaur, ivysaur and venusaur (17).
  - Inferred: no.

- **[standard, medium] `limit` and `offset` defaults and limits are only in prose.**
  - Area: Contract and docs
  - Rule: `openapi-docs` › Parameters and schemas: "Describe every parameter: unit, format, default, maximum. … If it says up to 100, set `maximum: 100`."
  - Evidence: the guide says "By default, a list 'page' will contain up to 20 resources". The spec has no `default` or `minimum` on any of the 50 `limit` or 50 `offset` parameters (checked by script). Live default is 20 (02).
  - Inferred: no.

- **[standard, medium] No response headers are documented.**
  - Area: Contract and docs
  - Rule: `openapi-docs` › Headers that matter: "Document these wherever they apply: `ETag` and `If-None-Match` on reads".
  - Evidence: spec stats `all_headers_documented: {}`. Live, every 200 sends `ETag` and `Cache-Control`, and honours `If-None-Match` (03, 05). All 20 of the 200 and 304 responses also send `X-PokeAPI-Hash` and `X-PokeAPI-Deploy-Date`, which CORS deliberately exposes (`access-control-expose-headers`, 01).
  - Inferred: no.

- **[standard, medium] The guide's edge-policy claims don't match the published rules or the live edge.**
  - Area: Contract and docs
  - Rule: `openapi-docs` › Checklist: "Nothing in the document describes behaviour the server doesn't have." The guide counts as contract text where the spec is thin (`rules.md` › Provider docs).
  - Evidence: the guide says requests with `.,*%;:'!@+[` "in the URL path or query string are blocked", but `block-symbols.txt` checks only `uri.path`. Live, `?limit=5%2C` gives 200 (27). The guide also says "Only `limit` and `offset` parameters are allowed", but `block-malformed-querystring.txt` only checks that the query starts with `offset=` or `limit=`. Live, `?limit=3&q=pika` gives 200 (17), while `?q=pika` gives 403 (16).
  - Inferred: no.

- **[standard, medium] Platform error pages instead of the API's error shape.**
  - Area: Production behaviour
  - Rule: `production.md` › Serverless and edge runtimes: "…so callers get a clean problem response rather than a platform error page."
  - Evidence: QUERY gives a 403 `text/html` Cloudflare block page of 4545 bytes (09). `?q=pika` gives the same page (16). `/api/v1/` gives a 404 `text/html` Firebase page (26). The origin's own errors are JSON (06, 08).
  - Inferred: no.

- **[standard, medium] `Cache-Control` is missing on 400 responses.**
  - Area: Caching and concurrency
  - Rule: `conventions.md` › Caching: "Set `Cache-Control` explicitly on every response."
  - Evidence: 08 and 24 (400 "Invalid endpoint") have no `Cache-Control`, but do carry an `ETag`. The 200, 304 and 404 responses checked all set it.
  - Inferred: no.

- **[standard, medium] No contract suite against the deployed service (public evidence only).**
  - Area: Testing
  - Rule: `conventions.md` › Testing: "After deploy, run the contract suite against the deployed service."
  - Evidence: `PokeAPI/deploy/scripts/test.sh` starts the Firebase emulator and curls `/api/v2/` and `/`. `PokeAPI/pokeapi` has `pokemon_v2/tests.py`, which tests the Django app, not the static deployment. The production-only bugs above (12, 29) are the kind a deployed contract suite would catch.
  - Inferred: yes. CI outside these repos could exist.

- **[standard, low] Unknown route gives 400, not 404.**
  - Area: Errors
  - Rule: `conventions.md` › Errors: "404 missing".
  - Evidence: `/api/v2/nonexistent/` (08) and `/api/v2/constructor/` (24) give 400 `{"status":400,"message":"Invalid endpoint"}`.
  - Inferred: no.

- **[standard, low] An unsupported method gets 403 from the edge, not 405 with `Allow`.**
  - Area: Errors
  - Rule: `conventions.md` › Errors: "405 with `Allow`."
  - Evidence: QUERY on `/api/v2/pokemon/` gives a Cloudflare 403 HTML page (09). This is a deliberate edge rule (`block-non-GET.txt`). The preflight does advertise `access-control-allow-methods: GET,HEAD` (10). The origin's own 405 can't be reached, so it is under Not checked.
  - Inferred: no.

- **[standard, low] The root index isn't in the contract.**
  - Area: Contract and docs
  - Rule: `api-audit` §1: "Routes missing from the contract … are findings". `conventions.md` › Contract: "Every group of routes has a root that lists its routes".
  - Evidence: `GET /api/v2/` (01) returns 51 links (the 50 list routes plus `meta`, so the root itself is good). The spec has no `/api/v2/` path.
  - Inferred: no.

- **[standard, low] Spec metadata defects.**
  - Area: Contract and docs
  - Rule: `openapi-docs` › Every operation: "`tags`: One per resource, each with a one-line description". "`operationId`: Verb and noun, camelCase".
  - Evidence: tag `contests` is used by operations, but the defined tag is `contest` (spec stats `tags_used_but_not_defined: 1`). Tags `encounters` and `utility` have no description (`tags_without_description: 2`). The `moves` tag's `externalDocs.url` points to Bulbapedia's `List_of_locations_by_name`, a copy-paste error (`/tags/7/externalDocs/url`). OperationIds are snake_case (`ability_list`, `pokemon_retrieve`). Spec stats `success_responses_with_example: 0` counts operation-level examples. Some schemas carry property-level `example` values (e.g. `PaginatedAbilitySummaryList.next`).
  - Inferred: no.

- **[standard, low] Collection names are singular.**
  - Area: Versioning, naming and methods
  - Rule: `conventions.md` › Resources and methods: "Collections are plural nouns (`/v1/orders`)."
  - Evidence: all 50 list paths (`/api/v2/pokemon/`, `/api/v2/berry/`, `/api/v2/ability/` …), checked against the spec path list.
  - Inferred: no.

- **[standard, low] The deploy timestamp is a Unix-seconds string.**
  - Area: Data types
  - Rule: `conventions.md` › Data: "Timestamps in ISO 8601 UTC, named `*_at`."
  - Evidence: `meta` returns `"deploy_date":"1797135913"` (21). The schema says "Unix timestamp string", with no `format` (`/components/schemas/PokeapiMetaResponse/properties/deploy_date`; spec stats `date_named_fields_without_format: 1`). The `X-PokeAPI-Deploy-Date` header uses the same form (01).
  - Severity: low. The flat rule without impact would be medium, but this is one diagnostics field outside the resource data.
  - Inferred: no.

- **[standard, low] No request id header.**
  - Area: Observability
  - Rule: `conventions.md` › Observability: "`X-Request-Id` on every response."
  - Evidence: none of the 30 responses has `X-Request-Id`. All 30 carry `cf-ray`, and the origin's responses carry `x-cloud-trace-context` (01, 10). So an id exists, under an undocumented name. Low as a naming difference.
  - Inferred: no.

## Opinions

- **[opinion, medium] 404s are cached for 5 days.**
  - Why: a resource added in a data release stays 404 at the edge and in browsers for up to 5 days for anyone who looked it up early, while 200s are cached for 1 day.
  - Evidence: `cache-control: public, max-age=432000, s-maxage=432000` on 06, 07 and 23, against `max-age=86400` on 200s (01–03).
- **[opinion, low] Names are matched case-insensitively with no canonical pointer.**
  - Why: `/pokemon/PIKACHU/` returns the full pikachu body (20: `name` `pikachu`, `id` 25) under a separate cache key and a different URL. A redirect to the canonical URL would improve cache hits and give agents one identity.
  - Evidence: 20.
- **[opinion, low] An unsupported `Accept` is ignored.**
  - Why: `Accept: application/xml` gets JSON with 200 rather than 406. That is harmless here, but it's a silent mismatch.
  - Evidence: 25.
- **[opinion, low] `ETag` isn't in `Access-Control-Expose-Headers`.**
  - Why: browser JS can't read the ETag to manage its own cache, though the browser's HTTP cache still revalidates. The guide asks clients to "Locally cache resources".
  - Evidence: `access-control-expose-headers: X-PokeAPI-Hash,X-PokeAPI-Deploy-Date` (01, 10).
- **[opinion, low] The legacy `/api/v1/` returns an HTML 404 with no pointer to v2.**
  - Why: v1 was retired long ago. A JSON 410 naming `/api/v2/` would serve old clients better.
  - Evidence: 26.
- **[opinion, low] Stack disclosure headers.**
  - Why: `x-powered-by: Express` and the echoed `x-country-code` and `x-orig-accept-language` reveal internals and add bytes.
  - Evidence: 01, 03.
- **[opinion, low] The encounters path has no trailing slash, unlike every other path.**
  - Why: inconsistent with the other 101 operations. Live accepts both forms on retrieve routes (19), so it's cosmetic.
  - Evidence: `/paths/~1api~1v2~1pokemon~1{pokemon_id}~1encounters`, probe 22.

## Ambiguous

- **[ambiguous] No rate limiting, yet permanent IP bans.**
  - Rules: `conventions.md` › Limits: "Rate-limit by a key callers can't mint for free … Send machine-readable rate-limit headers". Against that, `rules.md` › Deliberate deviation: "It's a finding only if the reason isn't written down." The guide gives the reason (static hosting, cost). But it also threatens permanent bans for breaking the fair-use policy, with no machine-readable signal before one.
  - Evidence: no `RateLimit-*` or `Retry-After` header in the 30 responses. The guide, sections "Information" and "Fair Use Policy".
- **[ambiguous] The deploy-metadata headers aren't consistent.**
  - Rules: the standard is silent on deploy or version headers.
  - Evidence: across the 20 responses carrying them, `X-PokeAPI-Hash` has 7 distinct values, and `X-PokeAPI-Deploy-Date` spans 2026-07-24 to 2026-12-13. The same resource with the same ETag shows hash `89aa167e…` in 03 and `8ad64654…` in 19. Clients can't use these headers to tell which data version they hold.

## Agent readiness

The checklist comes from an IETF individual draft (draft-gaikwad-agent-friendly-http-api-profile-01), not a standard.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | `/api/v2` paths have been stable for years. The operationIds are generated by drf-spectacular but follow a consistent pattern (`<resource>_list`, `<resource>_retrieve`). Inferred: rename history not checked |
| 2 | Descriptions say when to use, when not to, and side effects | no | List and retrieve share the same domain blurb (e.g. `ability_list` and `ability_retrieve`). No "use X instead" guidance, and no mention that `q` is unavailable is aimed at production callers |
| 3 | Strict inputs, enums, unknown fields rejected | no | Unknown `q` is ignored after `limit` (17). Invalid `limit` and `offset` are accepted (11, 12, 13, 29) |
| 4 | Small responses, field selection, list default and maximum | no | `pokemon/1/` is 319,002 bytes (03). No field selection. No `limit` maximum (14) |
| 5 | Pagination returns a ready-to-use next step | yes | Absolute `next` and `previous` URLs (02, 18) |
| 6 | Stable, documented order for every list | no | Order is stable by id ascending (14), but neither the spec nor the guide documents it |
| 7 | Conditional reads | yes | `ETag` and `If-None-Match` give 304 (03, 05) |
| 8 | Errors with stable codes and retry advice | no | `{"status":404,"message":"Not Found"}` only (06). No code beyond the HTTP status and no retry field. Edge errors are HTML (09) |
| 9 | Idempotency keys on writes with effects | n/a | No writes (GET only, `block-non-GET.txt`) |
| 10 | Risky writes previewable and marked | n/a | No writes |
| 11 | Machine-readable limits and wait advice | yes | No rate limits exist. The guide gives the reason ("rate limiting has been removed entirely"). Docs only, since there is nothing to observe live |
| 12 | Deprecations machine-readable and named | n/a | Nothing is deprecated (spec stats `deprecated: 0`) |
| 13 | Correlation id accepted, passed through, logged | no | No documented request id. `cf-ray` is generated, but acceptance of a client id wasn't probed and isn't documented |
| 14 | Returned content marked as data | n/a | All text is curated game data from the project's own data set, not caller-written content |

Count: 4 yes, 6 no, 4 n/a, 0 not checked. Result: gap, medium. A workaround exists for item 4 (the GraphQL beta), so no item blocks an agent outright.

## Insights

- **Strengths:**
  - *Schema fidelity.* Top-level fields match the spec exactly, with no extra or missing keys and all required keys present, for `PokemonDetail` (03), `BerryDetail` (25), `PokemonEncounterResponse` (22) and `PokeapiMetaResponse` (21). The unnamed-list special case (`CharacteristicSummary` with `url` only) also matches (28).
  - *Edge policy published as code.* The guide links the exact Cloudflare rule expressions (`PokeAPI/deploy/cloudflare/rules/`). An auditor or client can predict edge behaviour exactly, which is how the doc mismatches above could be proven. Worth copying.
  - *Caching done right for static data.* Weak ETags, working 304 (05), HEAD with the same headers and length as GET (03 against 04), explicit `public, max-age=86400` on success, and `Vary: Accept-Encoding` on compressed responses (01).
  - *Clean CORS everywhere.* `Access-Control-Allow-Origin: *` on 200, 404, 400 and even the edge 403 (01, 06, 08, 09). The preflight returns 204 with `GET,HEAD`, echoes the requested headers, and sets `max-age 86400` (10).
  - *Safe key lookup.* `/pokemon/constructor/` gives 404 (23), so the JS lookup doesn't match inherited properties.
  - *Discoverable root.* `/api/v2/` lists all 51 entry points, and none of them is missing from the spec's operations (01).
- **Patterns:**
  - *The spec describes a different server from the one in production* (inferred). It is generated from the Django app (drf-spectacular style IDs, the "only available locally" `q`). Production is static JSON served through a Firebase function behind Cloudflare. That one cause explains the phantom `q`, the undocumented 400 and 404 shapes, the undocumented `X-PokeAPI-*` headers, and the missing `limit` bounds. The function adds behaviour the spec never sees.
  - *One unvalidated helper behind every paging bug.* `parseInt(x) || default` plus a raw `Array.slice` (`functions_v2/src/index.js`) produces the zero and NaN fallback (11, 13), the off-by-one at `limit=-1` (12), the empty page at negative offset (29) and the missing cap (14). Clamping in one place fixes all of them.
  - *Edge rules written as prefix and path matches.* Both doc mismatches (17, 27) come from rules narrower than the prose that describes them.
- **Surprises:**
  - `limit=-1` looks like "give me everything" and nearly is. It returns 1350 of 1351 records with `count: 1351`, a silent off-by-one (12 against 14).
  - The same resource shows different deploy hashes on different requests (03 against 19, same ETag). 7 distinct hashes appear in 20 responses. The "deploy" headers describe the cached copy, not the data.
  - The `Vary` header sometimes lists a token `need-authorization` instead of `authorization` (02, 03, 22). It's harmless, since no auth exists, but it shows the header is assembled by more than one layer.
  - The same request can be blocked or accepted depending only on parameter order: `?q=pika` gives 403 HTML (16), and `?limit=3&q=pika` gives 200 (17).

## Not checked

- The origin's own 405 with `Allow`: the edge blocks QUERY (and every non-GET method) first (09). Per `rules.md` › Edge blocks, I sent no further QUERY probes. No POST-only route exists to use as the GET fallback.
- Oversized request bodies: no body limit is documented, and no method that takes a body passes the edge.
- The other 45 list routes and 48 retrieve routes weren't probed one by one. Inferred to behave like the sampled ones, because they share the function and static hosting.
- `Content-Type` on HEAD for 404s, and HEAD on list routes: budget.
- Whether a client-supplied `X-Request-Id` or `traceparent` is accepted or echoed: budget.
- Clients: the source of the official wrappers wasn't reviewed.
- Timeouts, concurrency limits and per-IP ban thresholds: not visible from outside, and probing them would breach the fair-use policy.
- Full OpenAPI lint (Redocly or Spectral): not run. Only the structural check in `spec_stats.py` ran.

## Requests sent

- GET: 27
- HEAD: 1
- OPTIONS: 1
- QUERY: 1 (`/api/v2/pokemon/`, the 405 check. The edge blocked it with 403, so no more were sent)
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- No response: 0 (counted above)
- Total: 30 of 30

Every request is saved as `scratch/` (01–30). Each file holds the request, the status line and headers, and the first 4 KB of the body. No 429 was seen. Requests were sent one at a time, at least 1.2 s apart.

## Next steps

Offered, not taken:

- **Paging function** (`functions_v2/src/index.js`, `paramsOrDefault`): reject non-integer, zero or negative `limit` and negative `offset` with 400 in the existing `{"status","message"}` shape. Cap `limit` (for example at 2000, or document "max = count"). This removes the silent data loss (12), the empty page (29) and the unbounded page (14).
- **Contract, all 50 `*_list` operations:** add `limit` with `minimum: 1`, `default: 20` and a `maximum`, and `offset` with `minimum: 0`, `default: 0`. Reason: the guide states the default only in prose.
- **Contract, all 44 operations with `q`:** remove `q` from the published spec, or move it to a local-only spec variant. Reason: `servers` declares only pokeapi.co, where `q` is ignored or blocked (16, 17).
- **Contract, all 102 operations:** add a shared `Error` schema (`status` integer, `message` string). Reference it from `404` on the 51 `*_retrieve` and encounters operations. Document the 400 for unknown routes. Reason: the live errors aren't documented (06, 08).
- **Contract, response headers:** document `ETag`, `Cache-Control`, `X-PokeAPI-Hash` and `X-PokeAPI-Deploy-Date` on 200 responses, and `If-None-Match` with 304 on reads.
- **Contract, small fixes:** rename tag `contests` to `contest` or define it. Add descriptions to the `encounters` and `utility` tags. Fix the `moves` tag's `externalDocs.url`. Add `/api/v2/` (root index). Give `meta.deploy_date` a documented format, or add an ISO 8601 `deployed_at` field.
- **Guide:** correct the edge-policy text. Symbols are blocked in the path only. Unknown parameters are blocked only when the query doesn't start with `limit=` or `offset=`. Or tighten the rules to match the text.
- **Origin:** return 404 for unknown routes, and set `Cache-Control` on 400s.
- **Deploy:** run a contract suite against the deployed host after each deploy, throttled. It should cover the paging edges above.
