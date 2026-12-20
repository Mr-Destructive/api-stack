---
name: api-design
description: "Design, review or change HTTP APIs with the decision made first: is REST, QUERY, events, or another style right for this requirement, then a consistent contract in OpenAPI 3.2. Use when starting an API, adding or changing endpoints, planning a redesign, choosing between REST and other styles, deciding whether a read should use QUERY, or auditing an API for consistency and security."
---

# API design

A good API is boring. Every resource behaves like every other one, errors look the same everywhere, limits exist before they are needed, and nothing surprising happens between a laptop and production. This skill gets there in a fixed order: **requirement, then style, then contract, then code.**

Write in plain words. If a term needs explaining to the person reading your design note, explain it or pick a simpler one.

## Read first

Open the reference before you decide. The short rules here point to it, and they are not the whole answer.

| When you are deciding | Read |
|---|---|
| Whether a read should use QUERY, or how to add it | `references/query-method.md` |
| Naming, errors, lists, caching, limits, auth, data types | `references/conventions.md` |
| Threats, access control, injection, output handling | `references/security.md` |
| Intermediaries, serverless limits, deploy and post-deploy tests | `references/production.md` |

## 1. Start with the requirement, then decide the style

Answer these before naming any style:

- **Who calls it?** Browsers, phones, partners, scripts, AI agents, other services.
- **What do they do most?** Read, create, change, or trigger actions?
- **How long does work take?** Milliseconds, seconds, or minutes?
- **Do they need live updates?** Push, or just the latest state?
- **What must be cached, retried or audited?**
- **Who may see what?** Per user, per team, public?

Then pick the style with this table and write a one-paragraph verdict in the design note. The verdict says **why** a style fits and **where it doesn't**.

| Requirement | Verdict | Why |
|---|---|---|
| Records people create, read, change and delete, used by many kinds of clients | **REST with OpenAPI. Good choice.** | Caching, retries, tooling and docs all work out of the box. |
| A public API for outside developers, or one that AI agents call | **REST with OpenAPI. Good choice.** Curate a smaller tool surface for agents separately (agent-api skill). | Predictable and documented; the contract is the source of truth. |
| Work that takes minutes (imports, renders, model runs) | **REST job resource.** `POST` creates the job, `GET` reads its status, `GET .../events` streams progress, `POST .../cancel` stops it. | Clients can close the connection and come back later. |
| Live updates pushed to a browser or dashboard | **Server-Sent Events (SSE)** for one-way push. REST alone is the wrong tool. | Simple, works through most proxies, resumes with `Last-Event-ID`. |
| Two-way, low-latency messages (chat, games, collaborative editing) | **WebSocket**, or a sync protocol built for the job. | REST request/response adds too much overhead per message. |
| Many different screens each need a different shape of the same data | **GraphQL is an option, not a default.** Usually REST with field selection plus two or three composite endpoints is simpler. | GraphQL moves cost, caching and access control into the query engine. Choose it only when many clients truly need many shapes. |
| Service-to-service calls inside your own network, high volume, strict types | **gRPC is reasonable.** Keep an OpenAPI or proto document for humans. | Compact, typed, fast. Weaker for browsers and for casual tools. |
| Actions that are not data (send, approve, refund, resend) | **REST sub-resource action.** `POST /v1/invoices/{id}/send`, documented as an action. | Honest about the effect. Don't disguise it as `PUT` on a field. |
| A read with a large, structured input (nested filters, a query language, many items to price) | **REST with QUERY** for that route, with a plain GET kept for the simple case. | See the QUERY section below. |

If none of these fit, say so in the design note and explain the trade-off. Don't force a style to match the team's habits.

**Is REST the right choice for this?** Yes when the work is about resources and their states. No when the work is a stream, a conversation, or a deep graph that each client shapes differently. Say which, in one sentence.

## 2. Workflow

1. **Audit what exists** (if there is an API). Call every route. List naming, verb, error, paging, auth and date inconsistencies, plus dead and undocumented routes and missing limits.
2. **Write the design note.** Requirement, style verdict, resources, methods, error approach, auth scopes, limits. One line per non-obvious decision, including each QUERY yes or no.
3. **Write the contract** in OpenAPI, at the version your tooling fully supports (see the `openapi-docs` skill). Code implements the contract; clients consume it.
4. **Build a shared layer first:** routing, validation, errors, paging, caching headers, CORS, limits, request ids. Endpoints compose it and don't reimplement it.
5. **Implement endpoints** against the contract, reusing existing logic.
6. **Contract-test every operation**, including error paths (references/conventions.md, Testing).
7. **Build clients** on a typed client package. For command-line tools, see the `cli-design` skill.
8. **Security review** by someone who did not write the code (references/security.md). One regression test per finding.
9. **Deploy, then test against production** (references/production.md).
10. **Agent readiness** if agents will call it (the `agent-api` skill).

