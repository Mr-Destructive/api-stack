# API audit report

## Summary

- **API:** apis.meetgor.com, base URL https://apis.meetgor.com, contract at https://apis.meetgor.com/v1/openapi.json (OpenAPI 3.2.0). Human docs: `/docs` (Scalar, loads the same spec), `/llms.txt`, per-group docs at `/v1/{group}/docs`.
- **Scope:** 81 operations in 67 paths (spec stats: 60 GET, 13 QUERY, 7 POST, 1 DELETE). That is more than 50, so I probed a sample: the root and group indexes, one list with full paging, conditional and error tests (`/v1/projects/items`), the full QUERY test list on `/v1/tech-blog/posts`, happy-path QUERY on two more routes (`/v1/tokenomics/compare`, `/v1/llamaline/models`), and one or two reads in the My, Games, Tokenomics, Daily Token, Flights and Projects groups, plus legacy and discovery paths. That is 48 requests. The Quiz, Doclet, Myths Blog and JSON Patch groups were read from the spec only. No POST, PUT, PATCH or DELETE was sent: the brief allowed only GET, HEAD, OPTIONS and QUERY. Writes and the read-only POST transforms were scored from the contract. The host also serves one spec per group at `/v1/{group}/openapi.json` (probe 47). I audited the combined spec the user named, and checked the My group spec only to see whether it lists `/v1/my/blogs`.
- **Graded against:** the `api-design` standard, not the provider's own guidelines. The standard was written for larger systems than a free personal API, and some rules (idempotency keys, body-cap documentation) read heavier here.
- **Overall:** A carefully built API. It returns RFC 9457 problems with `code`, `retryable` and `next_step`, precise 400/404/405/415/422 codes with `Allow`, strict validation of unknown parameters and QUERY members, cursor paging with a `Link` header, a maximum page size of 100, weak ETags with 304 on both GET and QUERY, `RateLimit-*` headers, a client `X-Request-Id` accepted only when it matches a pattern, and a QUERY setup that passes every test I ran, including a GET twin with the same body and ETag. The gaps are mostly contract drift: a live route the contract leaves out (`/v1/my/blogs`), docs that disagree with the API, and headers the docs promise but the spec doesn't declare. Fix the contract first: document `/v1/my/blogs` (or remove it) and make `llms.txt` match the API.
- **Top three findings:**
  1. medium: the live route `/v1/my/blogs` (GET, advertises QUERY) is in neither the combined spec nor the My group spec, yet a 503 error sends clients to it.
  2. medium: Tokenomics money values (prices, `total_cost`, `cost`) are JSON binary floats.
  3. medium: the rate-limit counter looks per-instance. `RateLimit-Remaining` resets to 119 between consecutive requests (inferred).

## Scorecard

