# Verification of gitlab.md

Judged against the installed `api-audit` skill (`~/.claude/skills/api-audit`), its `rules.md`, and the `api-design`, `openapi-docs` and `agent-api` references. I downloaded both specs again (`openapi_v2.yaml`, `openapi_v3.yaml`) and ran `spec_stats.py` plus my own yaml checks. Scratch files are in `scratch/`. I sent 3 live requests (V1 to V3): V1 `OPTIONS /projects` preflight for GET, V2 `GET /projects?simple=true&per_page=1&bogus_param=1`, and V3 `GET /projects/278964` with an `Origin` header.

## Verdicts

| Item | Verdict | Evidence | Note |
|---|---|---|---|
| **Findings** | | | |
| [high] No idempotency key on creating POSTs | confirmed | v2 stats `creates_201: 178`, `all_headers_documented: {'request:symbolchecksum': 2}` | conventions.md quote is exact. rules.md allows high on spec evidence alone when marked inferred, and the report marks it inferred. |
| [medium] Graded contract deprecated, frozen, drifts | partly right | v2 header says DEPRECATED. `/api/v4/user` is absent from v2 and present in v3. `pagination` is not a v2 `GET /projects` param. Tree documents 200/400/404 in v2 and adds 422 in v3. `/projects/{id}`, `/search` and `/releases` document 200 only. Probes 4, 7, 18, 27 and 29 are undocumented statuses. | The undocumented statuses and the missing `pagination` param are real. But rules.md, Sibling specs, says "Routes only in a sibling spec aren't missing … Routes the graded spec dropped but the server still serves go in Insights as surprises", and "Two published documents for one host is itself the disagreement" contradicts that rule. So `/user` belongs in Insights only (where the report also puts it). |
| [medium] No error schema in the contract | confirmed | v2 `error_responses_without_body: 2698` of 2698. v3 6779 of 6779. | |
| [medium] Security schemes declared but applied nowhere | confirmed | v2 `securityDefinitions` has 2 apiKey schemes, there is no top-level `security`, and 0 operations set `security`. 363 operations document neither 401 nor 403 (recounted). v3 `secured_ops_without_401_or_403: 498`. | |
| [medium] Limits in prose, bodies not strict | confirmed | 151 `per_page` params, 2 with `maximum`. Probe 11 asked for `per_page=101` and got `x-per-page: 100`. v2 contains 0 `additionalProperties: false`. v3 `request_bodies_strict: 0` of 706. Probe 26 sent `bogus_field` and got 200. | |
| [medium] No examples | confirmed | v2 `success_responses_with_example: 0` of 1163. v3: 6 of 2023 success responses, 0 of 706 bodies. | |
| [medium] Descriptions lack when-not / side effects / retry | confirmed | The descriptions of `postApiV4Glql`, `postApiV4Markdown` and `deleteApiV4ProjectsId` match the quotes. Delete documents 202. `missing_summary: 23`. | |
| [medium] Deprecated operations not machine-marked | partly right | `getApiV4Version` description says "deprecated in 15.5" and `deprecated` is unset. Probe 21 is a 401 with no `Deprecation` header. | Substance is right. The count is off: I find 6 v2 operations whose description mentions deprecation without the flag, not 5. Also unmentioned: v2 does mark 3 operations `deprecated` (`counts.deprecated: 3`). |
| [medium] 201 without Location | confirmed | `creates_201_without_location: 178` | Filed under Versioning as the skill requires. |
| [medium] Two error body shapes | confirmed | `{"error":…}` in 1, 9, 10, 12–14, 16, 28. `{"message":…}` in 7, 18–21, 27, 29. Probe 8 is `text/plain` "Method Not Allowed". | rules.md: a second shape doesn't qualify as a documented alternative. |
| [medium] GLQL paging shape differs | confirmed | Probe 26 has `data.nodes` and `data.pageInfo.endCursor`. REST uses a bare array plus `Link` (2, 15, 17, 22). | |
| [medium] Vary omits Accept-Encoding and auth headers | confirmed | 11 `content-encoding: br` responses (2, 3, 11, 15, 17, 22–26, 30), all with `vary: Origin` only. Every success response has `Cache-Control: private`. | Medium with the condition for high stated, as the skill requires. |
| [medium] No If-Match conditional updates | confirmed | No `If-Match` header parameter in v2. 412 appears on 7 responses (recounted). | |
| [medium] No documented request-body cap | confirmed | v2 has no body cap. The 10,000-byte GLQL cap appears only in the v3 tag description. | rules.md: "no documented cap is a finding". |
| [medium] Several machine auth schemes, token in query | confirmed | v2 has `access_token_header` (PRIVATE-TOKEN) and `access_token_query` (`private_token` in query). v3 adds http bearer and oauth2. | Security impact keeps it at medium or above, which matches the skill. |
| [medium] Request id missing on edge 405; client id ignored | confirmed | Probe 8 has no `x-request-id`. Probe 22 sent `X-Request-Id: audit-client-req-0001` and got back `x-request-id: a7080bf50eaa3501-BOM`. | The report itself says that generating an id is allowed (conventions.md: "Otherwise generate one"). Only the missing header on probe 8 is the violation. |
| [medium] POST used as a read for GLQL | confirmed | Spec description "Executes a GLQL query to search and filter". Probes 25 and 26 returned results. | The skill fixes this at standard, medium. |
| [medium] HEAD differs from GET on project route | confirmed | Probe 3: `cache-control: max-age=0, private, must-revalidate` plus `etag`. Probe 5: `cache-control: no-cache` and no `etag`. Probe 24 (files HEAD) has an `etag`. | |
| [medium] Date fields without format | partly right | `date_named_fields_without_format: 42` is correct. | False sub-claim: the v2 param `updated_after` on `GET /projects` **does** have `format: date-time` (and its description says ISO 8601). The matching next step ("add `format: date-time` to `updated_after`") is wrong. So is the next step to add `id_after`/`id_before`, which v2 already documents. |
| [low] Field naming not uniform; integer ids; `*_date` | confirmed | Probes 25 and 26 are camelCase (`titleHtml`, `endCursor`). Probe 3 has `"id":278964`. `due_date` is in the stats examples. | Low for naming and id format matches the skill. |
| [low] Wrong status codes on error paths | confirmed | Probe 29: unauthenticated request got 403. Probe 10: `GET /markdown` got 404. Probe 8: 405 without `Allow`. Probe 12: `per_page=0` got 400. Probe 18: 422. | rules.md: a wrong status for an unsupported method is low. |
| [low] Sub-resources nested more than one level | confirmed | The cited paths exist in v2. | |
| [low] Edge returns platform error | confirmed | Probe 8: `text/plain` with no request id, `vary` or rate-limit headers. Probe 6: 200 with no ACAO and a web-app CSP. | rules.md files a platform error page under Production behaviour. |
| **Opinions** | | | |
| Silent clamp of `per_page` | confirmed | Probe 11 (`x-per-page: 100`) vs probe 12 (400) | |
| Invalid cursor echoed in error | confirmed | Probe 18 body | |
| Cursors are base64 JSON, not opaque | misgraded | Probe 17's `page_token` decodes to `{"file_name":".ai","tree_oid":"54ca…"}` | The fact is right. But conventions.md, Lists, says "Cursors are opaque and validated". A cursor the report itself calls "not opaque" contradicts a written rule, so by the skill it is a standard finding (low/medium), not an opinion. Alternatively, call base64 opaque and drop the item. |
| `Accept: application/xml` gets JSON 200 | confirmed | Probe 23 | The standard says nothing about 406, so opinion is right. |
| No `WWW-Authenticate` on 401 | confirmed | None of the 401 probes (19–21, 27) has the header | |
| RateLimit-* not exposed to CORS | confirmed | The probe 7 `access-control-expose-headers` list has no RateLimit fields. V1 has the same list. | |
| Mixed absolute and relative URLs | confirmed | Probe 3: `avatar_url` is absolute, `namespace.avatar_url` is `/uploads/…` | |
| **Ambiguous** | | | |
| Silently ignored unknown GET parameters | misgraded | V2: `bogus_param=1` alone returned 200 with `x-per-page: 1` | rules.md settles this case ("silently ignored parameters are an opinion, unless the docs promise strict input"), so it isn't ambiguous. It should be an opinion, and one probe was enough to show it. |
| 400 for project not found in GLQL | confirmed | v3 `tags[GLQL].description` says this, word for word | |
| **Insights** | | | |
| Strength: strict, specific GET validation | confirmed | Probes 12–14, 16, 28 | Strict for values only. Unknown params are ignored (V2). |
| Strength: tampered keyset cursor gives 422 | confirmed | Probe 18 | |
| Strength: Link carries every effective default | confirmed | Probes 2, 15 | |
| Strength: RateLimit-* with name and observed (1–30) | partly right | The headers are on 28 responses | Absent on 6 and 8. The range "1–30" overstates it (the scorecard gets this right). |
| Strength: rich CORS expose headers, `*` without credentials | confirmed | Probe 7. V1 (GET preflight) returns ACAO `*` and allow-headers. No `allow-credentials`. | |
| Strength: file HEAD returns metadata headers | confirmed | Probe 24: `x-gitlab-blob-id`, `-commit-id`, `-size`, `-content-sha256` | |
| Strength: v3 fixes several v2 gaps | confirmed | v3 has `/api/v4/user`, tree 422, global security, and 51 of 307 `per_page` with `maximum` | |
| Pattern: frozen Swagger 2 root cause; v3 inherits gaps | confirmed | v3: 6779/6779 errors without body, 0/706 strict, 337/337 creates without Location | |
| Pattern: two shapes map to two layers (validation vs endpoint) | partly right | `error` also appears on route-not-found 404s (1, 9, 10), not just parameter validation | Better framing: Grape-level (routing plus validators) vs endpoint code. The report already marks it inferred. |
| Surprise: deprecated file still the pointed-to URL | confirmed | v2 header | |
| Surprise: ETag changed between 3 and 30 | confirmed | A body diff shows the only difference is project `avatar_url?v=1798370302` → `?v=1798371590` | The cause is marked inferred, which is correct. |
| Surprise: public project releases give 403 unauthenticated | confirmed | Probe 29 vs 22 and 24 | |
| Surprise: GLQL `fields: title` returns extra fields | confirmed | Probe 26 returns `titleHtml`, `webUrl`, `reference`, `state` and `widgets` | |
| Surprise: HEAD drops the ETag | confirmed | Probes 3 and 5 | Duplicates the HEAD finding, but as an insight that's allowed. |
| **Scorecard** | | | |
| Contract and docs: gap, medium | partly right | See the drift finding | The result and severity are right. Counting `/api/v4/user` as missing breaks the sibling-spec rule. |
| Versioning, naming and methods: gap, medium | confirmed | Stats, probe 21 | "`POST /markdown` returns 201" is from the spec only (not probed). The wording overstates it. |
| Data types: gap, low | confirmed | Probes 3, 22, 25, 26. `money_like_number_fields: 0`. | |
| Errors: gap, medium | confirmed | Probes 1, 7–10, 12, 29 | |
| Lists: gap, medium | confirmed | Probes 2, 11, 13, 15, 17, 18, 26. Spec `per_page` default 20. | |
| Caching and concurrency: gap, medium | confirmed | `cache-control` is on all 30 probes. Probes 3/4 show 304. | Misses `no-transform` (see False negatives). |
| Retries and idempotency: gap, high | confirmed | Stats | |
| Limits: gap, medium | confirmed | Probe 11. The headers are on 28 of 30. | |
| Auth: gap, medium | confirmed | Probes 20, 21, 27. `securityDefinitions`. | |
| Production behaviour: gap, low | confirmed | Probes 6, 8. V1 shows a GET preflight does get CORS, so the problem is QUERY-specific. | |
| Observability: gap, medium | confirmed | 29 of 30 have `x-request-id`. Missing on 8. | |
| Agent readiness: gap, medium (5 yes, 9 no) | confirmed | Every item checked against the agent-api checklist. Item 13 is no per the skill's correlation-id rule. Item 11 uses "docs only" for `Retry-After`, which is allowed. | |
| QUERY fit: gap, medium | confirmed | Probe 6 (no CORS for QUERY), probe 7 (allow-methods lacks QUERY), probe 8 (405) | Inferring the verdict for `/glql` after the edge block follows rules.md. |

