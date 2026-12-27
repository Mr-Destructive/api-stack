# api-stack

Agent skills for designing, auditing and documenting APIs and CLIs. Run `scripts/check-skills.sh` to check them.

## Skills

| Skill | Use it to |
|---|---|
| [api-design](skills/api-design) | Choose a style and design the contract, conventions and security |
| [api-audit](skills/api-audit) | Audit an existing API against its spec, docs and live behaviour |
| [agent-api](skills/agent-api) | Make an API safe and useful for AI agents |
| [openapi-docs](skills/openapi-docs) | Write and review OpenAPI documents |
| [cli-design](skills/cli-design) | Design a command-line tool that wraps an API |

## Install

Copy the skill folders into your agent's skills directory. For Claude Code that is `~/.claude/skills/`:

```bash
cp -r skills/* ~/.claude/skills/
```

Then ask your agent to audit an API, design an endpoint, or review a spec. Each skill loads when its description matches the request.

## Evals

`evals/` runs `api-audit` against live public APIs (GitHub, Stripe, Cloudflare, Spotify, Swagger Petstore, apis.meetgor.com) and grades each report with deterministic checks. See [evals/README.md](evals/README.md).

## Receipts

Each round ran `api-audit` against six live APIs (GitHub, Stripe, Cloudflare, Spotify, Swagger Petstore, apis.meetgor.com) with no credentials and read-only requests. A separate agent then checked every finding against the saved raw responses, the spec and the rule text.

| Round | Items checked | Confirmed | Partly right | False positives | Misgraded | Missed |
|---|---|---|---|---|---|---|
| [3](evals/receipts/round-3) | 212 | 174 | 30 | 0 | 8 | 22 |
| [4](evals/receipts/round-4) | 317 | 269 | 36 | 1 | 11 | 18 |
| [5](evals/receipts/round-5) | 359 | 296 | 48 | 0 | 15 | 26 |
| [Holdout](evals/receipts/holdout-1): GitLab, Wikimedia, PokéAPI, DigitalOcean, never used for tuning | 252 | 217 | 28 | 0 | 7 | 15 |

"Missed" depends on how deep each checker dug, so it is only roughly comparable between rounds. The skill changed between rounds based on these results. The holdout ran the round-5 skill, unchanged, on four APIs it had never seen.

## Skill evals

The other four skills are tested on fixed tasks, scored by deterministic checks and by a separate judge agent against an answer key or rubric written before the run. Tasks, keys and judge prompts are in `evals/skills/`.

| Skill | Task | Round 1 | Round 2 |
|---|---|---|---|
| openapi-docs | [Seeded spec, 16 planted defects](evals/receipts/skills-round-2/docs-seeded) | 16/16 found, 0 wrong fixes, 1 false positive | 16/16 found, 0 wrong fixes, 1 false positive |
| openapi-docs | [Petstore, 10 known defects](evals/receipts/skills-round-2/docs-petstore) | 9/10 found, 1 missed, 0 false positives | 9/10 found + 1 partly, 0 missed, 0 false positives |
| api-design + agent-api | [Invoices brief](evals/receipts/skills-round-2/design-invoices) | checks 14/14, rubric 28 pass / 1 partial / 1 fail, agent items 13/14 | checks 14/14, rubric 29 / 1 / 0, agent items 14/14 |
| api-design | [Telemetry brief (no QUERY expected)](evals/receipts/skills-round-2/design-telemetry) | checks 12/13, rubric 13 / 3 / 0 | checks 13/13, rubric 15 / 1 / 0 |
| cli-design | [Petstore CLI](evals/receipts/skills-round-2/cli-petstore) | checks 10/10, rubric 8 / 2 / 0, 10 problems | checks 10/10, rubric 8 / 2 / 0, 7 problems |

Round 1 results are in [skills-round-1](evals/receipts/skills-round-1). The skills were changed between rounds based on the judges' findings.

## Status

Early. Each skill has been through at least two verified eval rounds; see the tables above.

## License

MIT. See [LICENSE](LICENSE).