| Area | Result | Severity if gap or missing | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | Undocumented `/v1/my/blogs` (27). `llms.txt` claims offset paging, but the API rejects `offset` (39, 42). Docs promise `RateLimit-*`, `X-Request-Id` and `Cache-Control`, but the spec declares none of them. 405 and 429 responses are defined but used by no operation. 58 of 81 operations have no description. 0 of 80 success responses have an example. 12 of 13 tags have no description. A full OpenAPI 3.2 lint did not run (no validator available); only `spec_stats.py` and structural checks ran, with 0 unresolved `$ref`s. |
| Versioning and naming | gap | low | `/v1` prefix, snake_case, plural collections. Legacy paths send `Deprecation` and `Link rel="successor-version"` (02, 37). Naming: `GET /v1/myths-blog/essay?path=` is a singular item route keyed by a query string; `/v1/tokenomics/estimate`, `/compare` and `/cheapest` use verbs outside action sub-resources. |
| Data types (dates, money) | gap | medium | Timestamps are ISO 8601 UTC with `*_at`, dates use `*_on` (23, 45). Money is a binary float: `"input_per_1m":2.5`, `"total_cost":3.5` (22, 32), spec `TokenomicsPricing` and `TokenomicsEstimate` use `type: number`. |
| Errors | gap | low | Problem+json everywhere with `type`, `code`, `retryable`, `next_step`, `request_id`, `errors[]` (07–13, 16–19). `type` URIs resolve (26). 405 includes `Allow` (13). Gap: GET on the POST-only `/v1/my/newsletter/refresh` returns 404 "No newsletter issue with slug refresh" instead of 405 (24). |
| Lists | pass | | Default 20 (03), max 100 with 422 above it (07), `Link rel="next"` and `page.next_cursor` (06). Tampered cursors get 422 (08, 09). Sort is allowlisted (28). Unknown parameters get 422 (30, 42). `total` is included. |
| Caching and concurrency | gap | medium | ETag and 304 on GET (04) and QUERY (20). HEAD matches GET with no body (05, 41). `makeMove` takes `If-Match` with 412 (spec). Gap: no `Cache-Control` on the legacy root `/` (02) or on the OPTIONS 204 (14). |
| Retries and idempotency | gap | medium | `POST /v1/games/{game}/sessions` creates a session (201), but the spec declares no `Idempotency-Key` (no `idempotency` anywhere in the spec). Not probed: POST was outside the brief. |
| Limits | gap | medium | Page max 100 (07), date range capped at 31 days (34), `RateLimit-*` on every response. Gaps: no default body cap documented for JSON/QUERY bodies (only the Doclet uploads list 413). The rate-limit counter looks per-instance (`ratelimit-remaining: 118` then `119` with `reset: 60` on the next request: 10→11, 16→17, 19→20; inferred). |
| Auth | pass | | Public by design ("No sign-up and no API keys", `info.description`). Only `POST /v1/my/newsletter/refresh` declares bearer auth. Enforcement on it is not checked (POST not allowed). |
| Security risks | pass | | Prototype-named keys return 404 (`constructor` in 11, `__proto__` in 44). CORS `*` with no credentials on a public API (14). `X-Content-Type-Options: nosniff`. Errors leak no internals. SSRF on `doclet/inspect` (caller-supplied `url`) is not checked: see Not checked. |
| Production behaviour | pass | | Cloudflare passes QUERY end to end (15–23). Upstream failures return clear 502/503 problems, not empty successes (25, 37, 46). |
| Observability | pass | | `X-Request-Id` on every response. A client id matching the pattern is echoed (31). A malformed one is replaced (33). |
| Testing | not checked | | No access to the provider's test suite or CI. No public conformance results found. |
| Clients | not checked | | No official SDK or CLI is published in the docs or `llms.txt`. |
| Agent readiness | gap | medium | 8 yes, 1 n/a, 5 no, 0 not checked (see the Agent readiness table). |
| QUERY fit | pass | | No POST-as-read. 13 QUERY routes are native `query` operations with GET twins. The QUERY reference tests pass on `/v1/tech-blog/posts` (14–21). 413 is not checked. Two routes earn QUERY (quiz scoring takes a map keyed by question id; flights takes nested bbox and range objects). The rest would fit GET (see Opinions). |

## Operations

