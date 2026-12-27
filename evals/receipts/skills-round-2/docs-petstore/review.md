# OpenAPI review: Swagger Petstore (OpenAPI 3.0.4, info.version 1.0.27)

Source: `https://petstore3.swagger.io/api/v3/openapi.json`, downloaded once (17,106 bytes). Reviewed against the `openapi-docs` skill.

**Method and limits**
- No linter (Redocly or Spectral) is installed, so a full lint did **not** run. I ran a structural check (`api-audit/scripts/spec_stats.py`) instead. It found 0 unresolved `$ref`s and 0 duplicate `operationId`s. It also found 19 operations, 0 request or success examples, 0 strict request bodies, 45 error responses with no body, and 9 secured operations without a 401 or 403.
- I did not call the running API. The brief allowed only one network request. So findings about runtime behaviour are inferred from the contract, and no finding claims the server behaves differently from the document.
- The document declares 3.0.4. Following the skill, I review it as 3.0 and don't recommend moving it to 3.2. Fixes use 3.0 constructs.

Ranked by harm: security and data exposure first, then contract errors that lead to wrong calls, then missing guidance, then polish.

---

## 1. Store and user writes declare no authentication, but their prose says login is required

- **Location:** `placeOrder` (`POST /store/order`), `deleteOrder`, `getOrderById`, `createUser`, `createUsersWithListInput`, `updateUser`, `deleteUser`, `logoutUser`. There is no root `security`; `spec_stats` reports `global_security: False`.
- **What's wrong:** `createUser`, `updateUser` and `deleteUser` each say "This can only be done by the logged in user." None of these operations has a `security` field, and there is no global default. So the contract says anyone can delete any user or order without credentials. `loginUser` returns a session token (`200` → `type: string`), but no security scheme describes how to send it back.
- **Why it matters:** Generated clients and agents follow the `security` field, not the prose. They send these calls without credentials and get 401s they can't explain or recover from. Security reviewers who read the contract see destructive operations that need no auth. Nobody can tell how to use the login token: which header, which format.
- **Fix:** Add a scheme for the session token, for example `components.securitySchemes.session: {type: http, scheme: bearer}` or an `apiKey` cookie. Name `loginUser` as the way to get it. Set `security` on every user and order operation that needs it, and set `security: []` explicitly on `loginUser` and any operation that is really public. Add `401` to each secured operation (see #9).

## 2. `loginUser` sends the password in the URL query string of a GET

- **Location:** `GET /user/login`, parameters `username` and `password` (`in: query`). The description says "The password for login in clear text". Both parameters have `required: false`.
- **What's wrong:** Credentials end up in the URL. Access logs, proxies, browser history and `Referer` headers keep URLs. Both fields are optional, so the contract allows a login with no credentials at all.
- **Why it matters:** This is the pattern that leaks passwords. An agent that copies the documented call writes the user's password into every log it touches, including its own tool-call transcript. Optional credentials also mean generated SDKs will happily build an empty login call.
- **Fix:** Make it `POST /user/login` (or a token endpoint) with a required `application/x-www-form-urlencoded` or JSON body holding `username` and `password`, both `required`. Mark `password` as `format: password`. Return a typed token object (`access_token`, `expires_at`) instead of a bare string. If the GET has to stay for compatibility, mark it `deprecated: true` and name the replacement.

## 3. `User.password` is returned by reads, and other secrets are never write-only

- **Location:** `#/components/schemas/User/properties/password`, used as the 200 response of `getUserByName`, `createUser` and `createUsersWithListInput`.
- **What's wrong:** `password` is a normal read/write property with `example: "12345"`. Nothing marks it `writeOnly`, so the contract says `GET /user/{username}` returns the user's password. The same `User` schema serves as both input and output.
- **Why it matters:** Clients and agents that log, cache or show responses will treat the password as normal data. Generated models expose it as a readable field. Even if the server leaves it out, the contract tells every consumer to expect it, and anyone who builds a server from this spec will return it.
- **Fix:** Mark `password` as `writeOnly: true, format: password`. Better, split the schema into `UserCreate` (with password) and `User` (without). Also mark `id` as `readOnly: true` on `User`, `Pet` and `Order`.

## 4. Read operations require write scope, and the OAuth flow is implicit

- **Location:** `findPetsByStatus`, `findPetsByTags`, `getPetById` (`security: [{petstore_auth: ["write:pets","read:pets"]}]`); `#/components/securitySchemes/petstore_auth/flows/implicit`.
- **What's wrong:** Listing both scopes in one requirement object means both are required. So every read needs `write:pets`. Every pet write also asks for `read:pets`, which is harmless but inaccurate. Separately, the only OAuth flow is `implicit`, which current OAuth security guidance tells clients not to use.
- **Why it matters:** An agent or integration that only reads has to ask for write access, which breaks least privilege. A token leaked from a read-only dashboard can then delete pets. Implicit flow puts tokens in URL fragments, and many identity providers no longer allow it, so following the documented flow fails or is unsafe.
- **Fix:** Use `["read:pets"]` on reads and `["write:pets"]` on writes. Replace `implicit` with `authorizationCode` (PKCE noted in the scheme description), plus `clientCredentials` if machine clients are supported. State in `info.description` which scope each kind of client needs.

## 5. Filter parameters contradict their descriptions, so clients build the wrong URL

- **Location:** `GET /pet/findByStatus` → `status`; `GET /pet/findByTags` → `tags`.
- **What's wrong:**
  - `findPetsByStatus` says "Multiple status values can be provided with comma separated strings". But the schema is a single `string` enum, not an array. `explode: true` does nothing on a scalar. And `required: true` sits next to `default: "available"`, which is meaningless because a required parameter never falls back to a default.
  - `findPetsByTags` also says "comma separated", but declares `type: array` with `explode: true`. That serializes as `?tags=a&tags=b`, not `?tags=a,b`.
- **Why it matters:** The skill rule is that the description and the schema must agree. Here they don't. Generated SDKs follow the schema, while people and agents follow the prose, so the two groups send different requests. The server can accept only one form, and the result is either silent wrong filtering or a 400. An agent can't tell which one is real.
- **Fix:** For `status`, use `schema: {type: array, items: {$ref: PetStatus}}`, pick one style (`style: form, explode: false` for comma-separated, or `explode: true` for repeated keys), and rewrite the description to match. Drop either `required: true` or the default. Do the same for `tags`, and remove "Use tag1, tag2, tag3 for testing" (see #12).

## 6. `updatePetWithForm` says "form data" but takes query parameters, and `status` is untyped there

- **Location:** `POST /pet/{petId}` (`updatePetWithForm`), parameters `name` and `status` (`in: query`).
- **What's wrong:** The summary and description say the update uses form data. The operation has no `requestBody`; `name` and `status` are query parameters. Here `status` is a free `string`, while `Pet.status` everywhere else is an enum (`available`, `pending`, `sold`). Both parameters are optional, so a call with neither is valid and does nothing. `POST` on an item path to do a partial update also overlaps with `PUT /pet`, and neither description says which to use.
- **Why it matters:** An agent following the summary sends a form body that the contract says is ignored, or puts state changes in the URL where logs keep them. With a free-text `status`, an agent can send `"adopted"`, and the contract gives it no way to know that's invalid.
- **Fix:** Pick one: either define an `application/x-www-form-urlencoded` request body with `name` and `status` (status as `$ref: PetStatus`), or change the description to say query parameters. Better still, replace it with `PATCH /pet/{petId}` (`updatePetStatus` or `patchPet`). Say in both this description and `updatePet` when to use each.

## 7. Errors have no body, and `default` stands in for real failures

- **Location:** All 19 operations. `spec_stats`: 45 error responses, 45 without a body, 19 operations that rely on `default`. `#/components/schemas/ApiResponse` exists but is only used by `uploadFile`'s 200.
- **What's wrong:** Every 4xx is just a description string ("Invalid ID supplied", "Validation exception"). No error schema, no media type, no field-level errors, no request id. `400` and `422` both appear on `addPet` and `updatePet` with no rule for which one fires when.
- **Why it matters:** An agent that gets a 422 on `addPet` can't learn which field failed, so it can only guess and retry. That's the main way agents loop. People debugging can't link a failure to server logs. SDKs generate untyped errors.
- **Fix:** Define one shared error schema, preferably `application/problem+json` with `type`, `title`, `status`, `detail`, `request_id`, and an `errors[]` array of `{field, message}`. Reference it from every 4xx and 5xx through `components.responses` (`BadRequest`, `NotFound`, `ValidationFailed`, `Unauthorized`, `TooManyRequests`). Write down the rule: 400 for malformed syntax or a bad parameter type, 422 for a well-formed body that fails validation. Add one failure example per operation for its main error.

## 8. Descriptions don't say when to use an operation, what it changes, or whether a retry is safe

- **Location:** Every operation. Examples: `updatePet` "Update an existing pet by Id."; `addPet` "Add a new pet to the store."; `deletePet` "Delete a pet."; `placeOrder` "Place a new order in the store."; `createUsersWithListInput` repeats its summary.
- **What's wrong:** The descriptions repeat the summary. None of them says when to use the operation or when not to (`addPet` vs `updatePet`; `updatePet` vs `updatePetWithForm`; `createUser` vs `createUsersWithListInput`). None names side effects: does `placeOrder` reserve the pet or change its status to `pending`? Does `deletePet` cancel open orders? None says whether a retry is safe.
- **Why it matters:** Agents choose tools by reading descriptions. Without the decision text they pick by name similarity, and they retry `POST`s blindly after timeouts, which creates duplicate pets, orders and users (see #10).
- **Fix:** Rewrite each description in this order: when to use it, when not to (and what to use instead), what it changes, and whether a retry is safe. For example, for `placeOrder`: "Place an order for one pet. Use this when a customer commits to buying; to check stock first, use `getInventory`. Creates an order in `placed` status and [state whether it changes the pet's status]. Not safe to retry: each call creates a new order."

## 9. Secured operations don't document 401 or 403, and nothing documents 429

- **Location:** All 9 operations with `security` (`spec_stats`: `secured_ops_without_401_or_403: 9`), plus the ones that should have it (#1). Rate limiting appears only as `X-Rate-Limit` on `loginUser`'s 200.
- **What's wrong:** No operation declares `401` (missing or bad credentials) or `403` (valid credentials, missing scope). No `429` or `Retry-After` anywhere. The one rate-limit header uses a nonstandard name, sits on the login success response only, and its description ("calls per hour allowed by the user") doesn't say whether it's the limit or what's left.
- **Why it matters:** An agent can't tell "re-authenticate" from "ask for more scope" from "back off". Each needs a different recovery. With no documented 429 and `Retry-After`, clients retry immediately and make throttling worse.
- **Fix:** Add `401` and `403` (shared problem responses) to every secured operation. Add `429` with `Retry-After`, and document rate-limit headers (`RateLimit-*` or the API's real names) on every response they appear on. Say in `X-Rate-Limit`'s description whether it's the limit or the remaining count, or replace it.

## 10. Creating POSTs have no idempotency, and clients choose IDs

- **Location:** `addPet`, `placeOrder`, `createUser`, `createUsersWithListInput`. `#/components/schemas/Pet/properties/id` (and the `id`s on `Order` and `User`) are writable.
- **What's wrong:** No `Idempotency-Key` header, and no statement about what a repeated call does. Creates return `200` instead of `201`, with no `Location`. Because `id` isn't `readOnly`, `addPet` accepts a client-chosen `id` (the example even sends `10`). The contract doesn't say whether a clash overwrites, fails with `409`, or is ignored.
- **Why it matters:** A timeout followed by a retry creates a second order or user. An agent that copies the example `id: 10` may overwrite someone else's pet. With no `409`, collisions are invisible.
- **Fix:** Mark `id` as `readOnly: true` and use separate `PetCreate`/`OrderCreate`/`UserCreate` schemas without `id`. Add an optional `Idempotency-Key` header parameter to creating POSTs, and document that a retry with the same key returns the first result. Return `201` with a `Location` header. Add `409` where a unique field (such as `username`) can clash.

## 11. Request bodies accept unknown fields, mark nothing required, and some are optional

- **Location:** Request bodies of `addPet`, `updatePet`, `placeOrder`, `createUser`, `updateUser`, `createUsersWithListInput`. Schemas `Order`, `User`, `Category`, `Tag`, `Pet`. `spec_stats`: `request_bodies_strict: 0`.
- **What's wrong:** No schema sets `additionalProperties: false`. `Order` and `User` have no `required` list. So an empty `{}` is a valid order, and a valid user has no username. `placeOrder`, `createUser`, `updateUser` and `createUsersWithListInput` don't set `requestBody.required: true`, so sending no body is allowed. `updatePet` takes the pet `id` from the body, but `id` isn't required on `Pet`, so the contract allows an update that targets nothing.
- **Why it matters:** A typo such as `petID` or `quantiy` gets dropped silently, and the agent believes it worked. With no required fields, generated SDKs and agents can't tell what the minimum valid call is.
- **Fix:** Set `additionalProperties: false` on the request schemas (the `*Create`/`*Update` variants from #10). Add `required`: `Order` → `petId`, `quantity`; `User` create → `username`, `password`; `Pet` update → `id`. Set `requestBody.required: true` on every body that must be present.

## 12. Descriptions contain test-server instructions that contradict each other

- **Location:** `getOrderById` ("For valid response try integer IDs with value <= 5 or > 10. Other values will generate exceptions."). `deleteOrder` ("For valid response try integer IDs with value < 1000. Anything above 1000 or non-integers will generate API errors."). `findPetsByTags` ("Use tag1, tag2, tag3 for testing"). `getUserByName` → `username` ("Use user1 for testing").
- **What's wrong:** These describe how the demo server behaves, not the contract. They also disagree: under these rules, an order with id 7 can be deleted but can't be read. "Generate exceptions" doesn't say which status code comes back.
- **Why it matters:** Agents treat descriptions as rules. They'll refuse valid IDs, or think 6–10 are invalid. People can't tell what the API promises from what the sandbox does.
- **Fix:** Move sandbox hints into `examples` or a "Sandbox" section of `info.description`. If ID ranges really are limited, write them as `minimum`/`maximum` and document the error (`404` or `422`) that comes back for other values.

## 13. `createUsersWithListInput` returns one user for a list create, and its body is optional

- **Location:** `POST /user/createWithList`, `responses.200` → `$ref: User`; `requestBody` with no `required`.
- **What's wrong:** It sends an array of users but says it returns one `User`. It doesn't say whether the batch is all-or-nothing, or what happens when one item fails or clashes. The request is JSON only, while the response also offers XML.
- **Why it matters:** Clients can't map the results back to the inputs, or find out which users were created. On a partial failure, an agent will either retry everything (creating duplicates) or drop users without noticing.
- **Fix:** Return `type: array, items: User` in input order, or a batch result with a status per item. State whether the batch is atomic. Make the body required with `minItems: 1` and a `maxItems`. Make request and response media types match.

## 14. `logoutUser` is a GET that changes state

- **Location:** `GET /user/logout`.
- **What's wrong:** A GET ends the session. GET is defined as safe.
- **Why it matters:** Link prefetchers, crawlers, caches and agents that treat GET as safe to explore will log users out by accident. Agents scanning "read" tools will put this one in that group.
- **Fix:** Make it `POST /user/logout`, give it the session security scheme from #1, and return `204`. Say in the description that it invalidates the current token.

## 15. List endpoints are unbounded, with no pagination

- **Location:** `findPetsByStatus` and `findPetsByTags` → `200` is a bare `type: array` (`spec_stats`: `paging_offset: 0`, `paging_cursor: 0`).
- **What's wrong:** No `limit`, no cursor, no maximum, no `next` link. The response is a top-level array, so pagination metadata can't be added later without breaking clients.
- **Why it matters:** As the store grows, the response grows with it. Agents get large responses that blow their context budget, and they can't ask for "the first 20".
- **Fix:** Add `limit` (with `default` and `maximum`) and an opaque `cursor`. Wrap the response as `{data: Pet[], next_cursor: string|null}`. Document the order of results.

## 16. Form-encoded bodies reuse nested JSON schemas, with no encoding rules

- **Location:** `application/x-www-form-urlencoded` on `addPet`, `updatePet`, `placeOrder`, `createUser`, `updateUser`.
- **What's wrong:** `Pet` has a nested `category` object and arrays (`photoUrls`, `tags` of objects). Form encoding has no standard way to send these, and there's no `encoding` object to define one.
- **Why it matters:** Every client invents its own serialization (`tags[0][name]=`, `tags.name=`, JSON-in-a-field). Most will fail against the server or be silently misread.
- **Fix:** Remove form encoding from operations whose body is nested. If it has to stay, add an `encoding` map for each property (`style`, `explode`, `contentType: application/json` for object fields), and give an example.

## 17. No request or response examples anywhere

- **Location:** All operations. `spec_stats`: `request_bodies_with_example: 0`, `success_responses_with_example: 0`. Only property-level `example`s exist, and `Tag`, `Pet.photoUrls`, `Order.shipDate` and `ApiResponse` have none.
- **What's wrong:** No complete, realistic request or response appears anywhere. The property examples are weak (`phone: "12345"`, `password: "12345"`), and the only ID example, `10`, is the same across schemas.
- **Why it matters:** Agents and people copy examples. Without a whole-body example, they have to put the shape together from fragments, which is where nested `category`/`tags` mistakes happen.
- **Fix:** Add a named `examples` map on each request body and success response: for example `minimalPet` and `fullPet` for `addPet`, and a realistic `Order` with `shipDate`. Add one failure example per operation (see #7). Leave secrets out of examples.

## 18. Enums and value meanings are missing in several places

- **Location:** `#/components/schemas/User/properties/userStatus` (integer, "User Status"); `getInventory` 200 (`additionalProperties: integer`, "Returns a map of status codes to quantities"); `ApiResponse.code` and `ApiResponse.type`.
- **What's wrong:** `userStatus` is a bare integer with no list of allowed values or their meanings. The keys of the inventory map aren't constrained. "Status codes" reads like HTTP status codes, but it presumably means pet statuses, and the schema doesn't say. `ApiResponse` fields aren't described.
- **Why it matters:** An agent can't set or read `userStatus` correctly. It may treat inventory keys as HTTP codes, or miss statuses that aren't listed.
- **Fix:** Turn `userStatus` into an enum (string values, or integers with each meaning in the description). Define a shared `PetStatus` enum and use it for the inventory keys (`propertyNames: {$ref: PetStatus}` is 3.1+; in 3.0, list the keys as properties or describe them), and reuse it in `Pet.status`, `findPetsByStatus` and `updatePetWithForm`. Describe the `ApiResponse` fields.

## 19. `deletePet` declares a duplicate, undescribed `api_key` header

- **Location:** `DELETE /pet/{petId}` → parameter `{name: api_key, in: header, description: ""}`. Its `security` lists only `petstore_auth`.
- **What's wrong:** `api_key` is already a security scheme (`components.securitySchemes.api_key`). Declaring it again as a plain header parameter, with an empty description, means it's unclear whether the operation accepts API-key auth, needs both, or ignores the header.
- **Why it matters:** Agents may put a secret into an undocumented parameter, or think the API key is enough to delete a pet.
- **Fix:** Remove the parameter. If API-key auth is accepted, add `{api_key: []}` as another entry in this operation's `security`.

## 20. Copy-paste errors and vague names

- **Location:**
  - `updateUser` → path parameter `username` description: "name that need to be deleted" (it's an update).
  - `updateUser` → `200` has no body, while `updatePet` returns the resource.
  - `updatePetWithForm` and `uploadFile` operationIds: `uploadFile` is generic and doesn't name the resource.
  - `ApiResponse` is a generic name, and its `xml.name` is `"##default"`.
  - `components.requestBodies.Pet` and `components.requestBodies.UserArray` are defined but never referenced.
  - `uploadFile` request body has no `required: true` and no size or type limits; `octet-stream` with no allowed image types.
- **Why it matters:** Each one is small, but together they teach agents not to trust the descriptions. A delete-sounding parameter on an update can make a careful agent refuse the call. Unused components drift from the inline copies and confuse code generators.
- **Fix:** Fix the `updateUser` text and return the updated `User`. Rename `uploadFile` to `uploadPetImage` before release. If already released, keep it and say so in the description, because operationIds must not be renamed. Rename `ApiResponse` to `ImageUploadResult`. Delete the unused `requestBodies` or reference them from the operations. Make the upload body required, accept `image/png`/`image/jpeg` (or document allowed types), and document a maximum size and `413`.

## 21. Relative server URL and missing structure in the document

- **Location:** `servers: [{url: "/api/v3"}]`. Tags `pet`, `store`, `user`. `info.description`.
- **What's wrong:** The server URL is relative. Once the file is downloaded or loaded by a tool, there's no host. `info.description` is about the Swagger project, and doesn't cover auth, the error format, rate limits or sandbox behaviour. Tag descriptions are vague ("Everything about your Pets").
- **Why it matters:** An agent loading the spec from disk can't build a base URL. The top-level description is where agents look for cross-cutting rules, and right now it has none.
- **Fix:** Use an absolute server URL (`https://petstore3.swagger.io/api/v3`), with a description and a separate sandbox entry if needed. Rewrite `info.description` to cover how to authenticate (#1, #4), the error format (#7), rate limits (#9), and sandbox quirks (#12). Give each tag a one-line description of the resource.

---

## Checklist status

| Check | Status |
|---|---|
| `openapi:` declares a version; lint passes | 3.0.4 declared. **Full lint not run** (no linter installed); structural check clean (0 bad refs, 0 duplicate IDs). |
| operationId, summary, decision-bearing description | IDs and summaries present on all 19. Descriptions fail on all 19 (#8). |
| Strict request bodies, required fields | Fails (#11). |
| Fixed sets as enums | Partly: `Pet.status` and `Order.status` yes. `userStatus`, `updatePetWithForm.status` and inventory keys no (#6, #18). |
| Request, success and error examples | Fails: none (#17). |
| Shared error schema; headers that matter | Fails: no error bodies, no 401/403/429, no `Retry-After`, no `Idempotency-Key` (#7, #9, #10). |
| Deprecated operations name replacement and date | None deprecated. `loginUser` (GET) and `logoutUser` (GET) are candidates (#2, #14). |
| Document matches server behaviour | **Not tested**: the brief allowed no calls to the running API. |
