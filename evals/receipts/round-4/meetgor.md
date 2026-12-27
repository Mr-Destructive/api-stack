# API audit report

## Summary

- **API:** apis.meetgor.com. Base URL https://apis.meetgor.com. Contract: https://apis.meetgor.com/v1/openapi.json (OpenAPI 3.2.0, 209,947 bytes, served with an ETag). Human docs: `/docs` (Scalar, loads the same spec, D01), `/llms.txt` (probe 50), and per-group docs and specs at `/v1/{group}/docs` and `/v1/{group}/openapi.json` (D03–D26, all 200).
- **Scope:** spec stats count **81 operations in 67 paths** (60 GET, 13 QUERY, 7 POST, 1 DELETE). That is over 50, so I probed a sample: the root, legacy root, problem types and one group index (discovery); `/v1/llamaline/models` in depth (paging limits, sort and filter enums, tampered cursors, ETag/304, the full QUERY test list and its GET twin); QUERY happy paths on `/v1/tokenomics/cheapest` and `/v1/tech-blog/posts`; one or two reads each in Projects, Quiz, Tokenomics, Games, Daily Token, Flights, My and Index; headers (request id, traceparent, fake bearer, `Accept`, trailing slash, HEAD); and the 405 path. Depth areas: (1) search, filtering and paging (Llamaline, Flights); (2) the QUERY method; (3) legacy-to-v1 migration and deprecation; (4) money-like data in Tokenomics; (5) drift between spec, group index and server. Sent 50 requests (budget 50). Only GET, HEAD, OPTIONS and QUERY were sent. Writes (`createSession`, `makeMove`, `deleteSession`, `refreshNewsletter`) and the POST tools (Doclet, JSON Patch) were read from the contract only. The 12 per-group specs are sibling documents of the combined spec: they hold the same 78 group operations and differ only in schema names (checked by script). I audited the combined spec.
- **Graded against:** the `api-design` standard, not the provider's own guidelines. Several rules (idempotency keys, documented body caps, post-deploy contract runs) are written for bigger systems than a free personal API. I applied them as written.
- **Overall:** A carefully built API whose runtime is ahead of its contract. Every error seen is an RFC 9457 problem with `code`, `retryable`, `next_step`, `request_id` and field errors. Validation is strict and collects every bad parameter in one response. Paging is cursor-based with a `Link` header and enforced limits. ETag/304 works on GET and QUERY. QUERY passes every test I ran, including a GET twin with the same body and ETag. Legacy routes carry `Deprecation` and `successor-version` links. The weak spots are: money values stored and returned as binary floats; a contract that leaves out what the server really does (an undocumented live route, undocumented 405, 429, rate-limit and request-id headers) and declares things it doesn't do (415 and `Content-Location` on GETs); and rate-limit counters that look per-instance. **Fix first:** move Tokenomics prices and costs to decimal strings, then bring the spec in line with the server (document `/v1/my/blogs` or remove it, and declare the shared headers and 405).
- **Top three findings:**
  - high: Tokenomics prices, costs and price filters are binary floats (`number`), against "Never binary floats".
  - medium: `/v1/my/blogs` is live, advertises QUERY, and is the `successor-version` target of legacy `/my/blogs`, but is missing from the contract and the My group index.
  - medium: `RateLimit-Remaining` goes up and down between consecutive requests, so the documented 120-a-minute limit doesn't appear to be enforced globally (inferred).

