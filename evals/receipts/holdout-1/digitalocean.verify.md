# Verification: DigitalOcean API audit (`digitalocean.md`)

Checked against the installed `api-audit` skill (`~/.claude/skills/api-audit`), its `rules.md`, `explore.md` and `report-template.md`, `api-design/references/conventions.md` and `production.md`, `openapi-docs/SKILL.md` and `agent-api/SKILL.md`. The spec was downloaded fresh (5,153,002 bytes, `openapi: 3.0.0`) and `spec_stats.py` was re-run. Every count in the report's stats matches (1,015 ops, 706 paths, 515/259/132/82/27, `request_bodies_strict: 8`, `creates_201_without_location: 69`, `money_like_number_fields: 33`, `date_named_fields_without_format: 26`, `request:idempotency-key: 6`, `response:ratelimit-limit: 6471`, `text/plain: 7`). All 30 saved probes were reopened. I sent 2 extra GETs (v01: `GET /v2/does-not-exist-audit` with `Origin`; v02: `GET /v2/1-clicks?type=kubernetes` with `Origin`). Scratch files are in `scratch/`.

## Verdicts

| Item | Verdict | Evidence | Note |
|---|---|---|---|
| F1 [high] Billed Droplet prices are binary floats | confirmed | spec `#/components/schemas/size/properties/price_hourly`: `type: number, format: float, example: 0.00743999984115362`, "measured in US dollars". `balance`/`billing_history`/`invoice_item` amounts are strings (`"12.34"`). | High fits: flat "Never binary floats", and the skill counts "prices that are billed" as money impact. |
| F2 [high] Creating POSTs lack Idempotency-Key | confirmed | Exactly 6 ops take the header (harness workspaces, walletDeposits_create, sandboxes ×4). `POST /v2/droplets` has `parameters: None` and responses 202/401/429/500/default. | Correctly marked inferred (spec only). |
| F3 [medium] `/v2/1-clicks` declared secured but served without auth; enum and null | confirmed | Spec: `security: [{bearer_auth: []}]`, 401 documented, `type` enum `[droplet, kubernetes]`, `1_clicks` is `type: array` with no `nullable`. Probe 29: 200 with no Authorization header, `x-response-from: service`. Probe 27: `type=bogus` gives 200 `{"1_clicks":null}`. v02 reproduces the unauthenticated 200. `/v2/catalog/*` (4 ops) have `security: []`. | The move from high to medium is allowed ("impact can move a finding one level either way") and the reason is stated. |
| F4 [medium] HEAD doesn't behave as the guide says | confirmed | Guide (spec line ~93): HEAD "returns only the header of what would be returned with an associated GET request". Probe 29 GET gives 200; probe 30 HEAD gives 405, `x-response-from: service`, no `Allow`. Probe 03 HEAD matches probe 01 (401, content-length 64, empty body). | |
| F5 [medium] Page-size limit disagreement | confirmed | Guide: "The maximum number of results per page is 200." `#/components/parameters/per_page`: "values above 100 are capped at 100", `maximum: 100`. The `droplets_list` Go sample has `PerPage: 200`. | See false negative 4: the spec itself also declares 200 elsewhere. |
| F6 [medium] Scopes on an `http` bearer scheme | confirmed | `bearer_auth` is `type: http, scheme: bearer`, and the description is titled "OAuth Authentication". Script count: 987 ops list non-empty scopes. openapi-docs, "Scopes the scheme can't express", says this. | |
| F7 [medium] CORS docs differ from live | partly right | Guide (lines 698–756) promises the origin echoed, `Allow-Credentials: true`, `Expose-Headers` and `Max-Age`. Probes 04/05/06 send `*` and none of the other three. Probe 04 (GET preflight) has no `Allow-Methods`. | The facts hold. The second rule is misattributed: "expose the custom headers" is in `production.md` ("Expose custom headers to browsers explicitly"), not under Auth. |
| F8 [medium] Documented rate-limit headers absent | misgraded | Fact is right: no `ratelimit-*` in any of the 30 probes or in v01/v02, while the spec puts them on `#/components/responses/unauthorized` and on the `oneClicks_list` 200. | rules.md, "Auth-scoped behaviour": unauthenticated responses can't contradict per-token rate-limit docs, so score "docs only". The report does exactly that in the Limits row and agent item 11, which contradicts filing this as a standard finding. At most an opinion or a note. |
| F9 [medium] Bodies not strict, examples and descriptions thin | partly right | Stats confirm 8/350 strict, 151/350 bodies with an example, 464/1,017 success responses with an example, and 26 date fields. My "when not to" regex also gives 22. | "25 mention retries" doesn't reproduce: a word-boundary `retry/retries/retried/retrying` count gives 22. The count depends on the regex and the script isn't saved. Minor. |
| F10 [medium] No index at version root | confirmed | Probe 08: `GET /v2` gives 404 `not_found`. Probe 15: `/v1/droplets` gives 404. | Rule quoted correctly. |
| F11 [medium] Creates don't return Location | confirmed | `creates_201: 72`, `creates_201_without_location: 69`, `response:location: 3`. | |
| F12 [medium] POST used to read | confirmed | Summaries and descriptions of `insights_post_promQuery`/`logsSearch` etc. describe evaluation and search. `apps_list_metrics_bandwidth_daily` is summarised "Retrieve…", with `app_ids` `maxItems: 100`. | Medium per SKILL section 4. |
| F13 [medium] No machine-readable deprecation on the wire | confirmed | 27 `deprecated: true`. The spec has 0 `Deprecation:` and 0 `successor-version`. Its 6 "sunset" hits are all an image prompt ("city at sunset"). Probe 14 has no such headers. | Partly inferred, as stated. |
| F14 [medium] Error codes not uniform | confirmed | Probes 01/02/25 return `{"id": "Unauthorized", …}`. Probes 08/09 return `{"id":"not_found",…}`. The spec example is `"id": "unauthorized"`. `text/plain` appears on 7 error responses (tracesSearch 400/404/502, insights_get_trace 400/404/502, port-forward 400). | |
| F15 [low] 405 without Allow | confirmed | Probes 10, 18, 22, 30: no `Allow`. | Low matches rules.md (edge block, status detail). |
| F16 [medium] Gateway 405s bypass error shape | partly right | Probes 10, 18 and 22 have no content-type and an empty body. | Probe 30 is a HEAD (which never has a body) and carries `x-response-from: service`, so it is neither a gateway response nor evidence of a missing body. The finding stands on 10, 18 and 22. |
| F17 [medium] Unpaged list; mixed paging in a group | confirmed | `oneClicks_list` takes only `type`. Probe 29 holds 91 `"slug"` entries in the first 4 KB of 11,623 bytes. Script: Container Registry, Container Registries, Action Gateway and Harness Runtime GETs use both `page`/`per_page` and `page_token` (e.g. `/v2/registries/{registry_name}/repositoriesV2` declares both). | Downgrade from high is justified. |
| F18 [medium] No ETag; Cache-Control missing on errors; no Vary | confirmed | Probe 29 (and v02): `cache-control: public, max-age=3600…`, no ETag. Probe 29 has `content-encoding: gzip` and no `Vary`. Probes 01, 09 and 23 have no Cache-Control. The spec's only ETag/If-None-Match is `GET /tools` on `actions.do-ai.run`. `If-Match` count is 0. | Understated; see false negative 3. |
| F19 [medium] No documented body cap | confirmed | 413 appears on 13 ops (script). | Medium with the condition for high stated, per SKILL section 3. |
| F20 [medium] Request id missing on 404 and some 405 | confirmed | Probes 08, 09, 15, 19, 23 and 28 have no `x-request-id`; 10 has none; 18 and 22 have one; 01, 13, 27 and 29 have one. | Incomplete; see false negative 2. |
| F21 [low] operationIds not camelCase | confirmed | 0 of 1,015 match camelCase; style is `resource_verb`. | Low is right (naming). |
| O1 401 without WWW-Authenticate | confirmed | Probes 01, 02, 25 lack it. | |
| O2 DELETE with bodies | confirmed | All 11 are DELETE (cdn_purge_cache, firewalls_delete_rules, tags_unassign_resources, …). | |
| O3 OPTIONS without preflight returns bare 200 | confirmed | Probe 24: 200, no `Allow`, no body. | |
| O4 Overlapping path templates | partly right | Spec has both `/v2/registries/{registry_name}` and `/v2/registries/validate-name`. | Probe 11 returned the same 401 every route gives without auth, so it can't show which template matched. The live claim is inference that isn't marked as such. |
| O5 One document spans several hosts | confirmed | 25 paths with `servers`: inference.do-ai.run 17, actions.do-ai.run 6, `{agent_url}` 1, `/<upload_url>` 1. | |
| O6 Cloudflare bot cookie | confirmed | `__cf_bm` with `SameSite=None; Domain=digitalocean.com` in all 30 probes. | |
| A1 `ACAO: *` on a non-public API | confirmed | Probes 04, 05, 06 (and v01/v02). | Genuine ambiguity in "public APIs without credentials". |
| A2 Auth before method | confirmed | Probe 10: QUERY gives 405 with no auth check. Probe 21: GET on the POST-only route gives 401. | |
| AR1 Stable names: yes | confirmed | 0 missing or duplicate operationIds. | |
| AR2 Descriptions when/when not: no | confirmed | 22 of 1,015. | |
| AR3 Strict inputs: no | confirmed | Probe 27 (enum not enforced); 8/350 strict. | |
| AR4 Small responses / field selection: no | confirmed | Probe 29 unpaged; no field-selection param seen. | |
| AR5 Next step: yes (docs only) | confirmed | Guide: `links.pages` holds URIs. | No live list was reachable, so docs only is the correct label. |
| AR6 Stable documented order: no | partly right | — | "The guide and list descriptions state no order" is overstated. About 25 GET descriptions do state one (e.g. `/v2/insights/alert-instances` "ordered by `triggered_at` descending", `/v2/action-gateway/endpoints` "newest creation time first", `/v2/microvms/microvm_images`). Core lists such as `droplets_list` don't, so "no" can stand on core routes, but the stated reason is wrong. |
| AR7 Conditional reads: no | confirmed | Probe 29, v02; 1 op documents ETag. | |
| AR8 Stable error codes: no | confirmed | Probe 01 vs the spec example. | |
| AR9 Idempotency keys: no | confirmed | 6 of 259 POSTs. | |
| AR10 Risky writes preview/confirm: no | partly right | — | "`droplets_destroy_withAssociatedResources*` have no preview" is wrong. `GET /v2/droplets/{droplet_id}/destroy_with_associated_resources` (`droplets_list_associatedResources`) lists what would be destroyed, and Kubernetes has the same. "No" still holds because there is no machine-readable risk marker. |
| AR11 RateLimit / Retry-After: yes (docs only) | confirmed | Guide "Rate Limit" section; per-token. | Consistent with rules.md, though it contradicts F8. |
| AR12 Deprecations machine-readable: yes | confirmed | 27 `deprecated: true` with replacements named. | |
| AR13 Correlation id: yes | confirmed | Probe 05 echoes `audit-probe-0005`; probe 13 (~300-character malformed id) is replaced by a UUID. | |
| AR14 Content marked as data: no | confirmed | No marker in the schemas. | |
| Count line: 5 yes, 9 no | confirmed | Items 1, 5, 11, 12 and 13 are yes. | |
| I-S1 401/403 on every secured op; ids, summaries, descriptions and code samples on every op | partly right | `secured_ops_without_401_or_403: 0`; 0 missing id, summary or description. | Code samples are on 991 of 1,015 ops, not every op. "Four languages" wasn't checked. |
| I-S2 Billing decimal strings; wallet deposit takes Idempotency-Key | confirmed | `balance`, `billing_history` and `invoice_item` are strings; `walletDeposits_create` takes the header. | |
| I-S3 Greppable token prefixes and per-endpoint scopes | confirmed | `bearer_auth` description lists `dop_v1_`, `doo_v1_`, `dor_v1_` and the verb-to-scope table. | |
| I-S4 Careful request-id handling | confirmed | Probes 05, 13. | |
| I-S5 Full next/last URLs | confirmed | Guide "Links & Pagination". | Docs only. |
| I-S6 Catalog declared public | confirmed | 4 `/v2/catalog/*` ops have `security: []`. | |
| I-P1 Edge gateway is the root cause of the 405, request-id, Cache-Control and QUERY gaps | partly right | Probes 09 and 10 are gateway responses missing the service headers. | Probe 30's 405 comes from the service (`x-response-from: service`), and the OPTIONS responses with no request id have no `x-gateway` header at all. Not marked inferred. |
| I-P2 Spec generation explains the contract gaps | confirmed | `error_responses_default_only: 1006` (a count of `default` responses) and the other stats. | |
| I-P3 Guide older than spec | confirmed | Marked inferred; the disagreements are real (F4, F5, F7). | |
| I-U1 1-clicks no token, null, test slug | confirmed | Probes 27, 29 (`rajeshtestdelete` is the first slug). | Test entry marked inferred. |
| I-U2 HEAD fine on gated routes, 405 on the 200 route | confirmed | Probes 03, 30. | |
| I-U3 Go sample asks for PerPage 200 | confirmed | `droplets_list` x-codeSamples. | |
| I-U4 Unknown routes 404 before auth | confirmed | Probes 09, 19, 28. | |
| SC Contract and docs: gap, medium | confirmed | F4–F7, F9–F10. | Still gap and medium without F8. |
| SC Versioning, naming and methods: gap, medium | confirmed | F11–F13, F21. | |
| SC Data types: gap, high | confirmed | F1. | |
| SC Errors: gap, medium | confirmed | F14, F15. | |
| SC Lists: gap, medium | confirmed | F17. | |
| SC Caching and concurrency: gap, medium | confirmed | F18. | |
| SC Retries and idempotency: gap, high | confirmed | F2. | |
| SC Limits: gap, medium | confirmed | F19. | |
| SC Auth: gap, medium | confirmed | F3; probes 01, 02, 25. | |
| SC Production behaviour: gap, medium | partly right | F16. | Cites probe 30 as a gateway 405 (it is a service HEAD). The status page wasn't evidenced. |
| SC Observability: gap, medium | confirmed | F20. | Incomplete; see false negative 2. |
| SC Clients: pass | confirmed | `gh api repos/digitalocean/{godo,pydo,droplet_kit,doctl}`: all exist and none is archived. 991 ops have x-codeSamples. | |
| SC Agent readiness: gap, medium | confirmed | 5 yes, 9 no. | |
| SC QUERY fit: gap, medium | misgraded | Verdicts are sound: QUERY blocked (inferred) on the prom and logs, traces and spans routes; GET instead of POST for bandwidth_daily. | No standard finding is filed under this row. POST-as-read is filed under Versioning ("QUERY fit noted"), and SKILL section 3 says to mention other rows rather than count a finding twice. The row's severity therefore has no finding behind it. |

