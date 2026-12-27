# `pets`: a CLI for the Swagger Petstore

Source of truth: `https://petstore3.swagger.io/api/v3/openapi.json` (OpenAPI 3.0, API version 1.0.27). `pets` is a thin client. It turns arguments into one API call and responses into a table or JSON. It holds no business logic. The command list, arguments and `pets schema --json` (see `schema.json`) are generated from the OpenAPI document at build time. A build check fails if an operation has no command, or a command has no operation.

## 1. Commands

Groups use the API's own resource names (`/pet`, `/store/...`, `/user`). Path ids are positional. Query parameters are flags named after the spec field in kebab case (`additionalMetadata` → `--additional-metadata`). Request bodies come from `--file <path>`, or `--file -` for stdin, and are never typed in as JSON flags.

| Command | Operation | HTTP | Effect | Idempotent |
|---|---|---|---|---|
| `pets pet add --file F` | addPet | POST /pet | write | no |
| `pets pet update --file F` | updatePet | PUT /pet | write | yes |
| `pets pet find-by-status --status S` | findPetsByStatus | GET /pet/findByStatus | read | yes |
| `pets pet find-by-tags --tags T [--tags T…]` | findPetsByTags | GET /pet/findByTags | read | yes |
| `pets pet get PET_ID` | getPetById | GET /pet/{petId} | read | yes |
| `pets pet update-fields PET_ID [--name N] [--status S]` | updatePetWithForm | POST /pet/{petId} | write | yes (state), not auto-retried |
| `pets pet delete PET_ID [--yes]` | deletePet | DELETE /pet/{petId} | destructive | yes |
| `pets pet upload-image PET_ID --file IMG [--additional-metadata M]` | uploadFile | POST /pet/{petId}/uploadImage | write | no |
| `pets store inventory` | getInventory | GET /store/inventory | read | yes |
| `pets store order place --file F` | placeOrder | POST /store/order | write | no |
| `pets store order get ORDER_ID` | getOrderById | GET /store/order/{orderId} | read | yes |
| `pets store order delete ORDER_ID [--yes]` | deleteOrder | DELETE /store/order/{orderId} | destructive | yes |
| `pets user create --file F` | createUser | POST /user | write | no |
| `pets user create-with-list --file F` | createUsersWithListInput | POST /user/createWithList | write | no |
| `pets user login --username U [--password-stdin]` | loginUser | GET /user/login | write (session) | yes |
| `pets user logout` | logoutUser | GET /user/logout | write (session) | yes |
| `pets user get USERNAME` | getUserByName | GET /user/{username} | read | yes |
| `pets user update USERNAME --file F` | updateUser | PUT /user/{username} | write | yes |
| `pets user delete USERNAME [--yes]` | deleteUser | DELETE /user/{username} | destructive | yes |

Commands that run only on the local machine: `pets auth login|logout|whoami`, `pets config get|set`, `pets schema`.

### Parameter details that come from the spec

