# API audit report

## Summary

- **API:** Swagger Petstore - OpenAPI 3.0 (`info.version` 1.0.27). Base URL `https://petstore3.swagger.io/api/v3`. Contract at `https://petstore3.swagger.io/api/v3/openapi.json` (`openapi: 3.0.4`, `servers: [{url: /api/v3}]`). Server: Jetty 9.4.53 with Jersey 2.40 (probe 20).
- **Scope:** 19 operations on 13 paths (spec stats: 8 GET, 6 POST, 3 DELETE, 2 PUT). Under 50 operations, so no sampling. I probed every GET operation except `loginUser` and `logoutUser`: 6 of 8. The contract documents those two as creating and ending a session, so I skipped them. I also sent HEAD to two GET routes, one CORS preflight (OPTIONS) and one QUERY for the 405 check. I only read the 11 write operations (POST, PUT, DELETE) and the two session GETs in the contract. I sent no request bodies. 28 of 30 budgeted requests were used; the spec download is not counted. No validator was installed (`spectral`, `redocly`, `swagger-cli` and `openapi-spec-validator` are all absent), so the spec got a structural check through `spec_stats.py` and no full lint.
- **Graded against:** the `api-design` standard, not the provider's own guidelines. Several rules (cursor pagination, idempotency keys, rate-limit headers, request ids) were written for production systems larger than a demo store. I applied them as written.
- **Overall:** This is a small, consistent demo API, and its info block calls it a "sample Pet Store Server". Reads work and are served publicly. Invalid input gets a quick 400. It falls short of the standard on most cross-cutting conventions. No response carries `Cache-Control`, `ETag`, `Vary`, a request id or rate-limit headers. Errors use a custom `{code, message}` body instead of problem details, and some 404s send plain text labelled `application/json`. A lookup of a missing user returns 500, while the contract promises 404. List routes return the whole set with no limit, and `limit` is silently ignored. Auth is declared on the pet and inventory reads but not enforced (a demo, so `gap` at medium). **Fix first:** bound the list routes with a default and maximum page size and cursor paging. The store accepts public writes, so `findByStatus` grows without limit (14.5 KB already in probe 01).
- **Top three findings:**
  - high: list routes are unbounded, and `limit` is ignored (probes 01, 25).
  - high (inferred from the contract): no creating POST accepts an `Idempotency-Key` (`addPet`, `placeOrder`, `createUser`, `createUsersWithListInput`).
  - medium: a missing user returns 500 instead of the documented 404, and so does the inherited-property key `constructor` (probes 21, 17).

## Scorecard

