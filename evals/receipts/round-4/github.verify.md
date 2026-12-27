# Verification of `evals/out/github.md`

Checked against the installed `api-audit` skill (`~/.claude/skills/api-audit`) and the `api-design`, `openapi-docs` and `agent-api` references. I downloaded the spec again on 2026-12-27. It is byte-identical to the auditor's copy, and `spec_stats.py` gives identical output. Spec counts were rechecked with my own scripts in `scratch/verify/bin/`. Live claims were checked against the saved probes 01–39. I sent no new API requests, because every live claim had a saved probe. Two GitHub docs pages (api-versions, pagination) were fetched to check the quotes the report attributes to the docs.

## Verdicts

| Item | Verdict | Evidence | Note |
|---|---|---|---|
| F1 [high] Billing money fields are floats, no currency | confirmed | `budget.consumed_amount` is `number`, `budget_amount` is `integer`. `billing-usage-report` usageItems has `pricePerUnit/grossAmount/discountAmount/netAmount` as `number`. 7 sibling schemas carry the same fields as `number`. None of the 8 has a currency field. `money_like_number_fields: 31`. | High fits: "Never binary floats" plus billing records and prices, which the skill counts as money impact. |
| F2 [high] Creating POSTs don't document `Idempotency-Key` | confirmed | Only `agent-automations/create-repo-automation-tag` mentions idempotency. There are 0 header params. 124 POSTs return 201. Probe 06 allow-headers include `Idempotency-Key`. | Wording slip: 145 operations return 201 in total (17 PUT, 2 PATCH and 2 GET also do). 124 is the POST-create count. rules.md allows high on contract-only evidence. |
| F3 [medium] `Vary` omits `X-GitHub-Api-Version` | confirmed | 25: 5107 B, ETag `W/"f0902…"`. 26: 5085 B, ETag `W/"ad13c…"`. Both are `public, max-age=60` with `vary: Accept,Accept-Encoding, Accept, X-Requested-With`. | Probe 25 sent `1999-01-01` and fell back to 2022-11-28. The report says it sent "2022-11-28". That doesn't change the result (03 without the header matches 25). Medium plus a stated condition for high follows the skill. |
| F4 [medium] No security schemes or per-operation scopes | confirmed | `components.securitySchemes` absent, no global `security`, 0 operation-level security. 11 and 12 give 401. 214 operations document 401. | |
| F5 [medium] Live surface the contract doesn't describe | partly right | (a) The spec has only `/repositories`, while 29 gives 200 and the `Link` headers in 13 and 39 point to `/repositories/1296269/…`. (b) `issues/list-for-repo` declares no `after`, but 13 uses it and 19 validates it. (c) 0 header params. (d) No `ETag`, `Deprecation` or `Sunset` response headers are documented, and `X-RateLimit-*` is documented only on `rate-limit/get`. | The facts are all right. One cited rule means the opposite: the openapi-docs checklist line "Nothing in the document describes behaviour the server doesn't have" is about spec claims the server lacks, not server behaviour the spec lacks. The discovery.md quote is about code. The right rule is SKILL.md §1: "Routes missing from the contract … are findings". |
| F6 [medium] `sort` enum not enforced | confirmed | Spec `sort` enum is `[created, updated, comments]`. 17: 200, and the `Link` echoes `sort=bogus`. 16: `state=bogus` gives 422. | The quoted rules.md line exists word for word. |
| F7 [medium] Errors use GitHub envelope, not problem details | partly right | 08, 09, 10: `{message, documentation_url, status:"404"}` as `application/json`. 16, 19, 20 add `errors[]`. `basic-error` has no `required`. 89 operations return `application/scim+json` errors. | The facts are right and medium is still right by wording. The scoring rationale breaks rules.md, though: the report cites the "documented alternative convention" clause, which "doesn't qualify" when there is "a second error shape". It found that second shape (SCIM) and still filed one finding. rules.md asks for "one finding per distinct shape". |
| F8 [medium] Paging is mostly page numbers, three styles, no envelope | confirmed | Stats: offset 227, cursor 4, both 58. Page links in 37 and 39, `since` in 30, hybrid `after&page` in 13. Bodies are bare arrays (13, 30), and search uses an envelope (21). | It correctly declines the alternative-convention clause because the styles are mixed. |
| F9 [medium] Spec schemas disagree with own descriptions | confirmed | `per-page` says "(max 100)" with no `maximum`. 15 of 287 `per_page` uses set one. 42 of 379 request bodies are strict. 256 typed `*_at` props lack `date-time` (106 of them `created_at`). The `repos/get-content` GET has a `requestBody` that holds only response example summaries. | Recounted by script: same numbers. |
| F10 [medium] Undocumented errors on `markdown/render` | confirmed | Spec responses for `markdown/render` are only `200` and `304`. 34 gives 422, 35 gives 400. | |
| F11 [medium] Descriptions miss when-not-to-use; 28 have none | confirmed | `missing_description: 28`. The `markdown/render` description covers only token scopes. | The stated regex ("instead" or "not use") matches 48, not 49. 49 also needs "don't use". Immaterial. |
| F12 [medium] Deprecation signals not in standard form | confirmed | 33: `deprecation: Tue, 12 May 2026 00:00:00 GMT` (an HTTP-date; RFC 9745 uses `@epoch`). The `Link` has `rel="deprecation"` and `rel="alternate"`, with no `successor-version`. | |
| F13 [medium] Errors carry no `Cache-Control` | confirmed | No `cache-control` on 08–12, 16, 34 or 36. The search 422 (20) has `no-cache`. | |
| F14 [medium] Rate-limit headers use `X-RateLimit-*` | confirmed | `x-ratelimit-*` on every counted probe. Absent on 12 (bad credentials), 06 (OPTIONS) and 07 (edge). `Retry-After` is documented on 8 operations. | |
| F15 [medium] Creates without `Location` | confirmed | `creates_201: 124`, `creates_201_without_location: 95`. | Inferred, and marked so. |
| F16 [low] Wrong method returns 404, not 405 | confirmed | 08: `GET /markdown` returns 404. The fallback check follows rules.md, since the edge blocked QUERY (07). | |
| F17 [low] Wrong media type returns 400, not 415 | confirmed | 35: `Content-Type: text/plain` returns 400 "Problems parsing JSON". | |
| F18 [low] Mixed field naming, non-camelCase operationIds | confirmed | Billing schemas use camelCase (`usageItems`, `grossAmount`). 1307 of 1307 operationIds use the `group/kebab` form, 0 are camelCase. | |
| F19 [low] Request id header name differs | confirmed | `x-github-request-id` is on every API-origin probe. 26 sent `X-Request-Id: audit-corr-0001` and it was not echoed. | |
| O1 Invalid API version silently replaced | confirmed | 23 and 25: `1999-01-01` returns 200 with `x-github-api-version-selected: 2022-11-28`. The docs page says "no longer supported … 410 Gone" and says nothing about versions that never existed. | |
| O2 `per_page` clamped silently | confirmed | 13 and 14 have the same ETag. 15's `Link` shows `per_page=30`. The docs say "GitHub does not return an error" (pagination page). | |
| O3 401 without `WWW-Authenticate` | confirmed | There is no `www-authenticate` header in 11, 12 or 31. | Correctly an opinion: the standard is silent. |
| O4 Route past `Sunset` still serves 200 | confirmed | 33: `sunset: Fri, 13 Nov 2026`, status 200 on 2026-12-27. The spec's `x-github.removalDate` is 2026-11-13. | |
| O5 Legacy `/v3/...` documentation_url values | confirmed | `/v3/` URLs in 16, 20, 22 and 38. Current paths in 18, 19 and 34. | |
| O6 `Link rel="first"` is a URI template | confirmed | 30: `<https://api.github.com/users{?since}>; rel="first"`. | |
| O7 Agent task `usage.amount` is a double | confirmed | `/agents/tasks/{task_id}` `amount` is `number/double`, described as "Number of billing units". | Treating it as an opinion is right, since these are units, not money. |
| A1 Bad `Accept` gets 415, not 406 | confirmed | 36: 415 "Unsupported 'Accept' header". conventions.md lists 415 and no 406. | |
| A2 `/user` singular path | confirmed | 11. The standard covers only collections. | |
| A3 Date-header versioning | confirmed | 23–26, with the selected version echoed in 24. | |
| Strength: rate-limit headers name their bucket; `/rate_limit` is free | confirmed | 01: `x-ratelimit-resource: core`, used 0. 22: `search`. 02 is the first to show used 1. | |
| Strength: every response carries a request id, and CORS exposes it plus the rate-limit headers | partly right | True for 02, 06 and the other API-origin probes. | 07 (edge 403) has no request id. 01 (`/rate_limit`, `server: fasthttp`) exposes neither `X-GitHub-Request-Id` nor `X-RateLimit-Used`/`-Resource`, although it sends them. |
| Strength: version echoed in `x-github-api-version-selected` | confirmed | 24, 25. | |
| Strength: cursors validated | confirmed | 19: 422 `field: after`. | |
| Strength: search depth capped explicitly | confirmed | 22: "Only the first 1000 search results are available". | |
| Strength: deprecated routes carry `Deprecation`, `Sunset` and a changelog link | confirmed | 33. | |
| Strength: `X-Poll-Interval` | confirmed | 37: `x-poll-interval: 60`. | |
| Pattern: spec is a thin projection (0 header params, 0 security schemes) | confirmed | Spec checks above. | |
| Pattern: validation written per parameter | confirmed | 16 vs 17. `since` errors are worded differently in 18 and 38. | |
| Pattern: caching predates header versioning | confirmed | 25, 26. | Interpretive, but supported by the probes. |
| Surprise: `Link` headers point to undocumented `/repositories/{id}` routes and an undocumented `after` cursor | confirmed | 13, 39, 29. | |
| Surprise: QUERY blocked at the edge with an HTML 403 | confirmed | 07: `text/html`, "Access to this site has been restricted.", no request id or rate-limit headers. | |
| Surprise: GET on a POST-only route gives 404 | confirmed | 08. | |
| Surprise: Classroom operations still listed; 401 to anonymous callers | confirmed | 32. The spec marks all 3 `/classrooms*` operations deprecated as "no longer available as of August 28, 2026". | The report says it "couldn't see whether they would 404 or 410". The spec documents only `410` for them, which the report missed (see FN3). |
| Scorecard: Contract and docs (gap, medium) | confirmed | As F4, F5, F6, F9, F10, F11. | |
| Scorecard: Versioning and naming (gap, medium) | confirmed | F12, F15, F18. | |
| Scorecard: Data types (gap, high) | confirmed | F1. 256 `*_at` props without `date-time`. | |
| Scorecard: Errors (gap, medium) | confirmed | F7, F16, F17. | The result and severity are right. The F7 rationale caveat applies. |
| Scorecard: Lists (gap, medium) | confirmed | F8, F6, plus 14, 15, 19. | |
| Scorecard: Caching and concurrency (gap, medium) | confirmed | 03, 04, F3, F13. | The result is right, but the row understates it: some successful reads send no `Cache-Control` or `ETag` (FN1, FN2). |
| Scorecard: Retries and idempotency (gap, high) | confirmed | F2. | |
| Scorecard: Limits (gap, medium) | confirmed | F14. 14 shows the clamp, 22 the search cap. | |
| Scorecard: Auth (gap, medium) | confirmed | F4. 11, 12. | |
| Scorecard: Observability (gap, low) | confirmed | F19. | |
| Scorecard: Agent readiness (gap, medium; 5 yes, 9 no) | confirmed | Items rechecked. The totals add up: yes for 1, 6, 7, 11, 12. | Item 10 note: `x-github` isn't "category metadata only". It also holds `deprecationDate`/`removalDate` (35 operations) and `triggersNotification` (26). There is still no preview or risk marker, so "no" stands. |
| Scorecard: QUERY fit (pass) | confirmed | `get_ops_with_nested_query_params: 0`. `markdown/render` is a transform. 07 shows the edge block. | |

