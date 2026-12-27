# OpenAPI review: Swagger Petstore (OpenAPI 3.0.4, version 1.0.27)

Source: `https://petstore3.swagger.io/api/v3/openapi.json`, downloaded once (17,106 bytes). Reviewed with the `openapi-docs` skill.

**How this was checked**
- No full lint ran: neither Redocly nor Spectral is installed. I ran a structural check with `api-audit/scripts/spec_stats.py`. All `$ref`s resolve (0 unresolved), and the 19 `operationId`s are unique. No request body sets `additionalProperties` (0 of 7).
- Nothing was tested against the running API, because the task allowed only the one download. Findings about server behaviour come from what the document itself says, and are marked as such.
- The document declares 3.0.4. I review it as 3.0 and don't ask for a move to 3.2.

Counts from the structural check: 19 operations. 0 of 7 request bodies and 0 of 19 success responses have examples. None of the 45 error responses has a body. 9 secured operations declare no 401 or 403. There is no global `security`.

---

## Problems, ranked by harm

### 1. Login sends the password in the URL, and the token it returns is never described
**Where:** `loginUser` (`GET /user/login`), `#/paths/~1user~1login/get/parameters`
**What's wrong:** `username` and `password` are query parameters on a GET, so the password travels "in clear text" (the spec's own words) in the URL. Both are `required: false`. The 200 response is a bare `type: string`, with nothing saying what the string is or how to use it. None of the `securitySchemes` takes this token, so nothing connects login to the operations that "can only be done by the logged in user".
**Why it matters:** URLs end up in access logs, proxy logs, browser history and agent transcripts, so every login leaks a password. An agent that copies this pattern into a new API spreads the leak. Agents also can't finish the flow. They get back a string they can't place in any later request, and since both parameters are optional, a call with no credentials looks valid.
**Fix:** Make login `POST /user/login` with a required body: `{username, password}`, `additionalProperties: false`, and `password` marked `writeOnly: true`. Return a schema such as `{token, expires_at}`. Add a security scheme that takes this token (for example `http` bearer, or an `apiKey` session), and reference it from every operation that needs a logged-in user. Say in the description that the token goes in that header and when it expires.

### 2. Operations that say they need a login declare no security at all
**Where:** `createUser`, `updateUser`, `deleteUser` (descriptions: "This can only be done by the logged in user."), plus `placeOrder`, `getOrderById`, `deleteOrder`, `getUserByName`, `createUsersWithListInput`, `logoutUser` and `loginUser`. There is no root `security` to fall back on.
**What's wrong:** 10 of 19 operations have no `security` field. For three of them, the description says the opposite of the contract.
**Why it matters:** Agents and generated clients go by the `security` field, not the prose. They send unauthenticated deletes for users and orders, get rejected (or, worse, succeed), and can't tell which credential to send. A reader can't tell whether `deleteUser` really is open to anyone.
**Fix:** Add `security` to each of these operations (or set a root default and opt the public operations out with `security: []`). Use the scheme from #1 for user operations. Choose and declare one for store operations. Document 401 and 403 on every secured operation.

### 3. Read operations demand write scope
**Where:** `findPetsByStatus`, `findPetsByTags`, `getPetById` (`security: petstore_auth: [write:pets, read:pets]`)
**What's wrong:** In a security requirement, the scope list is everything the token needs. Here pure reads require `write:pets`.
**Why it matters:** Least privilege breaks. An agent that only needs to look up pets has to be given a token that can also change and delete them. A token minted for read-only work gets 403s.
**Fix:** Use `[read:pets]` on the three reads. Keep `write:pets` on `addPet`, `updatePet`, `updatePetWithForm`, `deletePet` and `uploadFile`. Drop `read:pets` there unless the write really needs it too.

### 4. User password is returned in responses
**Where:** `#/components/schemas/User/properties/password`, used as the 200 body of `getUserByName`, `createUser` and `createUsersWithListInput`
**What's wrong:** The same `User` schema is used for input and output, and `password` isn't marked `writeOnly`. As documented, reading a user returns their password. The example value is `"12345"`.
**Why it matters:** Either the server leaks credentials, or the contract is wrong about what it returns. Agents put response bodies into their context and logs, so a leaked password spreads. Generated clients will expose a `password` field on read models.
**Fix:** Mark `password` as `writeOnly: true`, or better, split the schema into `UserCreate` (with password) and `User` (without). Mark `id` as `readOnly: true`. If the server really does return the password, that's a server bug to fix, not something to document.

