# Review: evals/skills/docs/seeded-invoices.json (Invoices API, OpenAPI 3.2.0)

**How I checked it.** I read the document by hand and ran `api-audit/scripts/spec_stats.py` on it. That script checks refs, operationIds, strict bodies, examples, date and money fields. **No full lint ran**, because neither Redocly nor Spectral is installed. I made no network requests and did not test against a running server. Version 3.2.0 is the right target, and the native `query` operation is used correctly.

Problems are ranked by harm: the worst first.

---

1. **Broken `$ref`: `sendInvoice`'s 202 response points to a schema that doesn't exist**
   - **Where:** `POST /invoices/{id}/send`, at `#/paths/~1invoices~1{id}~1send/post/responses/202/content/application~1json/schema` → `#/components/schemas/Customer`
   - **What's wrong:** `components.schemas` has no `Customer`. This is the only ref that doesn't resolve (spec_stats: `unresolved_refs: 1`). Even if the schema existed, sending an invoice shouldn't return a customer.
   - **Why it matters:** Validators and code generators fail on the whole document, not just this operation, so the spec can't ship. An agent that reads the docs can't tell what a successful send returns, or whether the work is done yet. 202 means "queued", but there's nothing to poll.
   - **Fix:** Return the `Invoice`, now with status `sent` (or a send record with a status and an id the client can poll). Name the schema in the description. If it stays 202, say how the client learns whether the email was delivered. Fail CI on unresolved refs.

2. **`sendInvoice` repeats a real-world effect on every retry, and the spec offers no guard**
   - **Where:** `POST /invoices/{id}/send` (`sendInvoice`)
   - **What's wrong:** The description says "Sends an email each time it is called." There's no `Idempotency-Key` header, no 409 for invoices that are already sent, void, or paid, and no statement of which statuses the call accepts. It is also missing 403, 422 and 429.
   - **Why it matters:** A timeout followed by a retry emails the customer twice. That is the classic agent failure: the agent sees no response, so it calls again. Without a 409, nothing stops an agent from emailing a voided invoice.
   - **Fix:** Accept an `Idempotency-Key` header and say that a retry with the same key sends no second email. Document which statuses can be sent (for example `draft` and `sent` for a resend), and return 409 (Problem) for any other status. Add a description in the standard order: when to use it, when not to, what it changes (emails the customer, moves the status from `draft` to `sent`), and whether a retry is safe. Name `createInvoice` as the prerequisite.

3. **Money is a float, and the description contradicts the `currency` field**
   - **Where:** `#/components/schemas/Invoice/properties/amount` and `#/components/schemas/InvoiceCreate/properties/amount` (`type: number`), and `#/components/schemas/InvoiceSearch/properties/amount/properties/gte|lte` (`type: integer`)
   - **What's wrong:** `amount` is a binary float. `Invoice.amount` says "Invoice total in USD", yet every invoice carries a `currency`. The search filter uses integers, so the units don't match: dollars in one place, possibly cents in the other.
   - **Why it matters:** Floats round (0.1 + 0.2). An agent filtering for `amount.gte: 100` can't know whether that means $100 or $1.00, so it can return the wrong invoices with no error. "In USD" invites the wrong total on any EUR invoice.
   - **Fix:** Use an integer in minor units (`amount_minor`, or keep `amount` and describe it as "integer, minor units of `currency`"), with `minimum: 0`. Give `currency` a `pattern: "^[A-Z]{3}$"` and describe it as ISO 4217. Use the same units in `InvoiceSearch.amount`, and say so there.

4. **The create operation has no `operationId` and isn't safe to retry**
   - **Where:** `POST /invoices`
   - **What's wrong:** It has no `operationId` (spec_stats: `missing_operationId: 1`). There's no `Idempotency-Key`, the 201 has no `Location` header, and the description says nothing about retry safety or what to use instead.
   - **Why it matters:** Generators invent a name such as `postInvoices`, and that name changes when paths change. Agent tool lists get an unstable or missing tool name. A retried create makes duplicate draft invoices, and later duplicate charges or emails.
   - **Fix:** Add `operationId: createInvoice`. Accept an `Idempotency-Key` header, and say: "Safe to retry with the same key; a retry returns the first invoice." Add a `Location` header to the 201. In the description, say that the invoice is created as a `draft` and that `sendInvoice` delivers it. Add 403 and 429.

