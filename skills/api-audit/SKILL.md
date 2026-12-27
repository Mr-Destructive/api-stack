---
name: api-audit
description: Audit an existing REST API against its spec and the api-design standard, by reading the contract and calling the API. Use when asked to audit, review or grade an API, or whether QUERY fits. Read-only.
---

# API audit

Answer four questions, with evidence:

1. **What is the API?** Every operation, whether it reads or writes, and what the contract says.
2. **Does it do what the contract and standard say?** Check by calling it, not only by reading.
3. **Where does it fall short?** Score each area as `pass`, `gap`, `missing`, `ambiguous` or `not checked`.
4. **What does it teach?** Strengths worth copying, patterns behind the findings, and surprises.

The standard is the `api-design` skill's references, plus the `openapi-docs` rules for the Contract and docs row. Read the section you score before you score it. Agent readiness uses `agent-api`. Edge cases and judgment calls are in `references/rules.md`. How to go deep is in `references/explore.md`. Read both before you probe.

## Ground rules

- **Read-only on the target.** Never edit the project under audit.
- **Target:** ask for the base URL if it isn't given. Probe production only if the user asked for a live audit of that host.
- **Safe to probe:** `GET`, `HEAD`, `OPTIONS`, and `POST` or `QUERY` that the docs say create, store and change nothing. `references/rules.md` says what counts.
- **Writes:** never send `PUT`, `PATCH` or `DELETE` as a probe. Writes run only in a test environment the user approves.
- **Credentials:** use only a test credential the user gives you, never one you find on the machine. Without one, probe unauthenticated responses and mark auth-gated checks `not checked`.
- **The user's brief wins** where it is narrower than this skill (a smaller budget, fewer methods, fewer exemptions).
- **Budget:** 50 requests to the API unless the user sets another number. Every API request counts, including `HEAD` and `OPTIONS`; spec and docs downloads don't. Send one at a time, at least a second apart. Stop at a 429, or when the provider's remaining quota drops below a tenth. Say where you stopped.
- **Local copies:** copy the project to scratch, run the copy against a test database, change config only in the copy, and stop the server when done.
- Keep secrets and token-shaped strings out of the report.

## 1. Find the surface

- **Contract:** for OpenAPI, read the version from `openapi:` and check the document against that version and the `openapi-docs` rules. Use a validator the user has. If none, run a structural check and say a full lint did not run. For missing, generated, sibling or companion specs, see `references/rules.md`.
- **Spec stats:** download the spec to scratch (`curl -L`) and run `python3 scripts/spec_stats.py <spec>` from this skill's folder. It counts operations, descriptions, examples, request bodies, error responses and media types, documented headers, security schemes, broken refs, paging styles, nested GET parameters, timestamp formats, money-like numbers, secured operations without 401 or 403, 201 creates without `Location`, schema keywords set to null (often a description split by a stray comma), keywords on the wrong type (`minLength` on an array), and date-named fields without a format. Use these counts for spec-wide rows instead of counting by hand, and put the operation count in Scope. Name-based counts (paging style, money fields) are hints: confirm one example before you cite them. A zero can mean nothing was declared: with no security schemes, "secured operations without 401 or 403" is 0 by definition.
- **Sources:** docs, gateway config and the live index are in `references/discovery.md`.
- **Large APIs:** above 50 operations, probe a sample: one operation per main group, up to five reads that take a body, and the error paths. If every unauthenticated call gets the same response, one probe per distinct behaviour is enough. Describe the sample in Scope. The Operations table can list the sample plus counts.

Make a table: `method | path | auth | read or write | in contract | evidence`. Routes missing from the contract, and contract routes that 404, are findings. If sources disagree, the disagreement is the finding.

## 2. Probe and go deep

Spend about half the budget on the checks below, and half on three to five areas you choose for depth, following `references/explore.md`. Run the checks on two or three representative operations, and HEAD, CORS and discovery once per audit, not per operation. When the budget is small, keep the depth. Depth is where the important findings come from: places where the docs, the spec and the server disagree.

For each operation in scope:

- **Happy path:** the documented status, content type and body.
- **Conformance:** responses match the contract. Undocumented responses are findings. Secured operations should document 401 and 403.
- **Errors:** missing field, wrong type, unknown field, unknown route, and a wrong method (send `QUERY` to a GET-only read route for the 405 check). Send an oversized body only when the limit is documented.
- **Auth:** no credentials, a wrong credential (an obviously fake value), and, with test credentials, a wrong scope and another caller's resource.
- **Lists:** paging style, default and maximum size, sort allowlist, and whether the live limits match the docs.
- **Headers:** `Cache-Control`, `ETag`, `Allow` on 405, a request id, rate-limit headers, `Vary` for every request header that changes the response (including `Authorization`, and `Accept-Encoding` on compressed responses), and `Access-Control-Expose-Headers` for headers clients must read.
- **HEAD:** on GET routes, the same status and headers as GET and no body (`Content-Length` is optional). A mismatch is a Contract and docs finding.
- **CORS:** an `OPTIONS` preflight, and CORS headers on error responses too. If CORS isn't configured, use a made-up origin and record the result.
- **Discovery:** the root index, docs links and legacy paths. Record 404s too.

Edge blocks, auth-first APIs, session GETs and URL-fetching POSTs are in `references/rules.md`. A missing feature is a result: record it. Every non-zero problem count from spec stats becomes a finding, an opinion, or a stated reason why not. So does every gap you note in a scorecard row.

## 3. Score