| Area | Result | Severity if gap or missing | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | Spec served at a stable path (spec download). No route index: `GET /api/v3/` → 404 (probe 22). Live behaviour disagrees with the contract: comma-separated `status` is rejected (probe 05), a missing user gives 500, not 404 (probe 21), and 404 bodies are plain text (probes 10, 14, 28). 45 error responses, none with a schema or media type (spec stats `error_response_media_types: {}`). 0 of 6 request bodies and 0 of 19 success responses have an example. `status` is `required: true` and also has a `default`. The `updateUser`, `deleteUser` and `createUser` descriptions say "This can only be done by the logged in user", but those operations declare no `security`. |
| Versioning and naming | gap | medium | `/api/v3` prefix is one scheme (pass). Collections are singular (`/pet`, `/user`, `/store/order`). Verbs in paths (`findByStatus`, `findByTags`, `login`, `logout`, `createWithList`, `uploadImage`). Creating POSTs document `200`, not `201` with `Location`. `GET /user/logout` changes session state (contract). Field naming is consistently camelCase (pass). |
| Data types (dates, money) | gap | low | `shipDate` is ISO 8601 UTC (`2026-12-27T04:02:03.052+00:00`, probe 13) but isn't named `*_at`. Ids are int64 numbers, not opaque strings (spec `Pet.id`, `Order.id`). No money fields. |
| Errors | gap | medium | `application/json` `{code, message}` instead of RFC 9457 (probes 03, 04, 09, 18, 19). Plain-text 404 labelled `application/json` (probes 10, 14, 28). 500 for a missing user (probes 17, 21). 405 without `Allow` (probe 19). 400 where the standard says 422 for a well-formed but invalid enum (probe 03). |
| Lists | missing | high | `findByStatus` returns every match: 14,507 bytes for `available` (probe 01). `limit=1`, `cursor` and `sort` are silently ignored, and 10 items come back (probe 25). No paging parameters, `page` object or `Link` header in the spec or responses. |
| Caching and concurrency | gap | medium | No `ETag`, `Cache-Control` or `Vary` on any of 28 responses. The same URL returns JSON or XML depending on `Accept` (probes 07, 23), with no `Vary: Accept`. `If-Match` is not in the contract for `PUT /pet` or `PUT /user/{username}`. |
| Retries and idempotency | missing | high | No operation documents `Idempotency-Key` (spec stats `headers_documented: {}`; the contract has no such parameter). Inferred from the contract. No writes were sent. |
| Limits | gap | medium | No `RateLimit-*` or `Retry-After` on any response (probes 01–28). The only rate header in the contract is the non-standard `X-Rate-Limit`, on the `loginUser` 200 response alone. Body-size cap: not checked (needs write bodies). |
| Auth | gap | medium | Declared but not enforced. `getPetById` declares `api_key` or `petstore_auth`, yet it serves with no credential (probe 07) and with `api_key: invalid` (probe 08). `getInventory` declares `api_key` and also serves both ways (probes 11, 12). `findByStatus` and `findByTags` declare `petstore_auth` and serve without it (probes 01, 06). The info block says "sample Pet Store Server", so this is a demo: `gap`, medium. Two schemes (`apiKey` header, `oauth2` implicit), not one bearer scheme for machines. Scopes are declared per operation (pass). |
| Security risks | gap | medium | 400 messages expose an internal type name: `couldn't convert \`abc\` to type \`class java.lang.Long\`` (probes 09, 15). CORS `Access-Control-Allow-Origin: *` with no credentials header (probe 20). The standard allows that for public APIs without credentials (pass). 500 bodies are generic and carry a log id (probes 17, 21) (pass). |
| Production behaviour | not checked | | No access to deploy pipeline, status page or changelog. None looked up within scope. |
| Observability | gap | medium | No `X-Request-Id` on any response. A client-supplied `X-Request-Id: audit-test-0001` and `traceparent` were not echoed (probe 23). 500 bodies include `It has been logged (ID: …)` in the message text only (probes 17, 21). |
| Testing | not checked | | No access to the provider's test suite. The source repo is linked from `info.description` but was not inspected. |
| Clients | not checked | | No official typed SDK or CLI identified. Generated clients via Swagger Codegen exist in general, but none were verified as official for this host. |
| Agent readiness | gap | medium | 2 of 14 items yes or n/a, 12 no, 0 not checked. See the Agent readiness table. Checklist is an IETF individual draft. |
| QUERY fit | pass | | No read takes a body, and no GET encodes nested structures. `findByTags` takes a flat array of strings, and `findByStatus` takes one enum. All reads stay GET. The 405 check reached the app: Jersey answered 405 (probe 19), so no edge blocks QUERY. |

## Operations

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| PUT | /pet | petstore_auth (write:pets, read:pets) | write | yes | contract only | n/a (write) |
| POST | /pet | petstore_auth | write (creates) | yes | contract only | keep POST (write) |
| GET | /pet/findByStatus | petstore_auth declared, not enforced | read | yes | probes 01, 02 (HEAD), 03, 04, 05, 19 (QUERY 405), 20 (OPTIONS), 25 | keep GET |
| GET | /pet/findByTags | petstore_auth declared, not enforced | read | yes | probes 06, 27 | keep GET |
| GET | /pet/{petId} | api_key or petstore_auth declared, not enforced | read | yes | probes 07, 08, 09, 10, 23, 24 (HEAD), 26, 28 | keep GET |
| POST | /pet/{petId} | petstore_auth | write (updates via query params) | yes | contract only | n/a (write) |
| DELETE | /pet/{petId} | petstore_auth | write | yes | contract only | n/a (write) |
| POST | /pet/{petId}/uploadImage | petstore_auth | write (upload) | yes | contract only | keep POST (write) |
| GET | /store/inventory | api_key declared, not enforced | read | yes | probes 11, 12 | keep GET |
| POST | /store/order | none | write (creates) | yes | contract only | keep POST (write) |
| GET | /store/order/{orderId} | none | read | yes | probes 13, 14, 15 | keep GET |
| DELETE | /store/order/{orderId} | none | write | yes | contract only | n/a (write) |
| POST | /user | none (description says logged-in user) | write (creates) | yes | contract only | keep POST (write) |
| POST | /user/createWithList | none | write (creates) | yes | contract only | keep POST (write) |
| GET | /user/login | none | session (creates) | yes | not probed: GET that creates a session | n/a (write) |
| GET | /user/logout | none | session (ends) | yes | not probed: GET that ends a session | n/a (write) |
| GET | /user/{username} | none | read | yes | probes 16, 17, 21 | keep GET |
| PUT | /user/{username} | none (description says logged-in user) | write | yes | contract only | n/a (write) |
| DELETE | /user/{username} | none (description says logged-in user) | write | yes | contract only | n/a (write) |
| GET | / (under /api/v3) | none | read | no (not in contract) | probe 22: 404 `{"code":404,"message":"HTTP 404 Not Found"}` | keep GET |
| OPTIONS | any route | none | read | no (Jersey auto-generated) | probe 20: 200 `application/vnd.sun.wadl+xml`, `allow: HEAD,GET,OPTIONS` | n/a |

