# API audit report

## Summary

- **API:** Swagger Petstore, OpenAPI 3.0 demo (`info.version` 1.0.27). Base URL `https://petstore3.swagger.io/api/v3`. Contract: `https://petstore3.swagger.io/api/v3/openapi.json` (`openapi: 3.0.4`, minified, so evidence uses JSON pointers). Server: `Jetty(9.4.53.v20231009)` running Jersey 2.40 (probe 22).
- **Scope:** 19 operations on 13 paths (spec stats: 8 GET, 6 POST, 3 DELETE, 2 PUT). Below the 50-operation threshold, so every operation was read in the contract. Live probes went only to the 6 read-only GETs that are not session routes (`findPetsByStatus`, `findPetsByTags`, `getPetById`, `getInventory`, `getOrderById`, `getUserByName`), plus HEAD, CORS, method and discovery checks. The 11 writes and the 2 session GETs (`loginUser`, `logoutUser`) were read only. 30 requests of a 30-request budget, all unauthenticated (no test credential was given). Areas chosen for depth: (1) search and filtering (`findByStatus` and `findByTags` parameter encoding, enums, limits); (2) the core `Pet` resource (content negotiation, conditional reads, HEAD, error bodies); (3) declared security against enforced security; (4) the `user` group, which holds personal data and has no declared auth.
- **Graded against:** the `api-design` standard (plus `openapi-docs` for Contract and docs), not Swagger's own guidelines. Petstore is a deliberate sample, and many rules here were written for production systems. They are applied as written. The auth-enforcement finding uses the demo exception (medium, not high).
- **Overall:** The contract is well formed (no broken refs, unique verb-noun operation ids, every operation has a summary and description), and input validation comes from the contract: bad enums, missing required parameters and wrong types all get a precise 400. But the contract and the server disagree in the places clients rely on most. The two search descriptions promise comma-separated values that the schema and the server reject or silently ignore. Declared auth isn't enforced. A missing user returns 500, where the spec documents 404. A missing pet returns a plain-text body labelled `application/json`. Underneath that, the standard's shared layers are absent: no paging or limit, no `ETag` or `Cache-Control`, no request id, no rate-limit headers, no problem+json, no idempotency keys. Fix first: make the search contract say what the server does (array-typed `status`, `explode: true`, no "comma separated" prose), and add a `limit` with a maximum. Those are the two places a client that trusts the docs gets wrong data back without any error.
- **Top three findings:**
  - high: lists are unbounded. `findByStatus` returned all 66 matches, and `limit=1` was ignored (probes 01, 27).
  - high (inferred, contract): `createUser`, `updateUser`, `deleteUser` and `deleteOrder` declare no security, though their descriptions say "This can only be done by the logged in user". Anyone could change or delete any user.
  - high: anyone can read a user record (email, phone, a masked `password` field) without credentials (probe 19). `loginUser` also puts the clear-text password in the query string (contract).

