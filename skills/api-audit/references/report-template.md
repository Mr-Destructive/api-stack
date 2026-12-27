# API audit report

## Summary

- **API:** <name, base URL(s), contract location>
- **Scope:** <operation count from spec stats, sample size and how it was chosen, what was probed, what was only read>
- **Graded against:** the `api-design` standard, not the provider's own guidelines
- **Overall:** <one paragraph: how sound, and the one thing to fix first>
- **Top three findings:** <severity, one line each>

## Scorecard

Each row: `pass`, `gap`, `missing`, `ambiguous` or `not checked` (with reason).

| Area | Result | Severity if gap or missing (`-` otherwise) | Evidence |
|---|---|---|---|
| Contract and docs | | | |
| Versioning, naming and methods | | | |
| Data types (dates, money) | | | |
| Errors | | | |
| Lists | | | |
| Caching and concurrency | | | |
| Retries and idempotency | | | |
| Limits | | | |
| Auth | | | |
| Security risks | | | |
| Production behaviour | | | |
| Observability | | | |
| Testing | | | |
| Clients | | | |
| Agent readiness | | | |
| QUERY fit | | | |

## Operations

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| | | | | | | n/a (write) / n/a (session) / keep GET / keep POST (upload or transform) / QUERY / QUERY + keep GET / QUERY blocked by <name> / QUERY (not routed) / keep GET (QUERY not needed) |

## Findings

Standard violations only, most severe first:

- **[standard, severity] <short title>**
  - Area: <scorecard area>
  - Rule: <standard section and the words it uses>
  - Evidence: <request and response snippet, or contract path and line>
  - Inferred: yes / no

## Opinions

Practices the standard doesn't require. Not counted in the scorecard.

- **[opinion, low or medium] <short title>**
  - Why: <one line>
  - Evidence: <request and response snippet, or contract path and line>

## Ambiguous

- **[ambiguous] <short title>**
  - Rules: <the two rules that conflict, or "standard is silent">
  - Evidence: <what you saw>

## Agent readiness

| # | Checklist item | yes / no / n/a / not checked | Note |
|---|---|---|---|

## Insights

- **Strengths:** <what the API does well that others could copy, with evidence>
- **Patterns:** <root causes behind several findings>
- **Surprises:** <behaviour a client wouldn't expect>

## Not checked

- <what, and why>

## Requests sent

One line per method, then the total. Keep this format exactly.

- GET: <n>
- HEAD: <n>
- OPTIONS: <n>
- QUERY: <n> (which routes, and why)
- POST: <n> (which routes, and the docs that say each stores nothing)
- PUT: 0
- PATCH: 0
- DELETE: 0
- No response: <n> (counted above; connection dropped or timed out)
- Total: <n> of <budget>

## Next steps

- <offered, not taken. For contract fixes: operation, change, reason>