## False negatives

1. **No route-group root (discovery index).** Probe 1: `GET /api/v4/` → 404 `{"error":"404 Not Found"}`. Neither v2 nor v3 has a `/api/v4` path. The rule is conventions.md, Contract and docs: "Every group of routes has a root that lists its routes and doc links." The report lists the 404 in its Operations table but raises no finding and doesn't mention it in the Contract and docs row. It should be standard, medium.
2. **No `Cache-Control: no-transform` although clients echo weak ETags.** Every success response carries a weak `W/"…"` ETag over `content-encoding: br` (probes 2, 3, 11, 15, 17, 22–26, 30). Probe 4 shows clients echo it back (304). Cache-control values seen across all 30 probes: `max-age=0, private, must-revalidate` (12), `no-store, private, max-age=0` (16), `no-cache` (2). None has `no-transform`. The rule is conventions.md, Caching: "send `Cache-Control: no-transform` where clients echo tags back." It should be standard, medium. The impact is limited because the 304 works.
3. **The same field has a different type in REST and GLQL.** The same work item has `"id":216693231, "iid":651716` (integers) in REST probe 22, and `"id":"gid://gitlab/WorkItem/216693231", "iid":"651716"` (strings) in GLQL probe 25. The report notes the camelCase vs snake_case split but misses the type and id-format mismatch, which breaks clients that join the two. No explicit rule covers it beyond "Ids are opaque strings", so it fits as an opinion (medium) or under the existing Data finding.

Not counted as misses: spec counts (1,146 ops, 893 paths, method split, 2,698 errors, 178 creates, 42 date fields, 151/2 `per_page`, 414 body plus 357 formData params on 424 ops) all recomputed correctly. Rate-limit headers, CORS on errors (probe 7), auth 401s and request ids were reported accurately.

Totals: confirmed 51, partly right 6, false positive 0, unsupported 0, misgraded 2, false negatives 3