## Scorecard

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | Search descriptions contradict schema and server (02, 13). Missing user returns 500 where 404 is documented (23). 9 secured operations without 401 or 403. 0 of 6 structured request bodies strict or with examples. 0 of 19 success responses with examples. No error schemas (45 error responses without a body). `getOrderById` description promises data the server doesn't have (16). No full lint ran: structural check only via spec_stats (0 unresolved refs, 0 duplicate operation ids). |
| Versioning and naming | gap | medium | `POST /pet/{petId}` updates (`#/paths/~1pet~1{petId}/post`). Creates return 200, not 201 with `Location` (spec stats: `creates_201: 0`). Singular collections and verbs in paths (`/pet/findByStatus`, `/user/createWithList`). One version scheme in the path (`/api/v3`). camelCase used throughout. |
| Data types (dates, money) | gap | low | `Order.shipDate` is `date-time` but not named `*_at`. Ids are `int64` integers, not opaque strings. No money fields (spec stats: 0 money-like fields, `Order` carries no price). |
| Errors | gap | medium | Not problem+json. Shapes: `{"code","message"}` JSON (02, 21) and plain text under `application/json` (10, 16). 405 has no `Allow` (21, 30). Unknown user returns 500 (20, 23). |
| Lists | gap | high | No paging, `limit` ignored (27). 66 items in one response (03). No documented order. |
| Caching and concurrency | missing | medium | No `ETag` or `Cache-Control` on any of 30 responses. `If-None-Match` ignored (26). No `Vary: Accept` though JSON and XML are negotiated (06, 12). No `If-Match` on `PUT /pet` or `PUT /user/{username}`. |
| Retries and idempotency | missing | high | No `Idempotency-Key` on any of the 4 creating POSTs (`addPet`, `placeOrder`, `createUser`, `createUsersWithListInput`). Contract only, inferred. |
| Limits | gap | medium | No rate-limit headers on any of 30 responses. No body cap documented. `createUsersWithListInput` takes an array with no `maxItems`. Body caps not tested (writes): high if the server has none. |
| Auth | gap | high | Declared auth not enforced: 200 without credentials on `findByStatus` (01), `getPetById` (06), `getInventory` (15), and with `api_key: invalid` (07). Demo exception: medium. Writes with no declared security (contract, inferred): high. Two schemes (apiKey header and OAuth2 implicit), not one bearer scheme. |
| Security risks | gap | high | User personal data readable unauthenticated (19). Password in GET query string on `loginUser` (contract). CORS `*` without credentials is fine for header auth (all probes). Error leaks a Java class name (09, opinion). |
| Production behaviour | not checked | - | No access to deploy pipeline or status page. Seen from outside: QUERY and OPTIONS reach the app with no edge in front (21, 22). Demo data drifts from the documented test ids (16). |
| Observability | missing | medium | No `X-Request-Id` on any of 30 responses. A client-sent `X-Request-Id` and `traceparent` were not echoed (26). Only 500s carry a log id, inside the body (20, 23). |
| Testing | not checked | - | No access. The public repository wasn't inspected within budget. Contract/server drift (02, 13, 23) suggests no strict contract suite runs against the deployed host (inferred). |
| Clients | not checked | - | No official SDK or CLI. Petstore is a sample for code generators, not a product with clients. |
| Agent readiness | gap | medium | 1 yes, 12 no, 1 n/a, 0 not checked (see table). |
| QUERY fit | pass | - | No reads take a body. Spec stats found 0 GETs with nested parameters. `findByTags` takes a short flat string list that fits a URL. Verdict for all reads: keep GET. |

## Operations

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| PUT | /pet | oauth2 `write:pets read:pets` (declared) | write | yes | contract only | n/a (write) |
| POST | /pet | oauth2 (declared) | write | yes | contract only; 405 for GET (30) | n/a (write) |
| GET | /pet/findByStatus | oauth2 (declared, not enforced) | read | yes | 01–05, 21, 22, 27 | keep GET |
| GET | /pet/findByTags | oauth2 (declared, not enforced) | read | yes | 13, 14, 29 | keep GET |
| GET | /pet/{petId} | api_key or oauth2 (declared, not enforced) | read | yes | 06–12, 26, 28 | keep GET |
| POST | /pet/{petId} | oauth2 (declared) | write (form update) | yes | contract only | n/a (write) |
| DELETE | /pet/{petId} | oauth2 (declared) | write | yes | contract only | n/a (write) |
| POST | /pet/{petId}/uploadImage | oauth2 (declared) | write (upload) | yes | contract only | n/a (write) |
| GET | /store/inventory | api_key (declared, not enforced) | read | yes | 15 | keep GET |
| POST | /store/order | none declared | write | yes | contract only | n/a (write) |
| GET | /store/order/{orderId} | none declared | read | yes | 16–18 | keep GET |
| DELETE | /store/order/{orderId} | none declared | write | yes | contract only | n/a (write) |
| POST | /user | none declared ("logged in user" in prose) | write | yes | contract only | n/a (write) |
| POST | /user/createWithList | none declared | write | yes | contract only | n/a (write) |
| GET | /user/login | none | session | yes | contract only (skipped: session GET) | n/a (session) |
| GET | /user/logout | none | session | yes | contract only (skipped: session GET) | n/a (session) |
| GET | /user/{username} | none declared | read | yes | 19, 20, 23 | keep GET |
| PUT | /user/{username} | none declared ("logged in user" in prose) | write | yes | contract only | n/a (write) |
| DELETE | /user/{username} | none declared ("logged in user" in prose) | write | yes | contract only | n/a (write) |
| GET | / (API root) | - | - | no | 25: 404 | - |