No contract route returned 404 for a valid input. The unknown route `/api/v3/does-not-exist` returned a JSON 404 (probe 18).

## Findings

Standard violations only, most severe first:

- **[standard, high] List routes are unbounded and ignore paging parameters**
  - Area: Lists
  - Rule: conventions, Lists: "`limit` has a default and a maximum. `sort` and `fields` are allowlisted." "Cursor pagination: a `data` array, a `page` object with `limit` and `next_cursor`, and a `Link` header with `rel=\"next\"`." Section 3 of the audit skill names "an unbounded list" as high.
  - Evidence: probe 01, `GET /pet/findByStatus?status=available` → 200, 14,507-byte bare JSON array, no paging fields or `Link`. Probe 25, `?status=sold&limit=1&cursor=abc&sort=name` → 200 with 10 items: `limit`, `cursor` and `sort` silently ignored. The spec declares no paging parameters on `findByStatus` or `findByTags`. The store accepts public writes, so result size has no upper bound (availability impact).
  - Inferred: no

- **[standard, high] Creating POSTs don't accept `Idempotency-Key`**
  - Area: Retries and idempotency
  - Rule: conventions, Retries and idempotency: "Creating POSTs accept `Idempotency-Key`. Store the outcome per caller and key, for a bounded time, and replay it."
  - Evidence: contract `paths./pet.post` (`addPet`), `paths./store/order.post` (`placeOrder`), `paths./user.post` (`createUser`) and `paths./user/createWithList.post` declare no `Idempotency-Key` header parameter. Spec stats `headers_documented: {}`. Rated high for data impact: a retried `placeOrder` or `addPet` after a timeout creates a duplicate record.
  - Inferred: yes. Read from the contract; no writes sent.

- **[standard, medium] Missing user returns 500, not the documented 404; `constructor` too**
  - Area: Errors
  - Rule: conventions, Errors: "404 missing" and "Lookups by caller-supplied keys must not match inherited object properties (for example `constructor`). Those return 404." Status-code choice starts at low. Raised to medium because a 500 tells clients the server failed and invites retries of a request that can never succeed. It also contradicts the contract, which documents `404: User not found` for `getUserByName`.
  - Evidence: probe 21, `GET /user/no-such-user-audit-x` → `500 {"code":500,"message":"There was an error processing your request. It has been logged (ID: 05d7476d968efbd7)"}`. Probe 17, `GET /user/constructor` → same 500. Because an ordinary missing name also gives 500, the cause is missing-user handling, not inherited-property matching. Compare pets and orders, which return 404 (probes 10, 14).
  - Inferred: no

- **[standard, medium] Errors are not RFC 9457 problem details**
  - Area: Errors
  - Rule: conventions, Errors: "Use RFC 9457 `application/problem+json` for every error", with "a stable `type`, a `request_id`, and field-level errors" (api-design section 4).
  - Evidence: probe 03 → `400 application/json {"code":400,"message":"Input error: query parameter \`status value \`bogus\` is not in the allowable values …"}`. Probes 04, 09, 15, 18 and 19 use the same shape: no `type`, `title`, `request_id` or `errors[]`. The contract gives no error response a schema (45 error responses, `error_response_media_types: {}`). Not scored as a documented alternative convention: no provider docs describe `{code, message}` as the error format, and the API doesn't apply it consistently (see the next finding).
  - Inferred: no

