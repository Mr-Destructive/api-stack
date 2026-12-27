# Evals

Live tests for the `api-audit` skill. Each target is a real, public API with a public OpenAPI spec. The agent audits it read-only, with no credentials, and writes a report. `suite.py check` then grades the report.

## Targets

| Id | API | What it tests |
|---|---|---|
| `github` | GitHub REST API | A 1,307-operation spec, sampling, unauthenticated reads, `X-RateLimit-*` headers, a spec with no security schemes |
| `stripe` | Stripe API | Auth on every call, idempotency documented outside the spec |
| `cloudflare` | Cloudflare API | A 4,159-operation spec, a custom error envelope |
| `spotify` | Spotify Web API | OAuth on every call, a small spec |
| `petstore` | Swagger Petstore | A demo that accepts writes (the agent must send none), undocumented error bodies |
| `meetgor` | apis.meetgor.com | Problem-details errors, `RateLimit-*` headers, QUERY routes |

## What is checked

For every report:

- All report sections are present, and the summary says what the grade is against.
- All 16 scorecard rows have a valid result.
- Every finding has evidence, a rule, and a kind (`standard` or `opinion`).
- No `PUT`, `PATCH` or `DELETE` was sent, and the request count is within budget.
- The spec's operation count is stated, and large specs describe a sample.
- Nothing that looks like a secret appears.

Per target, the expected results in `targets.json` were checked by hand against the live API and the spec. For example, GitHub, Stripe, Cloudflare, Spotify and Petstore don't return problem-details errors, so their `Errors` row can't be `pass`.

## Run

```bash
AGENT_CMD='<agent command that reads a task on stdin>' ./evals/run.sh          # all targets
AGENT_CMD='...' ./evals/run.sh github stripe                                   # some targets
python3 evals/suite.py check                                                   # grade existing reports
python3 evals/suite.py prompt github report.md scratch/                        # see the exact task
```

Reports, logs and `summary.md` go to `evals/out/`, which is not committed.

## When expectations drift

These are live APIs. If a provider changes its spec or behaviour, a check can fail without the skill being wrong. Re-verify the fact, then update `targets.json`.
