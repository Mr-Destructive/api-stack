# Invoices API: design note

Contract: `openapi.json` (OpenAPI 3.2, because the invoice search uses the native `query` operation).

## Requirement

- **Callers:** a web app (browser, cookie session on its own origin, calling the API via CORS), a CLI (bearer token), and AI agents acting for one user (their own short-lived bearer token).
- **Most common work:** read. List invoices for one customer, or by status. Then create invoices, send them, record payments.
- **Rare but heavy:** accountants search invoices with nested and/or conditions (statuses, amount ranges, product ids on line items, date ranges).
- **Long work:** month-end CSV export, which can take minutes.
- **Live updates:** none needed. Export progress is polled.
- **Must be safe to retry:** creating an invoice, recording a payment, sending an email, starting an export. Money moves, so a lost response must never cause a second invoice, a second payment or a second email.
- **Audit:** every write records the actor (user, CLI token or agent token) and, for agents, the person they act for.
- **Visibility:** one account (business) sees only its own customers, invoices, payments and exports. Within an account, scopes split read, write, send and export.

## Style verdict

**REST with OpenAPI, plus one QUERY route, plus one job resource.**

- Fits: three plain resources (customers, invoices with embedded line items, payments) with create, read, update. Sending and voiding are actions, so they are POSTs to action sub-resources, not PUTs on a `status` field.
- QUERY fits exactly one read: the accountant search. Its input is a boolean filter tree, which doesn't fit a URL cleanly, and the only alternative is POST-as-read. The common list stays GET.
- The export is a job resource (create, read status, cancel), because it runs for minutes and returns a file.
- Doesn't fit: nothing needs streaming or two-way messages. GraphQL isn't justified; field selection (`fields`) covers the "smaller response" need.

## Resources

| Resource | Path | Notes |
|---|---|---|
| API root | `GET /v1` | Lists route groups and doc links. |
| Customers | `/v1/customers`, `/v1/customers/{customer_id}` | Name, email, currency, billing address. |
| Invoices | `/v1/invoices`, `/v1/invoices/{invoice_id}` | Line items are embedded, not a separate resource. |
| Invoice actions | `/v1/invoices/{invoice_id}/send`, `/v1/invoices/{invoice_id}/void` | POST actions. |
| Payments | `/v1/payments`, `/v1/payments/{payment_id}` | A recorded payment against one invoice. |
| Payment reversal | `/v1/payments/{payment_id}/reverse` | The undo path for a payment recorded by mistake. |
| Invoice exports | `/v1/invoice-exports`, `/v1/invoice-exports/{export_id}`, `.../cancel`, `.../file` | Job resource. |
| Health | `GET /healthz`, `GET /readyz` | Liveness, and readiness with dependency checks. |

Invoice status: `draft` → `open` (on first send) → `paid` (when `amount_due_minor` reaches 0), or `void`. Partial payment keeps it `open` with a lower `amount_due_minor`.

## Methods

| Operation | Method and path | Idempotency | Scope |
|---|---|---|---|
| getApiRoot | GET /v1 | safe | none |
| listCustomers | GET /v1/customers (`name`, `email` lookup) | safe | customers:read |
| createCustomer | POST /v1/customers | `Idempotency-Key` required | customers:write |
| getCustomer | GET /v1/customers/{id} | safe | customers:read |
| updateCustomer | PATCH /v1/customers/{id} (merge patch, `If-Match` required) | `Idempotency-Key` accepted | customers:write |
| listInvoices | GET /v1/invoices (`customer_id`, `status`, `sort`, `limit`, `cursor`, `fields`) | safe | invoices:read |
| searchInvoices | QUERY /v1/invoices (filter tree in body) | safe | invoices:read |
| createInvoice | POST /v1/invoices | `Idempotency-Key` required | invoices:write |
| getInvoice | GET /v1/invoices/{id} | safe | invoices:read |
| updateInvoice | PATCH /v1/invoices/{id} (draft only, merge patch, `If-Match` required) | `Idempotency-Key` accepted | invoices:write |
| sendInvoice | POST /v1/invoices/{id}/send (preview with `dry_run`, then confirm) | `Idempotency-Key` required | invoices:send |
| voidInvoice | POST /v1/invoices/{id}/void (preview, then confirm) | `Idempotency-Key` required | invoices:write |
| listPayments | GET /v1/payments (`invoice_id`, `customer_id`) | safe | payments:read |
| recordPayment | POST /v1/payments | `Idempotency-Key` required | payments:write |
| getPayment | GET /v1/payments/{id} | safe | payments:read |
| reversePayment | POST /v1/payments/{id}/reverse (preview, then confirm) | `Idempotency-Key` required | payments:write |
| createInvoiceExport | POST /v1/invoice-exports → 202 | `Idempotency-Key` required | exports:write |
| listInvoiceExports | GET /v1/invoice-exports | safe | exports:read |
| getInvoiceExport | GET /v1/invoice-exports/{id} | safe | exports:read |
| cancelInvoiceExport | POST /v1/invoice-exports/{id}/cancel | idempotent by state | exports:write |
| downloadInvoiceExport | GET /v1/invoice-exports/{id}/file → 303 to a signed URL | safe | exports:read |
| getLiveness, getReadiness | GET /healthz, GET /readyz | safe | none |