- **[standard, medium] 404 bodies are plain text labelled `application/json`**
  - Area: Errors
  - Rule: conventions, Errors: "Use RFC 9457 `application/problem+json` for every error". api-design section 4: "one problem-details shape … for every error".
  - Evidence: probe 10, `GET /pet/987654321098` → `404`, `content-type: application/json`, body `Pet not found` (13 bytes, not valid JSON). Probe 28 (`/pet/-1`) is the same. Probe 14, `GET /store/order/7` → `404`, `content-type: application/json`, body `Order not found`. The route-level 404 in probe 18 is JSON, so even 404s use two shapes.
  - Inferred: no

- **[standard, medium] No `ETag`, `Cache-Control` or `Vary` on any response**
  - Area: Caching and concurrency
  - Rule: conventions, Caching: "Reads send an `ETag` and honour `If-None-Match` with 304." "Set `Cache-Control` explicitly on every response." "Send `Vary` for every request header that changes the response."
  - Evidence: none of probes 01–28 carries `etag`, `cache-control` or `vary`. Probe 07 (`Accept: application/json`) and probe 23 (`Accept: application/xml`) on `/pet/10` return different representations with no `Vary: Accept`. Because no ETag was sent, `If-None-Match`/304 could not be exercised.
  - Inferred: no

- **[standard, medium] Auth declared in the contract but not enforced (demo)**
  - Area: Auth
  - Rule: security, Access control: "Every route's auth and scope match the contract." The audit skill's judgment case: declared but not enforced is high, "unless the docs say the API is a demo. Then score it `gap` at medium." `info.description` says "This is a sample Pet Store Server".
  - Evidence: probe 07, `GET /pet/10` with no credential → 200 pet. Probe 08 with `api_key: invalid` → 200 pet. Probes 11 and 12, `GET /store/inventory` → 200 with and without a fake key. Probes 01 and 06 serve `findByStatus` and `findByTags` with no OAuth token, though both declare `petstore_auth`.
  - Inferred: no

- **[standard, medium] More than one machine auth scheme, and none is bearer**
  - Area: Auth
  - Rule: conventions, Auth: "One scheme for machines: bearer tokens."
  - Evidence: `components.securitySchemes` declares `api_key` (`apiKey`, header `api_key`) and `petstore_auth` (`oauth2`, implicit flow). `getPetById` accepts either.
  - Inferred: no (from the contract)

- **[standard, medium] Error messages expose internal type names**
  - Area: Security risks
  - Rule: security, Output handling: "Errors contain no internals or secrets." Strong wording with negligible impact, so medium.
  - Evidence: probe 09, `GET /pet/abc` → `400 {"message":"Input error: couldn't convert \`abc\` to type \`class java.lang.Long\`"}`. Probe 15 (`/store/order/abc`) is the same.
  - Inferred: no

- **[standard, medium] Contract and live behaviour drift apart**
  - Area: Contract and docs
  - Rule: conventions, Contract and docs: "Derive routing, auth scopes and validation from the contract where you can, so they can't drift apart." The rule has a stated exception ("where you can"), so medium.
  - Evidence:
    - The `findByStatus` description says "Multiple status values can be provided with comma separated strings", but probe 05 (`status=available,sold`) → 400 "not in the allowable values". The schema is a single-value `enum` string.
    - `getUserByName` documents `404: User not found`, but probe 21 returns 500.
    - The `status` parameter is `required: true` with `default: available`, and the default never applies (probe 04 → 400 "missing required query parameter").
    - `getInventory` is summarised as "Returns pet inventories by status", but the keys returned are order statuses (`approved`, `placed`, `delivered`) plus a free-form key (probe 11). Pet statuses are `available`, `pending` and `sold`.
    - `updateUser`, `deleteUser` and `createUser` say "This can only be done by the logged in user" but declare no `security`.
  - Inferred: no for the probed items. The user-write auth mismatch is read from the contract.