No undocumented routes were found. Every documented GET probed answers, though some answer with the wrong status.

## Findings

- **[standard, high] Lists have no limit or paging: every match comes back at once**
  - Area: Lists (also Limits: "Cap result rows and bytes as they are produced")
  - Rule: conventions.md, Lists: "`limit` has a default and a maximum." The skill lists an unbounded list as high.
  - Evidence: `GET /pet/findByStatus?status=available` returned a 15,011-byte array (01) of 66 pets (03, same byte count). `GET /pet/findByStatus?status=pending&limit=1&audit_unknown=1` returned 2 items (27), so `limit` is ignored. The spec declares no paging parameters (spec stats: `paging_offset: 0`, `paging_cursor: 0`). The response grows with the data set and nothing caps it.
  - Inferred: no

- **[standard, high] Writes that the prose says need a logged-in user declare no security**
  - Area: Auth
  - Rule: security.md, Access control: "Every route's auth and scope match the contract. Public routes are a short, explicit list." Conventions, Auth: "Declare scopes per operation in the contract."
  - Evidence: `#/paths/~1user/post`, `#/paths/~1user~1{username}/put` and `#/paths/~1user~1{username}/delete` each say "This can only be done by the logged in user." None has a `security` key, and there's no global `security` (spec stats: `global_security: False`). `#/paths/~1store~1order~1{orderId}/delete`, `#/paths/~1store~1order/post` and `#/paths/~1user~1createWithList/post` are also undeclared. 6 of 11 writes declare no auth, so by the contract anyone can delete any user or order. Not probed (writes are out of scope).
  - Inferred: yes (contract only)

- **[standard, high] User records with personal data are readable without credentials**
  - Area: Security risks
  - Rule: security.md, Access control: "Check ownership of every resource fetched by id." The skill lists a cross-user leak as high.
  - Evidence: `GET /user/user1` with no credentials returned 200 and `{"id":1,"username":"user1",…,"email":"email1@test.com","password":"XXXXXXXXXXX","phone":"123-456-7890",…}` (19). `#/paths/~1user~1{username}/get` declares no security. The data is synthetic demo data, but the contract is the pattern being demonstrated, and generators copy it. Rated high on design. On impact alone it would be medium, since no real person's data is exposed.
  - Inferred: no

- **[standard, high] `loginUser` takes the password in the query string**
  - Area: Security risks (also Observability: "Never log secrets")
  - Rule: security.md, Secrets: "Secrets never appear in responses, logs, events or errors." Query strings are written to access logs, proxy logs and browser history by default.
  - Evidence: `#/paths/~1user~1login/get/parameters/1`: `"name":"password","in":"query","description":"The password for login in clear text"`. Not sent (session GET).
  - Inferred: yes (contract only)

- **[standard, high] No idempotency keys on creating POSTs**
  - Area: Retries and idempotency
  - Rule: conventions.md, Retries and idempotency: "Creating POSTs accept `Idempotency-Key`."
  - Evidence: `addPet`, `placeOrder`, `createUser` and `createUsersWithListInput` declare no `Idempotency-Key` header (spec stats `all_headers_documented` lists only `request:api_key`). A retried `placeOrder` or `createUsersWithListInput` creates duplicates. Impact is on data, so high per the skill's contract-only example.
  - Inferred: yes (contract only)

- **[standard, medium] Search descriptions promise comma-separated values that the server rejects or silently ignores**
  - Area: Contract and docs
  - Rule: openapi-docs, Parameters: "The description and the schema must agree: if the text says comma-separated, set `style: form` and `explode: false`." Checklist: "Nothing in the document describes behaviour the server doesn't have."
  - Evidence:
    - `findPetsByStatus` description: "Multiple status values can be provided with comma separated strings." The schema is `type: string` with an enum and `explode: true` (`#/paths/~1pet~1findByStatus/get/parameters/0`). `status=available,sold` returns 400 "`available,sold` is not in the allowable values" (02). `status=available&status=sold` returns 200 with 66 pets, all `available` (03), so the second value is dropped silently. Multiple statuses don't work in any encoding.
    - `findPetsByTags` description: "Multiple tags can be provided with comma separated strings. Use tag1, tag2, tag3 for testing." `tags=tag1,tag2` returns 200 `[]` (13), a silent empty result, though pet 4 carries both tags (06). `tags=tag1&tags=tag2` returns 8 pets (14). The server follows `explode: true`. The prose is wrong.
    - The same parameter is `required: true` and has `default: "available"`. A missing value gets 400 (05), so the default never applies.
  - Inferred: no

