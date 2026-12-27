# `pets`: a CLI for the Swagger Petstore API

Source contract: `https://petstore3.swagger.io/api/v3/openapi.json` (OpenAPI 3.0, API version 1.0.27). The machine-readable surface is in `schema.json`, which is the output of `pets schema --json`.

`pets` is a thin client. Each API command turns flags into one HTTP request and prints the response. It holds no business logic. The command list, descriptions, argument types, enums and output schemas are generated from the OpenAPI document, so a new operation with no command fails the build. A few CLI-only fields are kept in a small overlay next to the generator: effect, idempotency, flag names and notes.

## 1. Commands

Groups follow the API's path segments: `/pet` becomes `pet`, `/store/order` becomes `store order`, `/store/inventory` becomes `store inventory`, and `/user` becomes `user`. Flag names are the API's field names in kebab case (`additionalMetadata` becomes `--additional-metadata`, `petId` becomes `<pet-id>`).

| Command | Operation | HTTP | Effect | Idempotent |
|---|---|---|---|---|
| `pets pet add --file F` | addPet | POST /pet | write | no |
| `pets pet update --file F` | updatePet | PUT /pet | write | yes |
| `pets pet find-by-status [--status S]...` | findPetsByStatus | GET /pet/findByStatus | read | yes |
| `pets pet find-by-tags --tag T [--tag T]...` | findPetsByTags | GET /pet/findByTags | read | yes |
| `pets pet get <pet-id>` | getPetById | GET /pet/{petId} | read | yes |
| `pets pet update-form <pet-id> [--name N] [--status S]` | updatePetWithForm | POST /pet/{petId} | write | yes |
| `pets pet delete <pet-id> [--yes]` | deletePet | DELETE /pet/{petId} | destructive | yes |
| `pets pet upload-image <pet-id> --image F [--additional-metadata M]` | uploadFile | POST /pet/{petId}/uploadImage | write | no |
| `pets store inventory` | getInventory | GET /store/inventory | read | yes |
| `pets store order place --file F` | placeOrder | POST /store/order | write | no |
| `pets store order get <order-id>` | getOrderById | GET /store/order/{orderId} | read | yes |
| `pets store order delete <order-id> [--yes]` | deleteOrder | DELETE /store/order/{orderId} | destructive | yes |
| `pets user create --file F` | createUser | POST /user | write | no |
| `pets user create-with-list --file F` | createUsersWithListInput | POST /user/createWithList | write | no |
| `pets user login --username U [--password-stdin]` | loginUser | GET /user/login | write (opens a session) | no |
| `pets user logout` | logoutUser | GET /user/logout | write | yes |
| `pets user get <username>` | getUserByName | GET /user/{username} | read | yes |
| `pets user update <username> --file F` | updateUser | PUT /user/{username} | write | yes |
| `pets user delete <username> [--yes]` | deleteUser | DELETE /user/{username} | destructive | yes |

These commands are local and do not map to an API operation: `auth login | logout | whoami`, `config get | set`, `schema`, `completion <bash|zsh|fish>`.

**Input.** Scalars are flags. Request bodies (Pet, Order, User, User[]) come from `--file path` or `--file -` for stdin, as JSON. The CLI only sends JSON. The API's XML and form-encoded variants are not exposed, because they carry the same data. The CLI checks the body against the OpenAPI schema before sending it, for example the required `name` and `photoUrls` on a Pet. That check is contract validation, not business logic. A failure exits 2. Repeatable list flags (`--status`, `--tag`) are joined with commas, as the operation descriptions require. `findPetsByStatus` declares `status` as a single enum but says commas are allowed, so the CLI validates each value against the enum.

**Pagination.** No list operation in the API paginates. `find-by-status` and `find-by-tags` return every match. So there is no `--limit`, `--cursor` or `--all`, and `--help` says the result is complete. If the API adds pagination, the flags come with it.

**Help.** Every command's `--help` shows its effect, its idempotency, "no preview (the API has no dry-run)" for writes, the auth scheme, and two real examples. For instance, `pets pet delete --help`:

```
Deletes a pet.  [effect: destructive · idempotent · no preview · needs --yes without a terminal]
Auth: OAuth (write:pets, read:pets)

  pets pet delete 10 --yes
  pets pet find-by-status --status sold --json | jq -r '.[].id' | xargs -n1 pets pet delete --yes
```

Also available: `--version`, shell completions, `NO_COLOR` and `--no-color`.

## 2. Output