- **[standard, medium] No root index for the route group**
  - Area: Contract and docs
  - Rule: conventions, Contract and docs: "Every group of routes has a root that lists its routes and doc links."
  - Evidence: probe 22, `GET /api/v3/` → `404 {"code":404,"message":"HTTP 404 Not Found"}`.
  - Inferred: no

- **[standard, medium] No rate-limit headers**
  - Area: Limits
  - Rule: conventions, Limits: "Rate-limit by a key callers can't mint for free … Send `RateLimit-*` headers."
  - Evidence: no `ratelimit-*`, `x-ratelimit-*` or `retry-after` on any of probes 01–28. The contract documents only `X-Rate-Limit` ("calls per hour allowed by the user"), on the `loginUser` 200 response, which wasn't probed.
  - Inferred: no

- **[standard, medium] No request id on responses**
  - Area: Observability
  - Rule: conventions, Observability: "`X-Request-Id` on every response. Accept a client-supplied id only if it matches a strict pattern. Otherwise generate one."
  - Evidence: probe 23 sent `X-Request-Id: audit-test-0001` and `traceparent`, and the response carries neither. No other probe returns a request-id header. The 500 bodies embed a log id in the message text only (probes 17, 21).
  - Inferred: no

- **[standard, medium] `GET /user/logout` changes state**
  - Area: Versioning and naming (resources and methods)
  - Rule: conventions, Resources and methods: "GET reads." This is a flat rule. The impact is small (a cross-site GET can end a session), so medium.
  - Evidence: contract `paths./user/logout.get`, "Logs out current logged in user session". `GET /user/login` likewise creates a session. Neither was probed.
  - Inferred: yes (from the contract)

- **[standard, low] Collections are singular, and paths contain verbs**
  - Area: Versioning and naming
  - Rule: conventions, Resources and methods: "Collections are plural nouns (`/v1/orders`)." api-design section 4: "Verbs only in action sub-resources."
  - Evidence: contract paths `/pet`, `/user`, `/store/order`, `/pet/findByStatus`, `/pet/findByTags`, `/user/createWithList`, `/pet/{petId}/uploadImage`.
  - Inferred: no

- **[standard, low] Creation returns 200, not 201 with `Location`; POST used for a partial update**
  - Area: Versioning and naming (resources and methods)
  - Rule: conventions, Resources and methods: "`201 Created` with a `Location` header for creation." "POST creates or triggers. … PATCH updates partially."
  - Evidence: contract `addPet`, `placeOrder` and `createUser` document `200` only. `updatePetWithForm` (`POST /pet/{petId}`) updates `name` and `status` from query parameters.
  - Inferred: yes (from the contract)

- **[standard, low] 405 without `Allow`**
  - Area: Errors
  - Rule: conventions, Errors: "405 with `Allow`."
  - Evidence: probe 19, `QUERY /pet/findByStatus` → `405 {"code":405,"message":"HTTP 405 Method Not Allowed"}` with no `allow` header. The same route's OPTIONS response does carry `allow: HEAD,GET,OPTIONS` (probe 20).
  - Inferred: no

- **[standard, low] 400 for a well-formed but invalid value**
  - Area: Errors
  - Rule: conventions, Errors: "400 malformed … 422 well-formed but invalid."
  - Evidence: probe 03, `status=bogus` (well-formed, outside the enum) → 400. Probe 04 (missing required parameter) → 400 is arguably correct.
  - Inferred: no

- **[standard, low] Timestamp and id conventions**
  - Area: Data types
  - Rule: conventions, Data: "Timestamps in ISO 8601 UTC, named `*_at`." "Ids are opaque strings."
  - Evidence: probe 13, `"shipDate":"2026-12-27T04:02:03.052+00:00"` is the right format with the wrong name. `id` fields are int64 numbers in every schema and response (probes 07, 13, 16).
  - Inferred: no

## Opinions

Practices the standard doesn't require. Not counted in the scorecard.

- **[opinion, medium] Password sent in the query string on `GET /user/login`**
  - Why: credentials in URLs end up in access logs, proxies and browser history. The standard mentions this only as a reason to prefer QUERY ("sensitive values in logs and history") and has no flat rule against it.
  - Evidence: contract `paths./user/login.get.parameters`: `password`, `in: query`, "The password for login in clear text".