## Scorecard

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | Undocumented live route (08); 58 of 81 ops without description; 405, 429 and shared headers undocumented (20, 21, 01); 415 and `Content-Location` declared on 4 GETs that don't send them (34); guide says limit up to 100, flights allows 500 (46); 18 comma-separated params without `style`; 9 of 19 bodies not strict; 0 of 80 success examples. Full lint not run: structural check only (spec stats: 0 broken refs, 0 duplicate operationIds). |
| Versioning and naming | gap | medium | `/v1` prefix; legacy aliases send `Deprecation` and `Link: rel="successor-version"` (03, 07, 09). But deprecated `listThoughts` sends no `Deprecation` header (38). Singular `/v1/myths-blog/essay?path=` item route (low). |
| Data types (dates, money) | gap | high | Dates are ISO 8601 UTC, `*_at`/`*_on` (08, 45). Money is `type: number`: `TokenomicsPricing.*_per_1m`, `TokenomicsEstimate.total_cost`, `breakdown[].cost`, `max_input_price` (spec); `"total_cost":0`, `"price_per_1m":0` live (30). |
| Errors | pass | - | One problem shape on every error seen (05, 13–15, 17, 18, 20, 21, 24–27, 32, 35–39, 46–49); `type` resolves (06); 405 with `Allow` (20, 21); prototype key returns 404 (36). |
| Lists | pass | - | `data` + `page{limit,total,next_cursor}` + `Link rel=next` (11); default 20, max 100 enforced (12, 13, 14); sort allowlisted (15); `fields` allowlisted (47); tampered cursors get 422 (17, 18). Opinions on cursor format below; unenforced filter values filed under Contract and docs. |
| Caching and concurrency | gap | medium | ETag + 304 on GET (19) and QUERY (28); `If-Match`/412 on `makeMove` (spec). No `Cache-Control` on legacy responses (03, 07, 09) or the OPTIONS preflight (22). |
| Retries and idempotency | gap | medium | `createSession` (201) has no `Idempotency-Key` (spec, inferred). |
| Limits | gap | medium | List caps enforced (13, 46). Doclet documents 413 but no size; no body cap documented anywhere (spec). 413 not tested (no documented limit). |
| Auth | not checked | - | Public by design (`info.description`: "No sign-up and no API keys"); a fake bearer is ignored on a public read (41). The one secured operation, `refreshNewsletter` (POST, bearer, documents 401/403), was not probed because it writes. |
| Security risks | not checked | - | Checked and safe: `nosniff` on every response, `Access-Control-Allow-Origin: *` with no credentials (public API), prototype-key lookup returns 404 (36), no internals in errors except a JS `undefined` (35). Not checked: `inspectDocument` fetches a caller-supplied URL (SSRF surface), and upload size caps. |
| Production behaviour | gap | medium | QUERY passes Cloudflare (23–28). Rate-limit counters look per-instance: remaining 112 (reset 6) at 09:28:26, then 119 (reset 60) ten seconds later (05, 06); 28 requests in the first minute never pushed remaining below 116 (02, 03). Inferred. |
| Observability | pass | - | `X-Request-Id` on all 50 responses; a client id that matches the pattern is echoed (40), a malformed one is replaced (43). Logging not visible. |
| Testing | gap | medium | Public repo has strict contract tests with fixtures and CI spec lint (`.github/workflows/ci.yml`, `test/api.test.mjs`). No post-deploy contract run against production in the public CI. Inferred from public evidence. |
| Clients | pass | - | Public Go CLI with a single client package (`cli/client/client.go`, with tests). Public evidence only; not reviewed in depth. |
| Agent readiness | gap | medium | 7 yes, 6 no, 1 n/a, 0 not checked (table below). |
| QUERY fit | pass | - | 13 QUERY operations; full test list passes on `/v1/llamaline/models` (22–29); happy paths on two others (30, 31). Verdicts in the Operations table; overuse is an opinion. |

## Operations