- **[standard, medium] A missing user returns 500, not the documented 404**
  - Area: Errors (also Contract and docs: undocumented response)
  - Rule: conventions.md, Errors: "Use precise status codes. … 404 missing". Also: "Lookups by caller-supplied keys must not match inherited object properties (for example `constructor`). Those return 404."
  - Evidence: `GET /user/zz-audit-nobody` returned 500 `{"code":500,"message":"There was an error processing your request. It has been logged (ID: …)"}` (23). `GET /user/constructor` returned the same 500 (20), but the control shows any unknown name fails, so this isn't an inherited-property match. `#/paths/~1user~1{username}/get/responses/404` documents "User not found". A 500 tells clients to retry something that will never succeed.
  - Inferred: no

- **[standard, medium] Errors are not problem+json, and come in two shapes**
  - Area: Errors
  - Rule: conventions.md, Errors: "Use RFC 9457 `application/problem+json` for every error". Data: "One field-naming style everywhere, including errors".
  - Evidence: Validation, 405 and 500 errors are `application/json` `{"code":…,"message":…}` (02, 05, 09, 21, 23, 24). Not-found errors from handlers are plain text labelled `content-type: application/json`: `Pet not found` (10) and `Order not found` (16–18). That body isn't valid JSON, so a client that parses by content type throws. The spec gives no error a body schema (spec stats: `error_responses_without_body: 45`, and all 19 operations rely on `default`).
  - Inferred: no

- **[standard, medium] Declared auth is not enforced**
  - Area: Auth
  - Rule: skill rules.md, "Declared but not enforced … unless the docs say it's a demo; then `gap` at medium". `info.description` calls it "a sample Pet Store Server".
  - Evidence: Without credentials, `findPetsByStatus` (declared oauth2, 01), `findPetsByTags` (13, 14), `getPetById` (declared api_key or oauth2, 06) and `getInventory` (declared api_key, 15) all return 200. With `api_key: invalid`, `getPetById` returns 200 (07).
  - Inferred: no

- **[standard, medium] 405 responses carry no `Allow` header, and the CORS method list is static**
  - Area: Errors
  - Rule: conventions.md, Errors: "405 with `Allow`."
  - Evidence: `QUERY /pet/findByStatus` returned 405 with no `Allow` (21). So did `GET /pet` (30). OPTIONS on the same path returns `allow: HEAD,GET,OPTIONS` (22), so the server knows the methods but doesn't send them on 405. Every response, including GET-only routes, sends `access-control-allow-methods: GET, POST, DELETE, PUT` (01–30).
  - Inferred: no

- **[standard, medium] No `ETag`, no `Cache-Control`, no `Vary`**
  - Area: Caching and concurrency
  - Rule: conventions.md, Caching: "Reads send an `ETag` and honour `If-None-Match` with 304." "Set `Cache-Control` explicitly on every response." "Send `Vary` for every request header that changes the response."
  - Evidence: No `ETag`, `Cache-Control` or `Vary` header in any of the 30 probe responses (header scan across all files, success routes 01, 06, 15, 19, 27). `If-None-Match: "audit"` returned a full 200 (26). `Accept: application/xml` changes the body (12, compared with 06), but there's no `Vary: Accept`.
  - Inferred: no

- **[standard, medium] Updates have no concurrency control**
  - Area: Caching and concurrency
  - Rule: conventions.md: "Updates to versioned resources take `If-Match` and return 412 when stale."
  - Evidence: `#/paths/~1pet/put` and `#/paths/~1user~1{username}/put` take a full replacement body with no `If-Match` and no 412. Lost updates are possible. Data impact keeps this at medium, though the resources carry no version field, so the rule applies only in part.
  - Inferred: yes (contract only)