- **`find-by-tags`**: `tags` is an array with `style: form, explode: true`, so `--tags a --tags b` sends `?tags=a&tags=b`. Values are never comma-joined, even though the operation's prose says "comma separated strings".
- **`find-by-status`**: the schema says `status` is a single string enum (`available|pending|sold`, default `available`). The prose says multiple values work, but that contradicts the schema. The CLI follows the schema: one value, checked locally (exit 2 if it isn't in the enum). The spec should be fixed: either make it an array, or drop the prose.
- **`update-fields`**: despite the name "WithForm", the spec sends `name` and `status` as **query** parameters, with no body. The CLI does what the spec says. At least one of the two flags is required (exit 2 otherwise). The spec leaves `status` unconstrained here. The CLI checks it against `Pet.status`, a client-side guess that is flagged in the schema notes.
- **`delete` on pet**: the spec lists an optional `api_key` **header parameter**, which is the credential. It is filled from auth config and is never a flag.
- **`upload-image`**: sends the file bytes as `application/octet-stream`.
- **Bodies**: only JSON is sent (`Content-Type: application/json`), and `Accept: application/json` is always set. The API also offers XML and form encodings, but the CLI doesn't expose them. `loginUser` lists XML first, so the explicit Accept header matters.
- **Pagination**: no list operation in the API paginates. The CLI has no `--limit`, `--cursor` or `--all`. If the API adds pagination, those flags arrive in the same release.

### Help

Each command's `--help` shows the summary, the OpenAPI description as when-to-use text, the effect line (`Effect: destructive · idempotent · no dry-run (the API cannot preview this)`), the flags with types, enums and defaults, and two real examples. For instance:

```
pets pet find-by-tags --tags tag1 --tags tag2
pets pet find-by-tags --tags tag1 --json | jq '.[].id'
```

`pets --version`, plus shell completions for bash, zsh and fish (`pets completion zsh`). Colour is off when `NO_COLOR` is set or stdout is not a terminal.

## 2. Output

- `--json` on every command prints the response body as received, as valid JSON on stdout, and nothing else.
- On a terminal without `--json`, the output is a readable table: pets show `id, name, status, category.name, tags`, orders show `id, petId, quantity, status, shipDate, complete`, and the inventory shows `status, count`.
- Piped without `--json`, the output is tab-separated rows with a header row and no colour.
- **stdout is data, stderr is messages.** Prompts, progress (upload bytes), hints and warnings go to stderr.
- **Empty success.** `pet delete`, `store order delete`, `user update`, `user delete` and `user logout` have no response body. For every such command the rule is the same: nothing on stdout, exit 0. With `--json` too, nothing is printed, and the exit code is the result.
- **`user login`** returns a bare string plus the `X-Rate-Limit` and `X-Expires-After` headers. With `--json` it prints `{"session": "...", "rate_limit": 5000, "expires_after": "..."}`. This is the one place the CLI wraps a body, because a bare string is not useful JSON and the headers carry the meaning. The schema documents the wrapper.
- **Untrusted server text.** Every string from the server (pet names, tags, user fields, error messages) is sanitised before it is printed to a terminal or as TSV. The sanitiser strips ESC and all C0 and C1 control characters except `\n` and `\t`, which removes OSC 52 clipboard writes, OSC 8 hyperlinks and colour or cursor sequences. In `--json` mode, values are JSON-escaped by the encoder, so control characters appear as `\u001b` and are never raw.

## 3. Effects, confirmation and retries

- Every command declares `effect` (`read`, `write`, `destructive`) and `idempotent`, both in `--help` and in the schema.
- **Destructive** commands (`pet delete`, `store order delete`, `user delete`) need `--yes`, or a typed confirmation at a terminal (`Delete pet 10 "doggie"? Type the id to confirm:`). With stdin not a terminal and no `--yes`, the command exits **6** at once without sending a request. It never prompts and waits in a script.
- **No dry-run anywhere.** The API cannot preview a write, so no command has `--dry-run`. Each write's `--help` and its schema entry (`"dry_run": false` plus `preview_note`) say so. The CLI does not fake a preview locally.
- **Idempotency-Key.** The API declares no idempotency-key support, so the CLI doesn't send one. A key the server ignores would suggest a safety the API doesn't give. As a result, POST commands (`pet add`, `pet update-fields`, `pet upload-image`, `store order place`, `user create`, `user create-with-list`) are **never retried automatically**. After a timeout or network error on one of them, the CLI exits 5 and prints a hint on stderr: "The pet may have been created. Check with `pets pet find-by-status` before re-running." If the API adds `Idempotency-Key`, the CLI will generate one key per intended action, print it to stderr, and accept `--idempotency-key` so a retry can reuse it.
- **Automatic retries** apply only to GET, PUT and DELETE, which are idempotent by definition. They happen on network errors, 429 and 503, at most 3 attempts with exponential backoff and jitter, and honour `Retry-After`.
- **Ctrl+C**: every operation is a single synchronous request with no server-side job, so there is no remote work to cancel. Ctrl+C aborts the in-flight request and exits 130. For a POST interrupted mid-flight, the same "may have been applied" hint is printed. There is no `--detach`, no `wait` and no `events`, because the API has no long-running operations.

## 4. Errors

- **HTTP status to exit code**, one code per status:

| Code | Meaning | HTTP |
|---|---|---|
| 0 | Success | 2xx |
| 1 | Error the caller can't fix by changing input | 401, 403, 405, 500, 502, 504, any other status, unparseable success body |
| 2 | Usage error, caught locally before any request | (no request sent) |
| 3 | Not found | 404 |
| 4 | Rejected by the API, or unavailable | 400, 409, 412, 422 (rejected); 429, 503 (only these may succeed after a wait) |
| 5 | Network failure: DNS, connect, TLS, timeout | — |
| 6 | Confirmation required: destructive command, no terminal, no `--yes` | (no request sent) |
| 130 | Interrupted (Ctrl+C) | — |

The spec documents 400, 404 and 422 per operation, plus `default`. Before release, the contract suite checks each documented status against the live API (for example `pet get 0`, `pet get abc`, `store order get 7`, which the spec says fails, and a `pet add` without `name`), and the mapping above is the status-class fallback for anything undocumented. 401 and 403 go to exit 1 with a hint to run `pets auth login`, because changing the input won't help.

- **`--json` errors.** If the API returns a JSON error body, it goes to stdout unchanged. The spec declares **no error body schemas** (responses have descriptions only), so when there is no JSON body, the CLI prints one fixed shape, documented once in the schema as `error_shape`:

```json
{"error": {"status": 404, "code": "not_found", "message": "Pet not found", "request_id": null, "client_request_id": "pets-6f1c…"}}
```

`code` is one of `bad_request`, `unauthorized`, `forbidden`, `not_found`, `conflict`, `validation_failed`, `rate_limited`, `unavailable`, `server_error`, `network_error`, `timeout`, `usage_error`, `confirmation_required`. `message` falls back to the spec's response description for that status.

- **Without `--json`**, one sentence goes to stderr that says what to do next:
  - `Pet 99 not found. Check the id with "pets pet find-by-status --status available".`
  - `The API rejected the pet (422). Pet needs "name" and "photoUrls"; see "pets schema --json".`
  - `Not authorised (401). Run "pets auth login" or set PETS_API_KEY.`
  - `Cannot reach https://petstore3.swagger.io/api/v3 (timeout after 30s). Check the network or --base-url.`
- **Request ids.** The CLI sends `X-Client-Request-Id: pets-<uuid>` on every request. The spec declares no server request-id header. If the response carries one (`X-Request-Id`, `X-Amzn-RequestId` or `CF-Ray`), it is shown as `request_id`. Otherwise `request_id` is `null`, and only the client id is shown, labelled `client request id`, never passed off as the server's.

## 5. Auth and configuration

### Credentials

The spec declares two schemes: an `api_key` header (needed for `getInventory`, and accepted by `getPetById` and `deletePet`) and OAuth2 `petstore_auth` (scopes `read:pets`, `write:pets`, used by most pet operations). Store and user operations declare no security.

- **API key**: `pets auth login` reads the key from a no-echo prompt at a terminal, or from stdin with `--with-key-stdin` (`pass petstore | pets auth login --with-key-stdin`). It is sent as the `api_key` header.
- **OAuth**: the spec offers **only the implicit flow**. That flow returns the token in a URL fragment, which a loopback listener never receives, so a CLI can't complete it, and `pets auth login` doesn't offer OAuth. A token obtained elsewhere can be supplied with `PETS_ACCESS_TOKEN` and is sent as `Authorization: Bearer`. The API should add a device-code flow, or authorization code with PKCE, so that the CLI can sign in itself. When it does, `pets auth login --oauth` will use it, opening only `https://` (or `http://localhost`) URLs in the browser.
- **Choosing a credential per request**: the CLI sends whatever the operation's `security` list accepts. If both are configured, the token is used for `petstore_auth` operations and the key for `api_key` operations. If the operation needs a scheme that isn't configured, the CLI still sends the request and maps the resulting 401 or 403 to exit 1 with the hint. It doesn't guess locally.
- `pets auth logout` deletes the stored key. `pets auth whoami` prints the credential source and kind and the base URL, never the secret. The API has no identity endpoint, so this is local state only.
- **User sessions** (`pets user login`) are separate from CLI auth. The password is read from `--password-stdin`, `PETS_PASSWORD`, or a no-echo prompt. There is **no `--password` flag**. The API puts the password in the query string (`/user/login?password=…`), where it ends up in server and proxy logs. The CLI can't fix that, so `--help` warns about it, and the API should move it to a POST body.

### Secrets handling

- No secret is ever a command-line argument (no `--api-key`, `--token` or `--password`), so none ends up in shell history or `ps`.
- The credentials file is `$XDG_CONFIG_HOME/pets/credentials.json` (macOS `~/Library/Application Support/pets/`, Windows `%APPDATA%\pets\`). It has mode `0600` and is written to a temp file in the same directory, fsynced, then renamed into place. The CLI refuses to read it if it is group- or world-readable.
- Credentials are dropped on any redirect to a different origin (scheme, host or port).
- Secrets are redacted from `--verbose` request logs (`api_key: ****`, `password=****`).

### Settings and precedence

Precedence is **flag > environment variable > config file > default**.

| Setting | Flag | Env | Config key | Default |
|---|---|---|---|---|
| Base URL | `--base-url` | `PETS_BASE_URL` | `base_url` | `https://petstore3.swagger.io/api/v3` |
| Timeout | `--timeout` | `PETS_TIMEOUT` | `timeout` | `30s` |
| Profile | `--profile` | `PETS_PROFILE` | — | `default` |
| API key | — | `PETS_API_KEY` | credentials file | — |
| OAuth token | — | `PETS_ACCESS_TOKEN` | — | — |

The config file is `$XDG_CONFIG_HOME/pets/config.toml`, with one table per profile. The spec's `servers` entry is relative (`/api/v3`), so the default base URL is resolved against the spec's host. `--base-url http://localhost:8080/api/v3` points the tool at a local Petstore. `pets config set base_url …` and `pets config get` (which shows the value and its source) manage the file, and won't accept secrets.

## 6. Schema command

`pets schema --json` prints the document in `schema.json`. It contains `schema_version` (semver, with the major version bumped on any breaking change to commands, arguments or output), the API version it was generated from, the global flags, the exit codes, the fallback error shape, the empty-success rule, and a `commands` array. Each command has `name`, `description`, `when_to_use`, `operation_id`, `http`, `effect`, `idempotent`, `auto_retry`, `auth`, `arguments` (with kind, type, required, enum, default and repeatable), `output` (a `$ref` into the OpenAPI document), `dry_run` and `preview_note` for writes, `requires_confirmation` for destructive commands, and `documented_errors`.

## 7. Problems in the API this design works around

These belong in the API, not in the CLI:

1. OAuth offers only the implicit flow, which a CLI can't complete. Add device code, or authorization code with PKCE.
2. `loginUser` takes the password in the query string. Make it a POST with a body.
3. No error body schema is declared. Add one shared error shape, so the CLI can pass it through instead of making one up.
4. No `Idempotency-Key` support on POSTs (`addPet`, `placeOrder`, `createUser`), so a timed-out create can't be retried safely.
5. Some spec text contradicts its schema: `findByStatus` (single string vs. "comma separated"), `findByTags` (explode vs. "comma separated"), and `updatePetWithForm` (named "form" but sends query parameters).
6. `getOrderById` and `deleteOrder` describe test-data quirks ("try integer IDs <= 5 or > 10") in place of real behaviour.
7. No pagination on `findByStatus` or `findByTags`.
8. There is no server request-id header, and no identity endpoint for `whoami`.
