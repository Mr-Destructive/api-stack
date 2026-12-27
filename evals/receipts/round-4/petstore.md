# API audit report

## Summary

- **API:** Swagger Petstore – OpenAPI 3.0 (`info.version` 1.0.27). Base URL `https://petstore3.swagger.io/api/v3`. Contract at `https://petstore3.swagger.io/api/v3/openapi.json` (`openapi: 3.0.4`). The source is linked from `info.description` (github.com/swagger-api/swagger-petstore).
- **Scope:** 19 operations in 13 paths (from spec stats: 8 GET, 6 POST, 3 DELETE, 2 PUT). Every GET was probed except `loginUser` and `logoutUser`, which are session GETs (skipped by rule). The 11 writes were read from the contract only. Depth areas: (1) pet search (`findPetsByStatus`, `findPetsByTags`) and parameter encoding, (2) the error model across groups, (3) auth that the contract declares and the server enforces, (4) the store/order group (inventory and order lookup). The user's budget of 30 API requests was used in full: probes 01–30, one at a time, ≥1.2 s apart. No credentials were given. Anything gated by auth was probed without credentials and with obviously fake values.
- **Graded against:** the `api-design` standard (plus `openapi-docs` for Contract and docs, and `agent-api` for Agent readiness), not the provider's own guidelines. The Petstore calls itself "a sample Pet Store Server", so it is a demo. The standard's rules are written for production systems and are applied here as written.
- **Overall:** This is a teaching demo, and it reads like one. The contract is tidy and resolves cleanly: operation IDs are unique, every operation has a summary, and enum validation is real (probe 04). But the server and the spec disagree in several places that would mislead a generated client. The documented comma-separated form fails: as a 400 on `status` (05), and silently as an empty 200 on `tags` (12). Repeated `status` values drop all but the first (06). 404s come back as non-JSON text labelled `application/json` (11, 18, 19). An unknown user gives a 500 instead of the documented 404 (21). Auth that the spec declares isn't enforced (02, 08, 09, 14, 15). There is no paging, caching, request id, rate-limit signal or idempotency anywhere. **Fix first:** bound the list operations (add `limit` and a cursor). After that, make the error model one documented JSON shape whose status codes match the contract.
- **Top three findings:**
  - high: `findPetsByStatus` and `findPetsByTags` are unbounded lists with no paging or limit, over data that anyone can write to (02, 30).
  - high (inferred): creating POSTs (`addPet`, `placeOrder`, `createUser`, `createUsersWithListInput`) accept no `Idempotency-Key`, and they return 200 with no `Location`.
  - medium: the error model is inconsistent and sometimes not JSON. It isn't problem details, 404 bodies are plain text under `application/json`, and an unknown user returns 500 (11, 18, 21).

## Scorecard

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | Structural check passed (0 unresolved refs, 0 duplicate operationIds). No full lint ran. 0/6 request bodies strict. 0/6 request bodies and 0/19 success responses have examples. 0/45 error responses have a schema. 9/9 secured ops lack 401/403. Live behaviour contradicts the spec on probes 05, 06, 07, 12, 14, 18, 21, 27. Group root returns 404 (01). |
| Versioning and naming | gap | low | `/api/v3` prefix used consistently. Singular collections (`/pet`, `/user`), verb paths (`findByStatus`, `createWithList`), and an update sent as a POST (`POST /pet/{petId}`). |
| Data types (dates, money) | gap | medium | `shipDate` is ISO 8601 UTC (17) but isn't named `*_at`. Ids are `int64` numbers, not opaque strings. No money fields. |
| Errors | gap | medium | `{code,message}` shape, not RFC 9457 (04, 10). Plain-text 404 bodies (11, 18, 19). 500 for a missing user (21). 405 without `Allow` (22, 23). Java type name in an error (10). |
| Lists | missing | high | No paging, `limit` or sort. `limit=1&sort=bogus` ignored (30). 15,011-byte unpaged response (02). |
| Caching and concurrency | missing | medium | No `ETag` or `Cache-Control` on any of the 30 responses. No `If-Match` on `updatePet` or `updateUser` in the contract. |
| Retries and idempotency | missing | high | No `Idempotency-Key` on the 4 creating POSTs (contract, inferred). |
| Limits | missing | medium | No rate-limit headers on any response. No documented body cap. The body cap itself was not probed (writes not allowed). |
| Auth | gap | medium | Declared auth isn't enforced (02, 08, 09, 14, 15). The demo status keeps this at medium. Two schemes, and an implicit OAuth flow. User writes described as "only by the logged in user" carry no security. |
| Security risks | gap | low | Internal type name leaked in an error (10). Unvalidated stored values reach responses (14). Password sent in the query string of `loginUser` (contract; see Opinions). |
| Production behaviour | not checked | - | No status page, deploy or changelog evidence was examined. Live observations (Jetty 9.4 banner, WADL on OPTIONS) are listed under Opinions. |
| Observability | missing | medium | No request id on any response. A client `X-Request-Id` and `traceparent` were ignored (02). Only the 500 carries a log id in its body (21). |
| Testing | not checked | - | No access to a contract test suite. The public repo was not inspected. |
| Clients | not checked | - | No official SDK identified. Petstore is normally consumed through spec-generated clients, which were not examined. |
| Agent readiness | gap | medium | 1 yes, 12 no, 1 n/a, 0 not checked (see below). |
| QUERY fit | pass | - | No reads take a body, and spec stats report 0 GETs with nested parameters. `tags` is a flat string array that fits a URL. QUERY → 405 (22). |

