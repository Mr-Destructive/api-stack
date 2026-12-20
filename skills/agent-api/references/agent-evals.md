# Agent evals: does an agent actually use your API correctly?

Most API reviews check the endpoints. Almost none check whether an agent can finish a real job with them. That gap is the most useful thing to close. gstack, the coding-agent project by Garry Tan, measures its own skills against a plain baseline and deletes the ones that don't win; the same discipline fits APIs and MCP tools.

I did not find a widely adopted benchmark for "agent uses this API" in the sources I checked. This is a method to run yourself.

## What to measure

For each task in the suite:

| Measure | Why |
|---|---|
| **Task success**, judged by the **end state** of the system, not the agent's reply | An agent can say "done" and be wrong. Check the data. |
| **Wrong writes** (count, must be zero for protected cases) | The worst failure. Track it separately from success. |
| **Calls made**, and **calls per success** | Shows chaining cost and whether composite operations help. |
| **Retries and duplicate writes** | Shows whether idempotency and `retryable` work. |
| **Tokens used per task** | The context budget is a real limit. |
| **Recovered errors** | Did the agent follow `next_step` and finish, or give up? |

Run each measure with at least two models if you can. Results vary by model; a surface that works for one can fail for another.

## Building the task suite

- **20 to 50 tasks** to start. Write them from real support tickets, real logs, and the jobs people actually ask for.
- Each task has: a **starting state** (seed data), the **goal in plain words**, and a **checker** that reads the end state and returns pass or fail.
- Include **trap tasks**: ambiguous names, two customers with similar names, a request that should be refused, a retry after a timeout, a destructive action that needs confirmation. These show whether the surface is safe, not just whether it works on easy cases.
- Include a few tasks that **should fail** cleanly, for example an out-of-stock order. The right answer is the honest error and no write.
- Keep the suite in the repository, versioned with the API.

## Running it

1. Start the API with seed data, in a test environment. Never point evals at production data.
2. Give the agent **only** the surface it would really get: the MCP tools or the OpenAPI-based tool list, with the same descriptions, and nothing else.
3. Allow a fixed step budget (for example 15 calls) and a fixed token budget. Stop and record a failure when either runs out.
4. After each run, call the checker. Record the measures above, plus the request ids of every write.
5. Repeat each task several times (three is a sensible minimum), because agent runs are not deterministic.

## Comparing versions

Use the same suite to compare:

- the current surface against a version with fewer tools
- old descriptions against rewritten ones
- a flat list of endpoints against composite operations

Change one thing at a time. Keep a baseline. A change "wins" only if success goes up, wrong writes stay at zero, and cost doesn't rise without reason. If a change doesn't win, delete it, the way gstack cut its losing skills.

## Making it a gate

- Run the suite in CI on every change to descriptions, schemas, tools or error messages.
- **Fail the build** if wrong writes rise above zero, or task success drops below the agreed line. Set the line from your first baseline run, not from a number you wish for.
- Run it again against the deployed environment after release, with the same caution about production data as the contract suite (`api-design`, references/production.md).

## Common findings

- An operation's description didn't say it was a write, so agents used it to "check".
- Two operations with near-identical names were confused. Rename one.
- An error said "invalid input" with no field name, so the agent guessed and retried the same bad value.
- A list had no stable order, so the agent paged past items.
- A tool took an opaque id the agent had no way to find. Add a lookup by name.
