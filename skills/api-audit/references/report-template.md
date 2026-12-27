# API audit report

## Summary

- **API:** <name, base URL(s), contract location>
- **Scope:** <operation count from spec stats, sample size and how it was chosen, what was probed, what was only read>
- **Graded against:** the `api-design` standard, not the provider's own guidelines
- **Overall:** <one paragraph: how sound, and the one thing to fix first>
- **Top three findings:** <severity, one line each>

## Scorecard

Each row: `pass`, `gap`, `missing`, `ambiguous` or `not checked` (with reason).

| Area | Result | Severity if gap or missing | Evidence |
|---|---|---|---|
| Contract and docs | | | |
| Versioning and naming | | | |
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
| | | | | | | keep GET / keep POST / QUERY / QUERY + keep GET / blocked by <name> |

## Findings

For each finding:

- **[standard or opinion, severity] <short title>**
  - Area: <scorecard area>
  - Rule: <standard section and the words it uses>
  - Evidence: <request and response snippet, or contract path and line>
  - Inferred: yes / no

## Not checked

- <what, and why>

## Requests sent

- GET: <count>
- HEAD: <count>
- OPTIONS: <count>
- QUERY: <count>, with which routes
- POST / PUT / PATCH / DELETE: <count, and whether any were approved>

## Next steps

- <offered, not taken. For contract fixes: operation, change, reason>