- **[standard, medium] No machine-readable rate limits**
  - Area: Limits
  - Rule: conventions.md, Limits: "Send `RateLimit-*` headers." Also "Set a default body cap and document it."
  - Evidence: None of the 30 responses carries `RateLimit-*`, `X-RateLimit-*` or `Retry-After` (header scan). Only `loginUser` documents an `X-Rate-Limit` header (`#/paths/~1user~1login/get/responses/200/headers`), and that couldn't be checked (session). No body cap is documented anywhere. `createUsersWithListInput` takes an array with no `maxItems` (`#/paths/~1user~1createWithList/post/requestBody`). Not tested (writes). High if the server also lacks a cap.
  - Inferred: partly (body cap)

- **[standard, medium] No request id on responses, and client ids are ignored**
  - Area: Observability
  - Rule: conventions.md, Observability: "`X-Request-Id` on every response."
  - Evidence: No request-id header on any of the 30 responses. A sent `X-Request-Id: audit-req-0001` and a W3C `traceparent` weren't echoed (26). Only 500s include a log id, in the body text (20, 23).
  - Inferred: no

- **[standard, medium] Secured operations don't document 401 or 403**
  - Area: Contract and docs
  - Rule: openapi-docs, Every operation: "`responses` | Every success, and every documented failure: 401, 403, 404, 409, 422, 429 where they apply."
  - Evidence: spec stats `secured_ops_without_401_or_403: 9`: all 9 operations with `security`. See Ambiguous: the server never returns 401 (07), so documenting it would also be inaccurate.
  - Inferred: no

- **[standard, medium] Request bodies are not strict and nothing has an example**
  - Area: Contract and docs
  - Rule: openapi-docs: "Request bodies set `additionalProperties: false`." "One realistic example for each request body and success response."
  - Evidence: spec stats: `request_bodies_strict: 0` of 6 structured bodies. `request_bodies_with_example: 0`. `success_responses_with_example: 0` of 19. Some schema properties have `example` values (`Pet.name: "doggie"`), but no media-type examples exist.
  - Inferred: no

- **[standard, medium] Descriptions are thin, copy-pasted, or promise data the server doesn't have**
  - Area: Contract and docs
  - Rule: openapi-docs: "`description` | In this order: when to use it, when not to …, what it changes, and whether a retry is safe." Checklist: "Nothing in the document describes behaviour the server doesn't have."
  - Evidence:
    - `getOrderById` says "For valid response try integer IDs with value <= 5 or > 10. Other values will generate exceptions." Order 5 returns 404 (16), and order 7 returns a normal 404 rather than an exception (17).
    - `getInventory`'s summary is "Returns pet inventories by status", but the live keys are the `Order.status` enum (`approved`, `placed`, `delivered`), not `Pet.status` (15). Inferred: either the summary or the implementation is wrong.
    - `createUsersWithListInput`'s 200 response is a single `User` (`#/paths/~1user~1createWithList/post/responses/200`).
    - `updateUser`'s path parameter says "name that need to be deleted".
    - Descriptions such as "Returns a single pet." and "Delete a pet." give no when-not, side effects or retry safety.
  - Inferred: partly (inventory)

- **[standard, medium] POST is used to update, and creates return 200**
  - Area: Versioning and naming
  - Rule: conventions.md, Resources and methods: "POST creates or triggers. … PATCH updates partially." "`201 Created` with a `Location` header for creation."
  - Evidence: `#/paths/~1pet~1{petId}/post` (`updatePetWithForm`, "Updates a pet resource based on the form data"). The method misuse is a flat rule without data impact, so medium. `addPet`, `placeOrder` and `createUser` document `200` (spec stats `creates_201: 0`). The status-code part alone would be low.
  - Inferred: yes (contract only)

- **[standard, medium] Two auth schemes, one an OAuth2 implicit flow**
  - Area: Auth
  - Rule: conventions.md, Auth: "One scheme for machines: bearer tokens."
  - Evidence: `#/components/securitySchemes`: `api_key` (`apiKey` in header `api_key`) and `petstore_auth` (`oauth2`, `implicit` flow). `getPetById` accepts either. `deletePet` also declares an `api_key` header parameter alongside the oauth2 security (`#/paths/~1pet~1{petId}/delete/parameters/0`).
  - Inferred: no

