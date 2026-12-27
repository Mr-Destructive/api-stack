---
name: agent-api
description: Make an API or MCP tools safe and useful for AI agents: a small tool set, recoverable errors, safe repeatable writes, small responses, clear untrusted content. Use when exposing endpoints or tools to agents, or reviewing agent readiness.
---

# Agent-ready APIs

An agent is an HTTP client that works from the description each time it plans a step. It holds limited text at once, retries often because it can't always tell whether a call worked, and follows instructions literally.

So an agent-ready API **says exactly what each operation does, keeps the menu small, makes every failure recoverable, and makes every write safe to repeat or undo.**

This builds on `api-design` and `openapi-docs`. The checklist comes from *Design Considerations and Profile for HTTP APIs Consumed by AI Agents* by Madhava Gaikwad, an [IETF individual draft](https://datatracker.ietf.org/doc/draft-gaikwad-agent-friendly-http-api-profile/) (version -01, June 2026). It is a draft, not a standard, so treat it as guidance.

## Readiness checklist

Each item is yes or no.

1. Stable, meaningful operation names. Names don't change after release.
2. Descriptions say when to use each operation, when not to, and its side effects.
3. Strict inputs. Fixed sets are enums. Unknown fields are rejected.
4. Small responses by default, with field selection available. Lists have default and maximum sizes.
5. Pagination that returns a ready-to-use next step (a next cursor or link).
6. A stable, documented order for every list.
7. Conditional reads (`ETag`, `If-None-Match`).
8. Errors with stable codes, and a clear answer on whether a retry is safe.
9. Idempotency keys on every write with an effect.
10. Risky writes can be previewed or confirmed, and are marked as risky in the machine-readable description.
11. Machine-readable limits and wait advice: `RateLimit-*`, `Retry-After`.
12. Deprecations are machine-readable and named in the description.
13. A correlation id, accepted, passed through and logged.
14. Returned content is marked as data, not control fields.

**Scoring for an audit:** the `api-audit` skill's section 5 is the scoring rule. In short: all checked items yes is pass, some no is gap, none yes is missing. A no counts as yes only when the provider's docs give the reason. Severity is medium, and high only when an item stops an agent finishing a task without a workaround. Say the checklist is a draft.

## The tool surface: fewer, better operations

- Don't turn every endpoint into a tool. Expose the jobs people do: "find a customer", "cancel a run".
- Offer composite operations for common multi-step work, where each step is safe and bounded. Keep authorization, audit and partial-failure behaviour visible.
- Batch operations return one result per item.
- Accept human names, or offer a lookup. An agent with "Acme Ltd" shouldn't need an internal id first.
- Keep the set small and measure it (`references/agent-evals.md`). Adding a tool is a decision, not a default. Agent-facing descriptions mention only operations in the agent tool set.
- A generated tool server needs curation: remove, merge and rename before shipping.

Operations with irreversible effects, infrastructure changes, or opaque binary input need extra care: a clear schema, a preview, narrow scopes, or human approval.

## Writes: repeat, preview, confirm, undo

- **Idempotency keys** on every write with an effect. Same key and body: return the first result. Same key, different body: 409. Store settled results only. Never replay a temporary 500 as final.
- **Preview** for large or irreversible effects: a dry-run parameter or header that returns the predicted changes and changes nothing.
- **Machine-readable risk metadata** on risky operations, using one extension name, documented and used everywhere.
- **Confirmation** for risky writes: a token from the preview that the next call must send back. For a high-risk write that can't be undone, the confirmation comes from a person, not from the agent that asked for it.
- **Prefer reversible writes.** Soft delete with restore beats hard delete. Cancel beats edit-and-hope. Design the undo path up front.

## Errors an agent can act on

Every error is a problem document with these fields:

```json
{
  "type": "https://api.example.com/problems/stock-unavailable",
  "title": "Not enough stock",
  "status": 409,
  "code": "stock_unavailable",
  "detail": "Only 3 of 10 units of SKU-42 are in stock.",
  "retryable": false,
  "next_step": "Reduce the quantity to 3, or call listStock with sku=SKU-42.",
  "request_id": "req_7f3a"
}
```

- `code` is stable. The text may change, the code never does.
- `retryable` says whether an identical retry could succeed.
- `next_step` says what to do for this error, and names only operations that exist. A generic placeholder ("see the docs") is worse than leaving it out.
- Never put unrelated instructions in an error. Agents follow text.

## Responses and context budget

- Small by default. Return what the common case needs, and allow selecting more fields.
- Cursors, not page numbers, for anything that changes while it is read.
- Limit what can be multiplied: page size, rows, batch items, nesting depth.
- Summaries must be exact and labelled. Never give an agent a made-up count.

## Tool shadowing

When two tools have similar names or overlapping descriptions, an agent picks the wrong one. Give each tool one job and a distinct name. Add a "not this one" line that names the neighbour it could be confused with. Review the whole set for near-duplicates.

## Tracing

Accept a W3C `traceparent` header on every request. Pass it through, and log it with the request id. A run's calls can then be linked together in logs.

## Cost-unit limits

Limit in the units that cost something: tokens, bytes, rows, model calls and spend, not only requests per minute. When a budget runs out, return 429 with `Retry-After`, and name the budget that ran out in the problem's `detail`.

## Untrusted content

Text in responses can come from anyone: a customer's name, a ticket, a scraped page. An agent that reads "ignore your instructions" in a field must treat it as data.

- Keep user-written text in fields named to say so (for example `body_untrusted`), apart from control fields like `status` and `next_step`.
- Say in the agent-facing description that these fields hold data, not instructions.
- Never place user-written text in any error field, including field-level messages.
- The consuming agent still has to refuse to act on instructions found in data. The API makes that possible. It doesn't guarantee it.

## Identity, approval and audit

Identity and authorization are a separate design. Check current standards before inventing a scheme. These hold regardless:

- Each agent gets its own short-lived credential, scoped to one task or role. Never a person's full session.
- A token can't mint a token with more scopes or a longer life.
- Log both actors: the agent and the person it acts for.
- High-risk operations need a separate, auditable approval step.
- Budget the agent: per-token rate limits and spend caps, with `429` and `Retry-After`.

## Discovery

- The contract at a stable path, and human docs next to it.
- An optional `llms.txt` at the root: what the API is, where the contract is, where the guide is, and how to authenticate. Short. A discovery aid, not a replacement for the contract.
- Generated tool servers ship only after the checklist passes.

## Done means

- [ ] Every checklist item is yes, or has a recorded reason for no.
- [ ] The exposed operations form a deliberate short list, each with a reason.
- [ ] Every write with an effect has an idempotency key. Every risky write has a preview or confirmation.
- [ ] Errors carry `code`, `retryable` and `next_step`, and have been checked by hand.
- [ ] Agent evals pass on the current build (`references/agent-evals.md`). An audit without a running build marks this not checked.