- **[opinion, medium] Unauthenticated user lookup returns email, phone and a `password` field**
  - Why: `getUserByName` is public in the contract, so this matches the contract, but it exposes personal data to anyone who can guess a username. The password value is masked.
  - Evidence: probe 16 → `{"username":"user1",…,"email":"email1@test.com","password":"XXXXXXXXXXX","phone":"123-456-7890",…}`.
- **[opinion, low] Server and framework versions disclosed**
  - Why: `server: Jetty(9.4.53.v20231009)` appears on every response. OPTIONS returns an auto-generated WADL naming `Jersey: 2.40`. Both help an attacker pick exploits, and the Jetty 9.4 line is past community end of life (not verified here).
  - Evidence: probes 01–28 (Server header). Probe 20 (WADL body).
- **[opinion, low] OAuth implicit flow**
  - Why: current OAuth security guidance discourages the implicit grant in favour of authorization code with PKCE.
  - Evidence: `components.securitySchemes.petstore_auth.flows.implicit`.
- **[opinion, low] HEAD on the list route reports `content-length: 0`**
  - Why: GET streams 14.5 KB with no `content-length` (probe 01), while HEAD claims `0` (probe 02). Clients that size downloads from HEAD get a wrong answer. `HEAD /pet/10` correctly reports 62 (probe 24, matches probe 07).
  - Evidence: probes 01, 02, 07, 24.
- **[opinion, low] `Accept: text/plain` silently gets JSON instead of 406**
  - Why: lenient content negotiation hides client mistakes. The standard doesn't list 406.
  - Evidence: probe 26 → 200 `application/json`.

## Ambiguous

- **[ambiguous] `If-Match` on `PUT /pet` and `PUT /user/{username}`**
  - Rules: conventions, "Updates to versioned resources take `If-Match` and return 412 when stale". The standard doesn't say whether a resource with no version field counts as versioned. The schemas have no version or ETag.
  - Evidence: no `If-Match` parameter in the contract for either PUT. Not probed (writes).
