# API audit report

## Summary

- **API:** <name, base URL(s), contract location>
- **Scope:** <what was probed, and what was read>

- **Overall:** <one paragraph: how sound, and the one thing to fix first>
- **Top three findings:** <severity, one line each>

## Scorecard

| Area | Result | Severity if gap or missing | Evidence |
|---|---|---|---|
| Contract and docs | pass / gap / missing / ambiguous | | |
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

## Routes

| Method | Path | Auth | Reads / writes | In contract | Evidence | QUERY verdict |
|---|---|---|---|---|---|---|
| | | | | | | keep GET / keep POST / QUERY / QUERY + GET / blocked by <name> |

## Findings

For each finding:

- **[severity] <short title>**
  - Area: <scorecard area>
  - Rule: <standard section and the words it uses>
  - Evidence: <file:line, or request and response snippet>
  - Inferred: yes / no

## Not checked

- <what, and why>

## Next step

- <offered, not taken>