## False negatives

1. **X-Request-Id is sent but not documented in the spec (Contract and docs, medium).** Spec stats give `response:x-request-id: 1`: only `POST /v2/tags` 400 documents it. The server sends it on 401s (01, 02, 05, 11–14, 16, 17, 20, 21, 25, 26), on 200s (27, 29, v02) and on 405s (18, 22, 30). explore.md lists undocumented headers the server always sends as findings, and openapi-docs asks that "the headers that matter are documented". The report praises request-id handling but never notes that the contract omits it.
2. **The request id is also missing on every OPTIONS response and on the root 301 (Observability; widens F20).** Probes 04, 06 and 24 (OPTIONS 200) and 07 (301) have no `x-request-id`. The report limits the gap to 404s and one 405, and its Insights pattern blames only the gateway. These OPTIONS responses carry no `x-gateway` header.
3. **Cache-Control is missing on success-class non-error responses too (Caching; widens F18).** Probes 04, 06 and 24 (OPTIONS 200) and 07 (301) have no `Cache-Control`. The rule is "on every response"; the report says only errors lack it. Across all 30 probes, only 27 and 29 (and v02) carry Cache-Control.
4. **A second paging shape and a second page-size maximum inside the spec (Lists, and Contract and docs).** Four Insights list operations (e.g. `GET /v2/insights/dashboards`) take `pagination.page` / `pagination.per_page` with `maximum: 200`, plus `pagination.sort` / `pagination.sort_direction`. The shared `#/components/parameters/per_page` uses `per_page` with `maximum: 100`. The report's page-size finding compares the guide (200) with "the parameter" (100), but the spec itself declares both maxima under different parameter names. Rule: conventions.md, Lists, "One shape", and "`limit` has a default and a maximum" applied consistently. That makes this a per-product convention scored by wording and impact (medium), not something to pass silently.

Checked with no miss found: CORS on errors (05 and v01 both carry `access-control-allow-origin: *` on a 401 and a 404), error leakage (none in 30 probes), and auth on no, fake and malformed credentials (01, 02, 25 all give an identical 401). Rate-limit headers are absent everywhere, but that is docs only per rules.md.

confirmed 59, partly right 9, false positive 0, unsupported 0, misgraded 2, false negatives 4
