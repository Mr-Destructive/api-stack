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

## Status

Early. `api-audit` has run against several real APIs. The other skills have had fewer runs. Expect rough edges.

## License

MIT. See [LICENSE](LICENSE).
