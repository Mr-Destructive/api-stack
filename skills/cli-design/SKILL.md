---
name: cli-design
description: "Design or review command-line tools that wrap an API for people, scripts and AI agents: resource-based commands, machine-readable output, a schema command that describes every command, declared effects, dry runs, stable exit codes and safe terminal output. Use when building a CLI for an API, adding commands, or deciding how a CLI should relate to OpenAPI, HCLI or the CLI Agent Spec."
---

# CLI design for an API

A CLI for an API is a **thin client**. It holds no business logic. It turns arguments into an API call, and turns the response into text for a person or JSON for a script or an agent. If the CLI does something the API can't, fix the API first.

Plain rules, in priority order: **the output is data, the errors are data, and the tool describes itself.**

## Shape of the commands

- **Resource first:** `tool orders list`, `tool orders get ord_123`, `tool orders create --file -`, `tool runs cancel run_9`.
- **Group names match the API's resource names.** `tool orders` maps to `/v1/orders`. Use the API's form everywhere, so a name means the same thing in both places.
- **One command per operation** in the contract, grouped by tag. If the contract is good (see `openapi-docs`), generate the command list from it. A missing command then shows up as a build failure.
- **Flags for simple values, a file or stdin for structured input.** `--file -` reads JSON from stdin. Don't make people type nested JSON into a flag.
- **Same name for the same field everywhere.** If the API says `customer_id`, the flag is `--customer-id`, not `--customer` in one command and `--cust` in another.
- **`--help` with two real examples** per command. Shell completions. Respect `NO_COLOR`.

## Output

- **`--json` on every command.** Valid JSON on stdout, nothing else on stdout.
- **Streams use NDJSON** (one JSON object per line), for example `tool runs events run_9 --json`.
- **Human output on a terminal:** a readable table. **Piped output without `--json`:** tab-separated rows, no colour, no decoration.
- **stdout is data. stderr is messages.** Progress, warnings and hints go to stderr so they never break a pipe.
- **Server text is untrusted.** Strip terminal control sequences (ESC, C0 and C1 controls except newline and tab) before printing anything the server sent, including OSC 52 clipboard writes and OSC 8 links.

## The schema command

This is the most useful thing for agents. Add a command that prints the whole surface as data:

```
tool schema --json
```

For each command it lists:

- its name, one-line description and when-to-use notes (the same text as the OpenAPI description)
- its arguments and flags, with types, required or optional, allowed values and defaults
- its **effect**: `read`, `write` or `destructive`
- whether it is **idempotent** (safe to run twice)
- its output shape, or a link to the output schema

Put `schema_version` at the top of the output. Bump it on any breaking change. Generate the content from the OpenAPI document, so the CLI and the API can't disagree.

## Effects and confirmation

- **Declare the effect** of every command (read, write, destructive). It goes in the schema and in `--help`.
- **Destructive commands** need an explicit `--yes`, or an interactive confirmation when a person is at a terminal. With no terminal and no `--yes`, **fail immediately** with a clear message and a distinct exit code. Never prompt and hang in a script.
- **Writes the API can preview get `--dry-run`.** It shows what would change and changes nothing. If the API can't preview a write, don't add `--dry-run`. Say in `--help` and the schema that the command has no preview.
- **Make re-runs safe.** Writes send an `Idempotency-Key`, generated once per intended action and printed, so a retry can reuse it.

## Exit codes

Document them, keep them distinct, and print them in `--help` or the docs. Map each HTTP status to one code, and document the mapping.

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | Error the caller can't fix by changing input (server error, unexpected failure) |
| 2 | Usage error (wrong flags or arguments) |
| 3 | Not found |
| 4 | Rejected by the API (409 conflict, 412 precondition failed, 422 invalid), or temporarily unavailable (429, 503). A wait may help for 429 and 503 only. |
| 5 | Network failure |
| 130 | Interrupted (Ctrl+C) |

**Ctrl+C on a long operation cancels the server-side work by default.** A `--detach` flag may leave the job running. It must appear in `--help` and in the schema. It is the only exception.

## Errors

- With `--json`, errors are the same problem document the API returns (`application/problem+json`), printed to stdout, with the matching exit code.
- Without `--json`, print one human sentence on stderr that says what to do next, not a stack trace. "Order ord_123 not found. Check the id with `tool orders list`."
- Show `request_id` on every error so support can find the log line.

## Configuration and secrets

- **Precedence:** flag, then environment variable, then config file in the platform config directory.
- **A base-URL variable** lets people point the tool at a local server.
- **Never pass secrets as arguments.** They show up in shell history and process lists. Read them from an environment variable, or from a private file.
- **Credential files are private:** mode 0600, written to a temp file, synced, then renamed into place.
- **Don't send credentials across redirects** to another origin. Open only `http` and `https` URLs in a browser.

## Long operations

- `tool runs wait run_9` blocks until done, with progress on stderr.
- `tool runs events run_9 --json` streams NDJSON events, and resumes from the last event id if it is interrupted.
- A non-interactive caller can poll with `tool runs get run_9 --json` and read the status field. Document the statuses.

## Related formats

HCLI (an expired IETF individual draft) and the CLI Agent Spec and clispec (community guides) are idea sources, not contracts. Keep OpenAPI as the source of truth, use the schema command for discovery, and follow clispec's principles for behaviour: structured output, stdout and stderr kept apart, and declared effects.

## Checklist

- [ ] Every command maps to one API operation and holds no business logic.
- [ ] `--json` on every command; stdout is data only; stderr is messages.
- [ ] `tool schema --json` lists every command with its effect, arguments, idempotency and `schema_version`.
- [ ] Destructive commands need `--yes`; with no terminal and no `--yes`, the command fails fast.
- [ ] Exit codes are documented, distinct, and mapped from HTTP status.
- [ ] Server text is stripped of control sequences before printing.
- [ ] No secret is ever a command-line argument; credential files are 0600.
- [ ] Ctrl+C cancels server-side work for long operations; `--detach` is documented if it exists.
- [ ] Tested against production with the same contract suite as the API (see `api-design`).