- **[ambiguous] CORS allows `*` while auth is declared**
  - Rules: conventions, Auth: "`Access-Control-Allow-Origin: *` only for public APIs without credentials." The API is public in practice (auth isn't enforced) and sends no `Access-Control-Allow-Credentials`, but the contract declares `api_key` and OAuth. Whether it counts as "public" depends on which you trust. If auth were enforced through the `api_key` header, `*` would still be safe without credentials mode, but the rule's wording would be unmet.
  - Evidence: probe 20, `access-control-allow-origin: *`, `access-control-allow-headers: Content-Type, api_key, Authorization`, no allow-credentials.

## Agent readiness

Checklist from the IETF individual draft *draft-gaikwad-agent-friendly-http-api-profile-01* (a draft, not a standard). 2 of 14 yes or n/a, 12 no, 0 not checked → gap, medium. No item blocks a read; writes were not tested.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | Every operation has a unique `operationId` (spec stats: 0 missing, 0 duplicates). |
| 2 | Descriptions say when to use, when not, and side effects | no | Descriptions are one line ("Returns a single pet."). No when-not or side effects. `getOrderById` says "Other values will generate exceptions", which isn't what happens (probe 14 → 404). |
| 3 | Strict inputs: enums, unknown fields rejected | no | Enums are present (`status`), but unknown query parameters are silently accepted (probe 25). No request body is `additionalProperties: false` (spec stats `request_bodies_strict: 0`). |
| 4 | Small responses, field selection, list default and max sizes | no | No field selection. Lists are unbounded (probe 01, 14.5 KB). |
| 5 | Cursor pagination with next step | no | None (probe 25). |
| 6 | Stable, documented order for every list | no | No order documented. Results appear id-ordered for seeded rows, then by insertion (probe 01), undocumented. |
| 7 | Conditional reads (`ETag`, `If-None-Match`) | no | No `ETag` on any response. |
| 8 | Errors with stable codes and retry advice | no | `code` is just the HTTP status. No `type` or `retryable`. A 500 for a missing user implies the call can be retried (probe 21). |
| 9 | Idempotency keys on every write with an effect | no | Not in the contract for any of the 11 writes. |
| 10 | Risky writes previewed or confirmed, marked in the description | no | `deletePet`, `deleteUser` and `deleteOrder` have no preview, confirmation or risk extension. |
| 11 | Machine-readable limits and wait advice | no | No `RateLimit-*` or `Retry-After` (probes 01–28). |
| 12 | Deprecations machine-readable and named | n/a | No deprecated operations (spec stats `deprecated: 0`). |
| 13 | Correlation id accepted, passed through, logged | no | Client `X-Request-Id` and `traceparent` ignored (probe 23). The API's own log id appears only in 500 message text. |
| 14 | Returned content marked as data | no | User-supplied strings come back unmarked, including as map keys. `GET /store/inventory` returns the key `orignal5cfd0615<>"'&` (probe 11), and pet names and tags are free text (probe 01). |

## Not checked

- Every write operation (`updatePet`, `addPet`, `updatePetWithForm`, `deletePet`, `uploadFile`, `placeOrder`, `deleteOrder`, `createUser`, `createUsersWithListInput`, `updateUser`, `deleteUser`). The user forbade PUT, PATCH, DELETE and state-changing POSTs, and the contract describes every POST here as creating or updating.
- `GET /user/login` and `GET /user/logout`. The contract documents them as creating and ending a session, and the skill says to skip such GETs.
- Request-body checks (missing field, wrong type, unknown field, 413 oversized, 415 media type, 422). Every body-taking operation is a write.
- Body-size cap. It needs write bodies, and the limit is undocumented.
- Wrong scope and another caller's resource. No credentials were provided, and auth isn't enforced anyway.
- `If-None-Match` / 304. No `ETag` was ever sent, so there was nothing to send back.
- 429 behaviour and `Retry-After`. No rate limiter was observed within 28 requests, and none was provoked by design.
- Production behaviour, Testing, Clients. No access, and no public status page, test suite or official SDK was looked up within scope.
- Full OpenAPI lint. No validator was installed; only the structural `spec_stats.py` check ran (0 unresolved `$ref`s, no duplicate operationIds).
- Rendered docs page at the host root. Not fetched, so the existence of rendered docs next to the spec was not confirmed.
- QUERY on routes passing fit steps 1–4. No route reached step 2, so only the one 405 check was sent.

## Requests sent

- GET: 24
- HEAD: 2
- OPTIONS: 1
- QUERY: 1 (`/pet/findByStatus?status=available`, the once-per-audit 405 check. Answered 405 by the app, probe 19.)
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 28 of 30

Raw requests and responses: `scratch/probes/01.txt` through `28.txt`. `02.txt` was rebuilt from the captured console output after a script error overwrote it. Its request and headers are verbatim.

## Next steps

These are offered, not taken. Contract fixes are written for `openapi-docs`:

- **`findByStatus`, `findByTags`:** add `limit` (default 20, maximum 100) and `cursor` query parameters. Return `{data, page: {limit, next_cursor}}` with a `Link: rel="next"` header. Reason: unbounded public list (high).
- **`addPet`, `placeOrder`, `createUser`, `createUsersWithListInput`:** add an optional `Idempotency-Key` header parameter and document replay and 409 behaviour. Reason: duplicate records on retry.
- **All operations:** replace the empty `400`/`404`/`default` responses with `application/problem+json` referencing one `Problem` schema (`type`, `title`, `status`, `detail`, `instance`, `request_id`, `errors[]`). Make the server send JSON on every 404. Reason: one error shape, machine-readable codes.
- **`getUserByName`:** return 404 for an unknown username, as documented. Add a regression test for `constructor` and other inherited-property names.
- **`findByStatus`:** either declare `status` as `type: array` with `style: form, explode: false` so comma-separated values work as the description says, or remove the sentence. Drop `default` or `required: true`, since they contradict each other.
- **`getInventory`:** correct the summary to say the keys are order statuses, or return pet statuses.
- **`updateUser`, `deleteUser`, `createUser`:** declare `security`, or remove "This can only be done by the logged in user".
- **`loginUser`, `logoutUser`:** move to `POST /sessions` and `DELETE /sessions/current` with credentials in the body. Reason: GETs shouldn't change state, and passwords shouldn't be in URLs.
- **Server-wide:** send `Cache-Control`, `ETag` with 304 support, `Vary: Accept`, `X-Request-Id`, `RateLimit-*` headers, and `Allow` on 405. Add a `GET /api/v3/` index listing the routes and the spec link. Stop including Java type names in 400 messages.