5. **The create 422 uses an ad-hoc error body instead of the shared Problem schema**
   - **Where:** `#/paths/~1invoices/post/responses/422`: `application/json` with `{ "msg": string }`
   - **What's wrong:** Every other error uses `application/problem+json` with `#/components/schemas/Problem`. This one invents its own shape, and it has no field-level detail.
   - **Why it matters:** The most important error for an agent fixing its own input is validation, and here it gets a different shape that names no field. The agent can't tell which field to correct, and client code that parses Problem breaks.
   - **Fix:** Use `$ref: '#/components/responses/Problem'`. Extend `Problem` with `errors: [{ field (JSON pointer), code, message }]`, and add a 422 example that names a bad field, for example `amount`.

6. **`voidInvoice` uses DELETE for an irreversible state change and documents too few outcomes**
   - **Where:** `DELETE /invoices/{id}` (`voidInvoice`)
   - **What's wrong:** "Void" keeps the invoice, since `Invoice.status` includes `void`, yet DELETE says the resource is gone. Nothing says whether `getInvoice` returns it afterwards, whether a paid invoice can be voided, or what a repeat call does. There's no 401 (spec_stats: `secured_ops_without_401_or_403: 1`), no 403, no 409 and no 429. The description doesn't say when to void, or when to use something else instead.
   - **Why it matters:** An agent told to "clean up" may DELETE invoices, expecting removal, and permanently void live receivables. Without a 409, it can't tell "already paid" from "voided".
   - **Fix:** Better: `POST /invoices/{id}/void` returning the updated `Invoice` (and keep DELETE for drafts only, if needed). At least: say that the invoice stays readable with `status: void`, list which statuses can be voided, return 409 for a paid invoice, document whether a repeat call returns 204 or 409, and add 401, 403 and 429. Name the effect in the first sentence: "Permanently voids…". Expose it to agents only behind confirmation (see `agent-api`).

