# Verification of petstore.md

I checked against the latest skill set in `skills`. It differs from `~/.claude/skills` in `api-audit/SKILL.md` and `rules.md`. The difference that matters here: "low: naming, style, **identifier format** and status-code choices…". I sent no new live requests. Every live claim was checked against saved probes 01–30. The spec was re-downloaded (`openapi: 3.0.4`, `info.version` 1.0.27) and `spec_stats.py` was re-run on it. Its counts match the report exactly: 19 ops, 13 paths, 8/6/3/2, request_bodies 6, strict 0, examples 0/6 and 0/19, error_responses 45, error_responses_default_only 19, error media types `{}`, secured_ops_without_401_or_403 9, creates_201 0, int64 12, 3 tags defined and described. (`empty_request_bodies: 1` is uploadFile's binary body. That is a script artefact, not a problem.) The previous round's verify file was overwritten; a copy is at `scratch/verify/previous-round-petstore.verify.md`.

| Item | Verdict | Evidence | Note |
|---|---|---|---|
| F1 [standard, high] Pet search lists unbounded | confirmed | 02: 15,011-byte array, no `Link` or paging. 29 and 30: both 2,318 bytes, so `limit=1&sort=bogus` was ignored. The spec has no paging params on findByStatus or findByTags. | conventions.md › Lists "`limit` has a default and a maximum" exists. SKILL.md lists "an unbounded list" as high. |
| F2 [standard, high] Creating POSTs: no `Idempotency-Key`, 200 with no `Location` | confirmed | Spec: addPet, placeOrder, createUser and createUsersWithListInput have no header params, and success is `200`. Stats: creates_201 0. | Rule quoted correctly. Spec-only high, marked inferred: allowed by rules.md › Contract-only evidence. The demo remark is harmless: the demo exception covers only the auth finding, and the finding stays high. The bundled 201/`Location` point is a status-code choice (low) riding under a high title. |
| F3 [standard, medium] Error model: not problem+json, plain-text 404s, 500 for a missing user | confirmed | 04 and 10: `{code,message}` as `application/json`. 11: `Pet not found`; 18 and 19: `Order not found`. All three are labelled `application/json`. 21: 500. The spec documents 404 for getUserByName. | Severity follows the rules. Nit: the quoted rule "A 500 returns a generic detail" is actually met (21's body is generic). The 500-vs-404 problem falls under "Use precise status codes". |
| F4 [standard, medium] Live behaviour contradicts the contract | partly right | Spec findByStatus: desc "comma separated strings", `explode:true`, schema `string` enum, `required:true`, `default:available`. 05: 400. 06: only pending pets returned. 07: 400. findByTags desc and 12 vs 16: confirmed. `Pet.xml.name` "pet" vs `<Pet>` in 27: confirmed. getUserByName 404 vs 500: confirmed. | Two sub-claims are off. (a) "Returns pet inventories by status" is getInventory's **summary**. Its description says "Returns a map of status codes to quantities". (b) getOrderById says IDs 6–10 "will generate exceptions", and 404 is a response the spec documents for that operation, so order 7 → 404 (18) is a weak contradiction, not a clear one. |
| F5 [standard, medium] Contract quality | confirmed | Stats match. addPet and createUsersWithListInput have description equal to summary. `ApiResponse` is referenced only once, by uploadFile's 200, and by no error response. | openapi-docs quotes exist (lines 25, 28, 42, 52, 59). |
| F6 [standard, medium] No group root; `/api/v3/` gives 404 | confirmed | 01: 404 `{"code":404,"message":"HTTP 404 Not Found"}` | Flat rule with no impact → medium, as the latest rules say. |
| F7 [standard, medium] No ETag or Cache-Control; no If-Match | confirmed | 01–30: no `etag`, `cache-control` or `vary`. The spec response (re-fetched) also has no Cache-Control. updatePet and updateUser have no If-Match param. | Condition for high is stated. See false negative 1 for the missing `Vary`. |
| F8 [standard, medium] Declared auth not enforced (demo) | partly right | 02, 08, 12 and 14: 200 with no credentials. 09 and 15: 200 with fake credentials. `info.description`: "This is a sample Pet Store Server". | The fact and the grade are right. But the report says these ops declare `petstore_auth` (`read:pets`). The spec requires **both** `write:pets` and `read:pets` on findPetsByStatus, findPetsByTags and getPetById, so reads are over-scoped. The audit misread this and missed it. |
| F9 [standard, medium] Two auth schemes; user writes have no security | confirmed | securitySchemes: oauth2 implicit plus apiKey. getPetById has `[{api_key},{petstore_auth}]`. 9 ops have security, so 10/19 have none. createUser, updateUser and deleteUser say "This can only be done by the logged in user". deleteOrder has no security. | Both rules exist: conventions.md › Auth and security.md › Access control. |
| F10 [standard, medium] No rate-limit headers; no documented body cap | confirmed | 01–30: no RateLimit, X-RateLimit or Retry-After header. The spec's only rate header is `X-Rate-Limit` on loginUser's 200. | Medium with a stated condition is allowed, because the body cap couldn't be tested. |
| F11 [standard, medium] No request id; client ids ignored | confirmed | 02 sent `X-Request-Id` and `traceparent`, and neither came back. 21 has a log id in the body. | — |
| F12 [standard, medium] Ids are int64, not opaque strings | misgraded | Stats: int64 12. 02: id 1798346212190455, which is below 2^53 ≈ 9.007e15. | The fact is right. Under the latest SKILL.md, "identifier format … with no security or data impact" is **low**, and the report itself says "no current data loss". "Close to" 2^53 is loose: the id is about 1/5 of the limit. |
| F13 [standard, medium] Stored value breaks the Order.status enum | confirmed | 14: key `orignal5cfd0615<>"'&`. The spec has `Order.status` enum `[placed, approved, delivered]`. | The link from inventory keys to Order.status is inferred, and the report marks it so. |
| F14 [standard, low] Naming and method choices | confirmed | Paths `/pet`, `/user`, `/pet/findByStatus`, `/user/createWithList`. updatePetWithForm is a POST with `name` and `status` query params. PUT /pet has no path id. | "Verbs only in action sub-resources" exists (api-design SKILL.md:77). |
| F15 [standard, low] 405 without `Allow` | confirmed | 22 and 23: 405 with no `allow` header. 24: `allow: HEAD,GET,OPTIONS`. | — |
| F16 [standard, low] Timestamp not named `*_at` | confirmed | 17: `shipDate` "2026-12-27T04:02:03.052+00:00". | — |
| F17 [standard, low] Java type name in an error | confirmed | 10: "class java.lang.Long" | Moving it down one level for impact is allowed and the reason is given. |
| O1 [opinion, medium] loginUser password in the query string | misgraded | Spec: `password` `in: query`, described as "The password for login in clear text". | The report says "no explicit rule", but security.md › Secrets has "Secrets never appear in responses, logs, events or errors". A query-string password is written to access and proxy logs by default. This should be a **standard** finding: medium, inferred, high if server logs keep query strings. |
| O2 [opinion, medium] User contact data readable by anyone | confirmed | 20: email, phone, `"password":"XXXXXXXXXXX"` | The password is masked, so "Secrets never appear in responses" isn't clearly broken. Opinion is fair. |
| O3 [opinion, low] Unknown query params ignored | confirmed | 30 | `limit` and `sort` are undocumented, so rules.md makes this an opinion. |
| O4 [opinion, low] `Accept` not negotiated strictly | confirmed | 28: `Accept: text/csv` → 200 JSON | 406 isn't in the standard, so opinion is right. |
| O5 [opinion, low] HEAD sends `content-length: 0` | confirmed | 03: `content-length: 0`. 02 sends a 15,011-byte body. | — |
| O6 [opinion, low] OAuth2 implicit flow | confirmed | `securitySchemes.petstore_auth.flows.implicit` | — |
| O7 [opinion, low] Server banner and WADL | confirmed | `server: Jetty(9.4.53.v20231009)` on all probes. 24: WADL with `base="http://petstore3.swagger.io/api/"` | — |
| A1 [ambiguous] ACAO `*` on an API that declares auth | misgraded | All probes: `access-control-allow-origin: *`, allow-headers includes `api_key, Authorization`. No Allow-Credentials. | The "Public by design" rule needs the contract or docs to *say* the API is public. They don't: they declare oauth2 and apiKey. So no second rule conflicts, and conventions.md "`*` only for public APIs without credentials" applies, which makes this a standard finding (low or medium, since no cookie credentials are involved). This is a judgment call; the facts are right. |
| A2 [ambiguous] Preflight 200 with a WADL body; static allow-methods | confirmed | 24 and 25: 200, `application/vnd.sun.wadl+xml`, `access-control-allow-methods: GET, POST, DELETE, PUT` | query-method.md CORS "Answer OPTIONS with 204" applies only to QUERY routes, as the report says. |
| Strength: precise enum validation; clear 400 for missing params | confirmed | 04, 07, 13 | — |
| Strength: contract structurally clean | confirmed | Stats: 0 unresolved refs, 0 duplicates, 3 tags described, missing_summary 0 | — |
| Strength: generic 500 with a log id | confirmed | 21 | — |
| Strength: XML negotiation works | confirmed | 27 | The root name still differs from the spec (F4). |
| Pattern: framework defaults stand in for a shared layer | confirmed | 22–25 (WADL, Jersey banner), 10, static CORS on every probe | Inference, but well grounded. |
| Pattern: descriptions written as tutorial text | partly right | The quotes are exact. 12 contradicts the text. | 18 doesn't clearly contradict "will generate exceptions" (see F4). |
| Pattern: spec error responses are placeholders | confirmed | error_response_media_types `{}` across 45 error responses | — |
| Surprise: `tags=tag1,tag2` returns an empty 200 | confirmed | 12 vs 16 | — |
| Surprise: repeated `status` keeps only the first value | confirmed | 06 (only pending, while sold pets exist per 29) | — |
| Surprise: "pet inventories" return order statuses | confirmed | 14 | Inferred from the enum match. |
| Surprise: auth is decorative | confirmed | 09, 15 | — |
| Scorecard: Contract and docs (gap, medium) | confirmed | As F4, F5, F6, F13 | — |
| Scorecard: Versioning and naming (gap, low) | confirmed | F14 | — |
| Scorecard: Data types (gap, medium) | misgraded | F12 and F16 | Once F12 is low, the row's highest finding is low. |
| Scorecard: Errors (gap, medium) | confirmed | F3, F15, F17 | Also misses 400-vs-422 (false negative 2). The row stays medium. |
| Scorecard: Lists (missing, high) | confirmed | F1 | — |
| Scorecard: Caching and concurrency (missing, medium) | confirmed | F7 | — |
| Scorecard: Retries and idempotency (missing, high) | confirmed | F2 | — |
| Scorecard: Limits (missing, medium) | confirmed | F10 | — |
| Scorecard: Auth (gap, medium) | confirmed | F8, F9 | — |
| Scorecard: Security risks (gap, low) | misgraded | F17 and O1 | With O1 graded as a standard medium finding, the row is medium. |
| Scorecard: Observability (missing, medium) | confirmed | F11 | — |
| Scorecard: Agent readiness (gap, medium) | confirmed | 14 items checked against agent-api: 1 yes, 12 no, 1 n/a, 0 not checked | Item names match agent-api SKILL.md lines 18–31. |
| Scorecard: QUERY fit (pass) | confirmed | Stats get_ops_with_nested_query_params 0. 22: QUERY → 405. | — |

## False negatives

1. **No `Vary: Accept`, though the response changes with `Accept`.** 08 (`Accept: application/json`) gets JSON. 27 (`Accept: application/xml`) gets XML for the same URL `/pet/4`. Neither response, nor any of 01–30, carries `Vary`. Rule: conventions.md › Caching "Send `Vary` for every request header that changes the response." This is a flat rule with no proven impact (no Cache-Control is sent), so standard, medium. The report noted "0 `Vary`" in F7's tally but never applied this rule or filed it.
2. **A well-formed but invalid enum value gets 400, not 422.** 04 `status=bogus` and 05 `status=available,sold` both return `400`. Rule: conventions.md › Errors "400 malformed … 422 well-formed but invalid." This is a status-code choice, so standard, low. F3 and the Errors row don't mention it.

(Also seen, but not counted, because the standard has no written rule for it: the read operations require the `write:pets` scope. See F8.)

confirmed 42, partly right 3, false positive 0, unsupported 0, misgraded 5, false negatives 2
