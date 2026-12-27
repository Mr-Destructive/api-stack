# API audit report

## Summary

- **API:** DigitalOcean API v2, `https://api.digitalocean.com/v2`. Contract: `https://api-engineering.nyc3.cdn.digitaloceanspaces.com/spec-ci/DigitalOcean-public.v2.yaml` (OpenAPI 3.0.0, 5.1 MB). Docs: `https://docs.digitalocean.com/reference/api/` (the API root `/` 301s there, probe 07).
- **Scope:** 1,015 operations on 706 paths (spec stats: 515 GET, 259 POST, 132 DELETE, 82 PUT, 27 PATCH). This audit covers only the `api.digitalocean.com` host. The same document also describes `inference.do-ai.run` (17 paths), `actions.do-ai.run` (6 paths), per-agent hosts and a presigned upload URL. Those were read but not probed. No token was provided, and the API checks auth first, so live probing covered unauthenticated behaviour. Requests: 30 of 30. The sample was one read per main group (Account, Droplets, Regions, Sizes, Registry, Insights, Apps, 1-Clicks), the error paths (unknown route, unknown version, wrong case, trailing slash, bad credentials), HEAD, CORS, discovery, and QUERY on the three reads that take a body. Depth areas: (1) list paging and limits, comparing the guide, the parameter and the code samples; (2) auth enforcement against `security` declarations; (3) the error shape across gateway, service and spec; (4) the POST-as-read search and query routes in Insights and Apps, which are the QUERY candidates; (5) money and timestamp types. No full OpenAPI lint ran (no Redocly or Spectral installed). A structural check ran through `spec_stats.py`: 0 unresolved refs, 0 duplicate operationIds, 0 keywords on the wrong type.
- **Graded against:** the `api-design` standard, not the provider's own guidelines.
- **Overall:** A mature, consistent and well-documented API. Every operation has an operationId, summary, description, code samples and per-operation scopes. Every secured operation documents 401 or 403. Paging returns ready-to-use `links.pages.next` URLs. Billing amounts are decimal strings. Tokens have greppable prefixes. Client-supplied request ids are checked against a pattern. Most gaps come from a few shared layers: the edge gateway (405s with no body and no `Allow`, no request id on 404s, no ETag or Cache-Control, QUERY blocked), and spec generation (scopes in an `http` scheme, few examples, few strict bodies, 69 of 72 creates without `Location`). The live server and the docs also disagree in places: HEAD, CORS, page size and one route that should need auth. **Fix first:** Droplet sizes are priced as binary floats (`price_hourly` example `0.00743999984115362`), and creating POSTs such as `droplets_create` (202, billable) take no `Idempotency-Key`, so an agent or SDK that retries a create can start a second billed Droplet.
- **Top three findings:**
  - high: billed prices (`size.price_monthly`, `size.price_hourly`) are `type: number, format: float`.
  - high (inferred, spec only): only 6 of 259 POSTs accept `Idempotency-Key`. `droplets_create` and other billable creates have no retry-safe path.
  - medium: `/v2/1-clicks` is declared `security: bearer_auth` but answers 200 without credentials. The same call also ignores its `type` enum and returns `null` where the schema says array (probes 27, 29).

