# API audit report

## Summary

- **API:** apis.meetgor.com. Base URL `https://apis.meetgor.com`. Contract: `https://apis.meetgor.com/v1/openapi.json` (OpenAPI 3.2.0, 209,947 bytes, saved to scratch). Other discovery: `/v1` index (#01), `/llms.txt` (#33), `/problems` (#22). Per-group specs `/v1/{group}/openapi.json` and docs are listed in the index (#01) but were not downloaded; the combined spec was graded.
- **Scope:** 81 operations in 67 paths (spec stats: 60 GET, 13 QUERY, 7 POST, 1 DELETE). This is above 50, so I probed a sample. Depth areas: (1) the QUERY implementation (full test list on `queryPricedModels`, happy paths on `queryPositions` and `queryBlogs`); (2) Tokenomics money and cost endpoints (`listPricedModels`, `estimateCost`); (3) lists and paging (limits, sort, cursor validation, cursor reuse); (4) docs vs spec vs server (`llms.txt`, `info.description`, the index, legacy paths); (5) error shape and recovery fields across groups. Also probed: index, HEAD, CORS preflight, discovery, legacy aliases, one game-session read, one upstream-backed list (books), dates on Llamaline. Read only, not probed: every POST and DELETE (game sessions, moves, newsletter refresh, Doclet uploads, JSON Patch), and the Doclet URL-fetch input.
- **Graded against:** the `api-design` standard (plus `openapi-docs` for Contract and docs, `agent-api` for agent readiness), not the provider's own guidelines. Several rules were written for bigger systems and are applied as written.
- **Overall:** A careful, unusually consistent API. Every v1 response I saw carried `Cache-Control`, `X-Request-Id` and `RateLimit-*`; every error was one RFC 9457 shape with `code`, `retryable`, `next_step` and `request_id`; unknown parameters and unknown body members are rejected with "did you mean" hints; the QUERY routes pass the whole RFC 10008 test list including a byte-identical `Content-Location` GET twin. The gaps are mostly the contract lagging behind the server: 58 of 81 operations have no description, the spec under-declares the strictness, headers and status codes the server really sends, and one live route (`/v1/my/blogs`) is missing from the spec and the index while an error message sends clients to it. The one thing to fix first: the rate limiter is per instance, so `RateLimit-Remaining` jumps up and down between requests and the advertised 120/min is not what is enforced.
- **Top three findings:**
  - medium: rate-limit counters are per instance; `RateLimit-Remaining` rises between consecutive requests (#13 → #14, #15 → #16 → #17).
  - medium: 58 of 81 operations (including 11 of 13 QUERY operations) have no description, so use, non-use, effects and retry safety are undocumented.
  - medium: live route `/v1/my/blogs` (GET and QUERY) is in neither the spec nor the `/v1/my` index, yet the 503 on `/v1/my/thoughts` points clients to it (#32, #35, #43).

## Scorecard

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | 58/81 ops without description (spec stats); undocumented route `/v1/my/blogs` (#35); undocumented 405, 304, `RateLimit-*`, `X-Request-Id`, `Cache-Control`, `content-trust` (#06, #20, #01); spec under-declares strict bodies (#13, #27); docs disagree on `limit` max and `offset` (#29, #36); two schema keywords set to null; copied 415 on GET ops |
| Versioning and naming | gap | medium | `listThoughts` is `deprecated: true` but sends no `Deprecation` header (#32); legacy aliases do send `Deprecation` + `Link rel=successor-version` (#03, #34); item route `/v1/myths-blog/essay?path=` (low) |
| Data types (dates, money) | gap | medium | money as binary floats: `total_cost: 26.66665` (#24), spec `type: number` on `total_cost`, `cost`, `price_per_1m`, `max_*_price`; timestamps and dates conform (#28, #35, #05) |
| Errors | pass | - | One problem+json shape on 400/404/405/415/422/502/503 (#08–#11, #19–#21, #32, #44); `type` resolves (#23); 405 with `Allow` (#20); 400/415/422 split (#08, #09, #11); `constructor` lookup is 404 (#19). 401/403/429 not observed |
| Lists | pass | - | `data` + `page{limit,total,next_cursor}` + `Link rel=next` (#05); default 20 (#39); max 100 enforced (#15, #16); sort allowlisted (#14); tampered cursor 422 (#17). Opinion: cursor is a base64 offset (#40) |
| Caching and concurrency | gap | medium | ETag + 304 on GET and QUERY (#06, #12); `Cache-Control` on every v1 response incl. errors (`no-store`), but missing on legacy aliases (#03, #34) and the preflight (#04). `If-Match` on moves: contract only |
| Retries and idempotency | gap | medium | `createSession` (201 POST) documents no `Idempotency-Key` (spec `/paths/~1v1~1games~1{game}~1sessions/post`); inferred, not probed |
| Limits | gap | medium | Result caps enforced (#15, #29); `RateLimit-*` sent; no documented request-body cap for any JSON or upload body (spec has no size values); 413 on Doclet documented without a limit |
| Auth | not checked | - | Public by design (`info.description`: "No sign-up and no API keys"); 80 of 81 ops public. The one secured op (`refreshNewsletter`) writes, so the brief forbids probing it; its 401/403 are documented |
| Security risks | not checked | - | SSRF on `inspectDocument` (JSON `url`) and upload handling not probed (rules forbid URL-fetch probes and writes). Seen: `ACAO: *` with no credentials (#04, #21), `nosniff` on all responses, no internals in errors, client request id validated (#01 echoed, #47 replaced) |
| Production behaviour | gap | medium | Per-instance rate-limit counters (#13–#18, #22–#26); flights snapshot 5 h old served with `max-age=60` (#28, surprise) |
| Observability | pass | - | `X-Request-Id` on every response incl. HEAD, OPTIONS, errors (49/49 probes); `request_id` in problems; client id accepted when well-formed (#01), replaced when not (#47). Logging not visible |
| Testing | not checked | - | No access: no public conformance suite or CI found in discovery sources |
| Clients | not checked | - | No access: no official SDK or CLI named in `/v1`, `llms.txt` or the spec |
| Agent readiness | gap | medium | 7 yes, 6 no, 1 n/a, 0 not checked (draft checklist; see table) |
| QUERY fit | pass | - | 2 of 13 QUERY routes have nested or map input and earn QUERY; 11 have flat input (opinion, low). Implementation passes the test list (#04, #07–#12, #20) |

## Operations

Sample plus counts. All 81 operations are in the contract; the rows below are the ones probed or specifically read, plus routes found outside the contract.

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET, HEAD | /v1 | none | read | yes | #01, #02 | keep GET |
| GET | / | none | read | no (legacy, deprecated) | #03 | keep GET |
| GET | /llms.txt | none | read | no (discovery) | #33 | keep GET |
| GET | /problems, /problems/{slug} | none | read | yes | #22, #23, #47 | keep GET |
| GET | /v1/my | none | read | yes | #43 | keep GET |
| GET | /v1/my/books | none | read | yes | #44 (502) | keep GET |
| GET | /v1/my/thoughts | none | read | yes (deprecated) | #32 (503) | keep GET |
| GET, QUERY | /v1/my/blogs | none | read | **no** | #35 (`accept-query: application/json`) | keep GET (QUERY not needed), inferred from the sibling `/v1/tech-blog/posts` |
| GET / QUERY | /v1/my/links, /v1/my/newsletter | none | read | yes | spec only | keep GET (QUERY not needed) |
| POST | /v1/my/newsletter/refresh | bearer | write | yes | spec only | n/a (write) |
| GET | /v1/games/{game}/sessions/{id} | none | read | yes | #31 | keep GET |
| POST | /v1/games/{game}/sessions | none | write | yes | spec only | n/a (write) |
| POST | /v1/games/{game}/sessions/{id}/moves | none | write | yes | spec only | n/a (write) |
| DELETE | /v1/games/{game}/sessions/{id} | none | write | yes | spec only | n/a (write) |
| GET / QUERY | /v1/quiz/topics/{topic}/score | none | read ("Scoring stores nothing", #01) | yes | spec only | QUERY + keep GET (body `answers` is a map keyed by question id) |
| GET / QUERY | /v1/llamaline/models, /timeline, /providers/{id}/timeline, /models/{id}/timeline | none | read | yes | #45, #46, #48, #49 | keep GET (QUERY not needed) |
| POST | /v1/doclet/inspect, /operate, /merge | none | read (transform) | yes | spec only | keep POST (upload or transform) |
| GET / QUERY | /v1/flights/positions | none | read | yes | #28, #29 | QUERY + keep GET (nested `near`, `bbox`, range objects) |
| GET / QUERY | /v1/tokenomics/models | none | read | yes | #04–#18, #39–#41 | keep GET (QUERY not needed) |
| GET | /v1/tokenomics/models/{id} | none | read | yes | #19 | keep GET |
| GET / QUERY | /v1/tokenomics/estimate | none | read | yes | #24–#27, #42 | keep GET (QUERY not needed) |
| GET / QUERY | /v1/tokenomics/compare, /cheapest | none | read | yes | spec only | keep GET (QUERY not needed) |
| GET | /v1/projects/items | none | read | yes | #20 (405 to QUERY), #37 | keep GET |
| GET | /v1/daily-token/editions/{date} | none | read | yes | #38 | keep GET |
| GET / QUERY | /v1/tech-blog/posts | none | read | yes | #30 | keep GET (QUERY not needed) |
| POST | /v1/json-patch/apply | none | read (transform; "Stateless: nothing is stored", #33) | yes | spec only | keep POST (upload or transform) |
| GET | /tokenomics/v1/models | none | read | no (legacy alias) | #34 | keep GET |

Counts by group are in the spec: My 15, Games 7, Quiz 6, Llamaline 14, Doclet 5, Flights 4, Tokenomics 15, Projects 3, DailyToken 4, MythsBlog 3, TechBlog 4, JsonPatch 2, Index 3.

## Findings

- **[standard, medium] Rate-limit counters are per instance, so the limit and the headers don't agree**
  - Area: Production behaviour (also Limits, Agent readiness item 11)
  - Rule: `production.md`: "In-memory state is per instance. Use a shared store for anything that must be global, such as rate limits." `conventions.md`: "Send `RateLimit-*` headers."
  - Evidence: sequential requests one second apart: #13 `ratelimit-remaining: 115, reset: 25` → #14 `118, reset: 11` → #15 `114, reset: 22` → #16 `116, reset: 7` → #17 `117, reset: 2`. Remaining goes up without a window reset, and each value pairs with its own reset clock. Across 49 requests the lowest value seen was 113 (#23). `server: cloudflare`; the spec's servers list `wrangler dev`, so Workers isolates are the likely cause (inferred).
  - Inferred: the cause is inferred; the behaviour is observed.
  - Severity: "Use" is a flat rule; availability impact depends on how many isolates serve a client. Medium; high if the limiter is the only protection for the upstream-backed routes (Goodreads, OpenSky).

- **[standard, medium] Most operations have no description; most QUERY operations don't document their GET twin or error split**
  - Area: Contract and docs
  - Rule: `openapi-docs`: "`description`: In this order: when to use it, when not to ..., what it changes, and whether a retry is safe." QUERY routes: "In the description, document three things: the GET twin for simple cases, the accepted media types, and the difference between 400 ..., 415 ... and 422."
  - Evidence: spec stats `missing_description: 58` of 81. QUERY ops without a description: `queryNewsletter`, `scoreQuizQuery`, `queryProviderTimeline`, `queryLlamalineModels`, `queryModelTimeline`, `queryTimeline`, `queryPositions`, `queryPricedModels`, `estimateCostQuery`, `compareCostsQuery`, `cheapestModelsQuery` (11 of 13). Writes without one: `createSession`, `deleteSession`. Only `queryBlogs` documents the full QUERY contract. Also 12 of 13 tags have no description (spec stats).
  - Inferred: no

- **[standard, medium] Live route `/v1/my/blogs` is missing from the contract and the group index**
  - Area: Contract and docs
  - Rule: `api-audit` §1: "Routes missing from the contract ... are findings." `conventions.md`: "Every group of routes has a root that lists its routes and doc links."
  - Evidence: `GET /v1/my/blogs` → 200, a paged list with `accept-query: application/json` (#35). Not in the spec (0 matches for `blogs`), not in `/v1/my` resources (#43) or `/v1` (#01). Yet `GET /v1/my/thoughts` answers "Use /v1/my/blogs for posts" (#32). It looks like a dropped twin of `/v1/tech-blog/posts` (inferred).
  - Inferred: no

- **[standard, medium] The contract leaves out headers and status codes the server sends**
  - Area: Contract and docs
  - Rule: `openapi-docs`, Headers that matter: "Document these wherever they apply: `ETag` and `If-None-Match` on reads ... `Retry-After` and `RateLimit-*`". Checklist: "Errors share the problem schema. The headers that matter are documented." `openapi-docs`, Generated specs: "a returned response that isn't documented, is a finding."
  - Evidence: 405 with `Allow` is returned (#20), but `components/responses/MethodNotAllowed` is never referenced. 304 is returned (#06, #12), but no operation documents 304, and `If-None-Match` is not a declared parameter anywhere. `ETag` is sent on most reads (#05, #24, #37, #43, #49) but documented on only 11 responses. `RateLimit-*`, `X-Request-Id`, `Cache-Control` (`components/headers/CacheControl` unused) and `content-trust` are on every relevant response but declared on none. No operation documents 429 (`components/responses/RateLimited` is unused).
  - Inferred: no

- **[standard, medium] The spec under-declares the strictness the server enforces**
  - Area: Contract and docs (agent readiness item 3 is yes on live evidence)
  - Rule: `openapi-docs`: "Request bodies set `additionalProperties: false`." "Fixed sets are enums, not prose." `rules.md`: live versus spec mismatch is a Contract and docs finding.
  - Evidence: `estimateCostQuery`, `compareCostsQuery`, `cheapestModelsQuery` bodies don't set `additionalProperties` (spec stats: 10 of 19 bodies strict), yet the server rejects an unknown member (#27, 422 "is not a known query member"). QUERY body `sort` is a plain `string` in `TokenomicsModelQuery` and `FlightsPositionQuery`, but the server enforces the GET enum (#13). `createSession` and `makeMove` bodies also don't set `additionalProperties` (not probed).
  - Inferred: no

- **[standard, medium] `listThoughts` is deprecated in the spec but not on the wire, and doesn't name its replacement**
  - Area: Versioning and naming
  - Rule: `api-design` §4: "Retired routes keep working, with a Deprecation header (RFC 9745) and a link to the successor." `openapi-docs`: "Its first sentence names the replacement and the removal date."
  - Evidence: spec `/paths/~1v1~1my~1thoughts/get` has `deprecated: true`, description "The blog publishes no thoughts feed. Always 503." `GET /v1/my/thoughts` → 503 with no `Deprecation` or `Link` header (#32). The legacy aliases get this right (#03, #34: `deprecation: @1797033600`, `link: </v1/tokenomics/models>; rel="successor-version"`).
  - Inferred: no

- **[standard, medium] Money values are binary floats**
  - Area: Data types
  - Rule: `api-design` §4: "Money as integer minor units plus a currency code. Never floats." `conventions.md`: "or as decimal strings. Never binary floats."
  - Evidence: `GET /v1/tokenomics/estimate?...output_tokens=333333` → `"total_cost":26.66665, ... "cost":16.66665` (#24). `pricing.input_per_1m: 0.1`, `cache_read_per_1m: 0.025` (#40). Spec stats: 5 money-like `number` fields (`TokenomicsEstimate.total_cost`, `.breakdown[].cost`, `.breakdown[].price_per_1m`, `TokenomicsModelQuery.max_input_price`, `.max_output_price`).
  - Inferred: no
  - Severity: flat rule, but these are reference estimates, not amounts anything bills. Medium, not high.

- **[standard, medium] No idempotency key on the creating POST**
  - Area: Retries and idempotency (also agent readiness item 9)
  - Rule: `conventions.md`: "Creating POSTs accept `Idempotency-Key`."
  - Evidence: `POST /v1/games/{game}/sessions` (`createSession`, 201 with `Location`) declares no parameters and no `Idempotency-Key`; spec stats `Idempotency` occurrences: 0. A retried create after a timeout makes a second session.
  - Inferred: yes (contract only; writes not probed)
  - Severity: the rule is flat, but sessions are free and expire after 24 hours (#31), so there's no data or money impact. Medium.

- **[standard, medium] No request-body cap is documented**
  - Area: Limits
  - Rule: `conventions.md`: "Set a default body cap and document it." "Cap request bodies while reading them."
  - Evidence: no size limit appears in the spec (no `MB` and no byte values; `maxLength` and `maxItems` absent from QUERY bodies). Doclet documents a 413 "Upload too large." with no number. The oversized-body probe was skipped because no limit is documented.
  - Inferred: the documentation gap is observed; whether a cap exists is not known
  - Severity: medium. High if the Worker reads QUERY or upload bodies without a cap.

- **[standard, medium] `Cache-Control` is missing on legacy aliases and the preflight**
  - Area: Caching and concurrency
  - Rule: `conventions.md`: "Set `Cache-Control` explicitly on every response."
  - Evidence: `GET /` (#03) and `GET /tokenomics/v1/models` (#34) return 200 with `ETag` but no `Cache-Control`. `OPTIONS` (#04) returns 204 with no `Cache-Control`. All 46 other responses have it.
  - Inferred: no

- **[standard, low] The docs disagree with the spec and server on limits and paging**
  - Area: Contract and docs
  - Rule: `conventions.md`: "A short human guide: conventions, auth, errors, paging, limits". `openapi-docs`: "The description and the schema must agree."
  - Evidence: `info.description` says "Use `limit` (up to 100)", but `listPositions` declares `maximum: 500` and the server enforces 500 (#29). `llms.txt` says "Lists take limit and offset (or a cursor)", but `offset` returns 422 "is not a known parameter; pagination uses cursors" (#36). The `from` parameter declares `format: date` while its description says "or a full date-time", and the server accepts a date-time (#46).
  - Inferred: no

- **[standard, low] Broken schema keywords and descriptions**
  - Area: Contract and docs
  - Rule: `openapi-docs`: "Describe every parameter: unit, format, default, maximum."
  - Evidence: spec stats `schema_keywords_set_to_null: 2`. `/components/schemas/GamesSessionOptions/properties/opponent` has `"description": "tic-tac-toe", "chess": null`, meant as "tic-tac-toe, chess". `/components/schemas/FlightsPositionQuery/properties/near/oneOf/0` has `"description": "Airport code or lat", "lon": null`, meant as "Airport code or lat,lon". Both are descriptions split by a stray comma, and the second one misleads.
  - Inferred: the intended text is inferred

- **[standard, low] Date fields without `format: date`**
  - Area: Contract and docs
  - Rule: `openapi-docs`: "Calendar dates use `format: date`."
  - Evidence: `TokenomicsPricing.effective_on`, `TokenomicsModel.released_on` and `.deprecated_on` are `type: [string, null]` with no format (spec stats `date_named_fields_without_format: 3`). Live values conform (`"effective_on":"2026-11-05"`, #05). `LlamalineModel.released_on` does declare it.
  - Inferred: no

- **[standard, low] Responses documented that a GET can't produce**
  - Area: Contract and docs
  - Rule: `openapi-docs` checklist: "Nothing in the document describes behaviour the server doesn't have."
  - Evidence: GET operations `scoreQuiz`, `estimateCost`, `compareCosts` and `cheapestModels` document `415` ("Body format not accepted. For QUERY, see Accept-Query") and `400` (malformed JSON). A GET has no body, so these look copied from the QUERY twin. `listTimeline` (a collection) documents `404`. The live GET errors are 422 (#25, #26, #42).
  - Inferred: the copying is inferred

- **[standard, low] Comma-separated parameters declared as plain strings**
  - Area: Contract and docs
  - Rule: `openapi-docs`: "if the text says comma-separated, set `style: form` and `explode: false`."
  - Evidence: `provider`, `tag` (`listPricedModels`), `type`, `provider`, `model` (`listTimeline`), `fields` (`listPositions`) are `type: string` with "Comma-separated ..." descriptions. Encoding works live (#28 `fields=callsign%2Caltitude_m`), but generators can't see the list.
  - Inferred: no

- **[standard, low] An item addressed by a query parameter instead of a path**
  - Area: Versioning and naming
  - Rule: `conventions.md`: "Collections are plural nouns (`/v1/orders`). Items are `/v1/orders/{id}`."
  - Evidence: `GET /v1/myths-blog/essay?path=/navratri/2026/day-9/` (`getEssay`) sits beside the collection `/v1/myths-blog/essays`.
  - Inferred: no

## Opinions

- **[opinion, low] 11 of 13 QUERY routes have flat input that fits a URL (`keep GET (QUERY not needed)`)**
  - Why: `query-method.md` lists "The body is one or two scalar values ..." and "A rule that every list endpoint gets QUERY" as signs QUERY is forced. Tokenomics, Llamaline, newsletter, links and blog bodies are scalars plus short string lists. The GET twin carries the same thing (#07 `content-location: /v1/tokenomics/models?provider=anthropic&limit=2`). Flights (nested `near`, `bbox`, ranges) and quiz scoring (`answers` map) earn it.
  - Evidence: body schemas in the spec; #07, #30.
- **[opinion, medium] The cursor is an encoded offset, not bound to the query or the data version**
  - Why: `next_cursor: "bzoy"` is base64 `o:2` (#05). The same cursor works on a different filter (#40, `provider=openai&cursor=bzoy` → 200). On data that changes between pages (the flights snapshot), pages can skip or repeat rows. `agent-api`: "Cursors, not page numbers, for anything that changes while it is read." Validation is good (#17 rejects `o:-5`).
  - Evidence: #05, #17, #40.
- **[opinion, low] An endpoint that never has data answers 503**
  - Why: `/v1/my/thoughts` "Always 503" with `retryable: false` (#32). A 503 says "temporarily unavailable". A permanent absence reads better as 404 or 410, or as removal after a deprecation period.
  - Evidence: #32.
- **[opinion, low] An unsupported `Accept` is ignored**
  - Why: `Accept: application/xml` returns 200 JSON rather than 406 (#37). Common and harmless, but silent.
  - Evidence: #37.
- **[opinion, low] A "not imported yet" source answers 502 with `retryable: true`**
  - Why: `/v1/my/books` says Goodreads can't be read and the owner hasn't imported an export (#44). That doesn't change by retrying, so `retryable: true` will lead agents to retry. There's no `Retry-After` either.
  - Evidence: #44.
- **[opinion, low] Trailing slash is served as a duplicate URL**
  - Why: `/v1/tokenomics/models/` returns 200 with its own `Link` base (`/v1/tokenomics/models/?cursor=bzoyMA`) instead of redirecting (#39). Caches see two keys for one resource.
  - Evidence: #39.

## Ambiguous

- **[ambiguous] Field-error member names**
  - Rules: `conventions.md` shows `errors: [{ "field": ..., "message": ... }]` as an example; the text only requires "field-level errors". The API uses `{ "name", "reason" }` consistently (#11, #26). The standard doesn't say whether the example names are required.
  - Evidence: #11, #15, #26; `components/schemas/FieldError`.
- **[ambiguous] Shared-cache headers on QUERY responses**
  - Rules: `query-method.md`: "Don't assume shared caches store QUERY responses", and "Set `Cache-Control` explicitly". The API sends `cache-control: public, max-age=3600` on QUERY 200s (#07). This is allowed, but a URL-keyed cache that ignores the body would mix results. The standard is silent on whether `public` is appropriate for QUERY.
  - Evidence: #07, #28.

## Agent readiness

The checklist comes from an IETF individual draft (draft-gaikwad-agent-friendly-http-api-profile-01). It's guidance, not a standard. Count: **7 yes, 6 no, 1 n/a, 0 not checked → gap, medium.**

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | 81 unique camelCase `operationId`s (spec stats: 0 missing, 0 duplicates); legacy URLs kept as aliases (#34) |
| 2 | Descriptions say when to use, when not, side effects | no | 58 of 81 have no description |
| 3 | Strict inputs: enums, unknown fields rejected | yes | Live: unknown params and members are 422 with hints (#11, #18, #27, #36); enums enforced (#14, #41). The spec under-declares this (finding) |
| 4 | Small responses, field selection, default and max sizes | no | Defaults and maximums yes (#15, #29, #39), but `fields` exists only on flights, links and blog posts; e.g. Tokenomics models return about 15 KB per default page with no field selection (#39) |
| 5 | Cursor pagination returning the next step | yes | `page.next_cursor` + `Link rel=next` (#05, #28, #30) |
| 6 | Stable, documented order for every list | no | 11 of 22 paged lists document no sort or default order (socials, blogroll, shelves, games catalog, quiz topics, llamaline providers, airports, tokenomics providers, cheapest, projects items, essays) |
| 7 | Conditional reads | yes | 304 on GET and QUERY with `If-None-Match` (#06, #12) |
| 8 | Stable error codes and retry advice | yes | `code` + `retryable` + `next_step` on every error (#08–#11, #19–#21, #32, #44) |
| 9 | Idempotency keys on every write with an effect | no | `createSession` has none (contract) |
| 10 | Risky writes previewed or confirmed, marked risky | n/a | No risky writes: game sessions expire after 24 h (#31), Doclet and JSON Patch store nothing, refresh is owner-only |
| 11 | Machine-readable limits and wait advice | no | `RateLimit-*` sent, but live counters contradict the docs' "how many you have left" (#13–#17). `Retry-After` on 429 is docs only (`llms.txt`) |
| 12 | Machine-readable deprecations, named in the description | no | Legacy aliases yes (#03, #34); `listThoughts` is deprecated in the spec with no header and no named replacement (#32) |
| 13 | Correlation id accepted, passed through, logged | yes | Well-formed client `X-Request-Id` echoed (#01); malformed one replaced (#47). Logging not visible from outside |
| 14 | Returned content marked as data | yes | `content-trust: untrusted` on third-party text (#05, #28, #30, #35), explained in `llms.txt` (#33). Not declared in the OpenAPI document (Contract finding) |

## Insights

- **Strengths:**
  - Errors built for recovery. Every problem has `code`, `retryable` and `next_step`, and validation errors name each parameter with a fix: "providr: is not a known parameter; did you mean provider?" (#18), "offset: ... pagination uses cursors: pass page.next_cursor ..." (#36), and a 404 that suggests a search URL: "List models at /v1/tokenomics/models?q=constructor." (#19). Worth copying.
  - A complete QUERY implementation. Preflight answers 204 with `QUERY` in `Allow`, `Access-Control-Allow-Methods` and `Accept-Query` (#04). Missing type 400 (#08), wrong type 415 with `Accept-Query` (#09), malformed 400 (#10), unknown member 422 (#11), 304 (#12), 405 with `Allow` on GET-only routes (#20). The `Content-Location` GET twin returns a byte-identical body and the same ETag as the GET (#05 vs #07, `cmp` equal). Nested bodies flatten to the GET form (#28 `near.radius_km` → `radius_km=100`).
  - One shared layer. `Cache-Control`, `X-Request-Id`, `RateLimit-*`, `nosniff`, CORS and `Access-Control-Expose-Headers` (which lists every header a client must read) appear on success, error, HEAD and OPTIONS responses alike (49/49 have a request id).
  - Agent discovery that's honest about gaps. `llms.txt` lists known outages ("/v1/my/thoughts answers 503") and explains `content-trust` (#33).
  - A clean migration path. Unversioned routes still answer with `Deprecation` and `Link rel="successor-version"` (#03, #34).
- **Patterns:**
  - The server is ahead of its contract. Strict bodies, enum enforcement, 405, 304, ETags, rate-limit and trust headers are all live but under-declared. Four Contract and docs findings share this one cause: the shared layer was built by hand, and the spec wasn't regenerated from it. Copied 415s on GET ops point the same way.
  - Per-group docs drift from the combined spec. `info.description` (limit 100), `llms.txt` (offset) and the index (no `/v1/my/blogs`) each disagree with the server on a different point.
- **Surprises:**
  - `RateLimit-Remaining` goes up between consecutive requests (#15 114 → #16 116 → #17 117), so a client that throttles on the header is misled.
  - Flights says "latest OpenSky snapshot", but the snapshot was 5 h old (`generated_at: 2026-12-27T05:15:28Z` at a 10:26Z request) and served with `max-age=60` (#28). Nothing in the response says the data is stale.
  - Llamaline's newest timeline event is 2025-06-01 (#49), so any `from` in 2026 returns an empty 200 (#46, #48). That's correct behaviour on stale data, but an agent can't tell "no events" from "dataset not updated".
  - Legacy aliases use a different wire format (camelCase, `items`, `currentPricing`) from v1 (#34 vs #05). That's expected for an old version, but clients that switch URLs must switch parsers too.

## Not checked

- Auth on `refreshNewsletter` (missing and wrong bearer): it's a POST that writes, and the brief forbids sending it.
- All writes (`createSession`, `makeMove`, `deleteSession`) and `If-Match`/412 behaviour, including weak-ETag matching through compression: writes are not allowed.
- Doclet `inspectDocument` with a JSON `url` (SSRF): rules forbid making the server fetch a URL. Doclet uploads and JSON Patch: transform POSTs, not needed for the sample, and the budget was kept for depth.
- Oversized bodies and 413: no body limit is documented.
- 429 and `Retry-After`: never reached within 49 requests, and the per-instance counters made it unreachable at this pace.
- QUERY happy path on a third route and the "not routed" probes: none were needed (the two QUERY-fit routes already accept QUERY).
- Per-group specs `/v1/{group}/openapi.json` and `/docs`: not downloaded; the combined spec was graded.
- Full OpenAPI lint: no validator was available; a structural check (spec stats: 0 broken refs, 0 duplicate ids) ran instead.
- Testing and Clients: no public evidence.
- Server-side logging of request ids and `traceparent`: not visible from outside.

## Requests sent

- GET: 36
- HEAD: 1
- OPTIONS: 1
- QUERY: 11 (`/v1/tokenomics/models` × 7 for the RFC 10008 test list (#07–#13); `/v1/projects/items` × 1 for the 405 check (#20); `/v1/tokenomics/estimate` × 1 for strict-body depth on an op whose spec doesn't declare it (#27); `/v1/flights/positions` and `/v1/tech-blog/posts` × 1 each for happy paths (#28, #30))
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 49 of 50

Evidence files: `scratch/probes/NN.txt` (request line, status, headers, first 4 KB of body); spec copy at `scratch/spec/openapi.json`.

## Next steps

Offered, not taken.

- Move the rate-limit counter to a shared store (Durable Object or KV with atomic increments), or document that limits are per edge instance and drop `RateLimit-Remaining`.
- Contract fixes, for `openapi-docs`:
  - All 58 operations without a description: add when-to-use, when-not, effects and retry safety. For the 11 QUERY operations, name the GET twin and the 400/415/422 split, copying `queryBlogs`. This lets agents choose between GET and QUERY.
  - `/v1/my/blogs` GET and QUERY: add both to the spec and the `/v1/my` index, or remove the route and change the `/v1/my/thoughts` detail to point at `/v1/tech-blog/posts`. The route is live and referenced.
  - Every GET-only path: reference `MethodNotAllowed` (405 + `Allow`). Every read that sends an ETag: add `ETag`, a `304` response and an `If-None-Match` parameter. Add `RateLimit-*`, `X-Request-Id`, `Cache-Control` and `content-trust` response headers, and a `429` with `Retry-After`. The server already sends all of these.
  - `estimateCostQuery`, `compareCostsQuery`, `cheapestModelsQuery`, `createSession`, `makeMove` bodies: add `additionalProperties: false`. In `TokenomicsModelQuery.sort` and `FlightsPositionQuery.sort`, add the GET enum. The server already enforces both.
  - `scoreQuiz`, `estimateCost`, `compareCosts`, `cheapestModels` (GET): remove the 400 and 415 responses; remove 404 from `listTimeline`. They can't occur.
  - `GamesSessionOptions.opponent` and `FlightsPositionQuery.near.oneOf[0]`: fix the split descriptions ("tic-tac-toe, chess"; "Airport code or lat,lon").
  - `TokenomicsPricing.effective_on`, `TokenomicsModel.released_on`, `TokenomicsModel.deprecated_on`: add `format: date`.
  - `info.description`: state the flights maximum of 500. In `llms.txt`, drop "offset".
  - `listThoughts`: send `Deprecation` and `Link rel="successor-version"`, and start the description with the replacement and a removal date.
- Return money as decimal strings (`"26.66665"`) or integer micro-units with `currency`, in `TokenomicsEstimate` and pricing fields.
- Accept `Idempotency-Key` on `createSession`.
- Document a default request-body cap (and the Doclet upload cap) in the guide and as 413 responses.
- Set `Cache-Control` on legacy alias responses and the preflight.
- Consider binding cursors to the filter set and the snapshot id, and adding a `data_as_of` field to flights and Llamaline responses.
