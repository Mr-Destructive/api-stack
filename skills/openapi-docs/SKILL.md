---
name: openapi-docs
description: "Write or review OpenAPI 3.2 documents that people and AI agents can both read and use correctly: stable operation names, descriptions that say when to use an operation and what it changes, realistic examples, strict schemas, and linting. Use when writing or reviewing an OpenAPI spec, documenting endpoints, or making an API easier for agents to call correctly."
---

# OpenAPI docs for humans and agents

The OpenAPI document is the contract. People read it to learn the API. Agents read it every time they plan a call, with a limited amount of text to work with. So every field has to answer a question: **what does this do, when should I use it, what does it change, and what do I send?**

Write plainly. Short sentences. No internal jargon. If a word would confuse a new developer, replace it.

## Version and tooling

- Use **OpenAPI 3.2.0** (released September 2025). It is backwards compatible with 3.1 for most documents; the change is the `openapi:` version line.
- Support varies by tool. Some renderers and generators only partly support 3.2 today. Check that your renderer shows everything you rely on, such as the `query` operation and tag hierarchy.
- Lint on every change. Redocly CLI (`redocly lint`) and Spectral both work. Put the lint in CI and fail the build on errors.
- No linter installed? Run a structural check instead: every `$ref` resolves, `operationId`s are unique, every request body sets `additionalProperties`. Say in the report that a full lint did not run.

## Every operation gets these fields

| Field | Rule | Example |
|---|---|---|
| `operationId` | Verb plus noun, camelCase, unique, **never renamed after release**. It is the name clients and agents use. | `listOrders`, `createOrder`, `cancelRun` |
| `summary` | 3 to 8 words saying what it does. | "Create an order" |
| `description` | Three parts, in this order: **when to use it**, **when not to** (and what to use instead), **what it changes** (reads only / creates a record / sends an email / charges a card). Add retry safety: "Safe to retry with the same `Idempotency-Key`." | See below |
| `tags` | One tag per resource, with a one-line description for the tag. Use the 3.2 tag hierarchy for groups, if your tooling shows it. | `Orders` |
| `security` | Declared per operation. With `http` bearer auth, scopes go in `x-scope` instead (see below). | `orders:write` |
| `responses` | Every success and every documented failure, including 401, 403, 404, 409, 422, 429 where they apply. | |

A good description, written plainly:

> Create an order for one customer. Use this when the customer has confirmed their cart. To change an existing order, use `updateOrder`. This creates an order and reserves stock, and sends a confirmation email. Safe to retry with the same `Idempotency-Key`; a retry returns the first order and does not create a second one.

A weak description, which agents misuse: "Updates order." This leaves out what changes, when to use it, and whether a retry is safe.

**Scopes with bearer auth.** An `http` security scheme cannot list scopes in `security`. Set `x-scope` on every operation, not just some, and state the rule once in `info.description`. Use `x-scope` only for this case, since the standard has no other place for it.

## Parameters and schemas

- **Describe every parameter** with its unit, format, default and maximum. "Maximum number of results per page, 1 to 100, default 20."
- **Fixed sets are enums.** Do not describe them in prose only. `status: [pending, paid, shipped, cancelled]`.
- **Inputs reject unknown fields.** Set `additionalProperties: false` on request bodies. A typo should fail, not get silently ignored.
- **Mark required fields** with `required`. Say what a missing value means in the description if it matters.
- **Nullable and absent are different.** Decide, write it down, and keep it the same everywhere.
- **Dates:** `format: date-time` for timestamps (UTC, `Z`), `format: date` for calendar dates. Name them `*_at` and `*_on`.
- **Money:** an integer in minor units plus a currency code (`amount_minor: 1999, currency: "USD"`), or a decimal string. Never a float.
- **Keep nesting shallow.** Deeply nested `oneOf` and `allOf` trees are hard for people and agents alike. Prefer one clear schema per operation, and split a complex one into named parts.
- **Name schemas for what they are** (`Order`, `OrderCreate`, `OrderSummary`), not `Model2` or `Payload`.

## Examples are the most useful part