Evidence numbers refer to files under `scratch/probes/NN.txt`. "spec only" means the operation was read from the contract and not probed.

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET | /v1 | none (public) | read | yes | 01, 41 (HEAD), 43 | keep GET |
| GET | /problems | none (public) | read | yes | spec only | keep GET |
| GET | /problems/{slug} | none (public) | read | yes | 26 | keep GET |
| GET | /v1/my | none (public) | read | yes | 48 | keep GET |
| GET | /v1/my/profile | none (public) | read | yes | spec only | keep GET |
| GET | /v1/my/socials | none (public) | read | yes | spec only | keep GET |
| GET | /v1/my/blogroll | none (public) | read | yes | spec only | keep GET |
| GET | /v1/my/links | none (public) | read | yes | spec only | keep GET |
| QUERY | /v1/my/links | none (public) | read | yes | spec only | keep GET (QUERY not needed) |
| GET | /v1/my/newsletter | none (public) | read | yes | spec only | keep GET |
| QUERY | /v1/my/newsletter | none (public) | read | yes | spec only | keep GET (QUERY not needed) |
| GET | /v1/my/newsletter/stats | none (public) | read | yes | spec only | keep GET |
| POST | /v1/my/newsletter/refresh | bearer (declared) | write | yes | 24 (GET hits {slug} route, 404) | n/a (write) |
| GET | /v1/my/newsletter/{slug} | none (public) | read | yes | spec only | keep GET |
| GET | /v1/my/books | none (public) | read | yes | 46 (502) | keep GET |
| GET | /v1/my/books/shelves | none (public) | read | yes | spec only | keep GET |
| GET | /v1/my/books/reviews | none (public) | read | yes | spec only | keep GET |
| GET | /v1/my/thoughts | none (public) | read | yes | 25 (503, no Deprecation header) | keep GET |
| GET | /v1/games | none (public) | read | yes | spec only | keep GET |
| GET | /v1/games/catalog | none (public) | read | yes | spec only | keep GET |
| GET | /v1/games/{game} | none (public) | read | yes | spec only | keep GET |
| POST | /v1/games/{game}/sessions | none (public) | write | yes | spec only | n/a (write) |
| GET | /v1/games/{game}/sessions/{id} | none (public) | read | yes | 36 | keep GET |
| DELETE | /v1/games/{game}/sessions/{id} | none (public) | write | yes | spec only | n/a (write) |
| POST | /v1/games/{game}/sessions/{id}/moves | none (public) | write | yes | spec only | n/a (write) |
| GET | /v1/quiz | none (public) | read | yes | spec only | keep GET |
| GET | /v1/quiz/topics | none (public) | read | yes | spec only | keep GET |
| GET | /v1/quiz/topics/{topic} | none (public) | read | yes | spec only | keep GET |
| GET | /v1/quiz/topics/{topic}/score | none (public) | read | yes | spec only | QUERY + keep GET (GET twin) |
| QUERY | /v1/quiz/topics/{topic}/score | none (public) | read | yes | spec only | QUERY + keep GET |
| GET | /v1/llamaline | none (public) | read | yes | spec only | keep GET |
| GET | /v1/llamaline/providers | none (public) | read | yes | spec only | keep GET |
| GET | /v1/llamaline/providers/{id} | none (public) | read | yes | spec only | keep GET |
| GET | /v1/llamaline/providers/{id}/timeline | none (public) | read | yes | spec only | keep GET |
| QUERY | /v1/llamaline/providers/{id}/timeline | none (public) | read | yes | spec only | keep GET (QUERY not needed) |
| GET | /v1/llamaline/models | none (public) | read | yes | spec only | keep GET |
| QUERY | /v1/llamaline/models | none (public) | read | yes | 23 | keep GET (QUERY not needed) |
| GET | /v1/llamaline/models/{id} | none (public) | read | yes | spec only | keep GET |
| GET | /v1/llamaline/models/{id}/timeline | none (public) | read | yes | spec only | keep GET |
| QUERY | /v1/llamaline/models/{id}/timeline | none (public) | read | yes | spec only | keep GET (QUERY not needed) |
| GET | /v1/llamaline/timeline | none (public) | read | yes | spec only | keep GET |
| QUERY | /v1/llamaline/timeline | none (public) | read | yes | spec only | keep GET (QUERY not needed) |
| GET | /v1/llamaline/timeline/{id} | none (public) | read | yes | spec only | keep GET |
| GET | /v1/doclet | none (public) | read | yes | spec only | keep GET |
| GET | /v1/doclet/capabilities | none (public) | read | yes | spec only | keep GET |
| POST | /v1/doclet/inspect | none (public) | read-only transform (docs: "Stateless"); JSON form fetches a caller-supplied `url` | yes | spec only (not probed: server-side fetch) | keep POST (upload or transform) |
| POST | /v1/doclet/operate | none (public) | read-only transform (docs: "Stateless") | yes | spec only | keep POST (upload or transform) |
| POST | /v1/doclet/merge | none (public) | read-only transform (docs: "Stateless") | yes | spec only | keep POST (upload or transform) |
| GET | /v1/flights | none (public) | read | yes | spec only | keep GET |
| GET | /v1/flights/positions | none (public) | read | yes | 45 | QUERY + keep GET (GET twin) |
| QUERY | /v1/flights/positions | none (public) | read | yes | spec only | QUERY + keep GET |
| GET | /v1/flights/airports | none (public) | read | yes | spec only | keep GET |
| GET | /v1/tokenomics | none (public) | read | yes | spec only | keep GET |
| GET | /v1/tokenomics/providers | none (public) | read | yes | spec only | keep GET |
| GET | /v1/tokenomics/providers/{id} | none (public) | read | yes | spec only | keep GET |
| GET | /v1/tokenomics/models | none (public) | read | yes | spec only | keep GET |
| QUERY | /v1/tokenomics/models | none (public) | read | yes | spec only | keep GET (QUERY not needed) |
| GET | /v1/tokenomics/models/{id} | none (public) | read | yes | 44 | keep GET |
| GET | /v1/tokenomics/models/{id}/pricing | none (public) | read | yes | 32 | keep GET |
| GET | /v1/tokenomics/estimate | none (public) | read | yes | 35 | keep GET |
| QUERY | /v1/tokenomics/estimate | none (public) | read | yes | spec only | keep GET (QUERY not needed) |
| GET | /v1/tokenomics/compare | none (public) | read | yes | spec only | keep GET |
| QUERY | /v1/tokenomics/compare | none (public) | read | yes | 22 | keep GET (QUERY not needed) |
| GET | /v1/tokenomics/cheapest | none (public) | read | yes | spec only | keep GET |
| QUERY | /v1/tokenomics/cheapest | none (public) | read | yes | spec only | keep GET (QUERY not needed) |
| GET | /v1/projects | none (public) | read | yes | 31, 33 | keep GET |
| GET | /v1/projects/items | none (public) | read | yes | 03-09, 13 (QUERY 405), 30, 42 | keep GET |
| GET | /v1/projects/items/{id} | none (public) | read | yes | 10, 11 | keep GET |
| GET | /v1/daily-token | none (public) | read | yes | spec only | keep GET |
| GET | /v1/daily-token/editions/latest | none (public) | read | yes | spec only | keep GET |
| GET | /v1/daily-token/editions/{date} | none (public) | read | yes | spec only | keep GET |
| GET | /v1/daily-token/editions | none (public) | read | yes | 34 | keep GET |
| GET | /v1/myths-blog | none (public) | read | yes | spec only | keep GET |
| GET | /v1/myths-blog/essays | none (public) | read | yes | spec only | keep GET |
| GET | /v1/myths-blog/essay | none (public) | read | yes | spec only | keep GET |
| GET | /v1/tech-blog | none (public) | read | yes | spec only | keep GET |
| GET | /v1/tech-blog/posts | none (public) | read | yes | 14 (OPTIONS), 21, 28, 29 | keep GET |
| QUERY | /v1/tech-blog/posts | none (public) | read | yes | 14-20 | keep GET (QUERY not needed) |
| GET | /v1/tech-blog/posts/{slug} | none (public) | read | yes | spec only | keep GET |
| GET | /v1/json-patch | none (public) | read | yes | spec only | keep GET |
| POST | /v1/json-patch/apply | none (public) | read-only transform (docs: "Stateless") | yes | spec only | keep POST (upload or transform) |
| GET, QUERY (Accept-Query advertised) | /v1/my/blogs | none | read | **no** | 27 | not assessed (undocumented) |
| GET | / (legacy index) | none | read | no (named in llms.txt) | 02 | keep GET |
| GET | /my/books (legacy) | none | read | no (llms.txt: legacy paths) | 37 (503, Deprecation + successor Link) | keep GET |
| GET | /docs, /v1/{group}/docs | none | read (HTML) | linked from index | 38, 40 | n/a |
| GET | /llms.txt | none | read (text) | no | 39 | n/a |
| GET | /v1/{group}/openapi.json | none | read | sibling contracts | 47 | n/a |

