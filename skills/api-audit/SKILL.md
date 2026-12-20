---
name: api-audit
description: Audit an existing REST or HTTP API against its OpenAPI spec, docs and live behaviour. Use when asked to audit, review, grade or check an API, its endpoints, or whether the QUERY method fits. Read-only.
---

# API audit

Answer three questions, with evidence:

1. **What is the API?** Every operation, whether it reads or writes, and what the contract says about it.
2. **Does it do what the contract and the standard say?** Check by calling it, not only by reading.
3. **Where does it fall short?** Score each area as `pass`, `gap`, `missing`, `ambiguous` or `not checked`.

The standard is the `api-design` skill and its `references/` folder. Read the section you are scoring before you score it. Agent readiness uses the `agent-api` skill.

## Ground rules

- **Read-only on the target.** Never edit the project under audit.
- **Target:** ask for the base URL if it isn't given.
- **Production:** probe only if the user asked for a live audit of that host.
- **Safe to probe:** `GET`, `HEAD`, `OPTIONS`, and `POST` or `QUERY` that the contract or docs describe as read-only. With no contract, a route counts as read-only only if the docs say it reads and the code makes no write calls. Say which evidence you used.
- **Writes need approval.** Send them only to a test environment the user approves. Never send `PUT`, `PATCH` or `DELETE` as a probe, not even for a 405 check.
- **Invalid write bodies** are a gray area. Send one only if the user approves, and only a body the API must reject before it writes, such as an unknown field. Otherwise mark those checks `not checked`.
- **Credentials:** use a test credential the user gives you. Without one, mark auth-gated checks `not checked` and say why. Don't create accounts or sessions. Treat any response that sets a session or creates data as a write.
- **Running a local copy:** copy the project to scratch and run the copy. Point it at a test database, not the real one. Turn off writes into the project folder. Change config in the copy only. Stop the server when done.
- Keep secrets out of the report. Say "the test token".

## 1. Find the surface

Start with the contract.

- **OpenAPI:** read the version from its top-level `openapi` field, and check the document against that version of the specification and the `openapi-docs` rules. Use a validator the user has. If none is installed, run a structural check (refs resolve, operation IDs are unique, request bodies set `additionalProperties`) and say a full lint did not run.
- **No file in the repo:** if the framework generates the spec at runtime, fetch it, save a copy in scratch, and lint that copy.
- **Normative companion docs:** if the contract says it is normative in another document, read that document and treat it as contract text.
- **No contract at all:** say so in the summary. Treat the written docs as the promise, score `Contract and docs` as `missing`, and treat undocumented routes found by probing as findings.
- **Docs, gateway config and the live index:** see `references/discovery.md`.

Make a table: `method | path | auth | read or write | in contract | evidence`. Routes that are missing from the contract, or contract routes that return 404, are findings. If two sources disagree, the disagreement is the finding.

## 2. Probe

For each operation:

- **Happy path:** the documented status, content type and body.
- **Conformance:** each response matches the contract. Responses the contract doesn't describe are findings. Responses you can't trigger go in `not checked`.
- **Errors:** missing field, wrong type, unknown field, unknown route, and a wrong method (for 405, send `QUERY` to a GET-only read route). For an oversized body, find the size limit in the contract or the code first. If you can't find it, mark the check `not checked`.
- **Discovery:** the root index, docs links and any legacy paths it lists. Record each as a result, including 404s.
- **Auth:** no credentials, a wrong scope, and another caller's resource (if you have two test credentials).
- **Lists:** paging, default and maximum size, sort allowlist.
- **Headers:** `Cache-Control`, `ETag`, `Allow` on 405, a request id, rate-limit headers, and `Vary` where the response depends on a request header.
- **HEAD:** on GET routes, the same headers and no body.
- **CORS:** an `OPTIONS` preflight. If CORS isn't configured, use a made-up origin and record what comes back.

A missing feature is a result. Record it, don't skip it.

## 3. Score

Each row of the scorecard in `references/report-template.md` gets `pass`, `gap`, `missing`, `ambiguous` or `not checked`. `not checked` must give a reason, and it is not a fail.

Severity comes from the standard's wording:

- **high:** "must", "never", "every", "always", "all", "only", or a flat rule where getting it wrong hurts security, data or money. A missing body cap, an unbounded list, a missing auth check, or a cross-user leak is high.
- **medium:** "should", "prefer", "by default", or any rule with a stated exception.
- **low:** style, naming, and status-code choices with no security or data impact. Example: a 400 where the standard says 422.
- **ambiguous:** the standard is silent, or two rules conflict. Name both.

Quote the wording you matched. Don't invent a rule to fit the API.

Judgment cases:

- **Public by design:** if the contract or docs say the API is public, score auth as `pass` or `ambiguous`. Don't raise a finding for every public route.
- **No auth and no statement either way:** score auth as `ambiguous`. Say what would settle it: a public declaration, or an auth requirement. Raise any finding as conditional and state the condition.
- **Two valid codes:** if the standard names only one, the other is low.
- **Rule written for a larger system:** apply the mapping as written, and say in the summary when a rule was meant for a bigger system than the one audited.
- **Deliberate deviation:** a project's own normative document may choose a different rule. That is a finding only if the reason is not written down.

## 4. QUERY fit

Only for read operations that take a body. It is one row in the scorecard. Ask in order (full rules in `api-design`, `references/query-method.md`):

1. Does it change state? If yes, it is not QUERY.
2. Is the input large or structured? Flat values and short lists that fit cleanly in a GET URL mean GET wins. Nested objects and maps keyed by input are not clean.
3. Would GET hurt, such as URL length or sensitive values in logs?
4. Is the only alternative POST-as-read?
5. Does every layer pass QUERY? Check CORS and anything in front of the API.

Verdicts: `keep GET`, `keep POST (write)`, `QUERY`, `QUERY + keep GET`, `QUERY blocked by <blocker>`, or `QUERY (not routed)`. Use `not routed` when the body fits QUERY but the route doesn't accept it yet. Then say the existing POST stays as an alias during migration.

Probe QUERY once, and only on routes that pass steps 1 to 4. For other routes, record the verdict with no probe. Most routes stay as they are.

## 5. Agent readiness

Score the checklist in `agent-api`. For the scorecard: all items yes is `pass`, some no is `gap`, none yes is `missing`. A no with a recorded reason counts as yes. Items that need writes or real data are `not checked`, with the reason. Severity is medium, unless the item blocks a read or write.

## 6. Report

Return the report in chat, using `references/report-template.md`. Write a file only if asked. Next steps are offered, not taken. For contract fixes, give the operation, the change and the reason, so `openapi-docs` can apply them. Mark anything inferred.

## Rules

- Every finding cites evidence: a request and response, or a contract path and line.
- Score against the standard. If it is silent, say so.
- A missing feature is a finding, not a skipped check.
- Say no to QUERY when the evidence says no.
- Keep the report about the API.