## Operations

| Method | Path | Auth (contract → live) | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| PUT | /pet | petstore_auth | write | yes | contract `/paths/~1pet/put` | n/a (write) |
| POST | /pet | petstore_auth | write (create) | yes | contract `/paths/~1pet/post` | n/a (write) |
| GET | /pet | — | — | no (route has only PUT/POST) | 23 → 405, no `Allow` | n/a |
| GET | /pet/findByStatus | petstore_auth → none enforced | read | yes | 02, 03, 04, 05, 06, 07, 29, 30 | keep GET |
| GET | /pet/findByTags | petstore_auth → none enforced | read | yes | 12, 13, 16 | keep GET |
| GET | /pet/{petId} | api_key or petstore_auth → none enforced | read | yes | 08, 09, 10, 11, 27, 28 | keep GET |
| POST | /pet/{petId} | petstore_auth | write (update) | yes | contract `/paths/~1pet~1{petId}/post` | n/a (write) |
| DELETE | /pet/{petId} | petstore_auth | write | yes | contract | n/a (write) |
| POST | /pet/{petId}/uploadImage | petstore_auth | write | yes | contract | n/a (write) |
| GET | /store/inventory | api_key → none enforced | read | yes | 14, 15 | keep GET |
| POST | /store/order | none | write (create) | yes | contract | n/a (write) |
| GET | /store/order/{orderId} | none | read | yes | 17, 18, 19 | keep GET |
| DELETE | /store/order/{orderId} | none | write | yes | contract | n/a (write) |
| POST | /user | none | write (create) | yes | contract | n/a (write) |
| POST | /user/createWithList | none | write (batch create) | yes | contract | n/a (write) |
| GET | /user/login | none | session | yes | not probed (rule) | n/a (session) |
| GET | /user/logout | none | session | yes | not probed (rule) | n/a (session) |
| GET | /user/{username} | none | read | yes | 20, 21 | keep GET |
| PUT | /user/{username} | none | write | yes | contract | n/a (write) |
| DELETE | /user/{username} | none | write | yes | contract | n/a (write) |
| GET | / (group root) | — | — | no | 01 → 404 | n/a |

No route was found that the contract doesn't list, and no probed contract route returned 404 for an existing resource.

## Findings

- **[standard, high] Pet search lists are unbounded: no paging, no `limit`, no maximum**
  - Area: Lists
  - Rule: conventions.md › Lists: "`limit` has a default and a maximum. `sort` and `fields` are allowlisted." › Limits: "Cap result rows and bytes as they are produced." The audit skill counts an unbounded list as high.
  - Evidence: 02 `GET /pet/findByStatus?status=available` → 200, one 15,011-byte JSON array, no paging object or `Link`. 30 `?status=sold&limit=1&sort=bogus` → 200, the same 2,318-byte body as 29 (`limit` and `sort` silently ignored). Contract `/paths/~1pet~1findByStatus/get/parameters` and `/paths/~1pet~1findByTags/get/parameters` declare no paging parameters. Impact: the store accepts public writes, and list size grows with whatever anyone adds (01–30 show randomly generated pets from other callers).
  - Inferred: no

