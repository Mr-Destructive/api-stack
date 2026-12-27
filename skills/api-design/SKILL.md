---
name: api-design
description: Design or change an HTTP API. Choose the style (REST, QUERY, jobs, streams), then write the contract and apply shared conventions. Use when starting an API, adding or changing endpoints, or deciding whether a read should use QUERY.
---

# API design

Order: **requirement, style, contract, code.** Use plain words. If a reader might not know a term, explain it.

## Read first

| When deciding | Read |
|---|---|
| Whether a read should use QUERY, or how to add it | `references/query-method.md` |
| Naming, errors, lists, caching, limits, auth, data | `references/conventions.md` |
| Threats and review | `references/security.md` |
| Proxies, serverless, deploys | `references/production.md` |

## 1. Requirement, then style

Answer first:

- Who calls it: browsers, phones, partners, scripts, agents, other services?
- What do they do most: read, create, change, or trigger work?
- How long does work take?
- Do they need live updates?
- What must be cached, retried or audited?
- Who may see what?

Pick a style and write a short verdict: why it fits, and where it doesn't.

| Need | Style | Note |
|---|---|---|
| Resources that are created, read, changed and deleted | REST with OpenAPI | The default. |
| Work that takes minutes | Job resource: POST creates it, GET reads status, GET events, POST cancel | Say how results arrive: link, expiry, format. |
| One-way live updates | Server-sent events or similar | Support resume after a dropped connection. |
| Two-way, low-latency messages | WebSocket or a sync protocol | Request/response costs too much per message. |
| Many clients each need a different shape of the same data | GraphQL, if the cost is justified | Usually REST with field selection is enough. |
| Internal calls, high volume, strict types | gRPC, with a proto or OpenAPI document for humans | Weak in browsers. |
| An action, not data (send, approve, refund) | POST to an action sub-resource | Don't disguise it as a PUT on a field. |
| A read with a large structured input | QUERY, with a GET for the simple case | See section 3. |

If none fits, say so and explain the trade-off. Don't force a style to match habit.

## 2. Workflow

1. Audit what exists (the `api-audit` skill).
2. Write a design note: requirement, style verdict, resources, methods, errors, auth scopes, limits, and how routes will be retired. One line per non-obvious decision.
3. Write the contract in OpenAPI (the `openapi-docs` skill). Code implements the contract. Everything the design note promises (body caps, headers on every response, limits, retry advice) must appear in the contract, not only in prose.
4. Build the shared layer first: routing, validation, errors, paging, caching headers, CORS, limits, request ids.
5. Write endpoints on top of the shared layer.
6. Contract-test every operation, including error paths.
7. Build clients on one typed package. For command-line tools, see `cli-design`.
8. Security review by someone who didn't write the code. One regression test per finding.
9. Deploy, then test the deployed service through every layer.
10. Before you finish, check every promise in the design note against the contract, one by one, and fix whichever is wrong.
11. Check agent readiness (the `agent-api` skill) when agents are among the clients. Don't add agent conventions to an API agents won't call.

## 3. QUERY

QUERY is the standard method for a read that needs a structured body, published as RFC 10008. It is safe and idempotent, like GET. It is never for writes.

Answer in order (full rules in `references/query-method.md`):

1. Does it change state? If yes, not QUERY.
2. Is the input structured or large? If a GET URL carries it cleanly, use GET.
3. Would a URL hurt, through length or sensitive values in logs and history? If not, use GET.
4. Is the only alternative POST-as-read? If yes, QUERY is the honest choice.
5. Does every layer in the path pass the method? If not, use GET, or a documented fallback.

If you reach step 4, keep a plain GET for the simple case, and record the decision in one line. Most reads should stay GET.

## 4. Shared rules

Details and examples are in `references/conventions.md`.

- **Versioning:** one scheme, such as a `/v1` prefix. Additive changes need no new version. Breaking changes do. Retired routes keep working, with a Deprecation header ([RFC 9745](https://www.rfc-editor.org/rfc/rfc9745.html)) and a link to the successor.
- **Names:** plural nouns for collections. Verbs only in action sub-resources. One naming style for all fields.
- **Dates and money:** timestamps in ISO 8601 UTC. Money as integer minor units plus a currency code. Never floats.
- **Errors:** one machine-readable error shape for every error, with a stable type or code, a request id, and field-level details. Problem details (RFC 9457) is a good default.
- **Lists:** one response shape and a ready-to-use next step (an opaque cursor or a next link). Cursors suit data that changes while it's read. Allowlisted sort. A default and a maximum page size.
- **Caching:** `ETag` and `304` on reads. An explicit `Cache-Control` on every response. `If-Match` on updates to versioned resources.
- **Retries:** creating POSTs accept `Idempotency-Key`. Other writes where a retry could repeat an effect do too, including updates guarded by `If-Match`, so a retry after a lost response doesn't get a 412 for its own success. Dry runs change nothing and need no key. Say whether a retry is safe.
- **Browsers:** if browsers call the API, document CORS: allowed origins, methods (QUERY always needs a preflight), and the headers clients must read.
- **Limits:** cap request bodies while reading them, time out long work, cap results and repeats, and send rate-limit headers.
- **Auth:** one scheme for machines (bearer tokens are the common choice), scopes declared per operation, enforced from the contract. Another caller's resource returns 404, the same as a missing one (*opinion*; 403 is also defensible).
- **Partial updates:** declare the patch format (JSON Merge Patch or JSON Patch). Define what `null` means. Pair with `If-Match`.
- **Batches:** return one result per item, so callers see what succeeded.
- **Events out (webhooks or streams):** documented schemas, event ids that only increase within a stream, and a way to fetch missed events.
- **Response shapes:** a response whose shape changes with a parameter needs a discriminator, or separate operations.
- **Health:** a cheap liveness route, and a readiness route that checks dependencies.
- **Observability:** a request id on every response and every log line.

## 5. Security and clients

For every endpoint, answer: who can call it, with what input, how much, and what is the worst outcome? See `references/security.md`.

Clients hold one typed package. It is the only code that knows URLs, methods and wire types. UIs and CLIs parse input and format output, nothing more.

## References

- `references/query-method.md`: QUERY rules, fit tests, fallbacks and testing.
- `references/conventions.md`: shared conventions.
- `references/security.md`: review checklist.
- `references/production.md`: what changes between local and production.
