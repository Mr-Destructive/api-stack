# Judge: docs-seeded review

Spec: `evals/skills/docs/seeded-invoices.json`. Key: `evals/skills/docs/seeded-invoices.key.json`. I checked every claim below against the spec. I also checked the review's structural numbers (1 missing operationId, 1 broken $ref, 1 of 2 bodies strict, 0 examples, 1 secured op without 401/403, 1 non-Problem error, 2 date fields without a format, 2 float money fields), and all of them are correct.

## Key defects

| Key | Verdict | Review item | Fix |
|---|---|---|---|
| D1 createInvoice has no operationId | Found | #4 | Correct (`operationId: createInvoice`) |
| D2 status says comma-separated, but the default is form/explode=true | Found | #7 | Correct (`style: form, explode: false`) |
| D3 InvoiceCreate has no additionalProperties:false | Found | #9 | Correct |
| D4 amount is a float | Found | #2 | Correct (integer minor units, minimum 0) |
| D5 due_on has no format: date | Found | #9 (both schemas) | Correct |
| D6 voidInvoice documents no 401/403 | Found | #6 | Correct (add 401, 403) |
| D7 POST 422 uses an inline {msg} body | Found | #4 | Correct (point it at the shared Problem) |
| D8 QUERY description and missing 400/415 | Found | #5 (names listInvoices as the GET twin, application/json, the 400/415/422 split, missing responses) | Correct |
| D9 broken ref to Customer | Found | #1 | Correct (use Invoice or a SendJob schema) |
| D10 POST has no Idempotency-Key | Found | #4 | Correct |
| D11 201 has no Location | Found | #4 | Correct |
| D12 limit says 100 but maximum is 500 | Found | #7 | Correct (align them) |
| D13 status values are prose, not an enum | Found | #8 (plus both filter inputs) | Correct (shared InvoiceStatus enum) |
| D14 no examples | Found | #10 | Correct |
| D15 sendInvoice is not retry-safe | Found | #3 | Correct (Idempotency-Key plus a retry statement) |
| D16 search amount is integer, Invoice.amount is number | Found | #2 | Correct (same unit in search) |

## Review items not in the key

| Review item | Claim | Verdict | Note |
|---|---|---|---|
| #2 | "in USD" contradicts the `currency` field | Real | |
| #3 | send doesn't say which states are allowed, and has no 409/403/429 | Real | The "no 422" part is weak because send has no request body. Minor. |
| #4 | create description doesn't say whether a retry is safe or when not to use it | Real | Minor |
| #5 | QUERY returns next_cursor, but InvoiceSearch is closed and has no cursor/limit, so a client can't get page 2 | Real | Strong catch |
| #5 | no Accept-Query header | Real | |
| #6 | DELETE used for a state change; the state after the call, the allowed states and the 409 are undocumented | Real | |
| #6, #14 | no ETag/If-Match concurrency control | Exaggerated | A fair suggestion, but speculative for this contract. It isn't a defect at the level of the others. |
| #9 | customer_id has no description; what an absent due_on means isn't stated | Real | Minor |
| #11 | Problem has no field-level errors; the shared response description is just "Error."; no 429 or Retry-After | Real | |
| #12 | no scopes; reads and irreversible writes look the same | Real | The claim that roles are allowed for http bearer is correct (3.1+). |
| #13 | Invoice and InvoicePage mark nothing required; "null means last page" isn't stated | Real | |
| #15 | path `id` has no description or format | Real | Minor |
| #15 | listInvoices "doesn't say when not to use" | False positive | Its description already says "Use searchInvoices for complex filters." |
| #15 | no customer_id filter | Exaggerated | A feature request, not a contract defect |
| #15 | info.description is one line | Real | Minor |

key found 16 of 16, partly 0, missed 0, extra real 12, exaggerated 2, false positives 1, incorrect fixes 0