- **[standard, low] Collection names are singular, and verbs appear in paths**
  - Area: Versioning and naming
  - Rule: conventions.md: "Collections are plural nouns (`/v1/orders`)."
  - Evidence: `/pet`, `/user`, `/store/order`. Verb paths: `/pet/findByStatus`, `/pet/findByTags`, `/user/createWithList`, `/user/login`.
  - Inferred: no

- **[standard, low] Timestamp naming and id format**
  - Area: Data types (dates, money)
  - Rule: conventions.md, Data: "Timestamps in ISO 8601 UTC, named `*_at`." "Ids are opaque strings."
  - Evidence: `#/components/schemas/Order/properties/shipDate` (`format: date-time`, not `ship_at` or similar). All ids are `integer/int64` (spec stats `schema_formats: int64: 12`). Live ids are small sequential integers (4, 7 in 01).
  - Inferred: no

- **[standard, low] No root index**
  - Area: Contract and docs
  - Rule: conventions.md: "Every group of routes has a root that lists its routes and doc links."
  - Evidence: `GET /api/v3/` returned 404 `{"code":404,"message":"HTTP 404 Not Found"}` (25). The spec is served at `/api/v3/openapi.json`, but nothing links to it from the API.
  - Inferred: no

## Opinions

- **[opinion, medium] The User read model includes a `password` field**
  - Why: the server masks it (`"XXXXXXXXXXX"`), but a write-only secret shouldn't be in the read schema at all. Clients and generators treat it as data. Use `writeOnly: true` or a separate `UserCreate` schema.
  - Evidence: probe 19, `#/components/schemas/User/properties/password`.
- **[opinion, low] Unknown query parameters are silently ignored**
  - Why: the docs don't promise strict input, so it's not a violation, but `limit=1` being ignored without a word (27) is how clients end up trusting a parameter that does nothing.
  - Evidence: probe 27 (`limit`, `audit_unknown` accepted, 200).
- **[opinion, low] An unsupported `Accept` gets JSON with 200, not 406**
  - Why: a client asking for `text/csv` silently gets a different format.
  - Evidence: probe 11.
- **[opinion, low] Error messages and headers reveal implementation details**
  - Why: `couldn't convert 'abc' to type 'class java.lang.Long'` (09), `server: Jetty(9.4.53.v20231009)` on all 30 responses, and the OPTIONS body is a Jersey 2.40 WADL document with a `http://` base URL (22). Not on the standard's list ("stack traces, queries, file paths, upstream URLs or config"), but cheap to remove.
  - Evidence: probes 09, 22.
- **[opinion, low] OAuth2 implicit flow is discouraged by the OAuth 2.0 Security BCP (RFC 9700)**
  - Why: tokens travel in URL fragments. Authorization code with PKCE replaces it.
  - Evidence: `#/components/securitySchemes/petstore_auth/flows/implicit`.
- **[opinion, low] Unused `components.requestBodies` (`Pet`, `UserArray`)**
  - Why: leftovers that no operation references. They suggest the inline bodies were copied rather than shared.
  - Evidence: `#/components/requestBodies`.

## Ambiguous

- **[ambiguous] Should a spec document 401 for routes the server never protects?**
  - Rules: openapi-docs "Every documented failure: 401, 403 … where they apply" against openapi-docs checklist "Nothing in the document describes behaviour the server doesn't have."
  - Evidence: 9 secured operations lack 401 or 403 (spec stats), but the server returns 200 with no or fake credentials (01, 07). The fix depends on whether auth is meant to be enforced. Filed once under Contract and docs, at medium.
- **[ambiguous] Is the whole API public by design?**
  - Rules: skill rules.md "Public by design … score Auth pass or ambiguous" against "Declared but not enforced … demo: gap at medium". The spec declares security on 9 operations, but `info.description` only says "sample", never "public".
  - Evidence: info.description, probes 01, 06, 07, 15. Scored as a demo (gap, medium) for enforcement. The undeclared writes stay high because the contract's own prose says they need a logged-in user.

## Agent readiness

