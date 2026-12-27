# API audit report

## Summary

- **API:** Stripe API v1, base URL `https://api.stripe.com` (file uploads go to `https://files.stripe.com`, as the spec's server override on `POST /v1/files` says). Contract: `https://raw.githubusercontent.com/stripe/openapi/master/openapi/spec3.json` (OpenAPI 3.0.0, `info.version` `2026-09-30.endive`). Copy saved at `scratch/spec/spec3.json`.
- **Scope:** 612 operations on 431 paths (273 GET, 307 POST, 32 DELETE), all under `/v1`, from `spec_stats.py`. The full operation list is in `scratch/operations.tsv`. No API key was provided, and every known route returned the same 401 before checking anything else (probes 03, 15, 17, 18, 21). Following the "one probe per distinct behaviour" rule, I sent 22 requests. They covered discovery (root and `/v1`), unknown routes, auth (no key, bad Bearer key, bad Basic key), HEAD, CORS preflight with a made-up origin, the QUERY 405 check, plain HTTP, a deprecated route, the v2 namespace, and the reserved-name lookup (`constructor`). Everything behind auth (payloads, paging, ETags, validation) was read from the spec and Stripe's docs, not probed. The QUERY probe on `/v1/invoices/create_preview` was never sent, because the edge blocked QUERY first (probe 10). Stripe also runs a v2 API on the same host (probe 18) with its own spec. It is a sibling contract and out of scope here, so its routes are not "missing" from spec3. No linter (Redocly, Spectral) is installed, so a full lint did not run. I ran only the structural check from `spec_stats.py`: 0 unresolved `$ref`s and 0 duplicate operationIds.
- **Graded against:** the `api-design` standard, not the provider's own guidelines. Stripe follows its own documented conventions consistently: its own error envelope, Unix timestamps, POST for updates, `starting_after` cursors, and a dated `Stripe-Version` header. Each of these is scored `gap` at medium, not as a defect.
- **Overall:** The API is mature and consistent. Auth is enforced on every known route probed. HTTPS is mandatory. Errors are JSON with a stable `type`. Money is integer minor units. Lists have a documented default (10), maximum (100) and order. Idempotency keys are accepted on every POST. Most gaps come from Stripe's own conventions differing from the standard, plus a contract that leaves out much of what the docs promise: idempotency, version and request-id headers, specific error responses, examples. **Fix first:** the CORS layer. It reflects any `Origin` together with `Access-Control-Allow-Credentials: true` (probes 06, 07), which the standard forbids outright. The real impact depends on whether `api.stripe.com` accepts any ambient credential, and I could not test that.
- **Top three findings:**
  1. medium: CORS reflects any origin with `Access-Control-Allow-Credentials: true` (probes 06, 07). This would be high if any cookie-borne credential is accepted on this host.
  2. medium: The spec documents no specific error responses (612 of 612 operations have `default` only), no examples, and none of the headers the docs rely on (`Idempotency-Key`, `Stripe-Version`, `Request-Id`, `Stripe-Should-Retry`).
  3. medium: No request id on the error responses observed (probes 03, 04, 08, 16), although CORS exposes `Request-Id` and the docs say each request has one. The client's `X-Request-Id` is ignored (probe 11).

## Scorecard

| Area | Result | Severity if gap or missing | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | No route index at `/` or `/v1` (probes 01, 02). 612 of 612 ops document only a `default` error response. 0 request or response examples. 0 header parameters (no `Idempotency-Key`, `Stripe-Version`). 16 ops lack a summary and 5 lack a description. 4 deprecated GETs don't say they are deprecated or name a replacement. 0 tags. `spec_stats.py` output. Strong human guide at docs.stripe.com/api. |
| Versioning and naming | gap | medium | Two version layers: path `/v1` and `/v2` (probe 18), plus a dated `Stripe-Version` header (docs.stripe.com/api/versioning). Updates use POST (e.g. `POST /v1/customers/{customer}`), a documented Stripe convention. Naming is mostly plural nouns, with `invoiceitems` as an odd one out (low). |
| Data types (dates, money) | gap | medium | 218 timestamp properties are `integer` / `format: unix-time`, not ISO 8601. This is documented and consistent. Money is integer minor units plus `currency`, with `*_decimal` strings for sub-cent values: pass. |
| Errors | gap | medium | Stripe's own envelope `{"error":{"type","code","message","param","doc_url",...}}` as `application/json` (probes 01, 03, 08), documented at docs.stripe.com/api/errors. Uses 400 where the standard says 422 (low). The 401 has no `code` in v1 (probe 03), though v2 adds one (probe 18). Edge returns an HTML 403 for QUERY (probe 10). Missing and bad credentials correctly get 401 with `WWW-Authenticate` (probes 03, 04, 12). |
| Lists | gap | medium | Cursor via `starting_after`/`ending_before` object ids, with `has_more` and `url`. No `next_cursor`, no `Link` header (docs.stripe.com/api/pagination; spec `GET /v1/customers` 200 schema). `limit` defaults to 10 with a maximum of 100 (stated in prose only). Order is documented ("sorted by creation date, most recent first"). Not live-probed (auth first). |
| Caching and concurrency | gap | medium | `Cache-Control: no-cache, no-store` on JSON responses (probes 03, 04, 08), but none on OPTIONS 204s (probes 06, 19, 22) or on the HTTP 403 (probe 14). No `ETag` or `If-Match` in the spec or docs (inferred; a 200 could not be observed). `Vary: Origin` is present (probe 07). |
| Retries and idempotency | pass | | Docs: "For API v1, all `POST` requests accept idempotency keys". Kept at least 24h, a parameter mismatch gives `idempotency_error`, and replays carry `Idempotent-Replayed: true` (docs.stripe.com/api/idempotent_requests). The spec doesn't document the header (see Contract). Not live-tested: no key, and no writes allowed. |
| Limits | gap | medium | No `RateLimit-*` or `Retry-After` on any of 22 responses. The docs name only `Stripe-Rate-Limited-Reason` on 429s (docs.stripe.com/rate-limits). Page size capped at 100. `expand` depth capped at 4 levels (docs.stripe.com/api/expanding_objects). Body cap: not checked. |
| Auth | gap | medium | Enforced on every known route probed (probes 03, 15, 17, 18, 21). The spec declares two global schemes, `basicAuth` and `bearerAuth`, and both work (probes 04, 12). There are no per-operation scopes in the contract (`operation_level_security: 0`), although restricted keys exist in Stripe's product. |
| Security risks | gap | medium | Any origin is reflected with `Access-Control-Allow-Credentials: true` (probes 06, 07). When no Origin is sent, the response has `ACAO: *` together with `ACAC: true` (probe 03). Plain HTTP is refused with a 403 JSON response, not served (probe 14). HSTS with preload. `nosniff` and a strict CSP on responses. |
| Production behaviour | pass | | From public evidence only: docs.stripe.com/error-low-level documents retry guidance (`Stripe-Should-Retry`) and the 5xx semantics. Versioned changelog. Not verified live. |
| Observability | gap | medium | No `Request-Id` header on any 401 or 404 observed (probes 03, 04, 08, 16), although `Access-Control-Expose-Headers` lists it. A client-sent `X-Request-Id` is not echoed (probe 11). Docs: "You can find this value in the response headers, under `Request-Id`." |
| Testing | not checked | | No access. Stripe publishes `stripe-mock`, a spec-driven mock server, but no public conformance suite for the live API. |
| Clients | pass | | Official typed SDKs (Node, Python, Ruby, Go, Java, .NET, PHP) and the Stripe CLI, generated from this spec repo. Public evidence, not reviewed in depth. |
| Agent readiness | gap | medium | 3 of 14 yes, 11 no, 0 not checked (draft checklist). See the table below. |
| QUERY fit | gap | medium | `POST /v1/invoices/create_preview` is a POST-as-read with large nested input. Verdict: QUERY blocked by the nginx edge (probe 10: HTML 403) and by the CORS preflight (probe 19: 204 with no `Access-Control-Allow-*` for QUERY). All 273 GETs use `deepObject` only for `expand[]` and range filters like `created[gte]`, which fit a URL, so they stay GET. |

## Operations

612 operations. The full table is in `scratch/operations.tsv`. Every operation requires an API key (global `security`: basic or bearer). Every GET is a read and every POST and DELETE is a write, except `create_preview`. Below are the probed routes and one row per main pattern.

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET | / | none (404 first) | read | no | probe 01: 404 JSON, no route list | n/a (not a route) |
| GET | /v1 | none (404 first) | read | no | probe 02: 404 JSON | n/a (not a route) |
| GET | /v1/customers | API key | read | yes | probes 03, 04, 07, 11, 12, 13, 20: 401 | keep GET |
| HEAD | /v1/customers | API key | read | implicit | probe 05: same headers as 03, no body | keep GET |
| OPTIONS | /v1/customers | none | read | no (CORS) | probes 06, 22: 204 | n/a |
| QUERY | /v1/customers | n/a | read | no | probe 10: edge 403 `text/html` | keep GET (QUERY blocked by nginx edge) |
| GET | /v1/customers/{customer} | API key | read | yes | probe 17 (`constructor`): 401 before lookup | keep GET |
| GET | /v1/customers/{customer}/cards | API key | read (deprecated) | yes, `deprecated: true` | probe 21: 401, no `Deprecation` header visible before auth | keep GET |
| GET | /v1/customers/search | API key | read | yes | spec only; `query` is a Search Query Language string in the URL | keep GET |
| GET | /v1/invoices/{invoice} | API key | read | yes | probe 15 (`create_preview` as id): 401 | keep GET |
| POST | /v1/invoices/create_preview | API key | read (docs: "the invoice has not yet been created") | yes | spec only; OPTIONS for QUERY, probe 19 | QUERY blocked by nginx edge (and CORS) |
| POST | /v1/tax/calculations | API key | write (creates a retrievable `Calculation`) | yes | spec only | keep POST (write) |
| POST | /v1/customers | API key | write (create) | yes | spec only | n/a (write) |
| POST | /v1/customers/{customer} | API key | write (update via POST) | yes | spec only | n/a (write) |
| DELETE | /v1/customers/{customer} | API key | write | yes | spec only, not sent | n/a (write) |
| POST | /v1/files | API key | write (upload, host `files.stripe.com`) | yes | spec `servers` override | n/a (write) |
| GET | /v1/no_such_resource_audit | none (404 first) | read | no | probes 08, 09: 404 before auth | n/a |
| GET | /v1/customers/ | none (404 first) | read | no | probe 16: 404 with a trailing-slash hint | n/a |
| GET | /v2/core/events | API key | read | no (sibling v2 spec) | probe 18: 401 with `code: api_keys_missing` | not assessed (out of scope) |
| GET | http://api.stripe.com/v1/customers | none | read | no | probe 14: 403 "only accessible over HTTPS" | n/a |

## Findings

Standard violations only, most severe first:

- **[standard, medium] CORS reflects arbitrary origins together with credentials**
  - Area: Security risks
  - Rule: conventions.md › Auth: "CORS: `Access-Control-Allow-Origin: *` only for public APIs without credentials. Never reflect arbitrary origins together with credentials."
  - Evidence: probe 06, `OPTIONS /v1/customers` with `Origin: https://audit-probe.example`, returned `access-control-allow-origin: https://audit-probe.example` and `access-control-allow-credentials: true`. Probe 07, a GET with the same origin, returns the same pair. Probes 01 and 03 (no Origin) return `access-control-allow-origin: *` with `access-control-allow-credentials: true` on an API that requires credentials.
  - Severity: "Never" is strong wording, but I could show no real impact. Stripe's API authenticates with an `Authorization` header key, and the 401s only advertise `Basic`/`Bearer` realms, so a hostile page would still need the secret key. So medium. It becomes high if `api.stripe.com` accepts any cookie or other ambient credential, which I could not test without an account.
  - Inferred: impact is inferred. The header behaviour is observed.

- **[standard, medium] Contract leaves out errors, examples and the headers the docs depend on**
  - Area: Contract and docs
  - Rule: openapi-docs › Every operation: "`responses`: Every success, and every documented failure: 401, 403, 404, 409, 422, 429 where they apply." Examples: "One realistic example for each request body and success response." Headers that matter: "`Idempotency-Key` on creating POSTs… `Retry-After` and `RateLimit-*`."
  - Evidence: `spec_stats.py` reports `error_responses_default_only: 612`, `error_responses_specific: 0`, `request_bodies_with_example: 0`, `success_responses_with_example: 0`, and `headers_documented: {}`. The string `Idempotency-Key` does not occur in spec3.json. The docs promise `Idempotency-Key` on all POSTs (docs.stripe.com/api/idempotent_requests), `Stripe-Version` (docs.stripe.com/api/versioning), `Request-Id` (docs.stripe.com/api/request_ids), `Stripe-Should-Retry` (docs.stripe.com/error-low-level) and `Stripe-Rate-Limited-Reason` (docs.stripe.com/rate-limits). The live API returns 401 and 404 (probes 03, 08), neither documented per operation.
  - Inferred: no

- **[standard, medium] No route index at the API root**
  - Area: Contract and docs
  - Rule: conventions.md › Contract and docs: "Every group of routes has a root that lists its routes and doc links."
  - Evidence: probe 01, `GET /`, returns 404 "Unrecognized request URL (GET: /)". Probe 02, `GET /v1`, returns 404.
  - Inferred: no

- **[standard, medium] Deprecated operations aren't named as deprecated, and no replacement is given**
  - Area: Contract and docs
  - Rule: openapi-docs › Deprecation: "Mark a retired operation `deprecated: true`. Its first sentence names the replacement and the removal date."
  - Evidence: `GET /v1/customers/{customer}/cards`, `.../cards/{id}`, `.../bank_accounts` and `.../bank_accounts/{id}` have `deprecated: true`, but their descriptions start "You can see a list of the cards belonging to a customer…" with no replacement or date. The two Issuing `approve`/`decline` ops do say "[Deprecated]" and link a replacement, but give no date.
  - Inferred: no

- **[standard, medium] Request id missing from responses, and the client id is ignored**
  - Area: Observability
  - Rule: conventions.md › Observability: "`X-Request-Id` on every response. Accept a client-supplied id only if it matches a strict pattern. Otherwise generate one."
  - Evidence: probes 03, 04, 08 and 16 (401 and 404) have no `Request-Id` or `X-Request-Id` header, yet `access-control-expose-headers: Request-Id, …` advertises one. Probe 11 sent `X-Request-Id: audit-corr-0001` and it was not echoed. Stripe documents the header as `Request-Id` (docs.stripe.com/api/request_ids). The header name differs from the standard's `X-Request-Id`, but it is documented, so that part alone would be a documented alternative.
  - Inferred: no for the error responses. Successful responses could not be observed.

- **[standard, medium] Errors use Stripe's own envelope, not RFC 9457 problem details**
  - Area: Errors
  - Rule: conventions.md › Errors: "Use RFC 9457 `application/problem+json` for every error", with "a stable `type`, a `request_id`, and field-level errors" (SKILL.md › Shared rules).
  - Evidence: probe 03 returns `content-type: application/json` and `{"error":{"message":"You did not provide an API key…","type":"invalid_request_error"}}`. There is no `status` or `request_id` in the body, and no `code` on this v1 401. Spec `components.schemas.error` wraps `api_errors` (type, code, param, doc_url, …). Documented at docs.stripe.com/api/errors and applied consistently (probes 01, 04, 08, 14). Under the documented-alternative rule that makes it medium. The edge's HTML 403 for QUERY (probe 10) is the one inconsistency.
  - Inferred: no

- **[standard, medium] Timestamps are Unix integers, not ISO 8601**
  - Area: Data types
  - Rule: conventions.md › Data: "Timestamps in ISO 8601 UTC, named `*_at`."
  - Evidence: 218 schema properties use `type: integer, format: unix-time` (e.g. `customer.created`). The convention is documented and consistent, so medium.
  - Inferred: no

- **[standard, medium] Two version schemes**
  - Area: Versioning and naming
  - Rule: conventions.md › Versioning: "One version scheme."
  - Evidence: path majors `/v1` (spec) and `/v2` (probe 18), plus a dated `Stripe-Version` header that overrides the account default (docs.stripe.com/api/versioning; spec `info.version: 2026-09-30.endive`). Documented, so medium.
  - Inferred: no

- **[standard, medium] Updates use POST**
  - Area: Versioning and naming
  - Rule: conventions.md › Resources and methods: "POST creates or triggers. PUT replaces. PATCH updates partially."
  - Evidence: `POST /v1/customers/{customer}` "Updates the specified customer…", and the same holds for every resource update in the spec. No PATCH or PUT operations exist (`operations_by_method: post 307, get 273, delete 32`). This is a documented Stripe convention, so medium.
  - Inferred: no

- **[standard, medium] POST used as a read: `create_preview`**
  - Area: QUERY fit
  - Rule: conventions.md › Resources and methods: "GET reads. QUERY reads with a body. POST creates or triggers."
  - Evidence: `POST /v1/invoices/create_preview` description: "you are simply viewing a preview – the invoice has not yet been created… will not show up in invoice listing calls". The input is deeply nested (`subscription_details`, `invoice_items`, `customer_details`, all `deepObject`).
  - Inferred: no

- **[standard, medium] Lists return no next cursor or Link header**
  - Area: Lists
  - Rule: conventions.md › Lists: "Cursor pagination: a `data` array, a `page` object with `limit` and `next_cursor`, and a `Link` header with `rel="next"`."
  - Evidence: the spec's list response schema for `GET /v1/customers` has only `object`, `data`, `has_more` and `url`. Docs: the client passes the last object's id as `starting_after` (docs.stripe.com/api/pagination). Documented and consistent, so medium.
  - Inferred: the `Link` header absence is inferred (no 200 observed). The spec and docs mention none.

- **[standard, medium] No rate-limit headers**
  - Area: Limits
  - Rule: conventions.md › Limits: "Send `RateLimit-*` headers." Errors: "429 and 503 with `Retry-After` where a wait helps."
  - Evidence: none of the 22 responses carry `RateLimit-*`, `X-RateLimit-*` or `Retry-After`. docs.stripe.com/rate-limits names only `Stripe-Rate-Limited-Reason` on 429s, which gives a reason but no quota or wait time, so it doesn't count as an equivalent convention.
  - Inferred: 429 behaviour not triggered (by design).

- **[standard, medium] Cache-Control missing on some responses; no ETag or conditional requests documented**
  - Area: Caching and concurrency
  - Rule: conventions.md › Caching: "Set `Cache-Control` explicitly on every response." "Reads send an `ETag` and honour `If-None-Match` with 304." "Updates to versioned resources take `If-Match`."
  - Evidence: OPTIONS 204s (probes 06, 19, 22) and the plain-HTTP 403 (probe 14) have no `Cache-Control`. The JSON 401 and 404 responses do (probes 03, 08). No `ETag`, `If-None-Match` or `If-Match` appears in the spec or the docs pages read.
  - Inferred: ETag and If-Match absence on successful responses is inferred (no 200 observed).

- **[standard, medium] Two auth schemes, and no per-operation scopes in the contract**
  - Area: Auth
  - Rule: conventions.md › Auth: "One scheme for machines: bearer tokens." "Declare scopes per operation in the contract, and enforce them from the contract."
  - Evidence: spec `components.securitySchemes` has `basicAuth` and `bearerAuth`, both global. Probes 04 (Bearer) and 12 (Basic) both reach key validation. `operation_level_security: 0`, and no scope extension appears on any operation.
  - Inferred: no

- **[standard, low] 400 for well-formed but invalid input**
  - Area: Errors
  - Rule: conventions.md › Errors: "400 malformed… 422 well-formed but invalid."
  - Evidence: docs.stripe.com/api/errors lists 400 "often due to missing a required parameter" and does not list 422. Not live-tested.
  - Inferred: from docs.

- **[standard, low] operationIds aren't camelCase verb-noun names**
  - Area: Contract and docs
  - Rule: openapi-docs › Every operation: "`operationId`: Verb and noun, camelCase."
  - Evidence: `GetCustomers`, `PostCustomersCustomer` (an update), `GetCustomersCustomerCardsId`. These are PascalCase method+path, and "Post…" doesn't say create or update.
  - Inferred: no

- **[standard, low] Inconsistent resource naming**
  - Area: Versioning and naming
  - Rule: SKILL.md › Shared rules: "One naming style for all fields."
  - Evidence: `/v1/invoiceitems` sits beside snake_case paths such as `/v1/invoice_payments` and `/v1/subscription_items`.
  - Inferred: no

## Opinions

- **[opinion, medium] Idempotent replays return saved 500s**
  - Why: agent-api says "Store settled results only. Never replay a temporary 500 as final." Stripe documents the opposite. The api-design standard itself only asks to "Store the outcome… and replay it."
  - Evidence: docs.stripe.com/api/idempotent_requests: "Retries with the same key return the saved response, including `500` errors."

- **[opinion, low] Every GET and most DELETEs declare an empty form-encoded `requestBody`**
  - Why: OpenAPI 3.0 leaves GET bodies undefined. Generators and agents may try to send one.
  - Evidence: 273 of 273 GET operations have `requestBody: application/x-www-form-urlencoded` with an empty schema (e.g. `GET /v1/customers`). `spec_stats.py` counts these among `empty_request_bodies: 298`.

- **[opinion, low] `limit` bounds live only in prose**
  - Why: machines can't read "between 1 and 100, and the default is 10".
  - Evidence: `GET /v1/customers` parameter `limit` has `schema: {type: integer}`, with no `minimum`, `maximum` or `default`.

- **[opinion, low] HTML in descriptions**
  - Why: `<p>`, `<code>` and `<a>` markup costs agent context and renders poorly outside docs sites.
  - Evidence: every operation `description`, e.g. `GET /v1/customers`.

- **[opinion, low] Spec version lags the docs**
  - Why: the published spec on `master` names an older API version than the docs' current one, so generated clients may trail.
  - Evidence: spec `info.version: 2026-09-30.endive`. docs.stripe.com/api/versioning names `2026-12-16.endive` as current. Inferred: the public spec may be updated on its own schedule.

## Ambiguous

- **[ambiguous] Supplied key echoed in the 401 message**
  - Rules: security.md › Output handling: "Errors contain no internals or secrets." Against that, a helpful error that identifies which key was rejected.
  - Evidence: probes 04 and 12 return "Invalid API Key provided: invalid". Whether real-shaped keys are masked was not tested (the skill forbids sending token-shaped strings).

- **[ambiguous] HTTPS refusal status**
  - Rules: standard is silent on plain-HTTP handling.
  - Evidence: probe 14 returns `403` JSON "only accessible over HTTPS" with no redirect. That is good for security, but 403 is not a code the standard names for this case.

## Agent readiness

The checklist is an IETF individual draft (draft-gaikwad-agent-friendly-http-api-profile-01), so treat it as guidance. 3 yes, 11 no, 0 not checked. Result: gap, medium (no item blocks a read or write).

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | no | Stable, but not meaningful: `PostCustomersCustomer` doesn't say "update". |
| 2 | Descriptions say when to use, when not to, side effects | no | Mostly what the operation does. Search ops have one "don't use… in read-after-write flows" line. |
| 3 | Strict inputs: enums, unknown fields rejected | yes | `request_bodies_strict: 314/314` (`additionalProperties: false`). Fixed sets use `enum`. Not live-tested. |
| 4 | Small responses, field selection, list default and max | no | Default 10 and max 100 are present. No sparse field selection: `expand` only adds fields (docs.stripe.com/api/expanding_objects). |
| 5 | Cursor pagination that returns the next step | no | `has_more` only. The client builds the cursor from the last id. Search returns `next_page`. |
| 6 | Stable, documented order for every list | yes | e.g. "sorted by creation date, with the most recent customers appearing first". |
| 7 | Conditional reads (ETag, If-None-Match) | no | Not in the spec or docs (inferred; no 200 observable). |
| 8 | Errors with stable codes and a retry-safety answer | no | `Stripe-Should-Retry` gives the retry answer, but `code` is absent on some errors (probe 03, v1 401). |
| 9 | Idempotency keys on every write with an effect | yes | All v1 POSTs accept `Idempotency-Key`. DELETE is idempotent by method (docs). |
| 10 | Risky writes previewable or confirmable, and marked risky | no | Some previews exist (`create_preview`), but there is no machine-readable risk metadata. |
| 11 | Machine-readable limits and wait advice | no | No `RateLimit-*` or `Retry-After`. Only `Stripe-Rate-Limited-Reason`. |
| 12 | Deprecations machine-readable and named in the description | no | `deprecated: true` is set on 6 ops, but 4 descriptions don't mention it. |
| 13 | Correlation id accepted, passed through, logged | no | Client `X-Request-Id` ignored (probe 11). Stripe's own id was not seen on errors. |
| 14 | Returned content marked as data, not control fields | no | Free-text fields (`description`, `metadata`, `name`) are not labelled as untrusted. |

## Not checked

- **405 for a wrong method:** the edge blocked QUERY with an HTML 403 (probe 10), so the skill stopped further QUERY probes. GET on a POST-only path hits a GET wildcard route and then auth first (probe 15). PUT, PATCH and DELETE probes are forbidden.
- **Happy paths, response bodies against the schema, ETag/304, `Cache-Control` on 200s, `Request-Id` on 200s, HEAD on a 200:** no API key provided. Every known route answers 401 first.
- **Paging behaviour, `limit` bounds (e.g. 1000), unknown query params, tampered cursors:** auth runs before validation (probe 20: `limit=1000&unknown_param=1` gets 401).
- **Reserved-key lookups (`constructor`):** auth first (probe 17).
- **Another caller's resource (404 vs 403), wrong scope with restricted keys:** needs two test credentials.
- **Oversized bodies and the body cap:** no documented limit found, no key, and POST probes were not needed.
- **Idempotency replay and conflict behaviour, `Deprecation` header at runtime (probe 21 was a 401):** need a key or writes.
- **QUERY on `/v1/invoices/create_preview`:** not sent, because the edge had already blocked QUERY (probe 10).
- **Masking of real-shaped keys in 401 messages:** sending token-shaped strings is not allowed.
- **Rate-limit quota:** no quota headers to read. No 429 seen.
- **v2 API (`/v2/*`) and `files.stripe.com`:** out of scope (sibling spec and host).
- **CORS from a real browser:** curl only.
- **Testing row:** no access to Stripe's internal test suites.

## Requests sent

- GET: 17
- HEAD: 1
- OPTIONS: 3
- QUERY: 1 (`/v1/customers`, the single 405 check. Blocked by the edge, so the planned QUERY fit probe on `/v1/invoices/create_preview` was not sent.)
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 22 of 30

Each request and its raw response are saved as `scratch/probes/NN.txt` (01 to 22). Probe 14 went to `http://api.stripe.com` (same host, plain HTTP). Requests were sent one at a time, at least 1.5 s apart. No 429 was received.

## Next steps

Offered, not taken:

- **CORS:** stop reflecting arbitrary origins with `Access-Control-Allow-Credentials: true`. Either drop the credentials flag (header-key auth doesn't need it) or allowlist origins. Add a regression test with a made-up origin.
- **Request ids:** send `Request-Id` on every response, including 401 and 404 from the edge. Consider echoing a client correlation id that matches a strict pattern, or `traceparent`.
- **Contract fixes for `openapi-docs`:**
  - All POST operations: add an `Idempotency-Key` header parameter. Reason: the docs promise it, but the contract omits it.
  - All operations: add a `Stripe-Version` header parameter, or document it once in `info.description` and as a reusable component. Reason: it is a documented, behaviour-changing input.
  - All operations: replace `default`-only errors with `400`, `401`, `402`, `404`, `429` responses referencing `#/components/schemas/error`, with `Request-Id`, `Stripe-Should-Retry` and `Stripe-Rate-Limited-Reason` response headers. Reason: agents and generators can't see failure modes.
  - `GET /v1/customers/{customer}/cards`, `.../cards/{id}`, `.../bank_accounts`, `.../bank_accounts/{id}`: begin the description with the replacement (Payment Methods API) and the removal date. Reason: `deprecated: true` is set, but the text doesn't say so.
  - List operations: set `limit` to `minimum: 1, maximum: 100, default: 10` in the schema. Reason: the bounds exist only in prose.
  - All GET operations: drop the empty `requestBody`. Reason: GET bodies are undefined in OpenAPI 3.0.
  - Add one request and one success example to the most-used operations (customers, payment_intents, charges, invoices).
- **QUERY:** if Stripe wants to move `create_preview` off POST-as-read, the nginx edge and the CORS preflight both need to pass QUERY first. Until then, keep the POST and document it as read-only.
- **Rate limits:** add `RateLimit-*` (or at least `Retry-After`) on 429s.
- **Re-run with a test-mode key** to check happy paths, paging, ETag, validation codes (400 vs 422), and `Request-Id` on 200s.