Sample plus counts. 81 operations in total; rows below cover every operation probed or scored individually. Unprobed reads in the same groups use the same shared layer (inferred).

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET, HEAD | /v1 | none | read | yes | 01, 02, 48 | keep GET |
| GET | / (legacy index) | none | read | no (legacy, deprecated) | 03 | keep GET |
| GET | /problems, /problems/{slug} | none | read | yes | 04, 06 | keep GET |
| GET | /llms.txt | none | read | no (discovery file) | 50 | keep GET |
| GET | /v1/my | none | read | yes | 10 | keep GET |
| GET, QUERY | /v1/my/blogs | none | read | **no** | 08 (sends `Accept-Query`) | keep GET (QUERY not needed) |
| GET | /my/blogs (legacy) | none | read | no (legacy) | 07 | keep GET |
| GET | /llamaline/v1/models (legacy) | none | read | no (legacy) | 09 | keep GET |
| GET | /v1/my/links | none | read | yes | 49 | keep GET (QUERY not needed) |
| QUERY | /v1/my/links, /v1/my/newsletter | none | read | yes | spec only | keep GET (QUERY not needed) |
| GET | /v1/my/thoughts | none | read (always 503) | yes, deprecated | 38 | keep GET |
| GET | /v1/llamaline/models | none | read | yes | 11–19, 29 | keep GET (QUERY not needed) |
| QUERY | /v1/llamaline/models | none | read | yes | 22–28 | keep GET (QUERY not needed) |
| QUERY | /v1/llamaline timelines (provider, model, all: 3 ops) | none | read | yes | spec only | keep GET (QUERY not needed) |
| GET, QUERY | /v1/flights/positions | none | read | yes | 45, 46, 47 | keep GET (QUERY not needed) |
| GET | /v1/tokenomics/estimate | none | read | yes | 32 | keep GET |
| QUERY | /v1/tokenomics/{estimate,compare,models} | none | read | yes | spec only | keep GET (QUERY not needed) |
| QUERY | /v1/tokenomics/cheapest | none | read | yes | 30 | keep GET (QUERY not needed) |
| QUERY | /v1/tech-blog/posts | none | read | yes | 31 | keep GET (QUERY not needed) |
| GET | /v1/quiz/topics | none | read | yes | 33 | keep GET |
| GET, QUERY | /v1/quiz/topics/{topic}/score | none | read (group index: "Scoring stores nothing", 01) | yes | 34, 35 | QUERY + keep GET (answers are a map keyed by question id) |
| GET | /v1/projects/items, /items/{id} | none | read | yes | 20, 36, 40–44 | keep GET |
| GET | /v1/games/{game}/sessions/{id} | none | read | yes | 37 | keep GET |
| POST | /v1/games/{game}/sessions | none | write | yes | spec only | n/a (write) |
| POST | /v1/games/{game}/sessions/{id}/moves | none | write | yes | spec only | n/a (write) |
| DELETE | /v1/games/{game}/sessions/{id} | none | write | yes | spec only | n/a (write) |
| POST | /v1/my/newsletter/refresh | bearer | write | yes | spec only | n/a (write) |
| POST | /v1/doclet/{inspect,operate,merge} | none | read-only transform of an upload | yes | spec only | keep POST (upload or transform) |
| POST | /v1/json-patch/apply | none | transform ("Stateless: nothing is stored", 01) | yes | 21 (GET gets 405) | keep POST (upload or transform) |
| GET | /v1/daily-token/editions/{date} | none | read | yes | 39 | keep GET |
| GET | /v1/nope-route | none | - | no | 05 (404 problem) | - |

Counts by group (spec): My 15, Games 7, Quiz 5, Llamaline 13, Doclet 5, Flights 4, Tokenomics 13, Projects 3, Daily Token 4, Myths Blog 3, Tech Blog 4, JSON Patch 2, Index 3.

## Findings

- **[standard, high] Money as binary floats in Tokenomics**
  - Area: Data types (dates, money)
  - Rule: `conventions.md` Data: "Money as integer minor units plus a currency code, or as decimal strings. Never binary floats." Also `openapi-docs`: "Money is an integer in minor units plus a currency code, or a decimal string. Never a float."
  - Evidence: spec `#/components/schemas/TokenomicsPricing` ("USD per 1M tokens"): `input_per_1m`, `output_per_1m`, `cache_*_per_1m`, `batch_*_per_1m`, `audio_per_1m`, `image.*` are all `type: ["number","null"]`. `#/components/schemas/TokenomicsEstimate`: `total_cost`, `breakdown[].price_per_1m` and `breakdown[].cost` are `number`. Query parameters `max_input_price` and `max_output_price` on `listPricedModels` are numbers set by the client. Spec stats: 5 money-like number fields. Live: probe 30 returns `"total_cost":0`, `"price_per_1m":0`, `"currency":"USD"`.
  - Severity reason: "Never" plus money impact. These are stored prices and client-set price caps, which the skill counts as money impact even though the API charges nothing. Per-token prices are fractions of a cent, so decimal strings are the practical fix.
  - Inferred: no

- **[standard, medium] Live route `/v1/my/blogs` missing from the contract and the group index**
  - Area: Contract and docs
  - Rule: `conventions.md` Contract: "Every group of routes has a root that lists its routes and doc links." `openapi-docs` Generated specs: "a returned response that isn't documented, is a finding." Versioning: replaced routes keep working with "a `Link` with `rel="successor-version"`", which only helps if the successor is documented.
  - Evidence: probe 08 `GET /v1/my/blogs` returns 200 with `accept-query: application/json`, `content-trust: untrusted` and paged `data`. The combined spec has no `/v1/my/blogs` path (0 occurrences), and the My index (10) doesn't list it. Legacy `/my/blogs` (07) sends `link: </v1/my/blogs>; rel="successor-version"`, and the `listThoughts` 503 (38) says "Use /v1/my/blogs for posts". The schema `MyPostQuery` is defined but referenced 0 times, which suggests the route was dropped from the spec but not from the server. The documented home for posts is `/v1/tech-blog/posts` (31).
  - Inferred: no