## Findings

Standard violations only, most severe first:

- **[standard, medium] Live route missing from the contract: `/v1/my/blogs`**
  - Area: Contract and docs
  - Rule: conventions.md, Contract and docs: "Derive routing, auth scopes and validation from the contract where you can, so they can't drift apart." The api-audit skill also counts routes missing from the contract as findings.
  - Evidence: probe 27: `GET /v1/my/blogs` returns 200 with a paged list, `accept-query: application/json` and `content-trust: untrusted`. The path is absent from `/v1/openapi.json`, from `/v1/my/openapi.json` (47) and from the `/v1/my` index (48). The 503 for `/v1/my/thoughts` still tells clients "Use /v1/my/blogs for posts" (25).
  - Inferred: no

- **[standard, medium] Docs disagree with the API and the contract**
  - Area: Contract and docs
  - Rule: conventions.md, Contract and docs: "A short human guide: conventions, auth, errors, paging, limits…". A guide that contradicts the API fails that purpose. The audit skill: "If sources disagree, the disagreement is the finding."
  - Evidence: `llms.txt` (39) says "Lists take limit and offset (or a cursor)", but `?offset=2` gets 422 "offset: is not a known parameter; pagination uses cursors" (42). `llms.txt` says "Books come from the site owner's library export and answer 502 until it is imported", while the spec's `listBooks` description says "this reads the public profile". The live 502 (46) mentions both.
  - Inferred: no