## False negatives

1. **Successful reads with no `Cache-Control` (Caching, medium).** `GET /zen` returns 200 with no `cache-control` and no `etag` (probes 23 and 24 show the full header list). The report's Caching evidence says "Successes send it (03, 13)". Rule (conventions.md, Caching): "Set `Cache-Control` explicitly on every response."
2. **Reads without `ETag`, while the spec documents 304 for them (Caching and Contract and docs, medium).** `GET /search/repositories` (21) and `GET /rate_limit` (01) return 200 with `cache-control: no-cache` and no `ETag` or `Last-Modified`, so a client can't make a conditional request. The spec still documents `304` for both: `search/repos` responses are `200, 503, 422, 304` and `rate-limit/get` responses are `200, 304, 404`. Rules: "Reads send an `ETag` and honour `If-None-Match` with 304" (conventions.md), and "Nothing in the document describes behaviour the server doesn't have" (openapi-docs checklist). The 304 half is inferred, because no conditional request was sent to these routes.
3. **Auth-gated routes return 401s the contract doesn't document (Contract and docs, medium).** `teams/get-legacy` documents only `200, 404`, yet 31 returns 401. The three `/classrooms*` operations document only `410` ("no longer available"), yet 32 returns 401. An unknown route returns 404 without auth (10), so a 401 here shows the route is still routed. That makes the documented 410 unreachable for anonymous callers. Spec-wide, 780 of 1307 operations document neither 401 nor 403. Rules: SKILL.md §2, "Undocumented responses are findings. Secured operations should document 401 and 403", and the openapi-docs `responses` row.
4. **The live 415 is undocumented everywhere (Contract and docs, medium).** `GET /repos/{owner}/{repo}` with `Accept: application/xml` returns 415 (36). `repos/get` documents only `200, 403, 404, 301`, and 0 of 1307 operations document 415. The report discusses 415 vs 406 under Ambiguous but never files that the response is missing from the contract. Rule: SKILL.md §2, "Undocumented responses are findings."
5. **`/rate_limit` sends headers it doesn't expose to browsers (Observability or Limits, low).** In 01, `access-control-expose-headers` leaves out `X-RateLimit-Used`, `X-RateLimit-Resource` and `X-GitHub-Request-Id`, though the response sends all three. Every other API response exposes them (02, 21, 23). Rule: SKILL.md §2 Headers, "`Access-Control-Expose-Headers` for headers clients must read". The report states the opposite as a strength.

Totals: confirmed 52, partly right 3, false positive 0, unsupported 0, misgraded 0, false negatives 5