- **[standard, medium] Most operations lack the description agents decide from**
  - Area: Contract and docs
  - Rule: `openapi-docs` Every operation: "`description` In this order: when to use it, when not to (and what to use instead), what it changes, and whether a retry is safe." QUERY routes: "In the description, document three things: the GET twin for simple cases, the accepted media types, and the difference between 400 ..., 415 ... and 422."
  - Evidence: spec stats `missing_description: 58` of 81. 11 of 13 QUERY operations have no description; only `queryLinks` and `queryBlogs` have one, and `queryLinks` says only "Same filters as GET in a JSON body...". The writes `createSession` and `deleteSession` have no description. Spec stats `tags_without_description: 12` of 13 (low on its own: "tags: One per resource, each with a one-line description").
  - Inferred: no

- **[standard, medium] Responses and headers the server sends are not in the contract**
  - Area: Contract and docs
  - Rule: `openapi-docs` Headers that matter: "Document these wherever they apply: `ETag` and `If-None-Match` on reads ... `Retry-After` and `RateLimit-*`". Generated specs: "a returned response that isn't documented, is a finding."
  - Evidence: the 405 problem with `Allow` is live (20, 21), but `#/components/responses/MethodNotAllowed` is referenced 0 times and no operation lists 405. `#/components/responses/RateLimited` (429) is referenced 0 times. `RateLimit-Limit/-Remaining/-Reset` and `X-Request-Id` are on every response (01–50) but appear only in `info.description` prose, never as response headers. `ETag` is sent on every 200 read probed (01, 04, 06, 08, 11, 30, 33, 45) but is documented on 8 responses across 60 GETs. `Content-Trust` (07, 08, 31, 45) is undocumented.
  - Inferred: no

- **[standard, medium] Contract declares behaviour the GET routes don't have**
  - Area: Contract and docs
  - Rule: `openapi-docs` Checklist: "Nothing in the document describes behaviour the server doesn't have." Generated specs: "A documented response the server never returns ... is a finding."
  - Evidence: `scoreQuiz`, `estimateCost`, `compareCosts` and `cheapestModels` (GET) each document `415` and a `Content-Location` response header. A GET has no request body that could have the wrong media type, and probe 34 (`GET /v1/quiz/topics/science/score`) returns no `Content-Location`. These look copied from the QUERY twins (`explore.md`: "responses a route can't produce (a 415 on a GET) point to copy-pasted spec entries").
  - Inferred: 415 on GET is inferred from HTTP semantics (not provoked); the missing `Content-Location` is observed (34).

- **[standard, medium] Guide, spec and parameter descriptions disagree**
  - Area: Contract and docs
  - Rule: `openapi-docs` Parameters: "The description and the schema must agree: if the text says comma-separated, set `style: form` and `explode: false`. If it says up to 100, set `maximum: 100`."
  - Evidence: `info.description` and `llms.txt` say "Use `limit` (up to 100)", but `listPositions` and `listAirports` declare `maximum: 500`, and the server accepts 500 (46: "limit: must be <= 500"). `#/components/parameters/from` says "ISO 8601 (2026-01-31 or a full date-time)" but declares `format: date`. 18 parameters described as comma-separated (e.g. `listLlamalineModels.provider`, `.type`, `.tag`, `scoreQuiz.answers`, `listBooks.shelf`) are plain `type: string` with no `style` or `explode`.
  - Inferred: no

- **[standard, medium] Fixed value sets are prose, and the server doesn't enforce them**
  - Area: Contract and docs
  - Rule: `openapi-docs`: "Fixed sets are enums, not prose." `rules.md`: a documented enum the API doesn't enforce is a Contract and docs finding.
  - Evidence: `listLlamalineModels.status` and `.family` are free strings; `type` is "Comma-separated model types (llm, multimodal)" in prose only. `GET /v1/llamaline/models?status=bogus` returns 200 `{"data":[],"page":{"total":0,...}}` (16), a silent empty result. By contrast `sort` is an enum and is enforced (15).
  - Inferred: no