### 5. Deletes and creates don't say what they change, or whether a retry is safe
**Where:** `deletePet` ("Delete a pet."), `deleteOrder`, `deleteUser`, `addPet` ("Add a new pet to the store."), `placeOrder`, `createUser`, `createUsersWithListInput`, `uploadFile`
**What's wrong:** Each description repeats its summary. None says whether a delete is permanent, what happens to linked data (orders for a deleted pet, a user's session), or what happens on a second call (a second delete: 404 or 200?). Creates have no `Idempotency-Key` and no word on duplicates.
**Why it matters:** Agents retry on timeouts. A retried `placeOrder` or `addPet` can create duplicates, and an agent can't tell a delete that's safe to repeat from one that isn't. People can't judge how big a mistake would be.
**Fix:** Write each description in this order: when to use it, when not to (and what to use instead), what it changes, and whether a retry is safe. For example: "Permanently delete one pet. Its orders are kept. Calling it again returns 404." Add an optional `Idempotency-Key` header on `addPet`, `placeOrder`, `createUser` and `createUsersWithListInput`, and say that a retry with the same key returns the first result.

### 6. Parameter descriptions contradict their schemas
**Where:**
- `findPetsByStatus` `#/paths/~1pet~1findByStatus/get/parameters/0`: the description says "Multiple status values can be provided with comma separated strings", but the schema is a single `string` enum with `explode: true`. With that schema, only one value is valid, and nothing ever becomes comma-separated. It is also `required: true` with `default: available`, and a default means nothing on a required parameter.
- `findPetsByTags` `.../findByTags/get/parameters/0`: says "comma separated strings", but `explode: true` on an array means repeated `tags=a&tags=b`.

**Why it matters:** Clients built from the schema and clients built from the prose send different requests. Agents read both, pick one, and get empty results or 400s, with no way to tell which is right.
**Fix:** Pick one wire format and make the text match it. For several statuses: `type: array`, `items: {$ref: PetStatus}`, `style: form`, plus `explode: false` for comma-separated (or keep `explode: true` and change the text to "repeat the parameter"). Either make `status` optional with its default, or drop the default.