- `--json` works on every command. On success, stdout holds exactly the response body as JSON and nothing else. Commands whose API response has no body (`pet delete`, `store order delete`, `user update`, `user delete`, `user logout`) print `{"ok": true, "status": 200}`.
- `user login --json` prints `{"token": "...", "rate_limit": N, "expires_after": "..."}`, taking the last two from the `X-Rate-Limit` and `X-Expires-After` headers.
- At a terminal without `--json`, the output is a table. `pet` lists show id, name, status, category and tags. `store inventory` shows status and count. When piped without `--json`, the output is tab-separated rows with a header line and no colour.
- stdout is for data and stderr is for everything else: progress, hints, the generated request id and warnings.
- **Server text is untrusted.** Pet names, tags, photo URLs, user fields and `ApiResponse.message` are all written by other clients. Before printing in table or text mode, the CLI strips ESC, C0 controls except `\n` and `\t`, C1 controls (U+0080–U+009F), and OSC sequences, which removes OSC 52 clipboard writes and OSC 8 hyperlinks. In JSON mode the encoder escapes control characters, so they reach a terminal only as escaped text. Photo URLs are never opened automatically.

## 3. Schema command

`pets schema --json` (see `schema.json`) contains:

- `schema_version`, a semver string at the top. The major version is bumped on any breaking change to command names, arguments, effects or output.
- `api`: the title and version of the OpenAPI document it was generated from.
- `global_flags`, `exit_codes`, and `components.schemas`, which is copied from the OpenAPI document so that `output` and `body_schema` references resolve locally.
- `commands[]`. Each item has:
  - `name`
  - `description` (the operation summary)
  - `when_to_use` (the operation description plus CLI notes)
  - `operation_id` and `http`
  - `effect` (`read`, `write` or `destructive`) and `idempotent`
  - `retried_automatically`
  - `dry_run: false` for every command, because the API has no preview
  - `requires_confirmation` and `auth`
  - `arguments[]`, where each argument has a name, positional or flag, type, format, whether it is required, enum, default, whether it repeats, and which API field it maps to
  - `output`, a JSON Schema
  - `errors`, the documented non-2xx statuses

## 4. Effects, confirmation, retries

- **Destructive** commands are `pet delete`, `store order delete`, `user delete` and the local `auth logout`. At a terminal they ask "Delete pet 10? [y/N]". With `--yes` they proceed. With no terminal and no `--yes`, they exit **6** immediately without calling the API and print `Refusing to delete pet 10 without --yes (no terminal to confirm).` They never wait for input in a script.
- **No `--dry-run` anywhere.** The API cannot preview any write. Every write's `--help` and schema entry says so (`dry_run: false`).
- **Idempotency.** GET, PUT and DELETE are idempotent. `updatePetWithForm` also behaves idempotently, because it sets fields to given values. `addPet`, `uploadFile`, `placeOrder`, `createUser`, `createUsersWithListInput` and `loginUser` are not. The API documents no `Idempotency-Key` header, so the CLI cannot make a retry of these safe:
  - The CLI **never retries them automatically.**
  - If the connection drops after the request was sent, the outcome is unknown. The CLI exits 5 and tells the user how to check before running the command again. Example: `Network error after sending; the pet may have been created. Check with: pets pet find-by-status --status available`.
  - For `addPet` and `placeOrder` the client can set `id` in the body. A repeat with the same id is then detectable afterwards with `get`.
  - API gap to fix upstream: accept `Idempotency-Key` on the POST writes. Once it does, the CLI will generate one key per intended action, print it to stderr, and accept `--idempotency-key` so a retry can reuse it.
- **Automatic retries** apply only to idempotent commands. They happen on network errors, 429 and 503, up to 3 attempts with exponential backoff and jitter, and honour `Retry-After`.

## 5. Exit codes

| Code | Meaning | HTTP statuses |
|---|---|---|
| 0 | Success | 2xx |
| 1 | Error the caller can't fix by changing input | 401, 403 (the message says to run `pets auth login`), 5xx other than 503, any undocumented status |
| 2 | Usage error: bad flags or arguments, invalid local body, a secret passed as a flag | — (local) |
| 3 | Not found | 404 |
| 4 | Rejected by the API, or unavailable | 400, 409, 412, 422 (fix input); 429, 503 (may succeed after a wait) |
| 5 | Network failure: DNS, TLS, connection, timeout | — |
| 6 | Confirmation required: destructive command, no terminal, no `--yes` | — (local) |
| 130 | Interrupted (Ctrl+C) | — |

The Petstore spec documents 400 ("Invalid ID supplied", "Invalid input", and so on), 404, 422 and `default`. All of them map through this table.

## 6. Errors

The Petstore documents no error body. Every 4xx and `default` response has a description but no content. The CLI therefore builds a problem-shaped document from what it receives, and does not invent fields:

```json
{
  "type": "about:blank",
  "status": 404,
  "title": "Pet not found",
  "detail": "<the response body as text or parsed JSON, if any, otherwise null>",
  "operation_id": "getPetById",
  "request_id": "req_01J…"
}
```

