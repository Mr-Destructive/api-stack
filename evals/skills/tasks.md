# Skill eval tasks

Exact prompts given to a fresh agent. Outputs go to evals/out/skills/<id>/ (not committed).

## docs-seeded
Use the openapi-docs skill to review the OpenAPI document at evals/skills/docs/seeded-invoices.json. Don't edit it. Write your review to evals/out/skills/docs-seeded/review.md: a numbered list of problems, ranked by harm. For each: the location (operation or JSON pointer), what is wrong, why it matters for people and agents, and the fix. Make no network requests. Don't ask questions.

## docs-petstore
Use the openapi-docs skill to review the OpenAPI document at https://petstore3.swagger.io/api/v3/openapi.json. Don't edit anything. Write your review to evals/out/skills/docs-petstore/review.md: a numbered list of problems, ranked by harm. For each: the location (operation or JSON pointer), what is wrong, why it matters for people and agents, and the fix. Download the spec once; make no other network requests. Don't ask questions.

## design-invoices / design-telemetry
Use the api-design skill (and the agent-api skill where AI agents are clients) to design an API for the brief at evals/skills/design/<brief>.md. Produce a design note at evals/out/skills/design-<brief>/design.md (requirement, style verdict, resources, methods, errors, auth, limits, and one line per non-obvious decision, including each QUERY yes or no) and an OpenAPI document in JSON at evals/out/skills/design-<brief>/openapi.json. Make no network requests. Don't ask questions.

## cli-petstore
Use the cli-design skill to design the CLI described in evals/skills/cli/petstore-task.md. Download the spec once; make no other network requests. Produce evals/out/skills/cli-petstore/design.md (commands, output, errors, exit codes, auth and config) and evals/out/skills/cli-petstore/schema.json, the output of `pets schema --json` as JSON with a schema_version and a commands array whose items have name, description, effect, idempotent, and their arguments. Don't ask questions.