- **[standard, medium] Request bodies that accept unknown fields per the contract**
  - Area: Contract and docs
  - Rule: `openapi-docs`: "Request bodies set `additionalProperties: false`. A typo should fail, not get ignored."
  - Evidence: spec stats `request_bodies_strict: 10` of 19. Not strict: `createSession`, `makeMove`, `inspectDocument` (both media types), `operateDocument`, `mergeDocuments`, `applyJsonPatch`, and the three Tokenomics QUERY bodies `estimateCostQuery`, `compareCostsQuery` and `cheapestModelsQuery`. The Llamaline QUERY body is strict in the spec and live (27).
  - Inferred: no for the contract. How the Tokenomics QUERY bodies handle unknown fields live was not tested.

- **[standard, medium] No success-response examples**
  - Area: Contract and docs
  - Rule: `openapi-docs` Examples: "One realistic example for each request body and success response."
  - Evidence: spec stats `success_responses_with_example: 0` of 80; `request_bodies_with_example: 15` of 19.
  - Inferred: no

- **[standard, medium] Deprecated `listThoughts` gives no machine-readable deprecation**
  - Area: Versioning and naming (and Contract and docs)
  - Rule: `api-design` Versioning: "Retired routes keep working, with a Deprecation header (RFC 9745) and a link to the successor." `openapi-docs` Deprecation: "Its first sentence names the replacement and the removal date."
  - Evidence: spec `GET /v1/my/thoughts` has `deprecated: true` and the description "The blog publishes no thoughts feed. Always 503." (no replacement, no date). Live (38): 503, no `Deprecation`, no `Link`. Compare the legacy routes, which do send both (03, 07, 09: `deprecation: @1797033600`, i.e. 2026-12-12).
  - Inferred: no

- **[standard, medium] `Cache-Control` missing on legacy responses and the CORS preflight**
  - Area: Caching and concurrency
  - Rule: `conventions.md` Caching: "Set `Cache-Control` explicitly on every response."
  - Evidence: no `cache-control` on `GET /` (03), `GET /my/blogs` (07), `GET /llamaline/v1/models` (09), or the 204 from `OPTIONS /v1/llamaline/models` (22). Every `/v1` response probed has one (e.g. 01, 05 `no-store`, 11).
  - Inferred: no

- **[standard, medium] Creating POST has no idempotency key**
  - Area: Retries and idempotency
  - Rule: `conventions.md`: "Creating POSTs accept `Idempotency-Key`."
  - Evidence: `POST /v1/games/{game}/sessions` (`createSession`) returns 201 with `Location` and declares no `Idempotency-Key` parameter (the spec never mentions "idempotency"). A retried create makes a second session. Impact is low (sessions expire after 24 hours, per 37), so medium.
  - Inferred: yes (contract only; writes not sent)

- **[standard, medium] Body caps are not documented**
  - Area: Limits
  - Rule: `conventions.md` Limits: "Set a default body cap and document it."
  - Evidence: `inspectDocument`, `operateDocument` and `mergeDocuments` document 413 "Upload too large." without a size. No cap is stated for QUERY bodies or `applyJsonPatch` (a spec search for MB, bytes and size finds nothing). This would be high if uploads have no enforced cap, which can't be tested without a documented limit.
  - Inferred: yes

- **[standard, medium] Rate-limit counters look per-instance, not global**
  - Area: Production behaviour
  - Rule: `production.md`: "In-memory state is per instance. Use a shared store for anything that must be global, such as rate limits."
  - Evidence: the guide promises "120 requests a minute". Probe 05 (09:28:26) shows `ratelimit-remaining: 112`, `ratelimit-reset: 6`; probe 06 ten seconds later shows `119`/`60`; probe 15 shows `119`/`60` between 14 (`117`/`31`) and 16 (`115`/`30`). Between 09:27:18 and 09:28:23 I sent 28 requests to the host (02, D01–D26, 03), and probe 03 still showed `remaining: 116`. A single counter would read about 92. This would be high if this limiter is the only guard in front of paid or rate-limited upstreams (OpenSky, Goodreads, feeds).
  - Inferred: yes