- Give **one realistic example** for each request body and each success response. Use real-looking values, not `string` or `foo`.
- Use named `examples` when there are several cases, for example "minimal order" and "order with a discount".
- OpenAPI 3.2 adds `dataValue` (the value as data) and `serializedValue` (the exact text on the wire). Use `serializedValue` when the wire format matters, such as dates, encoded lists or a QUERY body in a specific media type.
- Add a failure example for the main error of each operation: a validation error, and what a conflict looks like.

## Streaming responses (SSE)

- **Version 3.2 or later:** describe each event with `itemSchema` on the `text/event-stream` media type. The `schema` can stay a plain string for the raw stream.
- **Older versions:** use the `x-oai-itemSchema` extension from the OpenAPI extension registry, and say in `info.description` that it is an extension.
- **Describe the wire, not an envelope.** SSE sends `event:` and `data:` lines. Make `event` an enum of the event names, and `data` the JSON for each event. Don't wrap them in an object the stream never sends.
- Say how a client resumes, such as with `Last-Event-ID`, if the server supports it.
- Check the exact rules in the OpenAPI specification for the version you use.

## Errors

- One shared `Problem` schema for every error response, with media type `application/problem+json` (RFC 9457). Reference it everywhere; do not write it out again per operation.
- Document the fields an agent acts on: `type`, `title`, `status`, `detail`, `request_id`, and any field-level `errors`. Add the fields your API uses for recovery, such as a `retryable` flag.
- Document headers on errors that carry them: `Retry-After` on 429 and 503.

## Headers that matter

Document these wherever they apply, because agents and clients depend on them:

- `ETag` and `If-None-Match` (reads), `If-Match` (updates to versioned resources)
- `Idempotency-Key` on every POST that changes state, not only ones that create. Say whether a retry is safe, even when no key is accepted.
- `Retry-After`, `RateLimit-*` (limits)
- `Deprecation`, `Sunset`, and `Link` with `rel="successor-version"` (retired routes)
- `Accept-Query` on QUERY routes, listing the accepted body media types

## QUERY routes

If a read uses the QUERY method (RFC 10008), use the `query` operation (OpenAPI 3.2). Document three things in the description: the plain GET that does the same thing for simple cases, the media types accepted, and the difference between 400 (missing media type), 415 (media type not accepted) and 422 (valid body that cannot be run). The design reasons live in the `api-design` skill.

## Deprecation

Mark a retired operation `deprecated: true`. Its description must name the replacement in the first sentence: "Deprecated: use `listOrdersV2`. This route is removed on 2027-06-30." Keep it documented until it is removed, so clients can find the path to the new one.

## Agent-specific rules

Agents pick operations by matching descriptions to goals, so:

- **Descriptions carry the decision.** An agent that reads "when to use" and "when not to" makes fewer wrong calls.
- **Say side effects in the description, not only in a warning.** "This charges the card on file" is machine-readable intent; a warning paragraph is easy to miss.
- **Use stable, specific names.** `cancelOrder` beats `update` with a status field.
- **Avoid hidden state.** If a call only works after another call, say so in both descriptions.
- **Keep the set small.** Document every operation, but do not expose all of them as agent tools. The `agent-api` skill covers which to expose.
- **Don't invent `x-` fields** for facts the standard already covers. Use `x-` only for things with no standard place, and describe each one in the human guide.

## Publishing

- Serve the document at a stable path, for example `/v1/openapi.json`, and render the human docs at `/docs`.
- If the framework generates the spec at runtime and there is no file in the repo, save a copy of the served document and lint that. Compare its responses with what the docs and code say. A documented response the server never returns, or a returned one that isn't documented (such as a 404 on `/{id}`), is a finding.
- Link to the document from `llms.txt` (see `agent-api`).
- Generate the typed client and the CLI command list from the document where you can. A mismatch then shows up as a build failure, not as a bug report.

## Checklist before publishing

- [ ] `openapi: 3.2.0`; lint passes with no errors.
- [ ] Every operation has a stable `operationId`, a `summary` and a `description` that says when to use it, when not to, what it changes, and whether a retry is safe.
- [ ] Every request body has `additionalProperties: false` and marks its required fields.
- [ ] Every fixed set of values is an enum.
- [ ] Every operation has a realistic request example and success example; the main errors have examples.
- [ ] Every error uses the shared problem schema, and the headers that matter are documented.
- [ ] Every deprecated operation names its replacement and its removal date.
- [ ] Nothing in the document is a claim the server does not actually implement. Test that the contract matches the running API.