## 3. The QUERY method: propose it when it fits, don't default to it

QUERY is a standard HTTP method, published as **RFC 10008 in June 2026**. It is **safe and idempotent, like GET, with the query in the request body.** It fills a real gap: complex reads that GET can't carry well, and that teams wrongly push into POST. POST-as-read loses safety, retries and caching.

It is a tool, not a style. For each read endpoint, ask in order:

1. **Does the request change state** (create, update, record, send, charge, queue)? If yes, it is not QUERY. Stop.
2. **Is the input large or structured?** Nested filters, boolean logic, lists of ids, a query language, a calculation over many items. If it fits naturally in a short URL, GET is better. Stop.
3. **Would GET hurt?** URL length limits, sensitive values landing in logs and history, awkward encoding. If none apply, GET is better. Stop.
4. **Would POST be lying?** If the only alternative is POST-as-read, QUERY is the honest choice.
5. **Does every layer pass it?** Check each proxy, CDN, gateway and static host. If one blocks it, use GET or a documented fallback for that route.

If you reach step 4, use QUERY **and** keep a plain GET for the simple case. Record it in one line, for example: "QUERY on /v1/search: nested filters and full-text options. GET kept for `q` and `limit`."

Good fits: search with rich filters, query languages over read-only data, aggregation and analytics, cost estimates over many items, previews rendered from a template without storing them.
Poor fits: lookup by id, two or three simple filters, anything with side effects (including "read and mark as seen"), file uploads, streams.

Rules and pitfalls: references/query-method.md.

## 4. Core conventions (details in references/conventions.md)

- **Versioning:** pick one version scheme (for example a `/v1` path prefix) and never mix schemes. Add things without a new version (new optional fields, new endpoints). Version only breaking changes. Old routes keep working during a migration, marked with `Deprecation` and a `Link` to the successor.
- **Names:** plural nouns for collections (`/v1/orders/{id}`). Verbs appear only in action sub-resources. One naming style for all fields.
- **Long-running work** is a resource: create it, read its status, stream its events, cancel it. Say how the result arrives: a content URL, when it expires, and the format. A job that is done but has no result link is incomplete.
- **Partial updates (`PATCH`):** declare the patch format in the contract, either JSON Merge Patch or JSON Patch. Say how `null` is handled, since in merge patch it removes a field. Pair `PATCH` with `If-Match` on versioned resources.
- **Dates and money:** ISO 8601 in UTC (`2026-01-02T03:04:05Z`). Money as integer minor units plus a currency code. Never binary floats for money.
- **Errors:** RFC 9457 problem details (`application/problem+json`) for every error, with a stable `type`, a `request_id`, and field-level details for validation. No other error shape anywhere.
- **Lists:** cursor pagination with one response shape and a `Link: rel="next"` header. Allowlisted sort and field selection. Default and maximum page sizes.
- **Caching and concurrency:** `ETag` with `304` on reads. `If-Match` with `412` on updates to versioned resources. An explicit `Cache-Control` on every response.
- **Retries:** `Idempotency-Key` on creating POSTs, scoped per caller, with a documented window.
- **Limits:** body size counted while reading, timeouts that actually stop work, result caps, concurrency caps, `RateLimit-*` and `Retry-After` headers.
- **Auth:** one scheme for machines (`Authorization: Bearer`). Scopes declared per operation in the contract and enforced from it. Another person's resource returns `404`, the same as a missing one.
- **Observability:** a request id on every response and every log line.

## 5. Security (details in references/security.md)

Think in threats, not features: injection, broken access control, SSRF, resource exhaustion, unsafe output, secrets exposure, and client-side risks such as terminal injection and credentials sent across redirects. For every endpoint, answer: **who can call it, with what input, how much of it, and what is the worst outcome?**

## 6. Clients

Put a typed client package in one place. It is the only code that knows URLs, methods and wire types. CLIs and UIs parse input and format output, nothing more. See the `cli-design` skill for command-line specifics.

## References

- `references/query-method.md`: QUERY in depth, with fit tests, implementation rules and pitfalls.
- `references/conventions.md`: full conventions, testing and client rules, with examples.
- `references/security.md`: threat-driven review checklist.
- `references/production.md`: how intermediaries and platforms break APIs, and how to test for it.

Related skills: `openapi-docs` (writing the contract), `cli-design` (command-line clients), `agent-api` (making the API safe for agents).