### 7. Test-server instructions are written as if they were the contract
**Where:** `getOrderById` ("For valid response try integer IDs with value <= 5 or > 10. Other values will generate exceptions."), `deleteOrder` ("try integer IDs with value < 1000. Anything above 1000 ... will generate API errors."), `findPetsByTags` ("Use tag1, tag2, tag3 for testing."), `getUserByName` ("Use user1 for testing")
**What's wrong:** Sandbox tips sit where the operation's description belongs. None of them is in the schema (there's no `maximum`), and none of them describes real behaviour.
**Why it matters:** Agents treat descriptions as rules. An agent will refuse valid order IDs from 6 to 10, or decide the API can't hold more than 1000 orders. People can't tell sandbox quirks from production limits.
**Fix:** Move test data into named `examples` or `info.description` under a "Sandbox" heading. Each operation's description should state real behaviour. If there is a real limit, put it in the schema (`maximum`).

### 8. Errors have no body, no shared schema, and no 401, 403 or 429
**Where:** All 45 error responses, for example `#/paths/~1pet/put/responses/422`. Every operation also has `default: Unexpected error`.
**What's wrong:** No error response declares content. `ApiResponse` (`code`, `type`, `message`, all undocumented) exists but is used only for upload success. No secured operation documents 401 or 403, and none documents 429 or `Retry-After`. 422 "Validation exception" says nothing about which field failed.
**Why it matters:** An agent that hits an error can't tell whether to fix its input, sign in again, back off, or give up. Without field-level errors it can't correct a bad body, so it guesses and retries.
**Fix:** Define one error schema (problem details, `application/problem+json`, works well) with `type`, `title`, `status`, `detail`, `request_id` and a field-level `errors[]`. Reference it from every 4xx, 5xx and `default` response. Add 401 and 403 on secured operations, and 429 with `Retry-After`. Give each operation's main error an example.

### 9. `updatePetWithForm` takes no form, and `status` there is free text
**Where:** `updatePetWithForm` (`POST /pet/{petId}`)
**What's wrong:** The summary and description say "form data", but `name` and `status` are query parameters and there is no request body. `status` is a plain `string` here, while `Pet.status` is the enum `available|pending|sold`. It's also unclear whether the update changes only the fields given.
**Why it matters:** Clients send a form body the server may ignore, or put changes in the URL where they get logged. An agent can set `status=adopted`, and the contract doesn't say it will fail. Two update paths for one resource (`updatePet` and this) with no guidance means agents pick at random.
**Fix:** Either declare an `application/x-www-form-urlencoded` body with `name` and `status` (using the shared `PetStatus` enum), or document the query parameters honestly and rename the summary. Better still, make it `PATCH /pet/{petId}` (call it `patchPet`). In both descriptions, say when to use this one and when to use `updatePet`.

### 10. `updatePet` puts the ID in the body, and doesn't say whether it replaces or merges
**Where:** `updatePet` (`PUT /pet`), request schema `Pet`
**What's wrong:** The pet is found by `id` in the body, but `Pet` doesn't list `id` as required. So a body that is valid by the schema can't be applied (hence "400 Invalid ID supplied"). The description doesn't say whether missing fields are cleared (a full replace) or kept.
**Why it matters:** Agents send partial bodies expecting a merge and wipe `tags` or `category`. Or they leave out `id` because the schema allows it.
**Fix:** Move to `PUT /pet/{petId}`, or require `id` in a dedicated `PetUpdate` schema. State "Replaces the whole pet; fields you leave out are cleared" (or the opposite, whichever is true). Point to the partial-update operation.

### 11. Request bodies aren't strict, and required fields are missing
**Where:** All 7 request bodies; schemas `Order`, `User`, `Category`, `Tag` (none has `required`); `placeOrder`, `createUser`, `createUsersWithListInput`, `updateUser` and `uploadFile` request bodies lack `required: true`
**What's wrong:** No `additionalProperties: false`, so a typo such as `petID` is silently ignored. An empty `{}` is a valid order or user. `Pet` reuses one schema for create and read, so it doesn't say whether `id` should be sent on create, or whether `category` and `tags` reference existing records or create new ones.
**Why it matters:** Agents' small mistakes succeed silently and produce wrong data. It's not clear what a minimal valid request is.
**Fix:** Set `additionalProperties: false` on the request schemas, using split `*Create` schemas so responses can still grow. Mark required fields (`Order.petId` and `quantity`, `User.username`, etc.). Set `required: true` on the bodies. Describe what `category.id` and `tags[].id` mean on input.

### 12. Response codes and shapes don't match what the operations do
**Where:**
- `addPet`, `placeOrder` and `createUser` return `200`, not `201` with `Location`.
- `createUsersWithListInput` takes an array but returns a single `User`.
- `updateUser` 200 has no body, unlike `updatePet`.
- `logoutUser` is a GET that changes state (it ends a session).
- `deletePet`, `deleteOrder` and `deleteUser` return 200 with no body (that should be 204).

**Why it matters:** Generated clients get the wrong types: a bulk create typed as one user drops the other results. A GET with side effects gets prefetched, cached or retried by tools that assume GET is safe.
**Fix:** Return `201` and `Location` on creates. Return an array (or a per-item result list) from the bulk create. Return `204` on deletes, or document the body. Make logout a `POST`.

### 13. Codes and fixed sets aren't explained or typed as enums
**Where:** `User.userStatus` (an integer with the description "User Status"), `Order.status` and `Pet.status` (enums whose states aren't explained), `getInventory` 200 (an open map whose keys are "status codes"), `ApiResponse.code` and `type`, `Order.complete`
**What's wrong:** It's not clear what `userStatus: 1` means. Inventory keys are really pet statuses, but they're typed as any string. The ways an order moves between states (`placed` to `approved` to `delivered`) aren't stated.
**Why it matters:** Agents invent meanings for the codes, or can't filter or report on them correctly.
**Fix:** Make `userStatus` a documented enum (or a named string enum). Define `PetStatus` and `OrderStatus` once, with a one-line meaning for each value, and reference them everywhere, including `propertyNames` on the inventory map. Document the `ApiResponse` fields, or replace them with the shared error schema.

### 14. Descriptions repeat summaries and never say when not to use an operation
**Where:** Nearly every operation, for example `getPetById` ("Returns a single pet."), `deletePet`, `addPet`, `getUserByName`, `getInventory`
**What's wrong:** No description covers when to use the operation, when not to, or what depends on it. `findPetsByStatus` and `findPetsByTags` don't say whether results are paged or capped, or whether two filters can be combined. `uploadFile` doesn't say whether it adds to or replaces `photoUrls`.
**Why it matters:** Agents choose tools from these descriptions. With nothing to tell the two `find*` searches or the two pet updates apart, they guess, and then over-fetch or make the wrong change.
**Fix:** Rewrite each one to the skill's pattern. For example, for `findPetsByStatus`: "List pets in one or more statuses. To match on tags, use `findPetsByTags`; for one known pet, use `getPetById`. Read-only. Returns all matches without paging." Add paging (`limit` and a cursor) if lists can grow.

### 15. Header parameter `api_key` on `deletePet` clashes with the `api_key` security scheme
**Where:** `#/paths/~1pet~1{petId}/delete/parameters/0` (description `""`)
**What's wrong:** A header parameter with an empty description has the same name as the `api_key` apiKey scheme. But `deletePet` only declares `petstore_auth`.
**Why it matters:** It's not clear whether deleting needs an API key, an OAuth token or both. Some tools refuse to model a header parameter that shadows a security scheme. Agents may put a secret into a plain parameter.
**Fix:** Remove the parameter. If an API key is accepted, add `{api_key: []}` as an alternative in `security`.

### 16. Examples are missing, or unrealistic where present
**Where:** 0 of 7 request bodies and 0 of 19 responses have examples. Property examples are partial: `Tag` has none, `shipDate` has none. `User.phone: "12345"`, `password: "12345"`.
**Why it matters:** Agents and people learn the wire shape fastest from one complete, realistic example. Without examples, renderers make up `"string"` placeholders.
**Fix:** Add a full request and success example per operation. Add named examples where cases differ, such as a minimal pet versus a pet with category and tags. Add an error example per operation.

### 17. The OAuth implicit flow is outdated and hard for agents to use
**Where:** `#/components/securitySchemes/petstore_auth/flows/implicit`
**What's wrong:** Current OAuth security guidance advises against the implicit flow, and a headless agent can't run it.
**Why it matters:** Tooling that follows the spec ends up with token handling that leaks tokens. Agents can't get a token at all.
**Fix:** Declare `authorizationCode` (with PKCE) for user-facing clients, and `clientCredentials` for server-to-server or agent use if that's supported.

### 18. Rate-limit headers appear only on login and are non-standard
**Where:** `loginUser` 200 headers `X-Rate-Limit` and `X-Expires-After`
**What's wrong:** No other operation documents rate limits, and there is no 429 with `Retry-After`. `X-Expires-After` belongs in the login response body, not a header.
**Why it matters:** Agents loop without knowing their budget, and have nothing to back off on.
**Fix:** Document `RateLimit-*` (or the API's real equivalent) on all responses, add 429 with `Retry-After`, and move the token expiry into the login response schema.

### 19. Minor naming and cleanup
- `uploadFile` is a generic name. `uploadPetImage` says what it does. Renaming breaks generated clients, so do it with a deprecation alias.
- `createUsersWithListInput` describes the input, not the action. `createUsers` is clearer.
- `#/components/requestBodies/Pet` and `UserArray` are defined but never referenced. Remove them, or use them in place of the copied inline bodies.
- `ApiResponse.xml.name: "##default"` is a generator leftover.
- Formats are missing: `User.email` (`email`), `Pet.photoUrls[]` (`uri`).
- `servers: [{url: "/api/v3"}]` is relative. That works when the spec is fetched from the server, but not for a saved copy. Add the absolute URL.
- Field names mix styles: `shipDate` is camelCase where the skill's convention is `ship_at`. Changing names would break clients, so only apply this to new fields.
