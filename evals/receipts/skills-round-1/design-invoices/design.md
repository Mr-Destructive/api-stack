# Invoices API: design note

Contract: `openapi.json` (OpenAPI 3.2) in this folder. This note says why the contract looks the way it does.

## Requirement

- **Callers:** a web app, a CLI, and AI agents acting for one user. All three use the same public API.
- **Most common work:** reads. Listing invoices for one customer or by status is the common case. Accountants also run searches with nested conditions.
- **Writes:** create customers and invoices, send an invoice by email, record payments. Money moves, so creating an invoice and recording a payment must be safe to retry.
- **Long work:** a month-end CSV export can take minutes.
- **Live updates:** only export progress. Nothing else needs push.
- **Retry, audit, cache:** every effectful write must be retry-safe. Invoices and payments are never deleted, only voided, so the record stays complete. Reads are private per account and can be revalidated with ETags, but must not sit in shared caches.
- **Who sees what:** each token belongs to one business account. A caller sees only that account's data. Scopes split read, write, send, payments and exports.

## Style verdict

**REST with OpenAPI, plus one QUERY route, one job resource, and action sub-resources.**

- REST fits: customers, invoices and payments are resources that are created, read and changed.
- The accountant search is a read with a structured input (an and/or tree with lists and ranges), so it is `QUERY /v1/invoices`, with `GET /v1/invoices` kept for the common case.
- The export is a job resource (`POST` creates it, `GET` reads status, SSE streams events, `POST .../cancel`), because it runs for minutes.
- Send and void are actions, not field edits, so they are `POST` to action sub-resources.
- Where it doesn't fit: GraphQL and gRPC buy nothing here. The clients want the same few shapes, and browsers are a client.

## Resources

| Resource | Path | Notes |
|---|---|---|
| Customer | `/v1/customers`, `/v1/customers/{customer_id}` | name, email, currency. |
| Invoice | `/v1/invoices`, `/v1/invoices/{invoice_id}` | Line items are embedded. Status: `draft`, `open`, `paid`, `void`. |
| Invoice actions | `/v1/invoices/{id}/send`, `/v1/invoices/{id}/void` | |
| Payment | `/v1/payments`, `/v1/payments/{payment_id}`, `/v1/payments/{id}/void` | Records money received. Does not charge anyone. |
| Invoice export (job) | `/v1/invoice-exports`, `/{export_id}`, `/{export_id}/events`, `/{export_id}/cancel`, `/{export_id}/file` | One month as CSV. |
| Meta | `/v1` (route index), `/health/live`, `/health/ready` | No auth. |

## Methods

| Operation | Method and path | Retry | Scope |
|---|---|---|---|
| listCustomers | `GET /v1/customers?name=&email=` | safe | customers:read |
| createCustomer | `POST /v1/customers` | Idempotency-Key | customers:write |
| getCustomer | `GET /v1/customers/{id}` | safe | customers:read |
| updateCustomer | `PATCH /v1/customers/{id}` (merge patch, If-Match) | read again on 412 | customers:write |
| listInvoices | `GET /v1/invoices?customer_id=&status=&number=&sort=&fields=` | safe | invoices:read |
| searchInvoices | `QUERY /v1/invoices` | safe | invoices:read |
| createInvoice | `POST /v1/invoices` (creates a draft) | Idempotency-Key, required | invoices:write |
| getInvoice | `GET /v1/invoices/{id}` | safe | invoices:read |
| updateInvoice | `PATCH /v1/invoices/{id}` (drafts only, If-Match) | read again on 412 | invoices:write |
| sendInvoice | `POST /v1/invoices/{id}/send` (dry_run, confirmation) | Idempotency-Key: at most one email per key | invoices:send |
| voidInvoice | `POST /v1/invoices/{id}/void` (dry_run, confirmation) | Idempotency-Key | invoices:write |
| listPayments | `GET /v1/payments?invoice_id=&customer_id=` | safe | payments:read |
| recordPayment | `POST /v1/payments` | Idempotency-Key, required | payments:write |
| getPayment | `GET /v1/payments/{id}` | safe | payments:read |
| voidPayment | `POST /v1/payments/{id}/void` (dry_run, confirmation) | Idempotency-Key | payments:write |
| createInvoiceExport | `POST /v1/invoice-exports` → 202 + Location | Idempotency-Key: same job | exports:write |
| getInvoiceExport | `GET /v1/invoice-exports/{id}` (Retry-After while running) | safe | exports:read |
| getInvoiceExportEvents | `GET .../events` (SSE, Last-Event-ID) | safe | exports:read |
| cancelInvoiceExport | `POST .../cancel` | idempotent by nature | exports:write |
| getInvoiceExportFile | `GET .../file` (text/csv) | safe | exports:read |