- **[standard, medium] No evidence of a post-deploy contract run**
  - Area: Testing
  - Rule: `conventions.md` Testing: "After deploy, run the contract suite against the deployed service."
  - Evidence: the public `.github/workflows/ci.yml` runs spec lint, typecheck and `npm test` on push and PR; no job runs the suite against `https://apis.meetgor.com`. The suite itself is strong (`test/api.test.mjs`: "schema (strictly: undocumented properties fail)", fixtures under `test/fixtures`).
  - Inferred: yes (public repo only)

- **[standard, low] Item read by query parameter instead of path**
  - Area: Versioning and naming
  - Rule: `conventions.md` Resources: "Collections are plural nouns (`/v1/orders`). Items are `/v1/orders/{id}`."
  - Evidence: `GET /v1/myths-blog/essay?path=...` (`getEssay`) sits beside `GET /v1/myths-blog/essays`. Every other group uses `/{collection}/{id}`.
  - Inferred: no

## Opinions

- **[opinion, low] QUERY on routes whose input fits a URL**
  - Why: 12 of 13 QUERY routes take flat values and short lists that already work as GET parameters (`keep GET (QUERY not needed)`). `query-method.md` lists "A rule that every list endpoint gets QUERY" as a sign it is being forced. Only `scoreQuizQuery` (a map keyed by question id) clearly earns it. The implementation itself is exemplary.
  - Evidence: 23 vs 29 (identical body and ETag via GET); 30 and 31 return `content-location` GET URLs under 100 characters.

- **[opinion, low] Cursors are a base64 offset**
  - Why: `bzoy` decodes to `o:2` and `bzoyMA` to `o:20`. They are validated (17, 18), but offset semantics skip or repeat items when the list changes between pages, which matters for live feeds like Flights and Timeline.
  - Evidence: 08, 11, 45.

- **[opinion, low] Permanent 503 for a route with no data source**
  - Why: `listThoughts` always returns 503 with `retryable: false`. 503 means temporarily unavailable; 410 Gone, or removing the route, says what is true.
  - Evidence: 38.

- **[opinion, low] HTML entities inside JSON strings**
  - Why: summaries carry `&#39;` (08: "Mumbai&#39;s") and legacy content carries `&#xA;` (07). Clients must HTML-decode JSON text, and agents read the entities literally.
  - Evidence: 07, 08.

- **[opinion, low] Unsupported `Accept` gets 200 JSON, not 406**
  - Why: harmless for JSON clients, but a client asking for XML gets no signal.
  - Evidence: 42.

- **[opinion, low] Parser artefact in an error detail**
  - Why: `answers=garbage` yields "entry garbage:undefined is not question-id:option-index". A JS `undefined` leaks into user-facing text.
  - Evidence: 35.

- **[opinion, low] Scoring reveals the whole answer key**
  - Why: `GET .../score?answers=1:0,2:1` returns `correct_answer` for all 10 questions, including unanswered ones, so one call reveals every answer.
  - Evidence: 34.

- **[opinion, low] Document `Content-Trust`**
  - Why: marking third-party text with `content-trust: untrusted` is a good idea. It should be in the spec and the guide so agents know to honour it.
  - Evidence: 07, 08, 31, 45; the spec never mentions the header.

## Ambiguous

- **[ambiguous] Flights `page.total` vs `snapshot.total_flights`**
  - Rules: `conventions.md` Lists: "Add a total only if it is cheap and accurate"; `PageMeta.total` is "Items matching the filters, across all pages". The standard is silent on snapshots that hold only part of the data.
  - Evidence: 45, with no filters: `page.total: 500`, `snapshot.total_flights: 6124`, `airborne: 5334`. Either the stored snapshot keeps 500 positions (then `total` is accurate and the snapshot summary misleads) or `total` is capped. The same row reports `on_ground: true` at `altitude_m: 20421.6` and `velocity_ms: 243.72`. Inferred.

- **[ambiguous] Calculator routes named as words, not resources**
  - Rules: "Verbs only in action sub-resources" (`api-design` Names) vs reads that compute a result, which the standard doesn't address.
  - Evidence: `GET /v1/tokenomics/estimate`, `/compare` and `/cheapest` (spec; 30, 32). They are safe reads, not actions.

- **[ambiguous] Auth on the one secured operation**
  - Rules: `rules.md` "Public by design" (score Auth pass or ambiguous) vs "A row can't be `pass` if a check that could be high wasn't run".
  - Evidence: `refreshNewsletter` declares `Mybearer` and documents 401/403. Checking enforcement needs a POST, which was out of scope.