- **[standard, medium] Headers the docs promise are not in the spec; 405 and 429 are never declared**
  - Area: Contract and docs
  - Rule: conventions.md: "One OpenAPI document…" as the contract, together with the audit rule on docs that promise more than the spec. Each such feature is scored under its own row, and the missing spec entry is a contract finding.
  - Evidence: `info.description` promises `X-Request-Id`, `RateLimit` headers and ETags on most reads. Spec stats list documented headers as `etag: 11` (60 GET operations) and no `X-Request-Id`, `RateLimit-*`, `Cache-Control` or `Retry-After`. `components.responses.MethodNotAllowed` and `RateLimited` are defined but referenced 0 times, although the API returns 405 (13) and `llms.txt` promises 429 with `Retry-After`.
  - Inferred: no

- **[standard, medium] Money as binary floats**
  - Area: Data types
  - Rule: conventions.md, Data: "Money as integer minor units plus a currency code, or as decimal strings. Never binary floats."
  - Evidence: probe 22: `"total_cost":3.5`, `"price_per_1m":2.5`, `"cost":1`. Probe 32: `"per_tile":0.001913`. Spec `TokenomicsPricing.*_per_1m` and `TokenomicsEstimate.total_cost` are `type: number`. The wording is strong, but these are display-only estimates of third-party prices, not amounts charged or stored, so the severity is medium, not high.
  - Inferred: no

- **[standard, medium] Rate limit counter appears per-instance**
  - Area: Limits
  - Rule: production.md: "In-memory state is per instance. Use a shared store for anything that must be global, such as rate limits." conventions.md: "Rate-limit by a key callers can't mint for free…"
  - Evidence: consecutive requests from one client: probe 10 `ratelimit-remaining: 118, reset: 33`, then probe 11 `remaining: 119, reset: 60`. Also 16 (117, 37) → 17 (119, 60), and 19 (118, 1) → 20 (119, 60). The counter never fell below 114 across 48 requests in about 4 minutes. If the limiter really is per isolate, the documented "120 requests a minute" is not enforced globally. Availability impact would push this to high, but the evidence is indirect (the counter could also reset by colo or window), so it stays medium.
  - Inferred: yes