## Errors

- One shape for every error: problem details (`application/problem+json`) with `type`, `title`, `status`, `detail`, `instance`, plus `code` (stable), `retryable` (bool), `next_step` (names a real operation, or is omitted), `request_id`, and `errors[]` (`field`, `code`, `message`) for validation.
- Status split: 400 malformed JSON, missing `Content-Type` on QUERY, or missing `Idempotency-Key`; 401; 403 missing scope; 404 missing or another account's resource; 405 with `Allow`; 409 state conflicts (`invoice_not_draft`, `invoice_has_payments`, `payment_exceeds_amount_due`, `currency_mismatch`, `idempotency_key_reused`, `idempotency_request_in_progress`); 412 stale `If-Match`; 413 body too large; 415 wrong media type; 422 valid JSON that can't run (unknown field, bad filter, filter too deep, tampered cursor, bad confirmation token); 428 `If-Match` missing on PATCH; 429 and 503 with `Retry-After`.
- 500 returns a generic detail; the cause is logged with the request id.
- No user-written text (customer names, memos, line descriptions) is ever echoed in an error field.

## Auth

- Machines: bearer tokens with a recognisable prefix (`inv_live_…`), revocable by id, stored as a hash.
- Browser: the web app uses an `HttpOnly; Secure; SameSite=Lax` session cookie plus an `Origin` check on every write. Same scopes as tokens.
- Scopes per operation, declared in the contract and enforced from it: `customers:read`, `customers:write`, `invoices:read`, `invoices:write`, `invoices:send`, `payments:read`, `payments:write`, `exports:read`, `exports:write`.
- Agents get their own short-lived token, minted by the user with a subset of the user's scopes. A token can't mint a broader or longer-lived token. Every write logs both the agent token id and the person.
- Another account's resource returns 404 (*opinion*; 403 is also defensible).

## Limits

- Request body cap: 64 KiB default, 16 KiB on QUERY /v1/invoices, enforced while reading.
- Lists: `limit` default 25, maximum 100. Cursors opaque, at most 512 characters.
- Search filter: at most 4 levels of nesting, at most 50 conditions, at most 100 values in any `in` list (statuses, product ids, customer ids). Date ranges at most 3 years. Query timeout 5 s → 422 `query_timeout` with a hint to narrow the filter.
- Invoice: at most 200 line items. Quantities and unit prices are integers with an upper bound; totals are computed by the server.
- Exports: one month per export, at most 2 running per account, 15-minute hard timeout, file link expires 24 hours after the export finishes, files deleted after 7 days.
- Email: at most 10 sends per invoice per day, and a per-account daily send budget (429 names the budget).
- Rate limits per principal, with `RateLimit-Policy` and `RateLimit` headers on every response and `Retry-After` on 429. QUERY search costs 5 units, other reads 1, writes 2.
- `X-Request-Id` on every response. `traceparent` accepted and passed through.

## Retiring routes

New API, nothing to retire. When a route is replaced, the old one stays as an alias with `Deprecation`, `Sunset` when the date is known, and `Link: <…>; rel="successor-version"`; the contract marks it `deprecated: true` and names the successor.

## Decisions (one line each)

