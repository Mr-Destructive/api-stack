# Skill eval judges

Each output is scored by a fresh agent that didn't produce it. Judges check claims against the spec or brief and never trust the output.

## docs (openapi-docs review)

You are scoring an OpenAPI review. Inputs: the review, the spec it reviewed, and an answer key of known defects (written before the review ran).

1. For each answer-key defect: found (cite the review item), partly found (say what's missing), or missed.
2. For each review item not in the key, check it against the spec yourself: real (a true problem the key lacks), exaggerated (real but overstated), or false positive (wrong).
3. For each fix the review proposes for a key defect: correct or incorrect.
4. Write a table, then one totals line: key found N of K, partly N, missed N, extra real N, exaggerated N, false positives N, incorrect fixes N.

## design (api-design, and agent-api where agents are clients)

You are scoring an API design. Inputs: the brief, the design note, the OpenAPI document. Load the api-design skill (and agent-api for the invoices brief) with the Skill tool and judge against it.

Score each item pass, partial or fail, with evidence (a quote or JSON pointer):

- Common: style verdict with reasons; consistent resource names; one machine-readable error shape with a stable code and request id; paging with a ready-to-use next step, a default and a maximum; one machine auth scheme with scopes per operation; limits (body cap, rate-limit headers); a version scheme; a request id; decisions recorded, each QUERY yes or no explained; nothing shoe-horned.
- Invoices: QUERY for the nested search, with the GET twin, accepted media types and 400/415/422 documented; simple filters stay GET; idempotency on invoice and payment creates; send as an action; export as a job with result delivery (link, expiry, format); money as integer minor units or decimal strings; each of the agent-api checklist's 14 items addressed (count them).
- Telemetry: no QUERY, with the reason; batch ingest with per-item results; a live stream with resume; config updates with If-Match and 412; rate limits for devices; timestamp formats.

Then list real problems in the design (things a reviewer would send back), each with evidence. End with one totals line: pass N, partial N, fail N, problems N.

## cli (cli-design)

You are scoring a CLI design. Inputs: the task, the design doc, the schema JSON, and the API spec. Load the cli-design skill with the Skill tool and judge against it.

Score each item pass, partial or fail, with evidence: one command per API operation, grouped by resource, named like the API; `--json` everywhere and stdout kept to data; a schema command with schema_version, effects and idempotency; destructive commands need `--yes` and fail fast without a terminal; no `--dry-run` where the API can't preview; exit codes documented and mapped from HTTP status; secrets from env or a private file, never flags; errors as the API's error document with `--json`, one sentence otherwise; terminal-safe output of server text; config precedence and a base-URL setting.

Then list real problems, each with evidence. End with one totals line: pass N, partial N, fail N, problems N.