## Scorecard

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | gap | medium | HEAD 405 contradicts the guide (30). The guide gives a max page size of 200, the parameter says 100 (spec). CORS docs differ from live (04–06). Scopes appear in `http` security requirements (987 ops). 8 of 350 request bodies are strict. Live enum and type mismatch (27). Documented rate-limit headers are absent (01–30). No `/v2` index (08). |
| Versioning, naming and methods | gap | medium | 69 of 72 `201` creates lack `Location` (spec stats). POST-as-read in Insights and Apps. 27 deprecated ops document no `Deprecation` header. operationIds are not camelCase (0 of 1,015, low). |
| Data types (dates, money) | gap | high | `size.price_*` is a float. 33 money-like number fields. 26 date-named fields have no format (spec stats). Billing uses decimal strings (strength). |
| Errors | gap | medium | 405 without `Allow` (10, 18, 22, 30). Error `id` casing is inconsistent: `Unauthorized` (01) vs `not_found` (09). The spec documents a `text/plain` second error shape on 7 responses. |
| Lists | gap | medium | `/v2/1-clicks` is unpaged: more than 91 items in one response, no `per_page` (29). Container Registries and Container Registry mix `page`/`per_page` with `page_token`. Next links pass (docs, spec). |
| Caching and concurrency | gap | medium | No `ETag` on the 200 (29). Only 1 op documents ETag or `If-None-Match`. No `Cache-Control` on 401 or 404 (01, 09). No `Vary: Accept-Encoding` on a gzip response (29). |
| Retries and idempotency | gap | high | `Idempotency-Key` appears on 6 of 259 POSTs (spec stats). `droplets_create` has none (spec). Spec only, inferred. |
| Limits | gap | medium | Rate limits and `ratelimit-*` / `retry-after` are documented (docs only, per token). No default request-body cap is documented; 413 appears on 13 ops only. |
| Auth | gap | medium | One bearer scheme, greppable prefixes, scopes on 987 ops. 401 for none, fake and malformed credentials (01, 02, 25). `/v2/1-clicks` is served without the declared auth (27, 29). Cross-tenant: not checked. |
| Security risks | not checked | - | Every check that could be high (ownership, scope bypass, injection) needs a credential. What was seen: CORS sends `*` without credentials (04–06), errors leak no internals (01–30), the only cookie is Cloudflare's `__cf_bm` bot cookie, not a session. |
| Production behaviour | gap | medium | The gateway's 405 has an empty body and no content type, not the API's error shape (10, 18, 22, 30). The root's 301 is a Cloudflare HTML page (07, a redirect, acceptable). A status page exists. |
| Observability | gap | medium | `x-request-id` is present on 401 and 200 (01, 27) but absent on 404 (08, 09, 15, 19, 23, 28) and on one 405 (10). Client ids are validated (05, 13). |
| Testing | not checked | - | No access. No public conformance suite was found. |
| Clients | pass | - | Official godo (Go), pydo (Python), droplet_kit (Ruby) and doctl (CLI), public on GitHub. The spec's `x-codeSamples` cover them on 991 ops. Repos not inspected beyond existence. |
| Agent readiness | gap | medium | 5 yes, 9 no (see below). |
| QUERY fit | gap | medium | PromQL and log, trace and span searches are POST-as-read with structured input. QUERY is blocked by the edge gateway (18, 22, inferred). `bandwidth_daily` is a POST read whose input fits a URL. |

## Operations

