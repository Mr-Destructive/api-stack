# Security review

Review the change as an attacker, ideally by a reviewer who did not write it. For each finding: severity, location, a concrete exploit, proof (a request and response, or a failing test), and the fix with a regression test. List what was checked and found safe, so coverage is visible. Skip theoretical issues with no exploit path; mark uncertain ones.

For every endpoint, answer: who can call it, with what input, how much of it, how often, and what is the worst outcome?

## Access control
- Every route's required auth and scope matches the contract. Public routes are a short explicit list.
- Object-level access: each resource fetched by id checks the owner, including nested and indirect paths (events, replays, cancel, exports, idempotency replays, search results). Foreign ids return 404.
- Privilege escalation: tokens minting tokens, role changes, scope checks on actions performed indirectly (an agent or job acting with the caller's stored credentials must be limited to the caller's scopes).
- Changing where a stored integration points (its URL) discards its stored credentials.
- Internal identity hand-offs (impersonation for internal calls) cannot be triggered by anything a client sends.
- CSRF for cookie-authenticated writes: origin checks, null origin, simple-request content types (text/plain, form posts).
- CORS never combines reflected origins with credentials.

## Injection
- Values reaching SQL, shell, templates, LDAP or file paths are bound or escaped by construction. Identifiers are allowlisted.
- Decoded cursors, sort keys and field lists are validated before use.
- Endpoints that accept a query language run with least privilege: read-only connection, one statement, denied functions (file access, extension loading, attaching databases, writes disguised as reads such as `VACUUM INTO` or `WITH ... DELETE`), and a tokenizer that understands comments and every quoting style.

## Server-side request forgery
- Any fetch of a caller-supplied URL: https only, default port, no userinfo, no IP literals, no internal, link-local or single-label hostnames, not the service's own hosts. Redirects off, or re-validated at every hop. Timeout and response size cap. Strip credentials when the origin changes.
- Upstream endpoints come from configuration only.

## Resource exhaustion and cost
- Body caps enforced while streaming (chunked uploads bypass `Content-Length` checks).
- Decompression and parsing bombs (zip, docx, PDF, images, deeply nested JSON): stream with caps, never trust declared sizes.
- Algorithmic complexity: quadratic regexes, unbounded loops over caller-supplied counts or ranges (clamp before looping), expensive query plans (cross joins, recursive queries, huge blobs).
- Memory: results checked per row or chunk before buffering, so one request can't exhaust a worker.
- Creation of stored things (sessions, jobs, tokens, uploads) rate limited and bounded in total, with cleanup that is itself bounded.
- Rate-limit keys that attackers can't mint for free.
- Storage read and write amplification per request (backfills, write-on-read).
- Paid downstream calls (LLMs, SMS, email) budgeted per caller.

## Output handling
- HTML built from request or stored data is escaped, or served with `Content-Security-Policy: sandbox` (no `allow-scripts`, no `allow-same-origin`) plus `X-Content-Type-Options: nosniff`.
- User-uploaded files are served as `application/octet-stream` or `text/plain` with nosniff and a restrictive CSP, preferably from a separate origin.
- Shareable content that carries markup renders inside a sandboxed iframe (`srcdoc`), never written into the application's own document.
- Iframes never combine `allow-scripts` with `allow-same-origin`.
- Markdown renderers have raw HTML off and drop `javascript:` URLs.
- Response headers built from input (`Location`, `Content-Location`, `Link`, `Content-Disposition`) are encoded, contain no CR/LF, and never point to another host unless that's the purpose.
- Errors contain no internals or secrets.

## Secrets and supply chain
- No secrets in the repository or anywhere in its history (scan history before publishing a repository). Example config files contain placeholders only.
- Secrets never appear in responses, logs, events, errors or artifacts produced by the service.
- Dependencies are necessary and pinned; third-party browser scripts use Subresource Integrity.
- CI: workflows triggered by untrusted contributions run without secrets and with minimal permissions; untrusted values are never interpolated into shell.

## Automation and agents
- Tools an automated agent can call on a user's behalf are limited by the user's scopes, not by what the stored credentials allow.
- Treat content the agent reads (web pages, documents, tool output) as untrusted instructions; design so a hijacked run can't exfiltrate stored credentials or touch the service's own infrastructure.
- Runs have hard time, step and cost limits that are enforced even if a tool ignores cancellation.

## Clients
- Terminal escape sequences from server data are stripped before printing.
- Credential files are private and written atomically; credentials aren't passed as command-line arguments by default.
- No credentials on cross-origin redirects. Only http(s) URLs are opened in a browser.
- Downloads go to private directories via temp file and rename, never to predictable shared paths.
- Responses from a user-chosen server are size-capped.