- **[standard, high] Creating POSTs accept no `Idempotency-Key`, and return 200 without `Location`**
  - Area: Retries and idempotency
  - Rule: conventions.md › Retries and idempotency: "Creating POSTs accept `Idempotency-Key`." › Resources and methods: "`201 Created` with a `Location` header for creation."
  - Evidence: contract `/paths/~1pet/post`, `/paths/~1store~1order/post`, `/paths/~1user/post`, `/paths/~1user~1createWithList/post`: no header parameter, success code `200`. Spec stats: `creates_201: 0`, and no idempotency header documented anywhere (`all_headers_documented` lists only `api_key`, `X-Rate-Limit`, `X-Expires-After`). Impact: a retried `placeOrder` creates a duplicate order. This would stay high in a production store. Here it is a demo.
  - Inferred: yes (contract only; no writes were sent)

- **[standard, medium] Errors are not one problem-details shape, 404 bodies aren't JSON, and missing users return 500**
  - Area: Errors
  - Rule: conventions.md › Errors: "Use RFC 9457 `application/problem+json` for every error." "Use precise status codes … 404 missing … 405 with `Allow`." "A 500 returns a generic detail."
  - Evidence: 04 and 10 → `{"code":400,"message":"Input error: …"}` with `content-type: application/json`, not problem+json, with no `type` or `request_id`. 11 `GET /pet/987654321987` → `404`, `content-type: application/json`, body `Pet not found` (not valid JSON). 18 and 19 → `404` body `Order not found`, same issue. 21 `GET /user/no-such-user-zz9` → `500 {"code":500,"message":"There was an error processing your request. It has been logged (ID: …)"}`, where the contract `/paths/~1user~1{username}/get/responses/404` promises 404. Severity: "every" is strong wording, but there is no security or data impact, so medium. Clients that parse JSON break on 11, 18 and 19.
  - Inferred: no

- **[standard, medium] Live behaviour contradicts the contract on parameter encoding, defaults, status codes and XML names**
  - Area: Contract and docs
  - Rule: openapi-docs › Parameters: "The description and the schema must agree: if the text says comma-separated, set `style: form` and `explode: false`." Checklist: "Nothing in the document describes behaviour the server doesn't have."
  - Evidence:
    - `findPetsByStatus` description says "Multiple status values can be provided with comma separated strings", but the schema is a single `string` enum with `explode: true` (`/paths/~1pet~1findByStatus/get/parameters/0`). Live: `status=available,sold` → 400 "not in the allowable values" (05). `status=pending&status=sold` → 200 with only `pending` pets (06): the second value is silently dropped.
    - `findPetsByTags` description says "comma separated strings. Use tag1, tag2, tag3 for testing", with `explode: true` on an array. Live: `tags=tag1,tag2` → `200 []` (12), but `tags=tag1` → 3 pets (16). That is a silent wrong result for the spec's own suggested test.
    - `status` is `required: true` with `default: available`. Omitting it → 400 "missing required query parameter" (07), so the default never applies.
    - `getOrderById` says IDs 6–10 "will generate exceptions". Live: order 7 → 404 (18).
    - `getUserByName` documents 404. Live: 500 (21).
    - `Pet` has `xml.name: pet`. Live XML root is `<Pet>` (27).
    - `getInventory` says it "Returns pet inventories by status". The live keys are `approved`, `placed` and `delivered`, which are the `Order.status` enum, not pet statuses (14).
  - Inferred: no (the inventory key origin is inferred from the enum match)