- **[standard, medium] Deprecated `/v1/my/thoughts` sends no Deprecation header**
  - Area: Versioning and naming
  - Rule: conventions.md, Versioning: "Mark it with a Deprecation header (RFC 9745)… and a `Link` with `rel=\"successor-version\"`."
  - Evidence: spec `listThoughts` has `deprecated: true`. Probe 25 returns 503 with no `deprecation` or `link` header, although its detail names replacements. Legacy paths do send both headers (02, 37), so the API already has the mechanism.
  - Inferred: no

- **[standard, medium] `Cache-Control` missing on some responses**
  - Area: Caching and concurrency
  - Rule: conventions.md: "Set `Cache-Control` explicitly on every response."
  - Evidence: probe 02 (`GET /`, 200, has an ETag but no `cache-control`). Probe 14 (OPTIONS 204, no `cache-control`). All other probed responses set it.
  - Inferred: no

- **[standard, medium] Creating POST has no `Idempotency-Key`**
  - Area: Retries and idempotency
  - Rule: conventions.md: "Creating POSTs accept `Idempotency-Key`."
  - Evidence: spec `POST /v1/games/{game}/sessions` (`createSession`, 201) declares no `Idempotency-Key` parameter. The string does not appear anywhere in the spec. The impact is a duplicate game session, with no data or money at stake, so medium.
  - Inferred: yes (contract only; POST was outside the brief)

- **[standard, medium] No documented default body cap**
  - Area: Limits
  - Rule: conventions.md, Limits: "Set a default body cap and document it."
  - Evidence: no QUERY operation and no JSON POST lists 413, and neither `info.description` nor `llms.txt` states a size limit. Only the three Doclet upload operations list 413. Whether a cap exists was not tested (see Not checked).
  - Inferred: no for the documentation gap; whether a cap is enforced is unknown.

- **[standard, low] GET on the POST-only refresh route returns 404, not 405**
  - Area: Errors
  - Rule: conventions.md, Errors: "405 with `Allow`."
  - Evidence: probe 24: `GET /v1/my/newsletter/refresh` returns 404 "No newsletter issue with slug refresh." The concrete path `/v1/my/newsletter/refresh` (POST only) is shadowed by the templated `/v1/my/newsletter/{slug}`. OpenAPI matches concrete paths first, so the contract implies 405. Status-code choice, so low.
  - Inferred: no

- **[standard, low] Route naming outside the resource pattern**
  - Area: Versioning and naming
  - Rule: conventions.md: "Collections are plural nouns (`/v1/orders`). Items are `/v1/orders/{id}`." SKILL.md: "Verbs only in action sub-resources."
  - Evidence: spec `GET /v1/myths-blog/essay?path=…` (`getEssay`) is a singular item route keyed by a query string, beside `/v1/myths-blog/essays`. `GET /v1/tokenomics/estimate`, `/compare` and `/cheapest` are verb or adjective routes used as reads. Naming, so low.
  - Inferred: no

## Opinions

Practices the standard doesn't require. Not counted in the scorecard.

- **[opinion, low] QUERY offered where GET is enough**
  - Why: query-method.md calls a blanket "every list endpoint gets QUERY" a sign QUERY is forced, and says to decide per endpoint. Eleven QUERY routes (links, newsletter, the four Llamaline lists and timelines, tokenomics models, estimate, compare and cheapest, tech-blog posts) take flat scalars and short string lists that the GET twin already carries cleanly. Probe 21 shows the full tech-blog QUERY as a 70-character GET URL. Keeping them costs little because the GET twin exists, so this is not a violation.
  - Evidence: probes 15, 21, 22, 23. Spec request schemas `TechBlogPostQuery`, `TokenomicsUsageQuery`, `LlamalineModelQuery`.