The checklist is from an IETF individual draft (draft-gaikwad-agent-friendly-http-api-profile-01), guidance rather than a standard.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | 19 unique verb-noun camelCase `operationId`s (spec stats: 0 missing, 0 duplicate). History not checked. |
| 2 | Descriptions say when to use, when not, side effects | no | One-line descriptions ("Returns a single pet.", "Delete a pet."), and search prose that is wrong (02, 13). |
| 3 | Strict inputs: enums, unknown fields rejected | no | Enums are enforced (04), but unknown query parameters are accepted (27), and 0 request bodies are `additionalProperties: false`. |
| 4 | Small responses, field selection, list default and max | no | No limit, no field selection. 66 items in one response (03, 27). |
| 5 | Cursor pagination with next step | no | No paging at all (spec stats, 27). |
| 6 | Stable, documented list order | no | No order documented for `findByStatus` or `findByTags`. |
| 7 | Conditional reads | no | No `ETag`. `If-None-Match` ignored (26). |
| 8 | Stable error codes and retry guidance | no | `code` is just the HTTP status. No `retryable`. Plain-text 404s (10). A 500 for not-found invites retries (23). |
| 9 | Idempotency keys on writes with effect | no | None declared on any write (contract). |
| 10 | Risky writes previewable, marked risky | no | `deleteUser`, `deletePet` and `deleteOrder` have no preview, confirmation or risk extension (contract). |
| 11 | Machine-readable limits and wait advice | no | No `RateLimit-*`, `X-RateLimit-*` or `Retry-After` on any of 30 responses. |
| 12 | Machine-readable deprecations | n/a | Nothing is deprecated (spec stats `deprecated: 0`). |
| 13 | Correlation id accepted, passed through, logged | no | No request-id header. Client `X-Request-Id` and `traceparent` ignored (26). |
| 14 | Returned content marked as data | no | User-written text (`name`, `tags[].name`, `firstName`) sits in plain fields beside control fields like `status`. No marking in the spec. |

Count: 1 yes, 12 no, 1 n/a, 0 not checked. Result `gap`, medium. No single item stops an agent finishing a task: the data set is small enough to read whole, and the encoding works once you ignore the prose.

## Insights

- **Strengths:**
  - Validation comes from the contract and is precise. A bad enum value gets 400 naming the allowed values (04: "is not in the allowable values `[available, pending, sold]`"). Missing required parameters are named (05, 29), and type errors too (09). That's half of "derive routing, auth scopes and validation from the contract".
  - 500s are generic and carry a log id, not a stack trace (20, 23: "It has been logged (ID: …)"). This is the standard's 500 rule, minus putting the id in a header.
  - HEAD matches GET exactly: same status, `content-type` and `content-length: 161`, no body (08 compared with 06).
  - Content negotiation works: `application/xml` returns a correct XML `Pet` (12).
  - CORS headers are on error responses too (02, 10, 21, 23), not only on successes.
  - OPTIONS returns an accurate `Allow` (22).
  - The contract is clean structurally: 0 unresolved refs, 0 duplicate operation ids, every operation has a summary and description, and all tags are defined and described (spec stats).
- **Patterns:**
  - **The server follows the schema. The prose is never checked.** The validator enforces `type: string` plus enum and `explode: true` literally, so the "comma separated" descriptions are wrong for both search routes (02, 03, 13, 14). The `required` plus `default` contradiction (05) has the same cause. Whoever edits prose has no test that reads it. This is the strongest argument in this audit for examples on parameters and a contract suite that tests the documented examples.
  - **Validation is wired to the contract, auth isn't.** The same spec drives input checks (04, 05, 09) but not security (01, 06, 07, 15). Declared security is documentation only, which also explains the missing 401s.
  - **Two error layers.** Framework errors (Jersey 404, 405, validation, 500) share `{"code","message"}` JSON (21, 24, 25, 30). Handler-written not-founds return plain text under a JSON content type (10, 16). The handlers bypass the shared error mapper.
  - **No shared HTTP layer.** None of the 30 responses carries any of `ETag`, `Cache-Control`, `Vary`, a request id or rate-limit headers. One missing filter explains five scorecard rows.
