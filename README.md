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

## Status

Early. `api-audit` is tested as above. The other skills have had fewer runs.

## License

MIT. See [LICENSE](LICENSE).
