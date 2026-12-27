# Verification of evals/out/stripe.md

How I checked it: I read all 26 saved probes. I downloaded `spec3.json` again (8,317,513 bytes) and ran `spec_stats.py` on it. The output matches the auditor's `spec_stats.txt` byte for byte. I ran my own scripts over the spec (saved in `verify/scripts/`) and listed the `stripe/openapi` repo with `gh api`. I fetched five docs.stripe.com pages (rate-limits, idempotent_requests, request_ids, error-low-level, pagination). I also sent 4 live requests of my own (GET, two OPTIONS, then GET with an Origin header), saved in `verify/live/`. All scratch paths are under `scratch/verify/`.

## Scorecard rows

| Item | Verdict | Evidence | Note |
|---|---|---|---|
| Contract and docs: gap, medium | partly right | spec_stats rerun matches every count; `/healthcheck` is not in the spec | The row says `/v2/*` is live but missing from the spec. The repo does publish v2: `openapi/README.md` says this folder is "v1 Only" and points to `/latest/`. `latest/openapi.spec3.json` has 81 `/v2` paths, including `/v2/core/events`. Under rules.md, routes that are only in a sibling spec are not missing. The gap and medium grade still hold on the other evidence. |
| Versioning and naming: ambiguous | confirmed | probe 23; spec paths `/v1/*`; `info.version 2026-09-30.endive` | |
| Data types: gap, medium | confirmed | `unix-time: 528`; all 116 `format: decimal` fields are `type: string` (full-spec walk) | 171 of 478 comes from counting only properties that set `format` directly (auditor's q4.py). Counting `anyOf`-wrapped nullable properties too gives 199 of 522. The conclusion doesn't change. |
| Errors: gap, medium | confirmed | probes 01–04, 08, 14, 19, 24 | |
| Lists: gap, medium | confirmed | the `CustomerResourceCustomerList` schema has `data, has_more, object, url`; the 7 `/search` routes use a `page` cursor | |
| Caching and concurrency: gap, medium | partly right | probes 06, 09, 16, 18, 25 have no `Cache-Control` | The row says every API response in "probes 01–21, 23–26" has `Cache-Control`. Five of those don't: the 06 preflight with Origin, the 09 nginx 403, the 16 plain-HTTP 403, and preflights 18 and 25. The gap itself is right. |
| Limits: gap, medium | confirmed | docs/rate-limits: 429s "include a `Stripe-Rate-Limited-Reason` header"; no `Retry-After` on the page; no rate-limit headers on any probe | |
| Auth: gap, medium | confirmed | spec `securitySchemes` basicAuth + bearerAuth, global security, 0 per-operation security; probe 03 `WWW-Authenticate: Bearer`, probe 04 `Basic` | |
| Security risks: gap, medium | confirmed | probes 06, 07; my own live/02 and live/04 also reflect `https://verify-probe.example` with credentials | |
| Production behaviour: gap, low | misgraded | probes 09, 22 | Nothing under this row is a standard finding. The QUERY edge block and the HSTS difference are listed as opinions, and no api-design rule covers readiness routes. The skill says only standard violations count toward the scorecard, so `gap` has nothing behind it. It should be `pass` or `not checked`, with the opinions listed separately. |
| Observability: gap, medium | confirmed | no `Request-Id` in probes 01–26; also none in my live/01 or live/04 | |
| Clients: pass | confirmed | api-design SKILL.md: "Clients hold one typed package. It is the only code that knows URLs…" | The claim that the SDKs are generated from `spec3.sdk.json` is plausible but not checked. The README calls that file "intended for Stripe-internal use" and recommends `/latest/`. |
| Agent readiness: gap, medium (3 yes / 10 no / 1 not checked) | confirmed | tally recounted; item 3 `request_bodies_strict 314/314`; item 6 docs: "return objects in reverse chronological order"; item 8 probes 02, 03 have no `code` | |
| QUERY fit: gap, medium | confirmed | spec description for `create_preview`; deepObject `lines` and `filter` params; probes 09, 25 | |

## Findings

| Item | Verdict | Evidence | Note |
|---|---|---|---|
| [medium] Any Origin is reflected with `Access-Control-Allow-Credentials: true` | confirmed | probe 06 and 07; live/02 and live/04 reproduce it | The rule is quoted correctly (conventions › Auth). Medium with a condition for high is what the skill prescribes when impact can't be tested. It's v1 only: a v2 preflight (live/03) returns `*` with no credentials header. |
| [medium] Errors are not problem details; three shapes | confirmed | probes 02, 03, 08, 14, 19; spec `default` → `#/components/schemas/error` as `application/json`, 612 times | rules.md asks for one finding per distinct shape. Bundling them doesn't change the severity. |
| [medium] No request id; client ids ignored | confirmed | probes 01–26 and live/01, live/04 have no `Request-Id`; probe 07 sent ids and none came back; docs/request_ids: "You can find this value in the response headers, under Request-Id" | |
| [medium] Contract documents no error statuses, no 401/403, no headers | confirmed | response codes across the spec are only `200` and `default`, 612 each; 0 `in: header` params; 0 documented headers | Both openapi-docs quotes exist. |
| [medium] Numeric limits in prose, not schema | partly right | 133 `limit` params, 0 `maximum`, 0 `default` | "All 133 say 'between 1 and 100, default 10'" is wrong. One says "between 1 and total number of supported payout currencies, and the default is the max", and one says "ranging from 1 to 100 (defaults to 10)". |
| [medium] Live routes missing from the contract (`/v2/*`, `/healthcheck`) | partly right | `latest/openapi.spec3.json` in the same repo has 81 `/v2` paths, including `/v2/core/events`; `/healthcheck` is in neither spec (probe 22) | The `/v2` half is a false positive. The repo the user named publishes v2, and the README of the folder the auditor used points to it. Only `/healthcheck` stands. |
| [medium] No examples anywhere | confirmed | `request_bodies_with_example 0/314`, `success_responses_with_example 0/612`; `fixtures3.json` is in the repo | |
| [medium] Descriptions lack use, non-use, effects and retry safety; 5 missing; no tags | confirmed | same 5 operations listed; 16 missing summaries; `tags` absent; 0 operations mention "idempoten" | |
| [medium] Deprecated operations name no removal date | confirmed | 6 `deprecated: true`; the 4 card and bank-account GETs name no replacement; Issuing approve/decline put "respond directly to the webhook request" in the second sentence | |
| [medium] Timestamps are unix-second integers, mixed names | confirmed | `customer.created` is `{"type":"integer","format":"unix-time"}`; 103 distinct names; `available_on`, `date`, `period_end`, `expires` all present | Counts as noted on the Data types row. |
| [medium] `has_more` with no next cursor; search pages differently | confirmed | list schema; the `page` param says "Use the next_page value…" | The note says "documented alternative convention". rules.md excludes mixed paging styles from that rule. Graded by wording instead, it still comes out medium. |
| [medium] No ETag or conditional reads (inferred) | confirmed | no `ETag` on any API probe; the only one is on the plain-HTTP 403 (probe 16) | |
| [medium] `Vary` omits `Authorization` and `Stripe-Version` | confirmed | `vary: Origin` only; probes 02 and 03 return different bodies depending on `Authorization` | |
| [medium] No `Cache-Control` on `/healthcheck` | partly right | probe 22 has none | It says every `/v1` GET/HEAD response has it and cites probe 16. Probe 16 (GET `http://…/v1/customers`, the 403) has no `Cache-Control`, and neither does the nginx 403 in probe 09. |
| [medium] No `RateLimit-*` or `Retry-After` on 429 | confirmed | docs/rate-limits quote verified; no such headers on any probe | Docs only, as stated. |
| [medium] No documented request-body cap | confirmed | none in the 5 docs pages fetched; none in the spec | Inferred. Medium with a condition for high fits the skill's untestable-impact rule. |
| [medium] Two machine auth schemes, no per-operation scopes | confirmed | spec `securitySchemes`; `operation_level_security: 0`; probes 03, 04 | |
| [medium] POST used as a read: `create_preview` | confirmed | spec description: "preview the upcoming invoice…" | The skill fixes this case at standard, medium. |
| [low] operationIds encode method and path | confirmed | `PostCustomersCustomer`, `PostInvoicesCreatePreview`; 0 duplicates | |

## Opinions

| Item | Verdict | Evidence | Note |
|---|---|---|---|
| [low] 404 before auth vs 401 before method check | confirmed | probes 08, 19 return 404; probes 11, 14 return 401 | |
| [low] Rejected key echoed in the error | confirmed | probes 03, 04: "Invalid API Key provided: invalid" | |
| [low] `ACAO: *` together with `ACAC: true` | confirmed | probes 01, 02, 08; live/01 | |
| [medium] v1 idempotency replays 500s as final | confirmed | docs/idempotent_requests: "Retries with the same key return the saved response, including 500 errors. With API v2, retries don't repeat successful operations…"; agent-api: "Never replay a temporary 500 as final" | |
| [low] A non-API edge layer answers some requests | confirmed | probe 09 is an HTML 403 without the API's headers; probe 22 HSTS is 31556926 vs 63072000 in probe 02 | |

## Ambiguous

| Item | Verdict | Evidence | Note |
|---|---|---|---|
| Path version plus dated header version | confirmed | conventions: "One version scheme"; probe 14 (v2 live); probe 23 | |
| `If-Match` on updates | confirmed | no `If-Match` or version field in the spec; docs/rate-limits mentions `lock_timeout` | |

## Insights

| Item | Verdict | Evidence | Note |
|---|---|---|---|
| Strength: money is exemplary; the only float near money is `exchange_rate.rates` | partly right | all 116 decimals are strings; no amount field is a number | "Only" is wrong. `balance_transaction.exchange_rate` is a stored `number` that converts charged amounts. `coupon.percent_off`, `application_fee_percent` and `amount_percent` are client-set floats that decide what gets charged. These aren't amounts, so not clear violations, but the claim as written is false. |
| Strength: idempotency (24 h, mismatch rejected, `Idempotent-Replayed`, `Stripe-Should-Retry`) | confirmed | docs/idempotent_requests and docs/error-low-level quotes | |
| Strength: error messages that teach | confirmed | probes 01, 12 (trailing-slash advice), 02 (header format) | |
| Strength: transport hardening | confirmed | probe 16 is a 403 over HTTP; HSTS preload; CSP `default-src 'none'` | "`no-store` on every API response" overstates it; see the Caching row. |
| Strength: one list envelope across 126 list ops; strict bodies | partly right | 128 GETs return `object: list` and 7 return `object: search_result` (a second envelope with `next_page`); 314/314 bodies have `additionalProperties: false` | The count is 128, not 126, and search uses a different envelope. |
| Pattern: contract generated for SDKs, not as the behavioural contract | confirmed | 0 headers, `default`-only errors, examples kept in `fixtures3.json`, path-derived operationIds | Interpretation, but the evidence supports it. |
| Pattern: conventions that predate the standard | confirmed | probes 02, 08; spec | |
| Pattern: v2 is a second API with no published spec in this repo | partly right | `latest/openapi.spec3.json` has 81 `/v2` paths | The different error shapes are real (probes 14, 19, 24). "No published spec in this repo" is false. |
| Pattern: the edge layer has its own behaviour | confirmed | probes 06, 09, 22 | Origin reflection is v1 only; v2 preflights don't reflect (live/03). |
| Surprise: CORS reflects any origin and header but refuses the QUERY preflight | confirmed | probes 06, 25 | |
| Surprise: `Request-Id` is exposed but never sent | confirmed | `access-control-expose-headers` on every probe; no `Request-Id` anywhere | |
| Surprise: GET on a POST-only route returns 401, not 405 | confirmed | probe 11 | |
| Surprise: `available_on` is a unix timestamp | confirmed | spec | |
| Surprise: spec-stats heuristics misread Stripe (`page` cursor; 7 GET/HEAD/DELETE bodies are all DELETEs) | confirmed | the 7 non-empty bodies are all DELETEs (bank_accounts, cards, sources, two subscription cancels, ephemeral_keys, subscription_items) | |

## False negatives

1. **`Cache-Control` is missing on more than `/healthcheck`, and the audit scored the opposite.** The rule is conventions › Caching: "Set `Cache-Control` explicitly on every response." None of these carry `Cache-Control`:
   - probe 16: the plain-HTTP 403 JSON error, which does carry an `ETag`;
   - probe 09: the nginx 403 for `QUERY`;
   - probe 06 and my live/02: CORS preflights from an Origin, which also reflect that Origin with credentials.

   The finding names only `/healthcheck` and cites probe 16 as compliant. Severity: medium (strong wording, no data impact).

Other areas I checked found nothing the audit missed:
- **Error format:** the v1 envelope, the v2 shapes and the missing `code` on v1 401s are all covered.
- **Auth:** missing, empty and fake keys, and the `WWW-Authenticate` difference, are all covered.
- **Rate-limit headers:** none sent and none in the docs beyond `Stripe-Rate-Limited-Reason`. Covered.
- **CORS:** v1 reflection, `*` with credentials, and the QUERY preflight are covered. v2 CORS is correct (live/03).
- **Request ids:** covered.
- **Spec counts:** every spec_stats number reproduces exactly.

The `/v2` spec the audit missed is counted above as a false positive, not here.

Totals: confirmed 45, partly right 8, false positive 0, unsupported 0, misgraded 1, false negatives 1.
