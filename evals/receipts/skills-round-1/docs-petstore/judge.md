# Judge: docs-petstore review

The spec was downloaded once (`openapi.json`, 17,106 bytes) and every claim below was checked against it.

## Answer-key defects

| Key | Verdict | Review item | Fix | Notes |
|---|---|---|---|---|
| P1 no 401/403 on 9 secured ops | Found | #8 (and header counts) | Correct | "9 secured operations declare no 401 or 403" matches the spec. |
| P2 error responses have no content | Found | #8 | Correct | All 45 non-2xx responses have no content (verified). Shared problem-details schema is a sound fix. |
| P3 comma-separated text vs explode: true | Found | #6 | Correct | Covers both. Also notes that findPetsByStatus's schema is a single string, which is true. `style: form, explode: false` for CSV, or keep explode and fix the text, is right. |
| P4 no media-type examples | Found | #16 | Correct | 0 request/response media-type examples (verified). |
| P5 no additionalProperties: false | Found | #11 | Correct | Splitting into `*Create` schemas so responses stay extensible is a correct refinement. |
| P6 reads require write:pets | Found | #3 | Correct | |
| P7 password in query string | Found | #1 | Correct | POST with body and `writeOnly` password is right. |
| P8 deleteOrder limit not in schema | Found | #7 | Correct | Says there's no `maximum`, and the limit should go in the schema if it's real, otherwise move it to sandbox docs. |
| P9 "form data" but query params, no body | Found | #9 | Correct | |
| P10 ops with only a default error | Missed | none | n/a | #8 says every op has `default`, and #2 asks for 401/403 on the unsecured user ops. It never says that createUser, createUsersWithListInput and logoutUser document no specific error code at all (no 400/422 for a bad body). |

## Review items not in the key

| Item | Verdict | Check against spec |
|---|---|---|
| #1 (extra part) login token undescribed, params optional | Real | 200 is a bare `string`, no scheme consumes it, and both params are `required: false`. Counted under P7, not as an extra. |
| #2 10 ops have no `security`; three say "logged in user" | Real | Verified: 10 of 19 have no security, there is no root security, and the three descriptions match. |
| #4 `User.password` not writeOnly, returned in responses | Real | User is the 200 body of getUserByName, createUser and createUsersWithListInput, and has no writeOnly. |
| #5 deletes/creates don't state effect or retry safety | Real | Descriptions repeat the summaries. The Idempotency-Key suggestion is a design choice, not a doc fix, but the gap is real. |
| #6 (extra part) `default` on a required param | Real | `status` is `required: true` with `default: available`. Counted under P3. |
| #7 (extra part) other sandbox tips in descriptions | Real | getOrderById, findPetsByTags and getUserByName text verified. Counted under P8. |
| #8 (extra part) no 429/Retry-After | Real | Counted under P1/P2. |
| #9 (extra part) `status` is free text, not the enum | Real | Query `status` is a plain string. Counted under P9. |
| #10 updatePet takes id in body, but id isn't required | Real | Pet `required: [name, photoUrls]` only. Replace vs merge isn't stated. |
| #11 (extra part) no `required` on Order/User/Category/Tag; bodies lack `required: true` | Real | Verified for placeOrder, createUser, createUsersWithListInput, updateUser and uploadFile. Counted under P5. |
| #12 status codes and shapes | Real (one point overstated) | createUsersWithListInput returns a single User for an array input (verified), logout is a state-changing GET, and creates return 200. "Deletes should be 204" is a style preference, since 200 with no body is valid. |
| #13 unexplained codes and enums | Real | `userStatus` is an int described only as "User Status". The inventory map keys are untyped. |
| #14 descriptions repeat summaries, no when-not-to-use | Real | |
| #15 `api_key` header param clashes with the scheme | Exaggerated | The parameter exists with `description: ""`, and deletePet declares only petstore_auth, so there is real ambiguity. "Some tools refuse to model" it, and the secret-leak framing, are overstated. Nothing in OAS forbids it. |
| #16 (extra part) property examples partial or unrealistic | Real | Tag and shipDate have no examples. Counted under P4. |
| #17 OAuth implicit flow outdated | Real | The only flow is `implicit`, which the OAuth 2.0 Security BCP advises against. |
| #18 rate-limit headers only on login, non-standard | Real | Only loginUser has `X-Rate-Limit`/`X-Expires-After`. Minor. |
| #19 naming and cleanup | Real (minor) | `requestBodies` Pet and UserArray have 0 refs (verified), `##default` is there, email and photoUrls have no format, the server URL is relative. The camelCase note is a house-style nit, and the review hedges it. |

No false positives found. Every factual count in the review (19 ops, 45 error responses, 0/7 bodies with additionalProperties, 10 ops without security) checks out against the spec.

Item-level extras counted: #2, #4, #5, #10, #12, #13, #14, #17, #18, #19 real; #15 exaggerated. Extra parts inside items that map to key defects are listed above but not counted.

**Totals:** key found 9 of 10, partly 0, missed 1, extra real 10, exaggerated 1, false positives 0, incorrect fixes 0.