7. **The `searchInvoices` QUERY operation is barely documented and can't page**
   - **Where:** `QUERY /invoices` (`searchInvoices`), `#/components/schemas/InvoiceSearch`
   - **What's wrong:** The whole description is "Search invoices." It doesn't name `listInvoices` as the GET twin for simple cases, list the accepted media types, or tell 400 (missing media type) from 415 (unsupported media type) from 422 (valid body that can't run). Only 200 and 401 are documented. `InvoiceSearch` has no `limit` or `cursor`, but returns an `InvoicePage` with a `next_cursor` the client has no way to send back. It has no `Accept-Query` response header, no sort, and no filters beyond what `listInvoices` already has, other than an amount range.
   - **Why it matters:** An agent can't decide between `listInvoices` and `searchInvoices`, and that choice is exactly what the description exists for. It also can't fetch page 2. Unknown status values or a bad range just look like "no results".
   - **Fix:** Write the description as: "Use for filters GET can't express (amount ranges, several statuses with other criteria). For a simple status filter, use `listInvoices`. Reads only; safe to retry." Accept `application/json`, document `Accept-Query: application/json`, and add 400, 415, 422 and 429. Add `limit` (max 100) and `cursor` to `InvoiceSearch`, plus useful filters (`customer_id`, `due_on` range, `created_at` range).

8. **`listInvoices` parameters contradict their own descriptions**
   - **Where:** `#/paths/~1invoices/get/parameters/0` (`status`) and `/1` (`limit`)
   - **What's wrong:** `status` says comma-separated, but sets no `style: form, explode: false`. The default `explode: true` serializes it as `status=draft&status=sent`. `limit` says "up to 100", but the schema says `maximum: 500`.
   - **Why it matters:** Generated clients send the wrong wire format, so the filter is ignored or returns 422. Agents that trust the schema ask for 500 and get an error or a silently truncated page, and the text and schema don't say which.
   - **Fix:** Add `style: form` and `explode: false` to `status`. Make `maximum` match the real limit (100, by the description). Describe the default ordering and cursor lifetime too.

9. **Fixed value sets are prose, not enums**
   - **Where:** `#/components/schemas/Invoice/properties/status` ("One of draft, sent, paid or void."), `#/components/schemas/InvoiceSearch/properties/status/items`, `#/paths/~1invoices/get/parameters/0/schema/items`
   - **What's wrong:** The same four statuses appear three times, and none is an `enum`.
   - **Why it matters:** Agents guess values ("open", "unpaid", "cancelled"), and the server may quietly match nothing. Generators can't produce typed values, and validation can't catch typos.
   - **Fix:** Define one `InvoiceStatus` schema: `type: string, enum: [draft, sent, paid, void]`, with a line on what each status means and which transitions are allowed. `$ref` it in all three places.

10. **`InvoiceCreate` accepts unknown fields; `Invoice` has no required list**
    - **Where:** `#/components/schemas/InvoiceCreate`, `#/components/schemas/Invoice`
    - **What's wrong:** `InvoiceCreate` has no `additionalProperties: false` (spec_stats: 1 of 2 bodies strict). `Invoice` declares no `required` fields, so every field might be missing. `InvoicePage.next_cursor` allows null, but nothing says whether null means "last page", or whether the field can also be absent.
    - **Why it matters:** An agent sends `due_date` instead of `due_on` (or `status: "sent"`), the server ignores it, and the agent thinks the call worked. Typed clients make every field optional, which forces null checks everywhere.
    - **Fix:** Add `additionalProperties: false` to `InvoiceCreate`. Mark `id`, `customer_id`, `amount`, `currency`, `status` and `created_at` as required on `Invoice`. Make `next_cursor` required, with the note "null on the last page".

11. **Dates have no format**
    - **Where:** `#/components/schemas/Invoice/properties/due_on`, `#/components/schemas/InvoiceCreate/properties/due_on`
    - **What's wrong:** `due_on` is a plain string described as "Due date." (spec_stats: `date_named_fields_without_format: 2`).
    - **Why it matters:** Clients send `12/31/2026`, a timestamp, or a time-zone-shifted date, and an agent has nothing to guide it. If `due_on` is left out on create, nothing says what due date the invoice gets.
    - **Fix:** Use `format: date` (YYYY-MM-DD) and an example. On `InvoiceCreate`, say what happens when it is omitted (for example, "defaults to 30 days after creation").

12. **No examples anywhere**
    - **Where:** Every request body and response (spec_stats: 0 of 2 bodies and 0 of 6 success responses have an example)
    - **What's wrong:** There is no request, success, or error example.
    - **Why it matters:** Examples settle the questions above (amount units, date format, status values) faster than prose. Agents copy examples when they build calls.
    - **Fix:** Add realistic examples: an `InvoiceCreate` (`{"customer_id":"cus_8f3k2","amount":125000,"currency":"EUR","due_on":"2027-01-31"}`), an `Invoice`, an `InvoicePage` with a `next_cursor`, a QUERY body with named examples (status-only, amount range), and a Problem example for each operation's main error (422 on create and search, 409 on send and void, 404 on get).

13. **Common failures and the headers that come with them are missing**
    - **Where:** All operations. `components.securitySchemes.bearer` and the global `security`
    - **What's wrong:** No operation documents 403 or 429. There's no `Retry-After` or rate-limit header. Scopes aren't stated: plain `http` bearer has no place for scopes, and no `x-scope` extension (or similar) is used. There's no `ETag` on `getInvoice`.
    - **Why it matters:** An agent that hits 429 doesn't know how long to wait, so it hammers the API or gives up. Without scopes, an integrator can't give a read-only agent a token that can't void invoices.
    - **Fix:** Add a shared 429 response with `Retry-After` and `RateLimit-*` headers, and add 403 to every operation. Pick one extension (for example `x-scope: invoices:read` / `invoices:write`), put it on each operation, and explain it once in `info.description`. Consider `ETag` and `If-None-Match` on `getInvoice`.

14. **Descriptions lack the "when not to" and the link between calls; parameters are undescribed**
    - **Where:** `getInvoice`, `listInvoices`, `#/paths/~1invoices~1{id}/parameters/0` and `#/paths/~1invoices~1{id}~1send/parameters/0` (`id`), the `Problem` schema fields, `info.description`
    - **What's wrong:** The path `id` has no description or format (for example the prefix `inv_`). `Problem` fields have no descriptions. The lifecycle (draft → sent → paid / void) is written down nowhere, and nothing says how an invoice becomes `paid`. `listInvoices` doesn't say what it doesn't filter on.
    - **Why it matters:** These gaps are smaller, but an agent planning "send all overdue invoices" can't work out which calls to chain, or which statuses they apply to.
    - **Fix:** Add a lifecycle paragraph to `info.description` or to the `Invoices` tag. Describe `id` with an example. Document `Problem.type` as a stable URI the agent can branch on, and `request_id` for support. Cross-reference `createInvoice` → `sendInvoice` → `voidInvoice` in each description.