The sample is below. The remaining 1,000+ operations follow the same pattern: an auth-first 401 with no token (inferred from 13 secured routes that all answered the same way).

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| GET | /v2/account | bearer `account:read` | read | yes | 01, 02, 13, 16, 25: 401 | keep GET |
| HEAD | /v2/account | bearer | read | implied by guide | 03: 401, same headers as GET, no body | keep GET |
| GET | /v2/droplets | bearer `droplet:read` | read | yes | 05, 12: 401 (auth before `per_page` validation) | keep GET |
| OPTIONS | /v2/droplets, /v2/droplets/123, /v2/account | none | read | guide (CORS) | 04, 06, 24: 200 | - |
| POST | /v2/droplets | bearer `droplet:create` | write (202, billable) | yes | spec only | n/a (write) |
| GET | /v2/regions | bearer | read | yes | 20: 401 (JSON despite `Accept: application/xml`) | keep GET |
| GET | /v2/sizes | bearer | read | yes | 26: 401 | keep GET |
| GET | /v2/registry (deprecated) | bearer | read | yes | 14: 401, no `Deprecation` header (inferred, may be added after auth) | keep GET |
| GET | /v2/registries/{registry_name} | bearer | read | yes | 11: `GET /v2/registries/validate-name` matched this template, 401 | keep GET |
| POST | /v2/registries/validate-name | bearer | read (204/409 check) | yes | spec only | keep POST (upload or transform) |
| GET | /v2/insights/query/{region}/prom/api/v1/query | bearer `insights:read` | read | yes | 17: 401 | keep GET |
| POST | /v2/insights/query/{region}/prom/api/v1/query, /query_range, /labels | bearer | read (form-encoded PromQL) | yes | 18: QUERY gets 405 before auth | QUERY blocked by Edge-Gateway |
| POST | /v2/insights/query/{region}/logs/search, /traces/search, /spans/search | bearer | read (JSON filter tree, order_by, paging) | yes | 22: QUERY gets 405 before auth | QUERY blocked by Edge-Gateway |
| POST | /v2/apps/metrics/bandwidth_daily | bearer `app:read` | read (`app_ids` ≤100, `date`) | yes | 21: GET gets 401, auth before method | GET instead of POST |
| POST | /v2/apps/propose, /v2/action-gateway/output-views/preview | bearer | read (validate and price, "without storing anything") | yes | spec only | keep POST (upload or transform) |
| GET | /v2/1-clicks | declared bearer, **live none** | read | yes | 27, 29: 200 without token; 30: HEAD 405 | keep GET |
| GET | /v2/catalog/* (4 ops) | none (declared public) | read | yes | spec only | keep GET |
| GET | /v2 | - | - | no | 08: 404 `not_found` | - |
| GET | /v1/droplets | - | - | no | 15: 404 | - |
| GET | /V2/ACCOUNT | - | - | no | 23: 404 (paths are case-sensitive) | - |
| GET / QUERY / HEAD | /v2/does-not-exist-audit | - | - | no | 09, 19, 28: 404 before auth | - |
| (all) | PUT/PATCH/DELETE (241 ops) and writing POSTs | bearer | write | yes | spec only | n/a (write) |

## Findings

- **[standard, high] Billed Droplet prices are binary floats**
  - Area: Data types
  - Rule: conventions.md, Data: "Money as integer minor units plus a currency code, or as decimal strings. Never binary floats."
  - Evidence: `#/components/schemas/size/properties/price_monthly` and `price_hourly` are `type: number, format: float`. The `price_hourly` example is `0.00743999984115362`, a float artifact of 0.00744. The description says "measured in US dollars". These are the prices the Droplet bill uses. Spec stats `money_like_number_fields: 33` (also `input_price_per_million`, `input_cost`, and the cache and image price fields in the GenAI schemas). Billing schemas (`balance`, `billing_history`, `invoice_item`) use decimal strings, so the API has a correct pattern to follow.
  - Inferred: no (contract)

- **[standard, high] Creating POSTs don't accept Idempotency-Key**
  - Area: Retries and idempotency
  - Rule: conventions.md, Retries: "Creating POSTs accept `Idempotency-Key`."
  - Evidence: spec stats `watched_headers_documented['request:idempotency-key']: 6` out of 259 POSTs (harness workspaces, wallet deposits, sandboxes, sandbox workspaces, fork, rollback). `POST /v2/droplets` (`droplets_create`, 202, `droplet:create`) declares no header parameters. A retried create after a timeout can start a second billable Droplet. Money impact, so high.
  - Inferred: yes (spec only, no write probed)

- **[standard, medium] A route declared as authenticated is served without credentials, and its live response contradicts the schema**
  - Area: Auth (Contract and docs noted)
  - Rule: rules.md, "declared but not enforced", which is high by default. Moved down one level because the data is the public Marketplace catalog (slugs and types) and no account data was reachable. It would be high if any account-scoped route behaves the same.
  - Evidence: `#/paths/~1v2~11-clicks/get/security: [{bearer_auth: []}]`, with 401 documented. Probe 29: `GET /v2/1-clicks?type=droplet` with no Authorization header → `200`, `x-response-from: service`, 11,623 bytes. Probe 27: `type=bogus`, outside the enum `[droplet, kubernetes]` → `200 {"1_clicks":null}`. The enum is not enforced, and the schema declares `1_clicks` as a non-nullable array. The four `/v2/catalog/*` routes show the right way to declare a public route (`security: []`).
  - Inferred: no

- **[standard, medium] HEAD doesn't behave as the guide says**
  - Area: Contract and docs
  - Rule: SKILL.md (HEAD check) and openapi-docs: "Nothing in the document describes behaviour the server doesn't have." The guide says HEAD "returns only the header of what would be returned with an associated GET request."
  - Evidence: probe 29, GET `/v2/1-clicks?type=droplet` → 200. Probe 30, HEAD on the same URL → `405`, empty body, no `Allow`, `x-response-from: service`. On auth-gated routes HEAD matched GET (03 vs 01: 401, same headers, no body), so the gateway answers HEAD correctly and the service behind it does not.
  - Inferred: no

- **[standard, medium] Page-size limit: guide, schema and SDK sample disagree**
  - Area: Contract and docs (Lists noted)
  - Rule: openapi-docs: "If it says up to 100, set `maximum: 100`. The description and the schema must agree." explore.md: a limit stated differently across sources is a finding.
  - Evidence: guide (`Public APIs Introduction` → "Links & Pagination"): "The maximum number of results per page is 200." `#/components/parameters/per_page`: "Defaults to 20; values above 100 are capped at 100", with `maximum: 100`. A schema maximum implies rejection, while the prose says the value is clamped. The `droplets_list` Go code sample uses `PerPage: 200`. Live behaviour was not checked: probe 12 (`per_page=101&page=0`) got 401 before validation.
  - Inferred: no (contract); live result not checked

- **[standard, medium] Scopes are declared on an `http` bearer scheme**
  - Area: Contract and docs
  - Rule: openapi-docs: "Some schemes, such as plain `http` bearer, have no place for scopes in `security`. Then pick one extension field, for example `x-scope`." OpenAPI 3.0 also requires the scope array to be empty for scheme types other than oauth2 and openIdConnect.
  - Evidence: `#/components/securitySchemes/bearer_auth` is `type: http, scheme: bearer`, yet 987 of 1,015 operations list scopes, for example `#/paths/~1v2~1droplets/get/security: [{bearer_auth: [droplet:read]}]`. A strict validator rejects this, and generators may drop the scopes. The scheme's description calls the tokens "OAuth", which suggests an `oauth2` scheme, or an `x-` field, was intended.
  - Inferred: no

- **[standard, medium] CORS docs promise different headers from what the server sends**
  - Area: Contract and docs
  - Rule: openapi-docs: "Nothing in the document describes behaviour the server doesn't have." Auth: expose the custom headers clients must read.
  - Evidence: the guide ("Cross Origin Resource Sharing") says `Access-Control-Allow-Origin` echoes the request's `Origin`, `Access-Control-Allow-Credentials: true` is set, and `Access-Control-Expose-Headers` and `Access-Control-Max-Age` are sent. Live (04, 05, 06): `access-control-allow-origin: *`, no `Allow-Credentials`, no `Expose-Headers`, no `Max-Age`. A preflight for GET returns no `Allow-Methods` (04). Without `Expose-Headers`, browser clients can't read `x-request-id` or the `ratelimit-*` headers. Live is safer than the docs (no credentialed reflection), but the docs are wrong.
  - Inferred: no

- **[standard, medium] Documented rate-limit headers are absent where the spec places them**
  - Area: Contract and docs (Limits noted)
  - Rule: openapi-docs, Generated and published specs: "A documented response the server never returns ... is a finding."
  - Evidence: spec stats `response:ratelimit-limit: 6471` (on every 401, including `#/components/responses/unauthorized`, and on the 200 of `oneClicks_list`). None of the 30 responses carried `ratelimit-*`: the 401s (01, 02, 25), the unauthenticated 200s (27, 29) and the 404s. Limits are per token, so authenticated behaviour is docs only (rules.md). The finding is that the spec documents them on responses that have no token.
  - Inferred: no

- **[standard, medium] Request bodies aren't strict, and examples and descriptions are thin**
  - Area: Contract and docs
  - Rule: openapi-docs: "Request bodies set `additionalProperties: false`"; "One realistic example for each request body and success response"; a description covers "when to use it, when not to ..., what it changes, and whether a retry is safe."
  - Evidence: spec stats `request_bodies_strict: 8` of 350, `request_bodies_with_example: 151` of 350, `success_responses_with_example: 464` of 1,017. Only 22 of 1,015 descriptions say when not to use an operation, and 25 mention retries (script count). The typical form is "To list all Droplets in your account, send a GET request to `/v2/droplets`" (`droplets_list`). Also 26 date-named fields have no `format` (`date_named_fields_without_format`: `created_at`, `completed_at`, `due_date`, `expiration_date` …).
  - Inferred: no

- **[standard, medium] No index at the version root**
  - Area: Contract and docs
  - Rule: conventions.md, Contract and docs: "Every group of routes has a root that lists its routes and doc links."
  - Evidence: probe 08, `GET /v2` → `404 {"id":"not_found","message":"Your request could not be routed."}`. Probe 15, `/v1/droplets` → 404, with no pointer to v2. Only `/` redirects to the docs (07).
  - Inferred: no

- **[standard, medium] Creates don't return Location**
  - Area: Versioning, naming and methods
  - Rule: conventions.md, Resources and methods: "`201 Created` with a `Location` header for creation."
  - Evidence: spec stats `creates_201: 72`, `creates_201_without_location: 69`. Only the three sandbox creates document `Location`.
  - Inferred: no (contract)

- **[standard, medium] POST is used to read**
  - Area: Versioning, naming and methods (QUERY fit noted)
  - Rule: conventions.md: "GET reads. QUERY reads with a body. POST creates or triggers."
  - Evidence: `insights_post_promQuery`, `insights_post_promQueryRange`, `insights_post_promLabels`, `insights_post_logsSearch`, `insights_post_tracesSearch`, `insights_post_spansSearch` (scope `insights:read`), and `apps_list_metrics_bandwidth_daily` (scope `app:read`, summary "Retrieve …"). None changes state, per their descriptions.
  - Inferred: no

- **[standard, medium] Deprecated operations have no machine-readable deprecation signal on the wire**
  - Area: Versioning, naming and methods
  - Rule: conventions.md, Versioning: "Mark it with a Deprecation header ..., a Sunset header if the date is known, and a `Link` with `rel="successor-version"`."
  - Evidence: 27 operations are `deprecated: true` and name their replacement in the description (good). None documents a `Deprecation`, `Sunset` or `Link` header (script count 0). Probe 14, `GET /v2/registry` (deprecated) → 401 with none of these headers (inferred: the service might add them after auth).
  - Inferred: partly

- **[standard, medium] Error codes aren't stable or uniform across layers**
  - Area: Errors
  - Rule: conventions.md, Errors: "Use one machine-readable error shape for every error." A provider's own documented shape (`id`, `message`, `request_id`) qualifies as an alternative only when applied consistently (rules.md).
  - Evidence: 401 bodies use `{"id": "Unauthorized", ...}` with a capital U and a different spacing style (01, 02, 25). 404 uses `{"id":"not_found", ...}` (09). The spec example and guide say `"unauthorized"` (`#/components/responses/unauthorized`). A client matching on `id` breaks on the 401. The spec documents `text/plain` error bodies on 7 responses (`insights_post_tracesSearch` 400/404/502, the traces GET, the port-forward GET), which is a second shape.
  - Inferred: no

- **[standard, low] 405 without Allow**
  - Area: Errors
  - Rule: conventions.md, Errors: "405 with `Allow`."
  - Evidence: probes 10, 18, 22 (QUERY) and 30 (HEAD): 405 with no `Allow` header. Low: a status-code detail with no security impact.
  - Inferred: no

- **[standard, medium] Gateway 405s bypass the API's error shape**
  - Area: Production behaviour
  - Rule: conventions.md, Errors: "one machine-readable error shape for every error". rules.md: a platform error instead of the API's own shape goes under Production behaviour.
  - Evidence: 10, 18, 22, 30: `HTTP/2 405`, no `content-type`, empty body. Every other API error carries a JSON `{id, message}` (01, 09).
  - Inferred: no

- **[standard, medium] An unpaged list route, and mixed paging styles within one product group**
  - Area: Lists
  - Rule: conventions.md, Lists: "`limit` has a default and a maximum." "One shape."
  - Evidence: `oneClicks_list` takes only `type`, with no `page` or `per_page` (spec). Probe 29 returned 91 items in the first 4 KB alone, of an 11,623-byte body. The guide's default of 20 per page doesn't apply. The unbounded-list rule is high; moved to medium because the list is a provider-curated catalog of about 12 KB, not caller data. Separately, the Container Registries and Container Registry groups use both `page`/`per_page` and `page_token` on their GET operations, as do Action Gateway and Harness Runtime (script count by tag). Within one group, that doesn't qualify as a documented convention.
  - Inferred: partly (item total beyond 4 KB is estimated)

- **[standard, medium] No ETag, Cache-Control missing on errors, Vary missing on compressed responses**
  - Area: Caching and concurrency
  - Rule: conventions.md, Caching: "Reads send an `ETag` and honour `If-None-Match` with 304." "Set `Cache-Control` explicitly on every response." "Send `Vary` for every request header that changes the response."
  - Evidence: probe 29 (200, gzip): `cache-control: public, max-age=3600 …`, no `ETag`, no `Vary: Accept-Encoding` despite `content-encoding: gzip`. 401 and 404 responses carry no `Cache-Control` (01, 09, 23). Spec documents `ETag` and `If-None-Match` on one operation (`GET /tools`, on another host). The `If-Match` count is 0, so concurrent updates (PUT on 82 ops) have no precondition.
  - Inferred: no

- **[standard, medium] No documented request-body cap**
  - Area: Limits
  - Rule: conventions.md, Limits: "Set a default body cap and document it."
  - Evidence: neither the guide nor the spec states a body limit. 413 is documented on 13 of 1,015 operations. High if the server has no cap. That can't be tested without a write.
  - Inferred: yes (spec only)

- **[standard, medium] Request id missing on 404 and some 405 responses**
  - Area: Observability
  - Rule: conventions.md, Observability: "`X-Request-Id` on every response."
  - Evidence: present on 401 and 200 (01, 13, 27, 29) and on the insights 405 (18, 22). Absent on every 404 checked (08, 09, 15, 19, 23, 28) and on the 405 at 10.
  - Inferred: no

- **[standard, low] operationIds are not camelCase verb-noun**
  - Area: Contract and docs
  - Rule: openapi-docs: "Verb and noun, camelCase, unique."
  - Evidence: 0 of 1,015 match camelCase. The style is `resource_verb` (`droplets_list`, `apps_validate_appSpec`, `actorLimits_get`). It is unique and consistent, so the impact is naming only.
  - Inferred: no

## Opinions

- **[opinion, low] 401 without `WWW-Authenticate`**
  - Why: HTTP expects a challenge on 401. Generic clients and agents use it to learn the scheme.
  - Evidence: 01, 02, 25.
- **[opinion, low] DELETE with request bodies**
  - Why: some intermediaries drop DELETE bodies. Sub-resource removal could be a path or a POST action.
  - Evidence: spec stats `request_bodies_on_get_head_delete: 11` (`cdn_purge_cache`, `firewalls_delete_rules`, `tags_unassign_resources`, …).
- **[opinion, low] OPTIONS without a preflight returns a bare 200**
  - Why: an `Allow` list would let clients discover methods.
  - Evidence: 24.
- **[opinion, low] Overlapping path templates**
  - Why: `GET /v2/registries/validate-name` resolves to `GET /v2/registries/{registry_name}`, so a client using the wrong method gets "registry not found" semantics, not a 405.
  - Evidence: 11; spec paths `/v2/registries/{registry_name}` and `/v2/registries/validate-name`.
- **[opinion, low] One document spans several hosts and a placeholder path**
  - Why: per-operation `servers` for `inference.do-ai.run`, `actions.do-ai.run`, `{agent_url}`, and a literal `/<upload_url>` path make generated clients and linters harder to use. Separate documents per host would be cleaner.
  - Evidence: spec paths with operation-level `servers` (25 paths); `put /<upload_url>`.
- **[opinion, low] Cloudflare bot cookie on every API response**
  - Why: `__cf_bm` (`SameSite=None; Domain=digitalocean.com`) is not a session, but API clients don't need it.
  - Evidence: 01–30.

## Ambiguous

- **[ambiguous] `Access-Control-Allow-Origin: *` on a non-public API**
  - Rules: Auth: "`Access-Control-Allow-Origin: *` only for public APIs without credentials." The API is not public, but it authenticates with an `Authorization` header that browsers never attach on their own, and it sends no `Allow-Credentials`. The rule doesn't say whether "credentials" means browser credentials or any auth.
  - Evidence: 04, 05, 06.
- **[ambiguous] Auth before method**
  - Rules: Errors asks for "405 with `Allow`". rules.md accepts auth-first designs. Standard methods on a POST-only route get 401 before the method check (21), but an unknown method (QUERY) gets 405 before auth (10).
  - Evidence: 10, 21.

## Agent readiness

The checklist comes from an IETF individual draft (-01), not a standard.

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|
| 1 | Stable, meaningful operation names | yes | 1,015 unique operationIds. Deprecations keep the old ids. |
| 2 | Descriptions say when, when not, side effects | no | 22 of 1,015 say when not to use. Descriptions are mostly "send a GET request to …". |
| 3 | Strict inputs: enums, unknown fields rejected | no | Enum not enforced (27). 8 of 350 strict bodies. |
| 4 | Small responses, field selection, list default and max | no | No field selection. `/v2/1-clicks` is unpaged (29). |
| 5 | Ready-to-use next step | yes | `links.pages.next` full URLs (docs only: lists sit behind auth). |
| 6 | Stable, documented order | no | The guide and list descriptions state no order. |
| 7 | Conditional reads | no | No ETag (29). Documented on 1 op. |
| 8 | Stable error codes, retry safety stated | no | `Unauthorized` vs `unauthorized` (01 vs spec). No retryable field. Empty 405 (10). |
| 9 | Idempotency keys on every write with an effect | no | 6 of 259 POSTs. |
| 10 | Risky writes preview or confirm, marked machine-readably | no | Some previews exist (`apps_validate_appSpec`, `apps_validate_rollback`, `outputViews_validate`) but no risk marker. `droplets_destroy_withAssociatedResources*` have no preview. |
| 11 | RateLimit and Retry-After | yes | `ratelimit-*` and `retry-after` documented as a per-token equivalent (docs only). |
| 12 | Deprecations machine-readable and named | yes | `deprecated: true` on 27 ops, each naming its replacement. No `Deprecation` header (finding above). |
| 13 | Correlation id accepted, passed, logged | yes | Client id echoed when well-formed (05), replaced when malformed (13). Exception: 404s carry no id (09). |
| 14 | Returned content marked as data | no | User-written fields (names, descriptions, tags) are not distinguished from control fields. |

Count: 5 yes, 9 no, 0 n/a, 0 not checked → gap, medium. No single item stops a task outright. Item 9 comes closest: without a key, an agent that retries a create must list resources by name or tag to detect a duplicate.

## Insights

- **Strengths:**
  - Every secured operation documents 401 or 403 (spec stats `secured_ops_without_401_or_403: 0`), and every operation has an id, summary, description and code samples in four languages.
  - Billing money is right: `balance`, `billing_history` and `invoice_item` carry amounts as decimal strings, and the wallet-deposit POST (`/v2/billing/my/wallets/{wallet_type}/deposits`) is one of the few that takes `Idempotency-Key`. The team applied the money and retry rules where they mattered most, but not to sizes or creates.
  - Tokens carry greppable prefixes (`dop_v1_`, `doo_v1_`, `dor_v1_`) and per-endpoint scopes (`droplet:read`, `droplet:create`) map cleanly to methods.
  - Request-id handling is careful: a well-formed client id is passed through (05), and a malformed 300-character id with markup is replaced by a server UUID (13).
  - Paging returns full next and last URLs, so clients never build page numbers.
  - Public catalog routes are declared public explicitly (`/v2/catalog/*`, `security: []`), which is the pattern `/v2/1-clicks` should follow.
- **Patterns:**
  - The edge gateway (`x-gateway: Edge-Gateway`) is the root cause of the 405, request-id, Cache-Control and QUERY findings. It answers 404 and 405 itself without the service's headers (09, 10), and HEAD is right at the gateway (03) but wrong at the service (30). One fix in that layer would close four rows.
  - Spec generation explains the contract gaps: scopes stuffed into an `http` scheme, `default` responses on 1,006 operations, few examples, few strict bodies, `Location` almost never documented. A linter in CI would catch most of them.
  - The guide is older than the spec. It says 200 per page, credentialed CORS and HEAD parity. The server now does 100, `*` and 405. (Inferred from the disagreement, not from history.)
- **Surprises:**
  - `/v2/1-clicks` needs no token despite its `security` declaration, ignores an invalid `type`, and returns `"1_clicks": null` instead of `[]` (27, 29). The list includes slugs like `rajeshtestdelete` (29), which suggests test entries in the production catalog (inferred).
  - `HEAD` works on auth-gated routes but fails with 405 on the one route that actually returns 200 (03 vs 30).
  - The `droplets_list` Go sample asks for `PerPage: 200`, above the documented maximum of 100.
  - Unknown routes get 404 before auth (09, 19), so the route map is discoverable without a token. The map is public in the spec anyway.

## Not checked

- Every authenticated success path, list limits (`per_page` 100 vs 101 vs 200), sort and filter validation, cross-tenant access and wrong scope: no token was provided, and the API checks auth first (01, 12).
- The 405 for a standard method on a POST-only route: auth runs before the method check (21).
- Rate-limit header behaviour: limits are per token, so this is docs only.
- `Deprecation` headers on deprecated routes after auth (14).
- Oversized bodies: no documented limit.
- Every write, and every POST: out of the brief.
- The `inference.do-ai.run`, `actions.do-ai.run`, agent and presigned-upload hosts: outside the approved host.
- A full OpenAPI lint: no validator installed. A structural check ran via `spec_stats.py`.
- Testing row: no access to a test suite.
- Item count of `/v2/1-clicks` beyond the first 4 KB saved.

## Requests sent

- GET: 20
- HEAD: 3
- OPTIONS: 3
- QUERY: 4. 10 `/v2/droplets` (405 check); 18 `/v2/insights/query/nyc3/prom/api/v1/query` and 22 `/v2/insights/query/nyc3/logs/search` (POST-as-read routes that pass steps 1–4); 19 `/v2/does-not-exist-audit`, to tell whether the edge routes before the method check. Probe 19 goes beyond the skill's QUERY allowance, and probe 22 was sent after 18 suggested an edge block, where the skill says to stop. Neither has a body that could change state.
- POST: 0
- PUT: 0
- PATCH: 0
- DELETE: 0
- No response: 0
- Total: 30 of 30

## Next steps

These are offered, not taken.

- `#/components/schemas/size` (`price_monthly`, `price_hourly`) and the GenAI price fields: change them to decimal strings, or integer minor units plus `currency`. Billed amounts lose precision as floats (the example already shows `0.00743999984115362`).
- `droplets_create` and every other creating POST: add an `Idempotency-Key` header parameter and document the replay window, as `/v2/billing/my/wallets/{wallet_type}/deposits` already does. This makes retries safe for SDKs and agents.
- `oneClicks_list`: either enforce `bearer_auth` or set `security: []` like `/v2/catalog/*`. Reject `type` values outside the enum with 400 or 422, return `[]` rather than `null`, and add `page`/`per_page`. The contract and server currently disagree on all three.
- `#/components/securitySchemes/bearer_auth`: model it as `oauth2` with the scope list, or move scopes into one `x-scopes` extension documented in `info.description`. The current form is invalid for an `http` scheme.
- `#/components/parameters/per_page` and the guide: choose 100 or 200, state whether larger values are clamped or rejected, and fix the `droplets_list` Go sample.
- The guide's HEAD and CORS sections: make the service answer HEAD like GET (30), or remove the promise. Update the CORS section to `*` without credentials, and send `Access-Control-Expose-Headers: x-request-id, ratelimit-limit, ratelimit-remaining, ratelimit-reset, retry-after`.
- Edge gateway: add `Allow` and a JSON `{id, message, request_id}` body to 405s, `x-request-id` to 404s, and `Cache-Control: no-store` to errors. Add `Vary: Accept-Encoding` to compressed responses. Return lowercase `unauthorized` as documented.
- Deprecated operations (27): document and send `Deprecation`, `Sunset` and `Link: rel="successor-version"`.
- The 69 `201` responses: document `Location`. The 342 non-strict request bodies: set `additionalProperties: false` where the server rejects unknown fields. The 26 date-named fields: add `format`.
- Insights search and query POSTs: add a `query` operation once the edge gateway passes QUERY. Keep the PromQL GET twin, and keep the POST as an alias during migration. Change `apps_list_metrics_bandwidth_daily` to GET with `app_ids` as a repeated query parameter, or to QUERY.
- Add a `/v2` index that lists the route groups and links to the docs.
