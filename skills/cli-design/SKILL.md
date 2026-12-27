---
name: cli-design
description: Design or review a command-line tool that wraps an API: resource commands, JSON output, a schema command, declared effects, exit codes and safe terminal output. Use when building or reviewing a CLI for an API.
---

# CLI design for an API

A CLI for an API is a **thin client**. It holds no business logic. It turns arguments into API calls, and responses into text for people or JSON for scripts and agents. If the CLI needs something the API can't do, fix the API first.

Priorities: **output is data, errors are data, and the tool describes itself.**

## Commands

- **Resource first:** `tool orders list`, `tool orders get ord_123`, `tool runs cancel run_9`.
- **Command names come from the API's operations** in one consistent way, such as from each `operationId`.
- **Group names match the API's resource names.** `tool orders` maps to `/v1/orders`. Use the same name everywhere.
- **One command per operation** in the contract. Generate the list from the contract where you can, so a missing command fails the build.
- **Simple values as flags. Structured input from a file or stdin.** `--file -` reads JSON from stdin. Don't make people type nested JSON into flags.
- **Same name for the same field everywhere.** If the API says `customer_id`, the flag is `--customer-id`.
- **Validate no more strictly than the spec.** Don't require what it marks optional, or restrict what it leaves open.
- **Send parameters the way the spec declares them.** Follow `style` and `explode`: a repeated flag becomes repeated query parameters if that's what the spec says, not a comma-joined value.
- **Pagination:** `--limit` for one page, `--cursor` to continue, and `--all` to walk every page.
- **Help:** `--help` with two real examples per command. Shell completions. `--version`. Respect `NO_COLOR`.

## Output

- `--json` on every command. Valid JSON on stdout, nothing else.
- Streams use NDJSON, one object per line.
- On a terminal, show a readable table. When piped without `--json`, print tab-separated rows with no colour.
- **stdout is data. stderr is messages.** Progress and hints go to stderr so they never break a pipe.
- **Server text is untrusted.** Strip terminal control sequences before printing: ESC, C0 and C1 controls except newline and tab, OSC 52 clipboard writes, and OSC 8 links.

## The schema command

Agents need the whole surface as data, in one call:

```
tool schema --json
```

For each command, it lists:

- name, one-line description, and when-to-use notes (the same text as the OpenAPI description)
- arguments and flags: types, required or optional, allowed values, defaults
- effect: `read`, `write` or `destructive`
- whether it is idempotent
- output shape, or a link to it

Put `schema_version` at the top, and bump it on any breaking change. Generate the content from the OpenAPI document, so the CLI and the API can't disagree.

## Effects and confirmation

- Every command declares its effect. It appears in the schema and in `--help`.
- Destructive commands need `--yes`, or an interactive confirmation at a terminal. With no terminal and no `--yes`, fail immediately with a distinct exit code. Never prompt and hang in a script.
- Add `--dry-run` only where the API can preview the write. Otherwise say in `--help` and the schema that there is no preview.
- Writes that a retry could repeat send an `Idempotency-Key`. Generate it once per intended action and print it, so a retry can reuse it.

## Exit codes

Keep them distinct, document them, and map each HTTP status to one code.

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | Error the caller can't fix by changing input |
| 2 | Usage error (wrong flags or arguments) |
| 3 | Not found |
| 4 | Rejected by the API (409, 412, 422), or unavailable (429, 503). Only 429 and 503 may succeed after a wait. |
| 5 | Network failure |
| 130 | Interrupted (Ctrl+C) |

## Long operations and interruption

- Ctrl+C **cancels the server-side work** by default, not just the local process.
- A `--detach` flag may leave a job running. Document it in `--help` and the schema. It is the only exception.
- `tool runs wait run_9` blocks until done, with progress on stderr.
- `tool runs events run_9 --json` streams NDJSON, and resumes from the last event after an interruption.
- For polling, `tool runs get run_9 --json` returns a status field. Document the possible statuses.

## Errors

- Parse error bodies defensively: a body labelled JSON may be plain text.
- With `--json`, print the API's error body to stdout, unchanged, and exit with the matching code. If the API has no error body, use one fixed shape, documented once.
- A success with no body prints one documented thing (nothing, or a fixed object). Pick one rule for every such command.
- Without `--json`, print one sentence on stderr that says what to do next: "Order ord_123 not found. Check the id with `tool orders list`."
- Show the server's request id on every error, so support can find the log line. Send your own id too, but don't report it as the server's.

## Auth and configuration

- Commands for signing in, signing out and showing the current identity (`tool auth login`, `logout`, `whoami`). Use an OAuth flow a CLI can complete: device code, or authorization code with PKCE and a loopback redirect. The implicit flow returns the token in a URL fragment, which a loopback listener never receives.
- Precedence: flag, then environment variable, then config file in the platform config directory.
- A base-URL setting, so people can point the tool at a local server.
- Never take secrets as arguments. They end up in shell history and process lists. Read them from an environment variable or a private file.
- Credential files are mode 0600, written to a temp file, synced, then renamed into place.
- Don't send credentials across redirects to another origin. Open only http and https URLs in a browser.

## Network behaviour

- A request timeout, configurable with `--timeout`.
- Retry only methods that are idempotent by definition, or requests sent with an `Idempotency-Key`, on network errors and on 429 or 503, honouring `Retry-After`. Never assume a POST is safe to retry.
- Map exit codes from what the API actually returns. Check documented error statuses against the live API where you can, and map by status class as a fallback.

## Other CLI-description formats

Other formats for describing CLIs come and go, and none is a contract. Keep the API's OpenAPI document as the source of truth. Use the schema command for discovery. Follow the behaviour rules in this skill.

## Checklist

- [ ] Each command maps to one API operation and holds no business logic.
- [ ] `--json` on every command. Stdout is data only, stderr is messages.
- [ ] `tool schema --json` lists every command with effect, arguments, idempotency and `schema_version`.
- [ ] Destructive commands need `--yes`. With no terminal and no `--yes`, they fail fast.
- [ ] Exit codes are documented, distinct, and mapped from HTTP status.
- [ ] Server text is stripped of control sequences before printing.
- [ ] No secret is a command-line argument. Credential files are 0600.
- [ ] Ctrl+C cancels server-side work. `--detach` is documented if it exists.
- [ ] Tested against the deployed API, with the same contract suite as the API.