- **[standard, medium] Contract quality: no bodies strict, no examples, untyped errors, secured ops without 401/403, thin descriptions**
  - Area: Contract and docs
  - Rule: openapi-docs › "Request bodies set `additionalProperties: false`." › "One realistic example for each request body and success response." › Errors: "One shared problem schema … referenced everywhere." › Every operation: `responses` lists "401, 403, 404, 409, 422, 429 where they apply". `description` covers "when to use it, when not to … what it changes, and whether a retry is safe."
  - Evidence: spec stats: `request_bodies_strict 0/6`, `request_bodies_with_example 0/6`, `success_responses_with_example 0/19`, `error_response_media_types {}` (0 of 45 error responses carry content), `secured_ops_without_401_or_403 9/9`, `error_responses_default_only 19`. 2/19 descriptions just repeat the summary (`addPet`, `createUsersWithListInput`). None say when not to use the operation or whether a retry is safe. `ApiResponse` (`code,type,message`) exists in `components.schemas`, but no error response references it. A full lint did not run (no validator available); this is a structural check plus spec_stats.
  - Inferred: no

- **[standard, medium] No group root, and `/api/v3/` returns 404**
  - Area: Contract and docs
  - Rule: conventions.md › Contract and docs: "Every group of routes has a root that lists its routes and doc links."
  - Evidence: 01 `GET /api/v3/` → `404 {"code":404,"message":"HTTP 404 Not Found"}`.
  - Inferred: no

- **[standard, medium] No `ETag` or `Cache-Control` on any response, and no `If-Match` on updates**
  - Area: Caching and concurrency
  - Rule: conventions.md › Caching: "Reads send an `ETag` and honour `If-None-Match` with 304." "Set `Cache-Control` explicitly on every response." "Updates to versioned resources take `If-Match` and return 412 when stale."
  - Evidence: header tally over probes 01–30: 0 `ETag`, 0 `Cache-Control`, 0 `Vary`. The spec download also had no `Cache-Control`. Contract `updatePet` and `updateUser` declare no `If-Match`. Condition for high: concurrent `PUT /pet` calls from different callers silently overwrite each other (lost update), which is untestable read-only.
  - Inferred: partly (If-Match from the contract only)

- **[standard, medium] Declared auth is not enforced (demo)**
  - Area: Auth
  - Rule: conventions.md › Auth: "Declare scopes per operation in the contract, and enforce them from the contract." rules.md: declared but not enforced is high, "unless the docs say it's a demo; then `gap` at medium."
  - Evidence: `findPetsByStatus`, `findPetsByTags` and `getPetById` declare `petstore_auth` (`read:pets`), and `getInventory` declares `api_key`. Live: no credentials → 200 (02, 08, 12, 14). Fake `Authorization: Bearer invalid` plus `api_key: invalid` → 200 with the same body (09, 15). `info.description` calls it "a sample Pet Store Server", so medium.
  - Inferred: no

- **[standard, medium] Two auth schemes, and user writes that the contract says need login carry no security**
  - Area: Auth
  - Rule: conventions.md › Auth: "One scheme for machines: bearer tokens." security.md › Access control: "Public routes are a short, explicit list."
  - Evidence: `components.securitySchemes` has `petstore_auth` (OAuth2 implicit) and `api_key` (header). `getPetById` accepts either. 10/19 operations declare no `security`, including `createUser`, `updateUser` and `deleteUser`, whose descriptions say "This can only be done by the logged in user", and `deleteOrder`. No document lists which routes are public by intent. Condition for high: if the server lets an anonymous caller delete or overwrite users, which is untestable read-only.
  - Inferred: partly (writes from the contract only)

- **[standard, medium] No rate-limit headers, and no documented body cap**
  - Area: Limits
  - Rule: conventions.md › Limits: "Send `RateLimit-*` headers." "Set a default body cap and document it."
  - Evidence: 0/30 responses carry `RateLimit-*`, `X-RateLimit-*` or `Retry-After`. The only rate header in the contract is `X-Rate-Limit` on `loginUser`'s 200 (`/paths/~1user~1login/get/responses/200/headers`). That is one route with a non-standard name, so it doesn't qualify as a documented alternative convention. No body size limit is documented. Condition for high: if the write endpoints accept unbounded bodies, which is untestable without writes.
  - Inferred: partly