- QUERY on `GET /v1/invoices` (customer_id, status): **no**. Two scalar filters read fine in a URL; this is the common case.
- QUERY on `QUERY /v1/invoices` (accountant search): **yes**. Nested and/or over statuses, amount ranges, product ids and dates is a filter tree, and the alternative is POST-as-read.
- QUERY sits on the collection path, so the search and its GET twin share one URL and parameter names (`status`, `customer_id`, `sort`, `limit`, `cursor`, `fields`).
- When a search body is expressible as the GET (only `customer_id` and/or `status` ANDed), the response carries `Content-Location` pointing at that GET; both return the same body and ETag.
- QUERY on customers list: **no**. Name/email lookup is two scalars.
- QUERY on payments list: **no**. Filters are ids.
- QUERY on exports: **no**. Creating an export queues work (a state change), and the output is a file.
- QUERY on single-resource reads: **no**. Fetch by id is GET.
- No `X-HTTP-Method-Override` fallback: POST /v1/invoices creates invoices, and an override that turns it into a read invites a mistaken money write. Every layer we deploy passes QUERY (tested through the deployed stack); if one ever doesn't, the route moves, not the method.
- QUERY accepts `application/json` only and advertises it with `Accept-Query` on OPTIONS and responses.
- Paging a search: the next page is the same QUERY body plus `cursor`. The cursor is bound to a hash of the filter and sort; a cursor reused with a different body gets 422 `cursor_query_mismatch`.
- Filter conditions are typed per field (`oneOf` on `field`), so `total_minor` takes integer ranges, `status` takes enum values, and a wrong pairing is 422, not a silent miss.
- Line items are embedded in the invoice, not a sub-resource: they're always read and written with it, and they freeze when the invoice is sent.
- Clients send line item quantities and unit prices; the server computes subtotals, tax and totals (intents, not client-computed results).
- Money is `*_minor` integers plus an ISO 4217 `currency`. Invoice currency comes from the customer; a payment in another currency is 409 `currency_mismatch`.
- Calendar fields are dates (`issued_on`, `due_on`, `received_on`); event times are UTC timestamps (`*_at`).
- An overpayment is rejected (409 `payment_exceeds_amount_due`) rather than stored as credit; credit notes are out of scope.
- Send is an action. The first send moves `draft` → `open` and freezes the invoice. Recipients come from the customer record only, never from the request, so a hijacked agent can't email invoices to an arbitrary address.
- Send, void and payment reversal are two-step: `dry_run: true` returns the predicted effect and a `confirmation_token` (valid 10 minutes, bound to the invoice ETag); the real call must send it back. All three are marked `x-risk` in the contract.
- No DELETE on invoices or payments. Mistakes are undone by void (invoice) or reversal (payment), which keep the audit trail.
- `Idempotency-Key` is required, not optional, on every POST with an effect. Replays return the stored first response with `Idempotency-Replayed: true`; same key with a different body is 409; keys live 24 hours per principal; a 5xx is never stored as final.
- PATCH requires `If-Match` (428 without it) and also accepts `Idempotency-Key`, so a retry after a lost response replays its success instead of getting 412.
- Patch format is JSON Merge Patch. `null` clears an optional field; absent leaves it unchanged. `line_items` in a patch replaces the whole array.
- Export progress is polled (`Retry-After` on the status response), not streamed: it changes a few times over minutes, and SSE would add a connection type for nothing.
- Export month boundaries use the account's time zone, recorded on the export (`time_zone`), so "November" means the same thing to the accountant and the file.
- The export file is fetched through `GET .../file`, which answers 303 to a short-lived signed URL; the signed URL is never logged in our access logs and `Cache-Control: no-store` is set.
- CSV cells that start with `=`, `+`, `-`, `@`, tab or carriage return are prefixed with `'` to block formula injection in spreadsheets.
- Default list order: `created_at` descending, ties broken by id. `sort` is an allowlist.
- `fields` lets agents and the CLI ask for small responses; line items are omitted from list results unless requested.
- Customer free-text fields and invoice/line/payment notes are user-written. Free-text fields are named `*_untrusted` (`memo_untrusted`, `description_untrusted`, `note_untrusted`), and every user-written field carries `x-untrusted: true`.
- `GET /v1/customers?name=` lets an agent go from "Acme Ltd" to an id without guessing.
- No webhooks yet: nobody in the brief consumes events. When added, events get increasing ids and a fetch-missed-events route.
- CORS: allowlisted web app origins only, with credentials. Methods include `QUERY` (always preflighted) and `PATCH`. Exposed headers: `ETag`, `Location`, `Content-Location`, `Retry-After`, `RateLimit`, `RateLimit-Policy`, `X-Request-Id`, `Idempotency-Replayed`, `Deprecation`, `Link`. Preflight answers 204.
- `Cache-Control: private, no-cache` on reads (ETag revalidation), `no-store` on writes and errors. `Vary: Authorization, Cookie, Accept`.

## Agent tool set

Agents are clients, so the agent-facing surface is a short list, not every route:

| Tool | Why |
|---|---|
| listCustomers | Find a customer by name or email. |
| listInvoices | The common read. |
| searchInvoices | Complex questions ("unpaid over $5,000 with product X last quarter"). |
| getInvoice | Detail and current ETag. |
| createInvoice | Draft an invoice. |
| sendInvoice | Preview, then confirm. |
| recordPayment | Record money received. |
| createInvoiceExport, getInvoiceExport | Month-end export. |

Kept out of the agent set: voidInvoice, reversePayment (irreversible or ledger-changing; a person does them), updateCustomer, cancelInvoiceExport, health routes. Readiness checklist: items 1–14 are met in the contract; item 10 by `dry_run` plus `confirmation_token` plus `x-risk`. Agent evals are not checked (no running build).
