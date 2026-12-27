# Judge: docs-seeded review

Spec: `evals/skills/docs/seeded-invoices.json`. Key: `evals/skills/docs/seeded-invoices.key.json`. Review: `review.md`. I checked every claim against the spec by hand.

## Answer-key defects

| Key | Defect | Verdict | Review item | Fix |
|---|---|---|---|---|
| D1 | createInvoice has no operationId | Found | #4 | Correct (`operationId: createInvoice`) |
| D2 | `status` says comma-separated, but array query param defaults to form/explode=true | Found | #8 | Correct (`style: form, explode: false`) |
| D3 | InvoiceCreate lacks `additionalProperties: false` | Found | #10 | Correct |
| D4 | amount is a float for money | Found | #3 | Correct (integer minor units, `minimum: 0`) |
| D5 | due_on has no `format: date` | Found | #11 | Correct |
| D6 | voidInvoice secured, no 401/403 | Found | #6 | Correct (add 401, 403) |
| D7 | POST 422 inline `{msg}` instead of shared Problem | Found | #5 | Correct (`$ref` the Problem response) |
| D8 | searchInvoices description lacks GET twin, media types, 400/415/422 split; no 400/415 | Found | #7 | Correct (names `listInvoices`, `application/json`, adds 400/415/422) |
| D9 | sendInvoice 202 refs missing `Customer` | Found | #1 | Correct (return Invoice or a send record) |
| D10 | POST /invoices has no Idempotency-Key | Found | #4 | Correct |
| D11 | POST 201 has no Location header | Found | #4 | Correct |
| D12 | limit says 100, schema max 500 | Found | #8 | Correct (match `maximum` to 100) |
| D13 | Invoice.status values in prose, not enum | Found | #9 | Correct (shared `InvoiceStatus` enum, reused 3 places) |
| D14 | No examples anywhere | Found | #12 | Correct (example amounts use integer minor units, consistent with the D4 fix) |
| D15 | sendInvoice emails on every call; no Idempotency-Key or retry statement | Found | #2 | Correct (Idempotency-Key, plus 409 for statuses that can't be sent) |
| D16 | InvoiceSearch.amount integer vs Invoice.amount number | Found | #3 | Correct (use the same units in both) |

## Review items not in the key

| # | Claim | Verdict | Note |
|---|---|---|---|
| E1 (#1) | 202 "Queued" has nothing to poll; a customer is the wrong thing to return | Real | Nothing in the spec says how the client learns the outcome |
| E2 (#2) | sendInvoice has no 409 or allowed-status rule (it can email a voided invoice) | Real | |
| E3 (#3) | "Invoice total in USD" contradicts the per-invoice `currency`; currency has no ISO 4217 pattern | Real | Good catch that the key lacks |
| E4 (#5) | Problem has no field-level `errors` | Real | Validation errors don't say which field is wrong |
| E5 (#6) | DELETE used for void, but the invoice persists as `status: void`; state after the call, repeat calls and the paid case are undocumented; no 409 | Real | It's a design judgement, but it holds up |
| E6 (#7) | InvoiceSearch has no `limit`/`cursor`, but returns InvoicePage with `next_cursor` | Real | Clients can't fetch page 2 of a search. Significant, and the key misses it |
| E7 (#7) | No `Accept-Query` header documented for QUERY | Real | Minor |
| E8 (#10) | Invoice has no `required`; `next_cursor` null vs absent is undefined | Real | |
| E9 (#11) | Default for an omitted due_on is undocumented | Real | Minor |
| E10 (#13) | No 403/429/Retry-After anywhere; no ETag on getInvoice | Real | Generic but true |
| E11 (#13) | "plain `http` bearer has no place for scopes", so an `x-scope` extension is needed | Exaggerated | The concern (no documented permissions) is real, but OAS 3.1+ lets the security requirement array list role names for any scheme type, so no extension is needed |
| E12 (#14) | Path `id` and Problem fields have no descriptions; the lifecycle is documented nowhere | Real | Minor |
| E13 (#8) | listInvoices should "describe the default ordering" | False positive | Its description already says "newest first" (cursor lifetime is a fair minor point) |

Also checked and accurate: OAS 3.2 native `query` is used correctly; Customer is the only unresolved ref; voidInvoice is the only secured operation with neither 401 nor 403; the counts of 0/2 bodies and 0/6 success responses with examples; 1/2 bodies strict; 2 date fields without a format.

**Totals:** key found 16 of 16, partly 0, missed 0, extra real 11, exaggerated 1, false positives 1, incorrect fixes 0.
