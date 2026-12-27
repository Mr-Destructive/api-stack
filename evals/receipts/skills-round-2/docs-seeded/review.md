# Review: `evals/skills/docs/seeded-invoices.json` (Invoices API, OpenAPI 3.2.0)

**How I checked it.** I read the whole document and ran the structural check from `api-audit/scripts/spec_stats.py`. I did not run a full lint, because neither Redocly nor Spectral is installed. I made no network calls and did not test anything against a running server, so the findings below cover the contract only. The document declares 3.2.0, which is right for its native `query` operation, so I kept that version.

**Structural numbers.** 6 operations. 1 operation has no `operationId`. 1 `$ref` does not resolve. 1 of 2 request bodies is strict. 0 of 2 request bodies and 0 of 6 success responses have an example. 1 secured operation documents no 401 or 403. 1 error response uses something other than problem details. 2 date fields have no format, and 2 money fields are floats.

Findings are ranked by harm, worst first.

---

1. **`sendInvoice` success response points at a schema that doesn't exist**
   - **Where:** `POST /invoices/{id}/send`, at `#/paths/~1invoices~1{id}~1send/post/responses/202/content/application~1json/schema` → `#/components/schemas/Customer`
   - **What's wrong:** `components.schemas` has no `Customer`. Even if it did, a send call wouldn't return a customer. A 202 should describe the queued send, or the invoice in its new state.
   - **Why it matters:** The document is invalid. Strict validators, code generators and doc renderers will fail or drop this operation. An agent that resolves the ref gets nothing, or a wrong idea of what it got back, and can't tell whether the send worked.
   - **Fix:** Return `Invoice` with `status: sent`, or define a `SendJob` schema (`id`, `status`, `invoice_id`, `queued_at`) with a `Location` header for polling. Add a lint rule that every `$ref` resolves, and fail CI on it.

2. **Money is a float, and the unit contradicts the `currency` field**
   - **Where:** `#/components/schemas/Invoice/properties/amount` ("Invoice total in USD", `type: number`), `#/components/schemas/InvoiceCreate/properties/amount` (`number`), and `#/components/schemas/InvoiceSearch/properties/amount/properties/gte` and `lte` (`integer`)
   - **What's wrong:**
     - Amounts are floats.
     - The description says USD, but there is a `currency` field, so is a EUR invoice still "in USD"?
     - Search compares against integers, while create and read use decimals. 12.50 can't be expressed in search, and whether the integers are cents or dollars isn't stated.
   - **Why it matters:** Floats cause rounding errors on invoices. An agent will happily send `amount: 19.99` in one place and filter with `gte: 1999` or `gte: 20` in another, and nothing in the document tells it which is right. A wrong currency assumption means bills for the wrong amount.
   - **Fix:** Use `amount` as an integer in minor units (`"description": "Total in the currency's minor unit, e.g. 1999 = 19.99 USD"`), with `minimum: 0`. Use the same unit in `InvoiceSearch.amount.gte` and `lte`. Remove "in USD". Make `currency` an ISO 4217 code (`pattern: "^[A-Z]{3}$"`, example `USD`).

3. **`sendInvoice` repeats its effect on every retry, and nothing makes a retry safe**
   - **Where:** `POST /invoices/{id}/send`
   - **What's wrong:** The description says it "sends an email each time it is called". There is no `Idempotency-Key` header. The description doesn't say which invoice states can be sent (draft only? re-send a sent one? void?). There is no 409 for a wrong state, no 422, and no 403.
   - **Why it matters:** Agents and HTTP clients retry on timeouts. Every retry emails the customer again. An agent can't tell a re-send apart from a duplicate, or know beforehand that sending a void invoice will fail.
   - **Fix:**
     - Add an optional `Idempotency-Key` header parameter. State that a retry with the same key within 24 h returns the first result and sends no new email.
     - Rewrite the description: "Email the invoice to its customer. Use after `createInvoice` once the draft is final. Moves a `draft` invoice to `sent`. Calling it on a `sent` invoice emails it again; calling it on a `void` or `paid` invoice returns 409. Without an `Idempotency-Key` a retry sends another email."
     - Add 403, 409 and 429 responses using `Problem`.

