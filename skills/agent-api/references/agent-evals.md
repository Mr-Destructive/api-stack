# Agent evals: can an agent finish real jobs with this API?

Most API reviews check endpoints. Few check whether an agent can finish a real job with them. That is the most useful check to add.

## What to measure

| Measure | Why |
|---|---|
| **Task success**, judged by the end state of the data, not the agent's reply | An agent can say "done" and be wrong. |
| **Wrong writes**, which must be zero for protected cases | The worst failure. Track it separately. |
| **Calls per task**, and calls per success | Shows chaining cost, and whether composite operations help. |
| **Retries and duplicate writes** | Shows whether idempotency and `retryable` work. |
| **Tokens per task** | The context budget is a real limit. |
| **Recovered errors** | Did the agent follow `next_step` and finish? |

Run each measure with at least two models if you can. Results vary by model.

## Building the suite

- Start with 20 to 50 tasks, written from real tickets, logs and the jobs people actually ask for.
- Each task has a starting state (seed data), a goal in plain words, and a checker that reads the end state and returns pass or fail.
- Include trap tasks: ambiguous names, similar customers, a request that should be refused, a retry after a timeout, and a destructive action that needs confirmation.
- Include tasks that should fail cleanly, such as an out-of-stock order. The right answer is the honest error and no write.
- Keep the suite in the repository, versioned with the API.

## Running it

1. Start the API with seed data in a test environment. Never use production data.
2. Give the agent only the surface it would really get: the same tool descriptions, nothing else.
3. Set a step budget and a token budget. Record a failure when either runs out.
4. After each run, call the checker. Record the measures, and the request id of every write.
5. Repeat each task at least three times. Agent runs aren't deterministic.

## Comparing versions

Use the same suite to compare: the current surface against one with fewer tools, old descriptions against rewritten ones, and flat endpoints against composite operations. Change one thing at a time. A change wins only if success rises, wrong writes stay at zero, and cost doesn't rise without reason. If it doesn't win, remove it.

## Making it a gate

- Run the suite in CI on every change to descriptions, schemas, tools or error messages.
- Fail the build if wrong writes rise above zero, or success drops below a line. Set the line from your first baseline run.
- Run it again against the deployed service after each release.

## Common findings

- An operation's description didn't say it was a write, so the agent used it to "check".
- Two operations had near-identical names. Rename one.
- An error said "invalid input" with no field name, so the agent retried the same bad value.
- A list had no stable order, so the agent paged past items.
- A tool needed an opaque id the agent couldn't find. Add a lookup by name.
