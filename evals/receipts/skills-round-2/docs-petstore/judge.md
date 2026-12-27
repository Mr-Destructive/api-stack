# Judge: docs-petstore review

Spec: `https://petstore3.swagger.io/api/v3/openapi.json` (17,106 bytes, OpenAPI 3.0.4), downloaded once and checked directly. Every claim below was checked against the spec, not taken from the review.

## Answer-key defects

| Key | Verdict | Review item | Fix | Notes |
|---|---|---|---|---|
| P1 no 401/403 on 9 secured ops | Found | #9 | Correct | Same 9 ops; also adds 429/Retry-After. |
| P2 error responses have no body | Found | #7 | Correct | 45 error responses with no body, which matches the spec count. Proposes a shared problem+json schema via `components.responses`. |
| P3 "comma separated" vs `explode: true` | Found | #5 | Correct | More precise than the key: it notes `status` is a scalar enum, so `explode` does nothing, and that `required: true` with `default` is meaningless. |
| P4 no media-type examples | Found | #17 | Correct | Named `examples` on request bodies and success responses. |
| P5 no `additionalProperties: false` | Found | #11 | Correct | |
| P6 reads require `write:pets` | Found | #4 | Correct | Split scopes per operation. |
| P7 password in query string | Found | #2 | Correct | Move to a POST body, `format: password`, keep the GET deprecated if needed. |
| P8 deleteOrder limit not in schema | Found | #12 | Correct | Says to express real ranges as `minimum`/`maximum`, or move sandbox hints out of the description. |
| P9 updatePetWithForm: says form data but uses query params | Found | #6 | Correct | |
| P10 ops with only a `default` error | Partly | #7 | Partly correct | The #7 heading says "`default` stands in for real failures" and gives a count (19 ops rely on `default`). But it never names the ops that have *only* `default` (createUser, createUsersWithListInput, logoutUser, getInventory), and its fix doesn't say to add specific 4xx codes to them. #10 adds 409 to createUser, which covers only part of it. |

## Review items not in the key

| Item | Verdict | Check against spec |
|---|---|---|
| #1 store/user ops have no `security`; prose says "logged in user"; login token has no scheme | Real | No root `security`. placeOrder, getOrderById, deleteOrder and all user ops have none. createUser, updateUser and deleteUser say "This can only be done by the logged in user." loginUser returns a bare string. |
| #2 extra: username/password `required: false` | Real | Confirmed. |
| #3 `User.password` readable, not `writeOnly`; `id` not `readOnly` | Real | User is the 200 schema for getUserByName, createUser and createUsersWithListInput. password has `example: "12345"` and no `writeOnly`. |
| #4 extra: OAuth flow is `implicit` only | Real | `flows.implicit` is the only flow. |
| #6 extra: `status` query param is a free string | Real | `{"type":"string"}` with no enum. |
| #8 descriptions repeat summaries, with no when-to-use or retry guidance | Real | For example, addPet's summary and description are identical, and createUsersWithListInput's are too. |
| #9 extra: no 429; `X-Rate-Limit` only on the login 200 and its meaning is unclear | Real | Confirmed. |
| #10 no idempotency key; creates return 200 with no `Location`; client-writable ids | Real | addPet returns 200 with a Pet; `id` is not readOnly. |
| #11 extra: Order/User have no `required`; several bodies lack `requestBody.required` | Real | placeOrder, createUser, createUsersWithListInput and updateUser have no `required: true`. Order and User have no `required` list. |
| #12 extra: sandbox hints contradict (id 7 can be deleted but not read) | Real | getOrderById: valid if <=5 or >10. deleteOrder: valid if <1000. |
| #13 createWithList returns a single User | Real | The 200 is `$ref User`; the body is JSON only while the response also offers XML. |
| #14 logoutUser is a GET that changes state | Real | `GET /user/logout`. |
| #15 list endpoints have no pagination | Real | Both find ops return a bare array and take no limit or cursor. |
| #16 form-urlencoded bodies reuse nested schemas with no `encoding` | Real | Pet has nested `category` and `tags[]`. No `encoding` object anywhere. |
| #18 userStatus has no enum; inventory keys unconstrained; ApiResponse undocumented | Real | Confirmed. The note that `propertyNames` is 3.1+ is accurate. |
| #19 deletePet has a duplicate `api_key` header with an empty description | Real | Parameter `api_key`, `in: header`, `description: ""`. deletePet's security is only petstore_auth. |
| #20 copy-paste errors | Real | updateUser's param says "name that need to be deleted". updateUser's 200 has no body. `requestBodies.Pet` and `UserArray` are never referenced. ApiResponse has `xml.name: "##default"`. The uploadFile body is not required. |
| #21 relative server URL; info.description has no auth/error/rate-limit guidance; vague tags | Real (minor) | `servers: [{url: "/api/v3"}]` is valid OAS, but it doesn't resolve once the file is loaded from disk. info.description is Swagger project text. |

No false positives found. Every factual claim spot-checked (counts, schemas, descriptions, parameter shapes) matched the spec. The 45-error-response count was recounted by hand and matches. No fix proposed for a key defect is wrong. The P10 fix is only incomplete.

Key found 9 of 10, partly 1, missed 0, extra real 12, exaggerated 0, false positives 0, incorrect fixes 0.
