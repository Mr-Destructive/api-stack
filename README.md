# mstack

Agent skills for designing, auditing and documenting APIs. Written for Claude Code.

## Skills

| Skill | Use it to |
|---|---|
| [api-design](skills/api-design) | Design REST APIs: conventions, errors, security, production, QUERY |
| [api-audit](skills/api-audit) | Audit an existing API against its spec, docs and live behaviour |
| [agent-api](skills/agent-api) | Make an API safe and useful for AI agents |
| [openapi-docs](skills/openapi-docs) | Write and review OpenAPI documents |
| [cli-design](skills/cli-design) | Design a command-line tool that wraps an API |

## Install

Copy the skill folders into your Claude Code skills directory:

```bash
cp -r skills/* ~/.claude/skills/
```

Then ask Claude to audit an API, design an endpoint, or review a spec. Each skill loads when its description matches the request.

## Status

Early. `api-audit` has run against two APIs. Expect rough edges.

## License

MIT. See [LICENSE](LICENSE).
