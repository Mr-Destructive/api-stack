---
name: openapi-docs
description: Write or review OpenAPI documents for people and agents: operation IDs, descriptions, examples, schemas, errors and linting. Use when writing, reviewing or linting an API spec, or documenting endpoints.
---

# OpenAPI docs for humans and agents

The OpenAPI document is the contract. Agents read it every time they plan a call, with limited text to work with. So every field should answer: **what does this do, when should I use it, what does it change, and what do I send?**

Write plainly. Short sentences. No jargon.

## Version and tooling

- New specs target **OpenAPI 3.2**, declared in `openapi:`. For an existing document, follow the version it declares, and don't rewrite it to 3.2 without a reason.
- Check that your renderer and generators show what you rely on: QUERY operations, tag groups, streaming items. If something isn't supported, say so in the report.
- Lint on every change, and fail CI on errors. Redocly and Spectral both work.
- No linter installed? Run a structural check: every `$ref` resolves, `operationId`s are unique, and every request body sets `additionalProperties`. The `api-audit` skill's `scripts/spec_stats.py` gives these counts. Say in the report that a full lint did not run.

## Every operation

| Field | Rule | Example |
|---|---|---|
| `operationId` | Verb and noun, camelCase, unique, never renamed after release. | `listOrders`, `cancelRun` |
| `summary` | 3 to 8 words. | "Create an order" |
| `description` | In this order: **when to use it**, **when not to** (and what to use instead), **what it changes**, and **whether a retry is safe**. | See below |
| `tags` | One per resource, each with a one-line description. | `Orders` |
| `security` | The scheme and the scopes or roles this operation needs. | `orders:write` |
| `responses` | Every success, and every specific failure: 400, 401, 403, 404, 409, 422, 429 where they apply. A `default` response alone isn't enough. | |

Good description:

> Create an order for one customer. Use this when the customer has confirmed their cart. To change an order, use `updateOrder`. Creates the order, reserves stock, and sends a confirmation email. Safe to retry with the same `Idempotency-Key`; a retry returns the first order.

Weak description, which agents misuse: "Updates order."

**Scopes with non-OAuth schemes.** In OpenAPI 3.1 and later, the security requirement array may list role or scope names for any scheme type, including plain `http` bearer, so put them there. Only a 3.0 document needs an extension field (for example `x-scope`) on every operation, with the rule stated once in `info.description`.

## Parameters and schemas

- Describe every parameter: unit, format, default, maximum. The description and the schema must agree: if the text says comma-separated, set `style: form` and `explode: false`. If it says up to 100, set `maximum: 100`.
- Fixed sets are enums, not prose.
- Request bodies set `additionalProperties: false`. A typo should fail, not get ignored. Response schemas stay open, so adding a field later isn't a breaking change.
- Mark required fields. Say what a missing value means if it matters.
- Nullable and absent are different. Decide, document, and keep it consistent.
- Timestamps use `format: date-time` (UTC). Calendar dates use `format: date`. Name them `*_at` and `*_on`.
- Money is an integer in minor units plus a currency code, or a decimal string. Never a float.
- Keep nesting shallow. Split complex `oneOf` and `allOf` trees into named parts.
- Name schemas for what they are (`Order`, `OrderCreate`), not `Model2`.

## Examples

- One realistic example for each request body and success response. Real-looking values, not `string` or `foo`.
- Named `examples` for several cases, such as a minimal order and one with a discount.
- A failure example for each operation's main error.
- OpenAPI 3.2 adds `dataValue` and `serializedValue`. Use `serializedValue` when the exact wire format matters.

## Errors

- One shared error schema, referenced everywhere. Problem details (`application/problem+json`) is a good default.
- Document the fields an agent acts on: `type`, `title`, `status`, `detail`, `request_id`, field-level `errors`, and any recovery field your API uses.
- Document headers where they apply: `Retry-After` on 429 and 503.

## Headers that matter

Document these wherever they apply:

- `ETag` and `If-None-Match` on reads; `If-Match` on updates to versioned resources
- `Idempotency-Key` on creating POSTs, and on other writes where a retry could repeat an effect. Say whether a retry is safe.
- `Retry-After` and rate-limit headers (`RateLimit-*` or the API's documented equivalent)
- `Deprecation`, `Sunset`, and `Link` with `rel="successor-version"`
- `Accept-Query` on QUERY routes

## Responses that aren't one JSON document

Streams (such as server-sent events), line-delimited records, files and exports:

- Declare the media type the response really sends. Describe each item or record, not only the whole body as one schema.
- Model the framing as it appears on the wire. Don't wrap it in an object the server never sends.
- Say how a client resumes after a dropped connection, if the server supports it.
- Use the per-item schema construct from OpenAPI 3.2 (`itemSchema`) on sequential media types. Only for a document that declares an older version, use the extension registry entry, and note it in `info.description`.

## QUERY routes

If a read uses QUERY, use the native `query` operation (OpenAPI 3.2). In the description, document three things: the GET twin for simple cases, the accepted media types, and the difference between 400 (missing media type), 415 (media type not accepted) and 422 (valid body that can't run). Design reasons are in `api-design`.

## Deprecation

Mark a retired operation `deprecated: true`. Its first sentence names the replacement and the removal date. Keep it documented until it is removed.

## Agent rules

- Descriptions carry the decision: when to use, when not to.
- Put side effects in the description: "This charges the card on file."
- Use stable, specific names. `cancelOrder` beats `update` with a status field.
- Say when one call depends on another, in both descriptions.
- Document every operation. Expose only a curated set as agent tools (see `agent-api`).
- Use `x-` extension fields only where the standard has no place for the fact. Describe each one in the human guide.

## Generated and published specs

- Serve the document at a stable path, and render docs next to it.
- If the framework generates the spec at runtime and there is no file in the repo, save a copy of the served document and lint that. Compare its responses with the code. A documented response the server never returns, or a returned response that isn't documented, is a finding.
- Generate typed clients and CLI command lists from the document where you can. A mismatch then fails the build.

## Checklist

- [ ] `openapi:` names the version, 3.2 for new specs. Lint passes (or the report says it didn't run).
- [ ] Every operation has an `operationId`, a `summary`, and a description covering use, non-use, effects and retry safety.
- [ ] Request bodies set `additionalProperties: false` and mark required fields.
- [ ] Fixed value sets are enums.
- [ ] Each operation has a request and success example. Main errors have examples.
- [ ] Errors share the problem schema. The headers that matter are documented.
- [ ] Deprecated operations name their replacement and removal date.
- [ ] Nothing in the document describes behaviour the server doesn't have. Test it against the running API.
