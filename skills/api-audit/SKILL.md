---
name: api-audit
description: Audit an existing REST API against its spec and the api-design standard, by reading the contract and calling the API. Use when asked to audit, review or grade an API, or whether QUERY fits. Read-only.
---

# API audit

Answer three questions, with evidence:

1. **What is the API?** Every operation, whether it reads or writes, and what the contract says.
2. **Does it do what the contract and standard say?** Check by calling it, not only by reading.
3. **Where does it fall short?** Score each area as `pass`, `gap`, `missing`, `ambiguous` or `not checked`.

The standard is the `api-design` skill and its `references/` folder. Read the section you score before you score it. Agent readiness uses `agent-api`.

## Ground rules

- **Read-only on the target.** Never edit the project under audit.
- **Target:** ask for the base URL if it isn't given.
- **Production:** probe only if the user asked for a live audit of that host.
- **Safe to probe:** `GET`, `HEAD`, `OPTIONS`, and `POST` or `QUERY` that the contract or docs describe as read-only. An operation's name alone isn't enough: the docs must say nothing is created, stored or changed (a preview or render that saves nothing counts). Never send a request that makes the server fetch a URL you supply; mark those `not checked`. Invalid bodies to read-only POSTs are fine. With no contract, a route counts as read-only only if the docs say it reads and the code makes no write calls. Say which evidence you used.
- **Writes need approval.** Send them only to a test environment the user approves. Never send `PUT`, `PATCH` or `DELETE` as a probe, not even for a 405 check.
- **Invalid write bodies:** send one only with approval, and only a body the API must reject before writing, such as an unknown field. Otherwise mark the check `not checked`.
- **Credentials:** use a test credential the user gives you. Without one, mark auth-gated checks `not checked` and say why. Don't create accounts or sessions. Treat any response that creates data or sets a session as a write. A session is a cookie or token that authenticates later requests; bot-protection and load-balancer cookies set on every response are not sessions.
- **Fake credentials:** to check the wrong-credential response, send an obviously fake value such as `invalid`. Never write token-shaped strings in the report.
- **GETs with side effects:** skip GET routes the contract documents as creating or ending a session (login, logout) or changing data. Record them as `not checked`.
- **Running a local copy:** copy the project to scratch and run the copy against a test database. Turn off writes into the project folder. Change config in the copy only. Stop the server when done.
- **Request budget:** 50 requests to the API host unless the user sets another number. Every API request counts, including `HEAD` and `OPTIONS`, whatever the provider's own rate limit counts. Spec and docs downloads don't count, even from the same host. Send one request at a time, at least a second apart. Read the rate-limit headers. Stop if you get a 429, or when the provider's remaining quota drops below a tenth, since other clients may share it. Report where you stopped.
- **APIs you don't own:** no credentials unless the user gives you some, so probe unauthenticated responses and mark the rest `not checked`. Never use a personal token you find on the machine.
- Keep secrets out of the report.

## 1. Find the surface

- **OpenAPI:** read the version from `openapi:`, and check the document against that version and the `openapi-docs` rules. Use a validator the user has. If none, run a structural check and say a full lint did not run.
- **No spec file:** if the framework generates it at runtime, fetch it, save a copy in scratch, and lint that. If there is no spec at all, say so. Treat the written docs as the promise, and score `Contract and docs` as `missing`.
- **Normative companion docs:** if the contract names another document as normative, read it. It is contract text.
- **Docs, gateway config, live index:** see `references/discovery.md`.
- **Spec stats:** download the spec once to scratch, following redirects (`curl -L`), and run `python3 scripts/spec_stats.py <spec>` from this skill's folder. It counts operations, missing summaries and descriptions, examples, strict and empty request bodies, error responses and their media types, documented headers, security schemes, and unresolved `$ref`s. Score spec-wide rows from these counts, and put the operation count in the report's Scope line. The script counts what the spec declares, so sanity-check any surprising number against the spec itself. Property-level `example` values don't count as a response example.
- **Large APIs:** with more than 50 operations, probe a sample. Include at least one operation per main group, up to five reads that take a body, and the error paths. Say the sample size and how you chose it in Scope. If every unauthenticated call gets the same response (an edge 401, say), one probe per distinct behaviour is enough. Say that too.
- **Several contracts:** if the provider publishes more than one spec for the same host (per tier, say), audit the one the user named. List the others in Scope. Routes found only in a sibling spec aren't missing.
- **Provider docs:** read the provider's own docs pages where the spec is thin. Link them when you grade a convention.
- **Docs that promise more than the spec:** if the docs describe a feature the spec leaves out (an idempotency header, a rate-limit header), score the feature from the docs and raise a contract finding for the gap. That makes two findings: the convention under its own row, and the missing spec entry under Contract and docs.