4. **The create operation has no `operationId`, no idempotency, and an off-standard error body**
   - **Where:** `POST /invoices` (`#/paths/~1invoices/post`)
   - **What's wrong:**
     - There is no `operationId`.
     - There is no `Idempotency-Key`, so a retry creates a duplicate invoice.
     - The 201 has no `Location` header.
     - The 422 returns ad-hoc `application/json` `{ "msg": string }` instead of the shared `Problem`.
     - The description doesn't say when not to use it, or whether a retry is safe.
   - **Why it matters:**
     - Generators invent names like `postInvoices`, which then change with tooling. Agent tool lists keyed on `operationId` skip or mislabel the operation.
     - Duplicate invoices are a real billing harm.
     - An agent that learned to read `detail` and `errors` from `Problem` everywhere else can't parse this 422, so it can't fix its input.
   - **Fix:**
     - Add `operationId: createInvoice`.
     - Add an `Idempotency-Key` header, and state that a retry returns the first invoice.
     - Add a `Location` header on 201.
     - Point 422 at `#/components/responses/Problem`, and add 400 and 403.
     - Rewrite the description: "Create a draft invoice for one customer. Nothing is emailed; call `sendInvoice` to deliver it. Safe to retry with the same `Idempotency-Key`."

5. **`searchInvoices` (QUERY) can't page, and its description is empty**
   - **Where:** `QUERY /invoices` (`#/paths/~1invoices/query`) and `#/components/schemas/InvoiceSearch`
   - **What's wrong:**
     - The response is `InvoicePage` with `next_cursor`, but `InvoiceSearch` has `additionalProperties: false` and no `cursor` or `limit` field, so a client can't ask for page 2 or set a page size.
     - The description is just "Search invoices."
     - Responses list only 200 and 401. There is no 400 (missing `Content-Type`), 415 (media type not accepted) or 422 (valid JSON the server can't run, such as an unknown status).
     - There is no `Accept-Query` header and no example body.
   - **Why it matters:** An agent following `next_cursor` has nowhere to send it. It either loops on page 1 or adds a `cursor` field and gets rejected. Without the when-to-use text and the 400/415/422 split, it can't choose between this and `listInvoices`, or recover from a failed search.
   - **Fix:**
     - Add `cursor` (string) and `limit` (integer, 1–100, default 20) to `InvoiceSearch`, or document that the cursor goes in a query parameter.
     - Description: "Search invoices with filters that don't fit a URL, such as amount ranges or many statuses. For a simple status filter, use `listInvoices` (GET). Accepts `application/json` only. Reads only; safe to retry. 400: missing or malformed body. 415: media type not accepted (see `Accept-Query`). 422: the body is valid JSON but the filter can't run."
     - Add those responses, an `Accept-Query: application/json` response header, and a request example such as `{ "status": ["sent"], "amount": { "gte": 10000 } }`.

6. **`voidInvoice` uses DELETE for a state change and doesn't say what it does**
   - **Where:** `DELETE /invoices/{id}` (`#/paths/~1invoices~1{id}/delete`)
   - **What's wrong:**
     - The summary says "void", and `Invoice.status` includes `void`, so the invoice keeps existing. DELETE suggests it is gone.
     - The description doesn't say whether `getInvoice` returns 404 or `status: void` afterwards.
     - It doesn't say which states can be voided (a paid invoice?).
     - There is no 409 for a wrong state, no 401 (the only secured operation without one), no 403, and no `If-Match`.
     - It doesn't say whether repeating the call is safe.
   - **Why it matters:** This is irreversible and has a financial effect. An agent that reads "delete" may call it to "clean up" drafts. One that retries can't tell whether a 404 on the second call means it worked or the id was wrong.
   - **Fix:**
     - Preferably add `POST /invoices/{id}/void` (`operationId: voidInvoice`) returning the `Invoice` with `status: void`. Otherwise keep DELETE but document the effect.
     - Description: "Void a draft or sent invoice. It can't be undone. Use instead of deleting; the invoice stays readable with `status: void`. Paid invoices return 409. Calling it again on a void invoice returns the same result."
     - Add 401, 403 and 409 responses, and an `If-Match` precondition (412 when stale).

7. **The `listInvoices` parameter descriptions contradict their schemas**
   - **Where:** `#/paths/~1invoices/get/parameters/1` (`limit`) and `#/paths/~1invoices/get/parameters/0` (`status`)
   - **What's wrong:**
     - `limit` says "up to 100", but the schema has `maximum: 500`.
     - `status` says "comma-separated", but it has no `style`/`explode`. The default (`form`, `explode: true`) serialises as `status=draft&status=sent`, not `status=draft,sent`.
   - **Why it matters:** Generated clients follow the schema and agents follow the text, so they send different requests. One of them gets a 422 or silently filtered results, depending on what the server really accepts.
   - **Fix:** Set `maximum: 100`, or change the text to match whatever the server enforces. On `status`, add `"style": "form", "explode": false`, and an enum on `items` (see 8).

8. **Invoice status is written as prose, not an enum**
   - **Where:** `#/components/schemas/Invoice/properties/status`, `#/components/schemas/InvoiceSearch/properties/status/items`, and `#/paths/~1invoices/get/parameters/0/schema/items`
   - **What's wrong:** "One of draft, sent, paid or void" appears only in a description. The two filter inputs accept any string.
   - **Why it matters:** Agents guess values (`"open"`, `"cancelled"`, `"PAID"`). Validators can't catch the mistake, so a typo filter may return an empty page that looks like "no invoices" instead of an error.
   - **Fix:** Define `InvoiceStatus` with `enum: [draft, sent, paid, void]` and reference it in all three places. Describe the lifecycle once: draft → sent (via `sendInvoice`) → paid, or → void (via `voidInvoice`).

9. **`InvoiceCreate` accepts unknown fields, and dates have no format**
   - **Where:** `#/components/schemas/InvoiceCreate`, `#/components/schemas/InvoiceCreate/properties/due_on`, and `#/components/schemas/Invoice/properties/due_on`
   - **What's wrong:** There is no `additionalProperties: false`. `due_on` is a bare string with no `format: date`. Nothing says what an absent `due_on` means.
   - **Why it matters:** A misspelled field such as `due_date` or `amount_cents` is silently dropped, and the invoice is created wrong with a 201. Agents will send `"due_on": "next Friday"` or a full timestamp.
   - **Fix:**
     - Add `additionalProperties: false`.
     - Set `due_on: { type: string, format: date, description: "Calendar date payment is due (YYYY-MM-DD). Omit for due on receipt." }`.
     - Give `customer_id` a description and its id format.

10. **There are no examples anywhere**
    - **Where:** Every request body (0 of 2) and success response (0 of 6), and all error responses
    - **What's wrong:** There is not one `example` or `examples` in the document.
    - **Why it matters:** Examples are the fastest way for a person or an agent to see the money unit, the date format, the id shape and the status values. Here every one of those is ambiguous (findings 2, 8 and 9), so the lack of examples makes those problems worse.
    - **Fix:**
      - Add a realistic example to each request body. For create, use named examples `minimal` and `with_due_date`, for example `{ "customer_id": "cus_8f2k1", "amount": 125000, "currency": "USD", "due_on": "2027-01-31" }`.
      - Add an example to each success response.
      - Add a failure example for each operation's main error: 422 on create, 409 on send and void, 404 on get.

11. **The error contract is too thin to recover from**
    - **Where:** `#/components/schemas/Problem` and `#/components/responses/Problem`
    - **What's wrong:**
      - `Problem` has no field-level `errors` array.
      - The shared response description is just "Error."
      - No operation documents 403 or 429.
      - There is no `Retry-After` or rate-limit header anywhere.
      - `type` has no `format: uri`, and no `type` values are listed.
    - **Why it matters:** An agent can't tell which field caused a 422, whether it lacks permission (403) or authentication (401), or how long to wait when throttled. So it retries blindly or gives up.
    - **Fix:**
      - Add `errors: [{ field, code, message }]`, and document the `type` URIs the API emits (for example `.../invalid-state` and `.../validation`).
      - Add separate shared responses `Unauthorized`, `Forbidden`, `NotFound`, `Conflict`, `ValidationFailed` and `TooManyRequests`, each with its own description.
      - Give `TooManyRequests` a `Retry-After` header plus the API's rate-limit headers, and reference it on every operation.

12. **Security has no scopes, so reads and irreversible writes look the same**
    - **Where:** `#/security` (`bearer: []`) and `#/components/securitySchemes/bearer`
    - **What's wrong:** The global requirement has an empty scope list, and no operation overrides it. The scheme has no description.
    - **Why it matters:** A person granting an agent a token can't see that `voidInvoice` and `sendInvoice` need more than `listInvoices`. Least-privilege tokens for agents can't be designed from this document.
    - **Fix:** In 3.2 you can list roles in the requirement array even for `http` bearer. Use `invoices:read` on the reads, and `invoices:write` on create, send and void (or a separate `invoices:void`). Describe how tokens are issued in the scheme's `description`.

13. **The `Invoice` response schema marks nothing required and its fields have no descriptions**
    - **Where:** `#/components/schemas/Invoice` and `#/components/schemas/InvoicePage`
    - **What's wrong:**
      - `Invoice` has no `required` list, so every field may be absent.
      - `id`, `customer_id` and `currency` have no descriptions or formats.
      - `InvoicePage` doesn't mark `data` and `next_cursor` as required.
      - It doesn't say that `null` means the last page.
    - **Why it matters:** Typed clients make every field optional, and agents add defensive checks or misread a missing `next_cursor` as "more pages". Without the null-means-done rule, a paging loop's stop condition is a guess.
    - **Fix:** Set `required: [id, customer_id, amount, currency, status, created_at]` on `Invoice` and `required: [data, next_cursor]` on `InvoicePage`. Describe `next_cursor` as "`null` on the last page". Decide whether `due_on` is absent or `null` when unset, and document that choice.

14. **There is no concurrency control on state changes**
    - **Where:** `getInvoice`, `voidInvoice` and `sendInvoice`
    - **What's wrong:** There is no `ETag` on `getInvoice` and no `If-Match` on void or send.
    - **Why it matters:** Two actors, for example an agent and a person, can void and send the same invoice at once. Nothing in the contract lets a client say "only if it is still a draft".
    - **Fix:** Return an `ETag` on `getInvoice` and on create. Accept `If-Match` on void and send, and document 412 Precondition Failed.

15. **Smaller gaps**
    - **Where and fix, one per line:**
      - `#/paths/~1invoices~1{id}/parameters/0` and `.../send/parameters/0`: the path `id` has no description or format. Say "Invoice id from `createInvoice` or `listInvoices`, e.g. `inv_3Hc9`" and define it once in `components.parameters`.
      - `getInvoice` and `listInvoices`: the descriptions don't say when not to use them. The list description could say "Use `getInvoice` when you have an id."
      - `listInvoices`: there is no `customer_id` filter, which is the most common invoice lookup. Agents will page through everything. Add the filter, or point to `searchInvoices` if it is added there.
      - `info.description`: one line only. Add the auth model, money and date conventions, pagination rules and the error format in a few sentences, so people and agents learn them once.
    - **Why it matters:** Each is minor alone. Together they make agents guess ids, over-fetch, and re-learn conventions on each operation.