## Errors

- Every error is a problem document (`application/problem+json`) with `type`, `title`, `status`, `code`, `detail`, `retryable`, `next_step`, `request_id` and field-level `errors[]`.
- `code` is a closed enum in the contract. Main ones: `validation_failed`, `invalid_query`, `query_too_complex`, `invalid_cursor` (422); `missing_content_type`, `idempotency_key_required` (400); `unsupported_media_type` (415); `body_too_large` (413); `idempotency_key_reused`, `idempotency_key_in_use`, `invoice_not_editable`, `invoice_not_sendable`, `invoice_not_payable`, `invoice_has_payments`, `payment_exceeds_amount_due` (409); `precondition_failed` (412); `if_match_required`, `confirmation_required` (428); `export_expired` (410); `rate_limited`, `export_concurrency_exceeded` (429, Retry-After); `service_unavailable` (503, Retry-After); `internal_error` (500, generic detail).
- `next_step` names real operations only, for example "Record a payment of at most 150000, or call getInvoice to check amount_due."
- `detail` and `next_step` never contain user-written text (names, memos, line descriptions, references).

## Auth

- OAuth 2 bearer tokens with prefix `inv_at_`, 1-hour life, revocable by id, stored hashed. The web app and agents use authorization code with PKCE. The CLI uses device authorization.
- Scopes: `customers:read|write`, `invoices:read|write|send`, `payments:read|write`, `exports:read|write`. Each operation declares its scope in the contract, and the server enforces scopes from the contract.
- Agents get their own delegated token (`actor_type: agent`) for the user, never the user's session. Audit logs record both the agent and the user. A token can't mint one with more scopes or a longer life.
- Another account's resource returns 404, the same as a missing one.

## Limits

- Bodies: 256 KiB cap, 32 KiB for QUERY, enforced while reading.
- Lists: default 25, maximum 100. Cursors are opaque and capped at 512 characters.
- Invoices: at most 200 line items. Quantity is an integer from 1 to 1,000,000. Amounts are integer minor units up to 10^11.
- QUERY filter: nesting depth 4, 50 conditions, 100 values per `in` list, 20 children per and/or node, date ranges up to 3 years, and a 5 s statement timeout (422 `query_timeout`).
- Rate limits per principal: 600 requests a minute in general, with a separate 60 a minute policy for `searchInvoices`. Reported with `RateLimit` and `RateLimit-Policy`, and 429 with Retry-After.
- Exports: at most 2 running per account, 15-minute job timeout, file kept 7 days.

## Decisions (one line each)

