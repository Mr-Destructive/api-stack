---
name: cli-design
description: "Design or review command-line tools that wrap an API for people, scripts and AI agents: resource-based commands, machine-readable output, a schema command that describes every command, declared effects, dry runs, stable exit codes and safe terminal output. Use when building a CLI for an API, adding commands, or deciding how a CLI should relate to OpenAPI, HCLI or the CLI Agent Spec."
---

# CLI design for an API

A CLI for an API is a **thin client**. It holds no business logic. It turns arguments into an API call, and turns the response into text for a person or JSON for a script or an agent. If the CLI does something the API can't, fix the API first.

Plain rules, in priority order: **the output is data, the errors are data, and the tool describes itself.**

## Shape of the commands

- **Resource first:** `tool orders list`, `tool orders get ord_123`, `tool orders create --file -`, `tool runs cancel run_9`.
- **One command per operation** in the API contract, grouped by the tag. If the contract is good (see `openapi-docs`), the command list can be generated from it. A missing command then shows up as a build failure.
- **Flags for simple values, a file or stdin for structured input.** `--file -` reads JSON from stdin. `--file order.json` reads it from a file. Don't make people type nested JSON into a flag.
- **Same name for the same thing everywhere.** If the API says `customer_id`, the flag is `--customer-id`, not `--customer` in one command and `--cust` in another.
- **`--help` with two real examples** per command. Shell completions. Respect `NO_COLOR`.

## Output

- **`--json` on every command.** Valid JSON on stdout, nothing else on stdout.
- **Streams use NDJSON** (one JSON object per line), for example `tool runs events run_9 --json`.
- **Human output on a terminal:** a readable table. **Piped output without `--json`:** tab-separated rows, no colour, no decoration.
- **stdout is data. stderr is messages.** Progress, warnings and hints go to stderr so they never break a pipe.
- **Server text is untrusted.** Strip terminal control sequences (ESC, C0 and C1 controls except newline and tab) before printing anything the server sent, including OSC 52 clipboard writes and OSC 8 links.

## Describe the tool to itself: the schema command

This is the single most useful thing for agents. Add a command that prints the whole surface as data:

```
tool schema --json
```

It lists every command, with for each one:

- its name, one-line description and when-to-use notes (the same text as the OpenAPI description)
- its arguments and flags, with types, required or optional, allowed values and defaults
- its **effect**: `read`, `write` or `destructive`
- whether it is **idempotent** (safe to run twice)
- its output shape, or a link to the output schema

An agent calls this once, rather than parsing `--help` text for every command. Keep the schema command's own output stable, and version it. Interop with other formats: see the HCLI and clispec notes below.

## Effects and confirmation

- **Declare the effect** of every command (read, write, destructive). It goes in the schema and in `--help`.
- **Destructive commands** need an explicit `--yes`, or an interactive confirmation when a person is at a terminal. When run without a terminal and without `--yes`, **fail immediately** with a clear message and a distinct exit code. Never prompt and hang in a script.
- **Writes that the API can preview get `--dry-run`.** It shows what would change and changes nothing. Make it the default for bulk or destructive operations if the API supports it.
- **Make re-runs safe.** Writes send an `Idempotency-Key` (generated once per intended action, and printed so a retry can reuse it).

## Exit codes

Document them, keep them distinct, and print them in `--help` or the docs. A suggested set, matching the API conventions:

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | Error the caller can't fix by changing input (server error, unexpected failure) |
| 2 | Usage error (wrong flags or arguments) |
| 3 | Not found |
| 4 | Rejected, or temporarily unavailable (you may retry after a wait) |
| 5 | Network failure |
| 130 | Interrupted (Ctrl+C) |

Ctrl+C on a long operation must **cancel the server-side work**, not only stop the local process. Make it a documented, explicit cancel call.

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

## HCLI, CLI Agent Spec and clispec: what they are and what to take from them

- **HCLI (Hypertext Command Line Interface)** is `draft-michaud-hcli-00`, an individual IETF Internet-Draft from February 2025. It describes a CLI's commands, options, parameters and how to execute them, using hypermedia links and forms with ALPS semantics, so that a CLI can be built from what the API serves. Its goal is a bridge between REST and Unix pipes. **Status:** an informational individual draft that **expired in August 2025**. It is not agent-specific and I found no major adopter. Treat it as an idea source, not a dependency.
- **CLI Agent Spec** (cli-agent-spec.github.io) and **clispec** (clispec.dev, github.com/rvben/clispec) are newer, community-written guides for CLIs that humans, scripts and agents all use. clispec's principles overlap with this skill: structured output, schema introspection, stdout and stderr kept apart, and declared effects and output cardinality.

**Recommendation:**

1. Keep **OpenAPI as the single source of truth**. Don't make HCLI the contract.
2. Generate the **schema command's output** from OpenAPI, so the CLI and the API can't disagree.
3. Borrow HCLI's one good idea: the tool's surface is **data**, and the API can describe it. If you want that, serve the same command description from a stable path (for example `/v1/cli.json`, as a suggestion) and have the CLI read it. Keep it optional; the CLI must still work offline with a bundled copy.
4. Revisit HCLI only if the IETF work is revived or a real client ecosystem appears.

Short answer to "is HCLI the right spec for CLI plus API design?": **it is the closest spec to the idea, but it's expired and not agent-focused. Use OpenAPI for the contract, the schema command for discovery, and the clispec principles for behaviour.**

## Checklist

- [ ] Every command maps to one API operation and holds no business logic.
- [ ] `--json` on every command; stdout is data only; stderr is messages.
- [ ] `tool schema --json` lists every command with its effect, arguments and idempotency.
- [ ] Destructive commands need `--yes`; with no terminal and no `--yes`, the command fails fast.
- [ ] Exit codes are documented and distinct.
- [ ] Server text is stripped of control sequences before printing.
- [ ] No secret is ever a command-line argument; credential files are 0600.
- [ ] Ctrl+C cancels server-side work for long operations.
- [ ] Tested against production with the same contract suite as the API (see `api-design`).