- **[opinion, low] Idempotency on `makeMove`**
  - Why: the `agent-api` checklist asks for keys on every write with an effect. `makeMove` already uses `If-Match` with 412, which gives retry safety through versioning. This is scored under Agent readiness, not here.
  - Evidence: spec `POST /v1/games/{game}/sessions/{id}/moves` parameters include `If-Match`, responses 409 and 412.

- **[opinion, low] `content-trust: untrusted` is applied unevenly**
  - Why: `llms.txt` promises the header on third-party text, including "model descriptions", but the Llamaline models QUERY response carries `description` fields without it (23). It is present on tech-blog, flights and tokenomics (15, 32, 45). Scored as item 14 in Agent readiness.
  - Evidence: probes 23 and 39.

## Ambiguous

- **[ambiguous] Legacy alias `/my/books` returns 503 instead of working**
  - Rules: conventions.md "When replacing a route, keep the old one working as an alias" against the audit rule on deliberate deviations: it is a finding only if the reason isn't written down.
  - Evidence: probe 37 sends the correct `Deprecation` and successor `Link`, and its detail explains why: "Goodreads retired the shelf RSS feed… its response shape cannot be rebuilt." The reason appears in the response, not in a normative document.

- **[ambiguous] Field-error member names**
  - Rules: the conventions.md example uses `errors[].field` and `errors[].message`. The standard shows the shape as an example and doesn't require those names.
  - Evidence: the API uses `errors[].name` and `errors[].reason` consistently (07, 19, 30), as the spec's `FieldError` declares.

## Agent readiness

The checklist comes from an IETF individual draft (draft-gaikwad-agent-friendly-http-api-profile-01), not a standard. Count: 8 yes, 1 n/a, 5 no, 0 not checked, so the result is gap. No item blocks a read or write, so the severity is medium.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | 81 of 81 `operationId`s, no duplicates (spec stats). |
| 2 | Descriptions: when to use, when not, side effects | no | 58 of 81 operations have no description. `createSession` and `deleteSession` don't describe their effects. |
| 3 | Strict inputs; enums; unknown fields rejected | no | Live reads reject unknown parameters and members (19, 30, 42). But 10 request bodies don't declare `additionalProperties: false`: tokenomics estimate, compare and cheapest QUERY bodies (`allOf`), both game-write bodies, json-patch, and the Doclet bodies. |
| 4 | Small responses, field selection, default and max list size | yes | `fields` on tech-blog, links and flights. Default 20, max 100 (03, 07). Lists omit `content` by default. |
| 5 | Cursor pagination returning the next step | yes | `page.next_cursor` and `Link rel="next"` (06, 23, 45). |
| 6 | Stable, documented order for every list | no | Order isn't documented for socials, blogroll, book shelves, games catalog, quiz topics, Llamaline providers, airports or Tokenomics providers (spec 200 descriptions). |
| 7 | Conditional reads | yes | ETag and 304 (04, 20). |
| 8 | Errors with stable codes and retry advice | yes | `code` and `retryable` on every problem (07–13, 25, 46). |
| 9 | Idempotency keys on every write with an effect | no | No `Idempotency-Key` on `createSession`, `makeMove` or `refreshNewsletter`. `makeMove` has `If-Match`, which covers concurrency but is not a key. |
| 10 | Risky writes previewable/confirmable and marked | n/a | No irreversible or large-effect writes. Writes are scratch game sessions (24-hour expiry, probe 36) and an authenticated newsletter refresh that a daily cron also runs. |
| 11 | Machine-readable limits: `RateLimit-*`, `Retry-After` | yes | `RateLimit-*` on every response. `Retry-After` on 429 is promised in `llms.txt` but was not observed (no 429 triggered). |
| 12 | Machine-readable deprecations named in the description | yes | `deprecated: true` plus a description on `listThoughts`. Legacy paths send `Deprecation` and a successor `Link` (02, 37). The missing header on `/v1/my/thoughts` is a separate finding. |
| 13 | Correlation id accepted, passed through, logged | yes | A client `X-Request-Id` is echoed (31), and a malformed one is replaced (33). Logging can't be seen from outside. |
| 14 | Returned content marked as data | no | A documented `content-trust: untrusted` header exists (39), but it is missing on Llamaline model descriptions (23), which `llms.txt` lists as untrusted. Field names don't mark untrusted text. |