- **QUERY on searchInvoices: yes.** Nested and/or over status lists, amount ranges, product-id sets and date ranges has no clean GET encoding. The only alternative is POST-as-read, which clients can't retry or cache.
- **QUERY on listInvoices: no.** One customer id and a few statuses fit a GET URL cleanly. This is the common case and stays GET.
- **QUERY on listCustomers and listPayments: no.** One or two scalar filters. GET fits.
- **QUERY on getInvoice, getCustomer, getPayment, getInvoiceExport: no.** Fetch by id.
- **QUERY for the export: no.** It creates a job and a file, which is a state change, and the result is a file, not a query response. It is POST to a job resource.
- **QUERY lives on `/v1/invoices`, not `/v1/invoices/search`.** It is a read of the same collection, so it shares a path with the GET twin and `Content-Location` can point at the equivalent GET URL when the filter is only customer_id and/or status.
- **No `X-HTTP-Method-Override` fallback on `/v1/invoices`.** POST on that path creates invoices, so a proxy that drops the header would turn a search into a money-creating write. All layers we run pass QUERY, and contract tests check that through each layer. Clients behind a blocking layer use listInvoices.
- **The QUERY body uses typed conditions per field** (`{"status":{"in":[...]}}`, `{"total":{"currency":"USD","gte":...}}`), not a generic `{field, op, value}`. The schema then rejects impossible combinations, and agents get enums instead of prose.
- **Amount ranges require a currency.** Minor units in different currencies don't compare.
- **The QUERY cursor is bound to a hash of the filter and sort.** Reusing it with a different body gets 422 `invalid_cursor`, not silently wrong pages.
- **`Accept-Query: application/json`** is sent on OPTIONS and QUERY responses. A missing Content-Type gets 400, a wrong one 415, an invalid filter 422.
- **Caching:** reads send `Cache-Control: private, no-cache` plus ETag, so clients can revalidate with 304 and shared caches don't store account data. Writes, errors and export files send `no-store`.
- **Idempotency-Key is required (not optional) on every effectful POST.** Money moves, and agents retry when unsure, so a missing key is a 400, not a silent risk. Keys are stored per caller for 24 hours, settled outcomes only. Same key with a different body gets 409.
- **Invoices are created as drafts, and `sendInvoice` finalizes them.** Sending assigns the number and `issued_on`, so numbers have no gaps from abandoned drafts, and one action covers "finalize and email".
- **sendInvoice is a POST action, not `PATCH status=sent`.** It has an external, irreversible effect (an email).
- **Invoices and payments are voided, never deleted.** This keeps an audit trail and gapless numbering. voidPayment is the undo for recordPayment.
- **Totals are always computed by the server.** Clients send line items (intents), never subtotals or totals.
- **recordPayment rejects overpayment (409)** and checks amount due atomically in storage, so two concurrent payments can't both pass.
- **Quantity is an integer.** Fractional quantities (hours) are out of scope for v1. Adding a decimal-string quantity later is additive.
- **Risky writes (send, void invoice, void payment) have `dry_run=true` and a Confirmation-Token** that agent tokens must send back. People in the web app and CLI aren't forced through it. Marked with `x-risk` in the contract.
- **List responses leave out `line_items` unless `fields` includes it.** Keeps agent context small. getInvoice always includes them.
- **Lookup by human handles:** `listCustomers?name=` and `listInvoices?number=INV-2026-0042`, so an agent with "Acme" or a printed number doesn't need an internal id first.
- **Free-text fields** (customer name, line description, memo, payment reference) keep natural names, marked `x-untrusted: true` and described as data. One API serves three clients, so renaming fields to `*_untrusted` was rejected. The marker and the rule that user text never appears in `detail` or `next_step` cover agents.
- **Agent tool set (`x-agent-tool: true`):** listCustomers, getCustomer, createCustomer, updateCustomer, listInvoices, searchInvoices, getInvoice, createInvoice, updateInvoice, sendInvoice, voidInvoice, listPayments, getPayment, recordPayment, voidPayment, createInvoiceExport, getInvoiceExport, cancelInvoiceExport. The SSE stream and the CSV download are left out: agents poll, and a large CSV would blow their context.
- **Export file is an authenticated route, not a pre-signed URL.** A link that leaks in a log or chat must not expose a month of invoices. It expires after 7 days with 410.
- **CSV cells starting with `=`, `+`, `-`, `@`, tab or CR are prefixed with `'`.** This stops formula injection when accountants open the file in a spreadsheet.
- **Export month boundaries use the account's timezone** (overridable with an IANA `timezone`), applied to `issued_on`. The current or a future month is rejected, so a "month-end" file is final.
- **Timestamps** are UTC `*_at`. Business dates are `*_on` in the account's timezone.
- **Webhooks, refunds, taxes and card charging are out of scope** for this brief. Each can be added without breaking v1.
- **Tracing:** every operation accepts `traceparent`. Every response carries `X-Request-Id`, which also appears in error bodies and logs.

## Not verified

- No linter run (none invoked). A structural check (`spec_stats.py`) passed: 24 operations, unique operationIds, 0 unresolved refs, all request bodies strict and with examples.
- Renderer and generator support for the OpenAPI 3.2 `query` operation, `deviceAuthorization` flow and `itemSchema` was not checked.