- **[standard, medium] No request id, and client correlation ids are ignored**
  - Area: Observability
  - Rule: conventions.md › Observability: "`X-Request-Id` on every response. Accept a client-supplied id only if it matches a strict pattern."
  - Evidence: 02 sent `X-Request-Id: audit-req-0002` and a `traceparent`. Neither was echoed, and 0/30 responses carry any request id header. 21 is the only response with an id (`It has been logged (ID: …)`, in the body).
  - Inferred: no

- **[standard, medium] Ids are `int64` numbers, not opaque strings**
  - Area: Data types
  - Rule: conventions.md › Data: "Ids are opaque strings."
  - Evidence: spec stats `schema_formats int64: 12`. Live ids such as `1798346212190455` (02) are close to JavaScript's 2^53 safe-integer limit. Medium: flat wording, no current data loss. Condition for high: ids above 2^53, which JS clients would silently round.
  - Inferred: no

- **[standard, medium] Stored values break the documented enum (inventory)**
  - Area: Contract and docs
  - Rule: openapi-docs › "Fixed sets are enums" and "Nothing in the document describes behaviour the server doesn't have."
  - Evidence: 14 `GET /store/inventory` → `{"approved":57,"placed":108,"delivered":50,"orignal5cfd0615<>\"'&":1}`. One key is a status outside `Order.status`'s enum `[placed, approved, delivered]`. The write path accepted it, while `findPetsByStatus` enforces its enum on reads (04).
  - Inferred: yes (which write stored it is inferred)

- **[standard, low] Naming and method choices: singular collections, verb paths, POST-as-update, PUT without id in path**
  - Area: Versioning and naming
  - Rule: conventions.md › Resources and methods: "Collections are plural nouns … Items are `/v1/orders/{id}`." "PATCH updates partially." api-design › Names: "Verbs only in action sub-resources."
  - Evidence: paths `/pet`, `/user` (singular). `/pet/findByStatus`, `/pet/findByTags` and `/user/createWithList` are verbs that aren't actions. `POST /pet/{petId}` (`updatePetWithForm`) updates with query parameters. `PUT /pet` takes the id in the body, not the path.
  - Inferred: no

- **[standard, low] 405 without `Allow`**
  - Area: Errors
  - Rule: conventions.md › Errors: "405 with `Allow`."
  - Evidence: 22 `QUERY /pet/findByStatus` → 405, no `Allow`. 23 `GET /pet` → 405, no `Allow`. (OPTIONS does return `allow: HEAD,GET,OPTIONS`, 24.)
  - Inferred: no

- **[standard, low] Timestamp not named `*_at`**
  - Area: Data types
  - Rule: conventions.md › Data: "Timestamps in ISO 8601 UTC, named `*_at`."
  - Evidence: `Order.shipDate` (`format: date-time`). Live `"shipDate":"2026-12-27T04:02:03.052+00:00"` (17): the format passes, the name doesn't.
  - Inferred: no

- **[standard, low] Error message exposes an internal type name**
  - Area: Security risks
  - Rule: security.md › Output handling: "Errors contain no internals or secrets."
  - Evidence: 10 `GET /pet/abc` → `couldn't convert \`abc\` to type \`class java.lang.Long\``. Moved down from medium: it reveals only the runtime language, which the `Server: Jetty(…)` header already shows.
  - Inferred: no

## Opinions

- **[opinion, medium] `loginUser` takes the password in the query string**
  - Why: Passwords in URLs end up in proxy, CDN and server logs. The standard has no explicit rule for login GETs.
  - Evidence: contract `/paths/~1user~1login/get/parameters` (`password`, `in: query`). Not probed (session GET).
- **[opinion, medium] User records with email and phone are readable by anyone**
  - Why: `getUserByName` is unauthenticated and returns contact data. It also returns a `password` field, masked, that a read model shouldn't carry at all.
  - Evidence: 20 → `email`, `phone`, `"password":"XXXXXXXXXXX"`.
- **[opinion, low] Unknown query parameters are silently ignored**
  - Why: `limit` and `sort` were ignored without warning (30), so a caller believes it paged. The docs don't promise strict input, so this isn't a standard finding.
  - Evidence: 30.
- **[opinion, low] `Accept` is not negotiated strictly**
  - Why: `Accept: text/csv` gets JSON with 200 instead of 406 (28).
  - Evidence: 28.