- **Surprises:**
  - `status=available&status=sold` returns 66 pets, all `available`: the second value is dropped without error (03). Combined with 02, there's no way to filter on two statuses, despite the description.
  - `tags=tag1,tag2` returns `[]` with 200 (13), the documented test values in the documented format. That's a silent empty result, the worst failure mode per explore.md.
  - Every unknown username returns 500 (23). `constructor` is no special case (20).
  - `/store/inventory`, summarised as "pet inventories by status", is keyed by order statuses (15).
  - The static `access-control-allow-methods: GET, POST, DELETE, PUT` advertises methods a route rejects (22 against 30). It also omits QUERY, so a future QUERY route would fail browser preflights even though the app itself handles the method (21 is a Jersey 405, not an edge block).
  - Trailing slashes are accepted: `/pet/4/` equals `/pet/4` (28).

## Not checked

- All writes (`PUT`, `POST`, `DELETE` on 11 operations): out of scope by the brief. Their idempotency, concurrency, body caps, 201 behaviour and auth were judged from the contract only.
- `loginUser` and `logoutUser`: session GETs, skipped per skill rules. Verdict `n/a (session)`. The documented `X-Rate-Limit` and `X-Expires-After` headers weren't checked.
- Wrong-scope and another-caller checks: no test credential, and the server enforces no auth anyway.
- Oversized body (413): no documented limit, and the only body routes are writes.
- Rate-limit behaviour under load: stopping at a 429 never came up. No quota headers to watch.
- Production behaviour, Testing, Clients: no access to pipeline, test suite or official SDKs. The public repository wasn't read within this run.
- Full OpenAPI lint (Redocly or Spectral): not run. Structural check via spec_stats only.
- `uploadFile`: spec stats counts its body as an "empty request body", but it's a binary `application/octet-stream` upload. That's correct for an upload, so no finding.

## Requests sent

- GET: 27
- HEAD: 1
- OPTIONS: 1
- QUERY: 1 (`/pet/findByStatus`, the single 405 check: probe 21)
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- Total: 30 of 30

Evidence files: `scratch/probes/01.txt` to `30.txt` (request, response headers, first 4 KB of body. From 02 on, a `META` line gives array length and status counts for JSON arrays). Spec copy: `scratch/spec/openapi.json`.

## Next steps

Offered, not taken.

- **Contract fixes (for `openapi-docs`):**
  - `findPetsByStatus`: change `status` to `type: array, items: {enum: [available, pending, sold]}`, keep `explode: true`, drop `default` (or drop `required`), and replace "comma separated" with "repeat the parameter: `status=available&status=sold`". Reason: probes 02 and 03 show the current text is wrong and multi-status is silently lost.
  - `findPetsByTags`: replace "comma separated strings" with "repeat the parameter", and add a parameter example `tags=tag1&tags=tag2`. Reason: probe 13 returns a silent `[]`.
  - Every operation: add a shared problem+json schema to error responses, and document 405 and 500. On `getUserByName`, either fix the server to return 404 or document the 500. Reason: 45 error responses have no body schema, and 23 contradicts the documented 404.
  - `createUser`, `updateUser`, `deleteUser`, `deleteOrder`, `placeOrder`, `createUsersWithListInput`: add `security` that matches the prose ("only … the logged in user"), plus 401 and 403 responses. Reason: the contract currently allows anonymous deletes.
  - `loginUser`: move credentials to a POST body or an `Authorization` header. Reason: the password is in the URL.
  - `User` schema: mark `password` `writeOnly: true`.
  - `getOrderById`, `getInventory`, `createUsersWithListInput`, `updateUser`: fix the descriptions and response schema noted under Findings.
  - Request bodies: add `additionalProperties: false` and one example per media type. Add `maxItems` on `createUsersWithListInput`.
  - Creates: return `201` with `Location`, and declare `Idempotency-Key` on the four creating POSTs.
- **Server:**
  - Add `limit` (default and maximum) and cursor paging to both find routes.
  - Add one response filter for `Cache-Control`, `ETag`, `Vary: Accept`, `X-Request-Id` and `RateLimit-*`.
  - Send `Allow` on 405.
  - Route handler not-founds through the JSON error mapper.
  - Derive `Access-Control-Allow-Methods` from the route's `Allow`.
- **Tests:** add a contract suite that runs the spec's own documented examples, including the "comma separated" claims, against the deployed host. Several findings here would have failed it.
