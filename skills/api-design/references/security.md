# Security review

Review as an attacker would, ideally someone who didn't write the change. For each finding, give: severity, location, a concrete exploit, proof (a request and response, or a failing test), and the fix with a regression test. List what you checked and found safe. Skip theoretical issues with no exploit path, and mark uncertain ones.

For every endpoint, answer: who can call it, with what input, how much, how often, and what is the worst outcome?

## Access control

- Every route's auth and scope match the contract. Public routes are a short, explicit list.
- Check ownership of every resource fetched by id, including nested and indirect paths (events, exports, replays, search results). Foreign ids return 404 (*opinion*: 403 is also defensible).
- Tokens must not mint more powerful tokens. Work done on a caller's behalf (jobs, agents) is limited to that caller's scopes.
- Changing where a stored integration points discards its stored credentials.
- Anything that acts as another identity must not be triggerable from client input.
- Cookie-authenticated writes need CSRF protection: origin checks, and care with simple content types.

## Injection

- Values reaching SQL, shell, templates or file paths are bound or escaped by construction. Identifiers come from allowlists.
- Validate decoded cursors, sort keys and field lists before use.
- A query language runs with least privilege: a read-only connection, one statement, no functions that touch files or the network, and no writes disguised as reads. Its parser must handle comments and every quoting style.

## Server-side request forgery

- Any fetch of a caller-supplied URL: allow only https, no credentials in the URL, no internal, loopback or link-local addresses, and not the service's own hosts. Turn redirects off, or validate each hop. Set a timeout and a size cap.
- Upstream addresses come from configuration only.

## Resource exhaustion

- Cap request bodies while streaming.
- Never trust declared sizes for compressed or nested input (archives, images, deeply nested JSON).
- Clamp counts before looping over them. Avoid patterns with quadratic cost.
- Check results per row or chunk, so one request can't exhaust memory.
- Bound the number of stored things a caller can create (sessions, jobs, tokens, uploads), and bound their cleanup.
- Budget paid downstream calls (model APIs, messaging, email) per caller.

## Output handling

- Escape any HTML built from request or stored data. Serve user uploads with a safe content type and `X-Content-Type-Options: nosniff`.
- Encode response headers built from input (`Location`, `Content-Disposition`). No CR or LF, and no redirects to other hosts unless that's the purpose.
- Errors contain no internals or secrets.

## Secrets and supply chain

- No secrets in the repository or its history. Scan the history before you publish a repository. Example config contains placeholders only.
- Secrets never appear in responses, logs, events or errors.
- Pin dependencies. Load third-party scripts with Subresource Integrity.
- CI workflows from untrusted sources run without secrets and with minimal permissions. Never interpolate untrusted values into shell commands.

## Automation and agents

- An agent acting for a user gets that user's scopes, not the service's full credentials.
- Treat content an agent reads (web pages, documents, tool output) as untrusted instructions. Design so a hijacked run can't leak credentials.
- Runs have hard limits on time, steps and cost, enforced even if a tool ignores cancellation.

## Clients

- Strip terminal control sequences from server data before printing.
- Credential files are private and written atomically. Don't pass credentials as command-line arguments.
- Don't send credentials across redirects to another origin.