Each row of the scorecard in `references/report-template.md` gets one result. `not checked` needs a reason, and it is not a fail.

Every finding has a **kind** and a **severity**. Only standard violations count toward the scorecard.

- **standard:** the rule is written in the `api-design` references, or in `openapi-docs` for Contract and docs. Quote it, and check what it covers (fields, paths, headers) before you apply it.
- **opinion:** a practice the standard doesn't require, or a judgment call, such as 404 rather than 403 for another caller's resource. Opinions go in their own section, at low or medium.
- **ambiguous:** the standard is silent, or two rules conflict. Name both. Not a violation.

Severity, for standard violations:

- **high:** strong wording ("must", "never", "every", "always", "all", "only", or a flat rule) **and** real impact on security, data, money or availability. Money impact covers amounts a charge, payment or limit acts on (prices that are billed, spend caps, balances, billing records). Reference or display figures aren't money impact, even when stored. A missing body cap, an unbounded list, a missing auth check, or a cross-user leak is high.
- **medium:** strong wording without that impact, or "should", "prefer", "by default", or a rule with a stated exception.
- **low:** naming, style, identifier format and status-code choices with no security or data impact. Other flat rules without impact are medium.

Impact can move a finding one level either way; say why. A finding with security, data or money impact never drops below medium. File a finding under the row whose rule you quote, and mention other rows in its note rather than counting it twice. Resources and methods rules (`201` with `Location`, what each method may do) go under Versioning, naming and methods. When impact depends on something you can't test, score medium and state the condition that would make it high. A row's severity is the highest of the findings filed under it. Quote the wording you matched. Don't invent a rule. Judgment cases are in `references/rules.md`.

## 4. QUERY fit

In scope: reads that take a body, and GETs whose parameters are nested objects, arrays of objects, or maps keyed by input (spec stats lists them). It is one row. If nothing is in scope, score it `pass` and say why. Ask in order (full rules: the QUERY reference in `api-design`):

1. Does it change state? If yes, not QUERY.
2. Is the input large or structured? Flat values and short lists that fit cleanly in a URL mean GET wins. Nested objects and maps keyed by input don't fit.
3. Would GET hurt, through URL length or sensitive values in logs?
4. Is the only alternative POST-as-read, or is an existing GET carrying input that breaks URLs?
5. Does every layer pass QUERY? Check CORS and anything in front of the API.

Verdicts: `n/a (write)` for PUT, PATCH, DELETE and writing POSTs; `n/a (session)` for login and logout GETs; `keep GET`; `GET instead of POST` for a POST-as-read whose input fits a URL; `keep POST (upload or transform)` for read-only POSTs that take a file or don't return a resource; `QUERY`; `QUERY + keep GET`; `QUERY blocked by <blocker>`; `QUERY (not routed)` when the input fits but the route doesn't accept QUERY yet (the POST stays as an alias during migration); `keep GET (QUERY not needed)` when a route accepts QUERY but its input fits a URL.

A POST used to read a resource breaks the method rule ("POST creates or triggers"): a standard finding, medium. Upload-or-transform POSTs are not findings. `keep GET (QUERY not needed)` is an opinion, low.

Send QUERY only: once for the 405 check; once for each route that passes steps 1 to 4 but doesn't accept QUERY (at most three, the rest inferred); and on routes that already accept QUERY, the reference's test list on one route (happy path, missing type 400, malformed 400, 415, 422, 304, CORS, the `Content-Location` GET twin, and 413 when the limit is documented), plus one happy path on up to two others.

## 5. Agent readiness

Score the 14-item checklist in `agent-api` and list every item in the report. Count yes, no, `n/a` and `not checked`. All checked items yes is `pass`, some no is `gap`, none yes is `missing`; `n/a` alone doesn't make a pass. A no counts as yes only when the provider's docs give the reason. Live behaviour beats docs: if any response you saw contradicts the docs, including a feature that is present but wrong, the item is no. On a large API, one exception doesn't sink an item that most routes meet: answer yes and list the exceptions, unless the exception is a core route. A ready-to-use next link counts as a next step, even with page numbers. Only when you have no live evidence at all is it yes, noted "docs only". An item that bundles two features needs both. A documented alternative (`X-RateLimit-*` for `RateLimit-*`) satisfies an item if the docs describe it and the API sends it. For the correlation id, an API that sends its own id but ignores the client's gets a no. Agent evals are not one of the 14. Severity is medium, unless an item stops an agent finishing a task without a workaround.

## 6. Report

Before you write, check your own work: list every status code you observed and check each against the contract; check caching and rate-limit headers across several success routes, not one; reopen the probe or spec entry behind each finding, recompute every number with a script instead of counting by hand, and check each severity against section 3 and each rule against what it covers.

Return the report in chat using `references/report-template.md`, or, if asked for a file, write the full report there and reply with the path. Standard violations go in Findings, everything else in Opinions or Ambiguous. Insights holds strengths, patterns and surprises, each with evidence. Say in the summary that the grade is against the `api-design` standard, not the provider's guidelines. Next steps are offered, not taken. For contract fixes, give the operation, the change and the reason, so `openapi-docs` can apply them. Mark anything inferred.

## Rules

- Every finding cites evidence: a probe number or range (for a pattern across responses), a contract path or JSON pointer, or a spec stats key and its value.
- Say "every" or "none" only when you checked all of them. Otherwise say how many you checked: "in the 12 responses checked".
- Mark inferences everywhere, Insights included.
- A missing feature is a finding, not a skipped check.
- Say no to QUERY when the evidence says no.
- Keep the report about the API.