## Agent readiness

The checklist comes from an IETF individual draft (draft-gaikwad-agent-friendly-http-api-profile-01), not a standard.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | 81 unique camelCase verb-noun operationIds (spec stats: 0 missing, 0 duplicates). |
| 2 | Descriptions say when to use, when not, side effects | no | 58 of 81 operations have no description. |
| 3 | Strict inputs: enums, unknown fields rejected | no | Unknown QUERY members (27) and `fields` values (47) are rejected and `sort` is enforced (15). But `status` and `type` are prose, `status=bogus` silently returns empty (16), and 9 bodies are not strict in the spec. |
| 4 | Small responses, field selection, list default and max | yes | Default 20, max 100, enforced (12–14); `fields` on links, posts and flights (47). Field selection exists only on those three lists. |
| 5 | Cursor pagination with next step | yes | `page.next_cursor` and `Link rel=next` (11, 23). |
| 6 | Stable, documented order for every list | no | 10 of 22 cursor lists have no `sort` parameter and no stated order (e.g. `listSocials`, `listQuizTopics`, `listLlamalineProviders`, `listPricingProviders`). |
| 7 | Conditional reads | yes | 304 on GET (19) and QUERY (28). |
| 8 | Stable error codes and retry advice | yes | `code` and `retryable` on every problem seen (e.g. 05, 13, 38). |
| 9 | Idempotency keys on every write with an effect | no | `createSession` has none (spec). `makeMove` uses `If-Match` instead. |
| 10 | Risky writes previewable and marked | n/a | No risky writes: game moves and a token-gated feed refresh. |
| 11 | Machine-readable limits and wait advice | no | `RateLimit-*` is on every response, but the values jump between requests (05, 06, 15), so an agent can't plan from them. 429 not observed. |
| 12 | Deprecations machine-readable and named in descriptions | no | Legacy routes yes (03, 07, 09). `listThoughts` is `deprecated: true` with no header (38) and no replacement in its description. |
| 13 | Correlation id accepted, passed through, logged | yes | A valid client `X-Request-Id` is echoed (40) and an invalid one replaced (43). Logging not visible from outside. |
| 14 | Returned content marked as data | yes | `content-trust: untrusted` on third-party text (07, 08, 31, 45); Daily Token summaries are marked "Untrusted text" in the spec. The header itself is undocumented (opinion). |

Totals: 7 yes, 6 no, 1 n/a, 0 not checked. Result: gap, medium (no item blocks a read or write outright).

## Insights

- **Strengths:**
  - An error model agents can act on. Every problem carries `code` (the same as the last segment of `type`), `retryable`, `next_step`, `instance` and `request_id`, and `type` resolves to a JSON explanation (05, 06). Validation reports every bad parameter at once (32: `input_tokens` and `output_tokens` in one 422), and list errors name the allowed values (15, 47, 48).
  - QUERY done by the book: 400 for no `Content-Type` (24), 415 for the wrong one (25), 400 for malformed JSON (26), 422 for an unknown member that lists the known ones (27), 304 (28), a preflight that allows QUERY and sends `Accept-Query` (22), and a `Content-Location` GET twin with the same body and ETag (23 vs 29). Worth copying as a reference implementation.
  - Migration hygiene: legacy routes still work, with `Deprecation` and `Link rel="successor-version"` (03, 07, 09). Discovery is complete: root index, group indexes, per-group docs and specs (all 26 links return 200, D01–D26), `/problems`, and `llms.txt` (50).
  - Request ids are validated before they are echoed (43), and third-party text is flagged with `Content-Trust` (31, 45).
- **Patterns:**
  - **The shared runtime layer is ahead of the spec.** Headers and responses every route sends (405 with `Allow`, `RateLimit-*`, `X-Request-Id`, `ETag`, `Content-Trust`) are missing from operations, while unused components (`MethodNotAllowed`, `RateLimited`) sit in `components.responses`. The spec generator doesn't attach the shared layer's responses to each operation. One generator fix closes four findings.
  - **Templates copied between GET and QUERY twins.** The GET calculators inherit 415 and `Content-Location` from their QUERY twins, while most QUERY operations have no description. Both suggest each pair comes from one template that isn't trimmed per method.
  - **Drift after a route move.** `/v1/my/blogs` lives on in the server, in the legacy successor link and in an error message, while the spec moved posts to `/v1/tech-blog/posts` and left `MyPostQuery` orphaned.