- **[opinion, low] HEAD advertises `content-length: 0`**
  - Why: The GET response is 15,011 bytes (02). A HEAD should carry the GET's headers.
  - Evidence: 03.
- **[opinion, low] OAuth2 implicit flow**
  - Why: Current OAuth security guidance deprecates the implicit grant in favour of authorization code with PKCE.
  - Evidence: `components.securitySchemes.petstore_auth.flows.implicit`.
- **[opinion, low] Server banner and WADL exposure**
  - Why: `Server: Jetty(9.4.53.v20231009)` on every response, and OPTIONS returns a Jersey-generated WADL with the internal base `http://petstore3.swagger.io/api/` (24). That is version disclosure, and the WADL uses http, not https.
  - Evidence: 01–30, 24.

## Ambiguous

- **[ambiguous] `Access-Control-Allow-Origin: *` on an API that declares auth**
  - Rules: conventions.md › Auth: "`Access-Control-Allow-Origin: *` only for public APIs without credentials." against rules.md › "Public by design": the API is a public demo and enforces no auth.
  - Evidence: every response sends `access-control-allow-origin: *` and `access-control-allow-headers: Content-Type, api_key, Authorization` (01–30). The preflight from a made-up origin gets the same static headers (24). No `Access-Control-Allow-Credentials`, so cookies are excluded either way.
- **[ambiguous] CORS preflight answered with 200 and a WADL body, and allowed methods that don't match the routes**
  - Rules: The standard asks for OPTIONS 204 only for QUERY routes (query-method.md › CORS). It is silent for other routes.
  - Evidence: 24 and 25 → `200`, `application/vnd.sun.wadl+xml`. `access-control-allow-methods: GET, POST, DELETE, PUT` on every route, regardless of the route's methods (it omits HEAD, OPTIONS and QUERY).

## Agent readiness

The checklist comes from an IETF individual draft (draft-gaikwad-agent-friendly-http-api-profile-01), not a standard.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | `findPetsByStatus`, `getPetById` and the rest are unique verb-noun camelCase. Stability is from docs only. |
| 2 | Descriptions say when to use, when not to, side effects | no | 2/19 descriptions repeat the summary. None say when not to use the operation, or what side effects it has. |
| 3 | Strict inputs: enums, unknown fields rejected | no | The enum is enforced (04), but unknown params are ignored (30), and 0/6 bodies set `additionalProperties: false`. |
| 4 | Small responses, field selection, list default and maximum | no | 15 KB unpaged list (02). No `fields` and no `limit`. |
| 5 | Cursor pagination with a next step | no | No paging at all (02, 30). |
| 6 | Stable, documented list order | no | No order documented. `sort` is ignored (30). |
| 7 | Conditional reads | no | No `ETag` on 30 responses. |
| 8 | Errors with stable codes and retry advice | no | `code` is just the HTTP status. There is no `retryable`, and 404s aren't JSON (11). |
| 9 | Idempotency keys on every write with an effect | no | None in the contract (inferred). |
| 10 | Risky writes previewable and marked | no | `deletePet` and `deleteUser` have no preview and no risk metadata (contract). |
| 11 | Machine-readable limits and wait advice | no | No `RateLimit-*` or `Retry-After` (01–30). |
| 12 | Machine-readable deprecations | n/a | No operation is deprecated (spec stats `deprecated: 0`). |
| 13 | Correlation id accepted, passed through, logged | no | Client `X-Request-Id` and `traceparent` ignored (02). |
| 14 | Returned content marked as data | no | User-written text (pet names, tags, inventory keys like `orignal…<>"'&` in 14) sits in unmarked fields. |

Totals: yes 1, no 12, n/a 1, not checked 0 → **gap**, medium. No single item blocks an agent outright. Multi-status search needs one call per status, because of 05 and 06.

## Insights

- **Strengths:**
  - Enum validation on the query string is real, and its message is precise: it names the parameter and the allowed values (04). Missing required parameters get a clear 400 (07, 13).
  - The contract is clean structurally: 0 unresolved refs, 0 duplicate operationIds, all 3 tags defined and described, and a summary on every operation.
  - The 500 response is generic and carries a log id (21): the right instinct, though it belongs on every response.
  - Content negotiation for XML works (27).
