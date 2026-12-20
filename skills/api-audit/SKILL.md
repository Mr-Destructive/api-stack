---
name: api-audit
description: Audit an existing REST or HTTP API against its OpenAPI spec, docs and live behaviour. Use when asked to audit, review, grade or check an API, its endpoints, or whether the QUERY method fits. Read-only.
---

# API audit

Answer three questions, with evidence:

1. **What is the API?** Every operation, whether it reads or writes, and what the contract says about it.
2. **Does it do what the contract and the standard say?** Check by calling it, not only by reading.
3. **Where does it fall short?** Score each area as `pass`, `gap` or `missing`.

The standard is the `api-design` skill: its `conventions.md`, `security.md`, `production.md` and `query-method.md` in `references/`. Read the section you are scoring before you score it. Agent readiness uses the `agent-api` skill.

## Ground rules

- **Read-only.** Don't change code, config or data.
- **Target:** ask for the base URL if it isn't given. For production, only probe if the user asked for a live audit of that host.
- **Safe to probe:** `GET`, `HEAD`, `OPTIONS`, and `POST` or `QUERY` on routes that are read-only.
- **Writes need a yes.** `POST`, `PUT`, `PATCH` and `DELETE` that change state only run in a test environment the user approves. Never send `PUT`, `PATCH` or `DELETE` as a probe, not even for a 405 check.
- Keep secrets out of the report. Say "the test token".

## 1. Find the surface

Start with the contract (OpenAPI or similar). Then check the docs and live responses against it. If there is an OpenAPI file, read its version from the top-level `openapi` field and check the document against that version of the OpenAPI specification. Use the `openapi-docs` skill for quality rules, and a validator the user already has.

Code is evidence, not the contract. Use it only when no contract exists, or to explain a route. See `references/discovery.md`.

Make a table: `method | path | auth | read or write | in contract? | evidence`. A route missing from the contract, or a contract route that returns 404, is a finding.

## 2. Probe

For each operation:

- **Happy path:** the documented status, content type and body.
- **Conformance:** each response matches what the contract says. Undocumented responses are findings. Responses you can't trigger go in "Not checked".
- **Errors:** missing field, wrong type, unknown field, oversized body, unknown route, wrong method (use `QUERY` on a GET-only route for the 405 check).
- **Auth:** no credentials, wrong scope, another caller's resource.
- **Lists:** paging, default and max page size, sort allowlist.
- **Headers:** `Cache-Control`, `ETag`, `Allow` on 405, request id, rate-limit headers.
- **CORS:** a preflight. If CORS isn't set up, use a made-up origin and record what comes back.
- **`Accept`:** if a path returns different types, request each and check `Vary`.

If a feature is missing, record that as the result. Don't skip the check.

## 3. Score

Score each row of the scorecard in `references/report-template.md`. Each row maps to a section of the standard. Each row gets `pass`, `gap`, `missing` or `ambiguous`.

Severity comes from the standard's wording:

- **high:** "must", "never", "every", "always", "all", "only", or a flat rule with no exceptions.
- **medium:** "should", "prefer", "by default", or a rule with a stated exception.
- **low:** examples or style.
- **ambiguous:** the standard is silent, or two rules conflict. Name both.

Quote the wording you matched. Don't invent a rule to fit the API.

A few cases need judgment:

- **Public by design:** if the docs say the API is public, score auth as pass or ambiguous. Don't raise a finding for every public route.
- **Two valid error codes:** if the standard names only one, don't call the other a finding.

## 4. QUERY fit

Only for read operations that take a body. It's one row in the scorecard, not the point of the audit.

Ask in order:

1. Does it change state? If yes, not QUERY.
2. Is the input large or structured? If flat values and short lists fit in a GET URL cleanly, GET wins.
3. Would GET hurt? (URL length, sensitive values in logs.)
4. Is the only alternative POST-as-read?
5. Does every layer pass QUERY? Check the CORS preflight and anything in front of the API.

Verdicts: `keep GET`, `keep POST (write)`, `QUERY`, `QUERY + keep GET`, or `QUERY blocked by <named blocker>`.

Most routes stay as they are. Say "no" when the evidence says no. Probe QUERY only on routes that pass steps 1 to 4.

## 5. Agent readiness

Score it with the `agent-api` checklist. If an item needs writes or real data to test, mark it "not checked" and give the reason.

## 6. Report

Return it in chat unless the user asks for a file, using `references/report-template.md`. For contract fixes in the next steps, list the operation, the change and the reason, so `openapi-docs` can apply them. Mark anything inferred.