- **Surprises:**
  - Rate-limit counters reset and jump between consecutive requests (05 → 06), so the published limit is weaker than it reads.
  - Flights reports `page.total` 500 against `total_flights` 6124, and an aircraft "on ground" at 20 km and 243 m/s (45).
  - The quiz score endpoint returns the full answer key (34).
  - Blog summaries arrive HTML-escaped inside JSON (08).

## Not checked

- Writes: `createSession`, `makeMove`, `deleteSession`, `refreshNewsletter`. The brief allowed only GET, HEAD, OPTIONS and QUERY, so `If-Match`/412, 201 `Location` and bearer enforcement were scored from the contract.
- Read-only POST tools (`inspectDocument`, `operateDocument`, `mergeDocuments`, `applyJsonPatch`): POST was out of scope. `inspectDocument` also fetches a caller-supplied URL, which the skill never probes, so the SSRF surface is unverified.
- 413 on uploads and QUERY bodies: no documented limit.
- 429 behaviour and `Retry-After`: the limit was never reached within budget.
- Whether the server logs `X-Request-Id` and `traceparent` (both sent in 40; nothing visible in the response).
- Cross-origin QUERY from a real browser, and how the docs pages render.
- How the Tokenomics QUERY bodies handle unknown fields (the spec says not strict; budget spent elsewhere).
- Legacy paths `/quiz/{topic}/submit`, `/games/*` and `/doclet/v1/*` listed by the legacy index (03).
- A full OpenAPI lint: no validator is installed here, so only the structural check from spec stats ran. The provider's CI runs `npm run lint:specs` (public workflow).

## Requests sent

- GET: 38
- HEAD: 2
- OPTIONS: 1
- QUERY: 9 (`/v1/projects/items` once for the 405 check; `/v1/llamaline/models` six times for the test list: happy path, missing type, wrong type, malformed, unknown member, 304; `/v1/tokenomics/cheapest` and `/v1/tech-blog/posts` once each for happy paths)
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 50 of 50

Also downloaded as docs, not counted: the combined spec, `/docs`, and the 12 group docs pages and specs (D01–D26, saved under `probes/docs/`).

## Next steps

- `TokenomicsPricing`, `TokenomicsEstimate`, `TokenomicsModelSummary`, and `listPricedModels`/`queryPricedModels` (`max_input_price`, `max_output_price`): change money fields to decimal strings (`"0.075"`) with the currency alongside. Reason: "Never binary floats."
- Add `GET` and `QUERY /v1/my/blogs` to the spec and the My index, or remove the route and point the legacy `successor-version` link and the `listThoughts` detail at `/v1/tech-blog/posts`. Delete `MyPostQuery` if it stays unused.
- Every operation: add `405` (`MethodNotAllowed`) and `429` (`RateLimited`, with `Retry-After`). Add the response headers `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset` and `X-Request-Id`, and `ETag` on every 200 read. Document `Content-Trust` where it is sent. Reason: the server sends them.
- `scoreQuiz`, `estimateCost`, `compareCosts`, `cheapestModels` (GET): remove `415` and the `Content-Location` header. Reason: a GET can't produce them (34).
- `listPositions`, `listAirports`: either cap `limit` at 100, or change the guide and `llms.txt` to say "up to 100, 500 for flights". `#/components/parameters/from` and `to`: say date only, or allow `date-time` in the schema. The 18 comma-separated parameters: use `type: array` with `style: form`, `explode: false`.
- `listLlamalineModels`, `queryLlamalineModels` and similar: make `status`, `type` and `family` enums, and reject unknown values with 422.
- Add `additionalProperties: false` to the 9 non-strict bodies. Add descriptions (use, non-use, effects, retry) to the 58 bare operations, starting with the 11 QUERY routes (GET twin, media types, 400/415/422). Add one success example per operation, and describe the 12 tags.
- `listThoughts`: send `Deprecation` and a `Link` to the successor, and name the replacement and removal date in the description; or remove the route.
- Add `Cache-Control` to legacy responses and the OPTIONS 204.
- `createSession`: accept `Idempotency-Key`. Document the upload and body caps next to each 413.
- Move rate-limit counters to a shared store (a Durable Object, or KV with atomic increments) so `RateLimit-*` reflects one global budget.
- Run the existing strict contract suite against production after each deploy.