## Not checked

- All POST, PUT, PATCH and DELETE operations (`createSession`, `makeMove`, `deleteSession`, `refreshNewsletter`, the Doclet transforms, `applyJsonPatch`): the brief allowed only GET, HEAD, OPTIONS and QUERY. This includes auth enforcement and the wrong-credential response on `refreshNewsletter`, invalid-body handling on the stateless transforms, and idempotency behaviour.
- SSRF on `POST /v1/doclet/inspect` (JSON body with `url`): never send a request that makes the server fetch a URL you supply.
- Oversized bodies and 413 on QUERY: no documented limit to probe against.
- 429 shape and `Retry-After`: the limit was never reached within the 48-request budget.
- Groups probed only through the spec: Quiz, Doclet, Myths Blog, JSON Patch, and most Llamaline item routes (sample limit).
- Another caller's resource: no second credential, and the API is public.
- Server-side logging of the request id and `traceparent`: not visible from outside. `traceparent` is not echoed (31).
- Testing and Clients: no access to a test suite, and no published SDK or CLI.
- Full OpenAPI 3.2 lint: no validator available, so only `spec_stats.py` and structural checks ran.

## Requests sent

- GET: 36
- HEAD: 2
- OPTIONS: 1
- QUERY: 9 (`/v1/projects/items` once for the 405 check; `/v1/tech-blog/posts` six times for the QUERY test list: happy path, missing Content-Type, malformed, 415, 422, 304; `/v1/tokenomics/compare` and `/v1/llamaline/models` once each for the happy path)
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 48 of 50

The spec download (`/v1/openapi.json`) is not counted. Docs pages (38, 40) and the group spec (47) are counted, to be safe. Requests were sent one at a time, at least 1.2 s apart. No 429. `RateLimit-Remaining` never fell below 114 of 120.

## Next steps

Offered, not taken:

- Contract, `GET /v1/my/blogs`: add the operation (and its QUERY twin if kept) to the combined and My specs and to the `/v1/my` index, or remove the route and change the `/v1/my/thoughts` detail to point at `/v1/tech-blog/posts`. Reason: an undocumented route that an error message sends clients to.
- Contract, `info.description` and `components.headers`: declare `X-Request-Id`, `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset`, `Cache-Control` and `ETag` on responses, and reference `MethodNotAllowed` (405) and `RateLimited` (429) where they apply. Reason: the docs promise them and the API sends them.
- Docs, `llms.txt`: replace "limit and offset (or a cursor)" with cursor-only paging, and reconcile the Books source with the `listBooks` description.
- Contract, `listThoughts`: send `Deprecation` and a `Link` to `/v1/tech-blog/posts`, as the legacy paths already do.
- Tokenomics schemas (`TokenomicsPricing`, `TokenomicsEstimate`, `TokenomicsComparison`): move to decimal strings (or integer micro-units plus currency) in a new version, or record the deviation in the guide. Reason: "Never binary floats."
- Routing: give the concrete `/v1/my/newsletter/refresh` priority over `{slug}`, so GET returns 405 with `Allow: POST`.
- Contract, `createSession`: accept `Idempotency-Key`.
- Limits: document the body cap for JSON and QUERY bodies, add 413 to those operations, and move the rate-limit counter to a shared store (Durable Object or KV) if it is per isolate.
- Contract, operations: add descriptions to the 58 operations without one (when to use, when not, effects, retry safety), a success example per operation, tag descriptions, a documented order for the unsorted lists, and `additionalProperties: false` on the remaining request bodies.
- Add `Cache-Control` to OPTIONS 204 responses and to the legacy root `/`.