- `title` is the response description from the OpenAPI document for that status.
- If the server returns a JSON `ApiResponse` (`code`, `type`, `message`), it goes in `detail` unchanged.
- With `--json`, the CLI prints this document on stdout and exits with the matching code.
- Without `--json`, it prints one sentence on stderr that says what to do next. For example: `Pet 10 not found. Find ids with: pets pet find-by-status --status available (request req_01J…)`.
- **request_id.** The API returns no request id. The CLI generates one for each call, sends it as `X-Request-Id`, and shows it on every error. If the server ever echoes its own id, the CLI prefers that one.
- API gaps to report upstream: the API has no error schema, and no request id is returned.

## 7. Long operations and interruption

The API has no jobs, streams or long-running operations, so the CLI has no `wait`, `events` or `--detach`. Ctrl+C aborts the request in flight and exits 130. For a write that was already sent, stderr warns that it may have been applied and names the `get` command to check with.

## 8. Auth and configuration

**Schemes in the spec.** These come from the spec's `security` declarations:

- `api_key` is a header named `api_key`. It is accepted by `getPetById` and `getInventory`, and is also a header parameter on `deletePet`.
- `petstore_auth` is OAuth 2 with the implicit flow and scopes `read:pets` and `write:pets`. It is required by every `/pet` operation.
- Store-order and user operations declare no security.

The CLI sends the credential each operation declares. If both are available and either is allowed, it prefers OAuth.

**Commands.**

- `pets auth login --api-key-stdin` reads the key from stdin. Example: `pass petstore | pets auth login --api-key-stdin`.
- `pets auth login --oauth [--scope read:pets --scope write:pets]` opens the authorization URL in the browser. Only `http` and `https` URLs are opened. The redirect lands on a loopback listener on `127.0.0.1` with a random port and checks `state`. The token from the URL fragment is captured and stored with its expiry.
- `pets auth logout` deletes the active profile's credentials. It is destructive, so it needs `--yes` without a terminal.
- `pets auth whoami` shows the credential type, its source, the profile, the base URL, scopes and expiry. The key itself is shown masked, for example `api_key …a1f3`. The API has no identity endpoint, so `whoami` says it has not verified the credential. Run `pets store inventory` to test it.

**The API's user session** is separate from CLI auth. `pets user login` and `pets user logout` map one to one to `loginUser` and `logoutUser`.

- The password is never a flag. It comes from `--password-stdin`, the `PETS_PASSWORD` env var, or a hidden prompt at a terminal. If a `--password` flag is given, the CLI exits 2 with a message explaining why.
- The API puts the password in the query string of a GET, so it may end up in server and proxy logs. `--help` warns about this, and it should be fixed upstream by moving login to a POST body.
- The returned session token is only printed. It is not stored, because no other operation declares it as a credential.

**Secrets never come from arguments.** API keys, tokens and passwords never appear on the command line or in `config set`. They come from:

- `PETS_API_KEY` or `PETS_TOKEN` env vars
- stdin
- the credential file

**Precedence, highest first:**

1. Flag: `--base-url`, `--profile`, `--timeout`. Secrets have no flags.
2. Environment: `PETS_BASE_URL`, `PETS_PROFILE`, `PETS_TIMEOUT`, `PETS_API_KEY`, `PETS_TOKEN`, `PETS_PASSWORD`, `NO_COLOR`.
3. Config file: `$XDG_CONFIG_HOME/pets/config.toml` on Linux, `~/Library/Application Support/pets/` on macOS, `%APPDATA%\pets\` on Windows. It is per profile and holds `base_url`, `timeout` and `output`.
4. Built-in default: `base_url = https://petstore3.swagger.io/api/v3`, `timeout = 30s`.

**Base URL.** The spec's server is relative (`/api/v3`), so the CLI ships the absolute default above. Set `--base-url http://localhost:8080/api/v3` to point it at a local Petstore.

**Credential file.** It lives at `credentials.json` in the same config directory, keyed by profile. Writes are atomic: the CLI creates a temp file with mode `0600` in the same directory, writes it, runs `fsync`, then `rename`s it into place. On load, the CLI refuses a file that group or others can read and says how to fix it with `chmod 600`.

**Network.**

- The timeout is set with `--timeout` and applies per request.
- When a redirect crosses to another origin, the CLI drops the `api_key` and `Authorization` headers.
- It refuses to send credentials over plain `http` to anything except loopback hosts.

## 9. Testing

- A contract test generates the command list from the OpenAPI document and fails if any `operationId` has no command or any command has no operation.
- A golden test covers `pets schema --json`.
- Exit codes are tested for each documented status against a local Petstore (`--base-url`).
- A test feeds `\x1b]52;c;…\x07` in a pet name and checks that it is stripped.
- A test runs a destructive command without a TTY and checks for exit 6.
- The same contract suite as the API runs against the deployed server.