- **Patterns:**
  - **Framework defaults stand in for a shared layer.** Jersey/JAX-RS behaviour explains much of what's above: the `{code,message}` envelope, 405 without `Allow`, WADL on OPTIONS, the Java conversion error text, static CORS headers, and the lack of a request id or caching. No single API-wide middleware sets errors, ids or cache headers. That one missing layer is the root of the Errors, Caching, Observability and Limits rows.
  - **The descriptions were written for humans trying the demo, not for clients.** "Use tag1, tag2, tag3 for testing" and "try integer IDs with value <= 5 or > 10" are tutorial text. Where they make testable claims, the server contradicts them (12, 18).
  - **The spec's error responses are placeholders.** All 45 error responses are description-only, with no schema, so nothing caught the plain-text 404s or the 500 on a missing user.
- **Surprises:**
  - The spec's own testing hint, `tags=tag1,tag2`, returns an empty 200 (12). A single tag returns three pets (16). That is a silent wrong answer, not an error.
  - Repeating `status` drops every value after the first (06). Neither documented way to ask for several statuses works.
  - "Pet inventories by status" returns *order* statuses (14), including a key that isn't in any enum.
  - The declared OAuth/api_key auth is decorative. Fake credentials get the same 200 as none (09, 15).

## Not checked

- All 11 write operations (PUT, POST, DELETE): forbidden by the user's read-only rule. Body caps, unknown-field rejection on bodies, idempotency behaviour, `If-Match`, and auth on writes were read from the contract only.
- `loginUser` and `logoutUser`: session GETs, skipped by rule (`n/a (session)`).
- Wrong-scope and other-caller checks: no test credential. With auth unenforced, they wouldn't distinguish anything anyway.
- `If-None-Match`/304: the server sends no `ETag`, so there was nothing to send back.
- 413 oversized body: no documented limit.
- 429 behaviour and real rate limits: no limit signalled, and the budget doesn't allow load.
- Production behaviour, Testing and Clients: no status page, changelog, test suite or SDK examined. The public GitHub repo was not inspected.
- Full OpenAPI lint: no validator available. Only a structural check and spec_stats ran.
- Trailing-slash and case variants beyond one probe (29: `/pet/findByStatus/` behaves like no slash).

## Requests sent

- GET: 26
- HEAD: 1
- OPTIONS: 2
- QUERY: 1 (`/pet/findByStatus`, the 405 check on a GET-only route)
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 30 of 30

## Next steps

Offered, not taken:

- `findPetsByStatus`, `findPetsByTags`: add `limit` (default and `maximum`) and an opaque `cursor`. Return `{data, page:{limit,next_cursor}}` plus `Link: rel="next"`. Reason: unbounded lists (02).
- `findPetsByStatus` parameter `status`: change the schema to `type: array, items: {enum…}`, with `style: form, explode: false` if comma-separated is the intent, and make the server honour it. Or reword the description. Drop `default` or `required`, one of the two. Reason: 05, 06, 07.
- `findPetsByTags` parameter `tags`: set `explode: false` to match "comma separated", and make the server split on commas. Reason: 12 vs 16.
- All operations: add a shared `Problem` schema (RFC 9457) under `components.responses`, and reference it from every 4xx and 5xx. Fix the plain-text 404 bodies. Reason: 11, 18, 19, and 0/45 typed errors.
- `getUserByName`: return 404 for unknown users, as documented. Reason: 21.
- `getInventory`: correct the description (it counts orders) and validate `Order.status` on write. Reason: 14.
- Creating POSTs: document and honour `Idempotency-Key`, and return `201` with `Location`. Reason: duplicate creates on retry.
- Secured operations: add `401` and `403` responses (9/9 missing). Either enforce auth or remove `security` from the read operations and state that the demo is public. Reason: 02, 09.
- Request bodies: add `additionalProperties: false` and one realistic example each. Add success examples. Reason: 0/6, 0/19.
- Shared layer: `X-Request-Id`, `Cache-Control`, `ETag` on reads, `Allow` on 405, `RateLimit-*`. Reason: absent on all 30 responses.