Make a table: `method | path | auth | read or write | in contract | evidence`. Routes missing from the contract, and contract routes that 404, are findings. If sources disagree, the disagreement is the finding.

## 2. Probe

For each operation:

- **Happy path:** the documented status, content type and body.
- **Conformance:** responses match the contract. Undocumented responses are findings. Responses you can't trigger go in `not checked`.
- **Errors:** missing field, wrong type, unknown field, unknown route, wrong method (for 405, send `QUERY` to a GET-only read route). For oversized bodies, find the limit first. If you can't, mark `not checked`.
- **Auth:** no credentials, a wrong scope, another caller's resource (only with two test credentials).
- **Lists:** paging, default and maximum size, sort allowlist.
- **Headers:** `Cache-Control`, `ETag`, `Allow` on 405, request id, rate-limit headers, and `Vary` where a request header changes the response.
- **HEAD:** on GET routes, the same headers and no body.
- **Edge blocks:** if a layer in front of the API rejects a method (an HTML 403 for QUERY, say), record that the edge blocked it, and mark the route's 405 check `not checked`. Send no more QUERY probes after that.
- **Auth first:** if the API answers 401 before checking the route or method and you have no credential, skip the 405 check and mark it `not checked`.
- **CORS:** an `OPTIONS` preflight. If CORS isn't configured, use a made-up origin and record the result.
- **Discovery:** the root index, docs links, and any legacy paths listed. Record 404s too.

A missing feature is a result. Record it. Don't skip it.

## 3. Score

Each row of the scorecard in `references/report-template.md` gets one result. `not checked` needs a reason, and it is not a fail.

Every finding has two labels. **Kind** and **severity** are separate, and only standard violations count toward the scorecard.

**Kind:**

- **standard:** the rule is written in the `api-design` references. Quote it.
- **opinion:** a recommended practice the standard doesn't require, or a judgment call. Examples: 404 rather than 403 for another caller's resource, or an idempotency key on every state-changing POST (the standard asks for it on creating POSTs; the `agent-api` checklist asks for more, and that is scored under Agent readiness, not as a violation). Report opinions in their own section. Don't count them as violations.

**Severity** (standard violations only, from the wording):

- **high:** strong wording ("must", "never", "every", "always", "all", "only", or a flat rule) **and** a real impact on security, data, money or availability. Money impact means a wrong amount can be charged, paid or stored; display-only prices are not. A missing body cap, an unbounded list, a missing auth check, or a cross-user leak is high.
- **medium:** strong wording with no such impact (a missing `Cache-Control` on a static route, a missing route index), or "should", "prefer", "by default", or a rule with a stated exception.
- **low:** style, naming, and status-code choices with no security or data impact. A 400 where the standard says 422 is low.
- **ambiguous:** the standard is silent, or two rules conflict. Name both. Ambiguous items aren't violations.

Opinions get a severity of low or medium, and the label `opinion`. Strong wording without impact starts at medium, not high. Naming and status-code choices are low even when the wording is strong. Impact can move a finding one level up or down from its wording, also after the convention rule below (for example, a wrong status code that triggers harmful retries). Say why. A row's severity is the highest of its findings. Quote the wording you matched. Don't invent a rule.

Judgment cases:

- **Public by design:** if the contract or docs say the API is public, score auth as `pass` or `ambiguous`. Don't raise a finding per public route.
- **Declared but not enforced:** if the contract declares auth but the server serves the route without it, that's high, unless the docs say the API is a demo. Then score it `gap` at medium, and say so in the summary.
- **Where auth codes go:** a wrong status for missing or bad credentials is scored under Errors. The Auth row covers who can call what. A route with optional auth (`security: [{}]`) counts as public-capable.
- **Rows you can't see from outside:** for an API you don't own, score Clients from the provider's official SDKs or CLIs if they're public. Score Testing and Production behaviour from public evidence (status page, changelog, conformance suite), otherwise `not checked: no access`.
- **No auth and no statement either way:** score auth as `ambiguous`. Say what would settle it. Make any finding conditional and state the condition.
- **Two valid codes:** if the standard names only one, the other is low.
- **Deliberate deviation:** a project's own normative document may choose differently. That's a finding only if the reason isn't written down.
- **Rule written for a bigger system:** apply it as written, and note in the summary that it was meant for a larger system.
- **Documented alternative convention:** a provider may use its own consistent, documented convention instead of the standard's choice, such as its own error envelope or `X-RateLimit-*` headers. Score the row `gap` with medium severity, unless the difference hurts security, data or money. This overrides the wording rule. A convention counts only if the provider's docs describe it and the API applies it consistently. Link the docs. Otherwise score by wording and impact.

## 4. QUERY fit

For reads that take a body, and for GETs whose parameters encode nested structures (such as `deepObject`). It is one row in the scorecard. If there are none, score the row `pass` and say why. Ask in order (full rules: the QUERY reference in the `api-design` skill):

1. Does it change state? If yes, not QUERY.
2. Is the input large or structured? Flat values and short lists that fit cleanly in a GET URL mean GET wins. Nested objects and maps keyed by input don't fit.
3. Would GET hurt, through URL length or sensitive values in logs?
4. Is the only alternative POST-as-read?
5. Does every layer pass QUERY? Check CORS and anything in front of the API.

Verdicts: `n/a (write)` for PUT, PATCH, DELETE and writing POSTs, `keep GET`, `keep POST (write)`, `keep POST (upload or transform)` for read-only POSTs whose input is a file or whose output isn't a representation of a resource, `QUERY`, `QUERY + keep GET`, `QUERY blocked by <blocker>`, `QUERY (not routed)`, or `keep GET (QUERY not needed)` for a route that accepts QUERY although its input fits a GET URL cleanly. Use `not routed` when the body fits QUERY but the route doesn't accept it yet. The existing POST stays as an alias during migration.

A POST used to read a resource breaks the method rule in the conventions ("POST creates or triggers"), so it is a standard finding, medium. POSTs with the `keep POST (upload or transform)` verdict are not findings. Which method should replace it is the QUERY fit verdict.

Send QUERY for three reasons only: once per audit for the 405 check (section 2); once for each route that passes steps 1 to 4 but doesn't accept QUERY yet (at most three; mark the rest inferred); and, on routes that already accept QUERY, the full test list from the QUERY reference on one route (happy path, missing type 400, malformed 400, 415, 422, 304, CORS, and the `Content-Location` GET twin), plus one happy-path QUERY on up to two others. For other routes, record the verdict without a probe. Most routes stay as they are.

## 5. Agent readiness

Score the checklist in `agent-api`. All items yes is pass, some no is gap, none yes is missing. A no counts as yes only when the provider's docs give the reason, not when you infer one. An item that doesn't apply counts as yes (mark it `n/a`). Leave `not checked` items out of the count, and say how many there were. "Blocks" means an agent can't finish the task without a workaround. Agent evals are not one of the 14 items. An item that bundles two features is yes only if both are present; say which one is missing. For the correlation id item, an API that sends its own id but ignores the client's gets a no. List every item in the report's Agent readiness table. Items needing writes or real data are `not checked`, with the reason. Severity is medium, unless the item blocks a read or write.

## 6. Report

Return the report in chat using `references/report-template.md`. Standard violations go in Findings, everything else in Opinions or Ambiguous. Write a file only if asked, and then put the full report in the file and reply with its path. Say in the summary that the grade is against the `api-design` standard, not the provider's own guidelines. Next steps are offered, not taken. For contract fixes, give the operation, the change and the reason, so `openapi-docs` can apply them. Mark anything inferred.

## Rules

- Every finding cites evidence: a request and response, or a contract path and line.
- A missing feature is a finding, not a skipped check.
- Say no to QUERY when the evidence says no.
- Keep the report about the API.
