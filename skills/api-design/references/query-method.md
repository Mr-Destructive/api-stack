# The HTTP QUERY method

Spec: RFC 10008, "The HTTP QUERY Method". Read it before relying on details below.

## What it is

- **Safe**: the client does not request any change of state. Servers may log or cache, nothing more.
- **Idempotent**: repeating it has the same effect as sending it once, so clients, proxies and libraries may retry it automatically.
- **Has a body**: the query travels in the request content, described by its `Content-Type`.
- **Cacheable**: a response can be cached, but the cache key must include the request body and its media type.

It is GET with a body, done properly. The usual alternatives are worse: GET with a body has undefined semantics and is dropped by many intermediaries, and POST-as-read tells everyone the request may change state, so it is not retried, not cached and not prefetched.

## Deciding whether it adds value

Answer these in order. Write the answer down next to the endpoint in the contract.

| Question | If yes | If no |
|---|---|---|
| Does the request change state, even a little (record a view, decrement a quota visible to the user, enqueue work)? | Not QUERY. Use POST/PUT/PATCH/DELETE. | Continue. |
| Is the input structured or large: nested filters, boolean logic, arrays of values, a query language, a list of items to compute over? | Continue. | GET with query parameters. |
| Does putting it in the URL hurt: length limits (a few KB in practice), sensitive values in logs and browser history, lossy encoding of structure? | Continue. | GET is fine; prefer it. |
| Is the alternative POST-as-read? | QUERY is the honest replacement. | Reconsider; GET may suffice. |
| Does every proxy, gateway, CDN and static host in the path pass the method? | Use QUERY. | GET, or a per-route fallback (below). |

Signals that it is being shoehorned:
- The body has one or two scalar fields that would read fine as `?q=x&limit=10`.
- The endpoint fetches one thing by id.
- The response is a file download or a stream subscription.
- "Every list endpoint gets QUERY" as a rule. It should be per endpoint, justified.

Signals it earns its place:
- Clients today build long URLs or use POST to search.
- The input is a language (SQL, a search DSL, a filter AST) or a computation spec (estimate cost for these 12 models at these token counts).
- Sensitive query values (emails, personal filters) should stay out of URLs and logs.
- The same read is repeated and would benefit from caching keyed on the full query.

## Implementation rules

1. **Pair with GET.** Keep a plain GET with the same parameter names for the simple case. QUERY is the rich path, not the only path.
2. **Require a media type.** Missing `Content-Type` gives 400. A type you don't accept gives 415. A well-formed body that can't be executed (unknown field, invalid filter, query rejected by policy, timeout) gives 422. All as problem details.
3. **Advertise accepted formats** with the `Accept-Query` response header on OPTIONS and on the resource's responses, e.g. `Accept-Query: application/json, application/sql`.
4. **Point at the equivalent GET** when one exists: `Content-Location` with the GET URL that returns the same representation, so clients and caches can switch. Test that it really returns the same body and ETag. For results you store, `Location` can name the stored result.
5. **Caching.** ETag and 304 behave as with GET. Make `Cache-Control` explicit. Don't assume shared caches will cache QUERY; many won't yet. Vary on any header that changes the result.
6. **CORS.** QUERY is not a CORS-safelisted method, so browsers send a preflight. Include it in `Access-Control-Allow-Methods`, answer OPTIONS with 204 and the right headers, and test from a real browser cross-origin.
7. **Validate the body strictly.** Unknown keys are errors (422), not silently ignored. Cap the body size (e.g. 64 KB) while reading. Cap whatever the query can multiply (result rows, items to compute, nesting depth).
8. **Same authorization as GET.** Safe does not mean public.
9. **Document it.** OpenAPI 3.2 has a native `query` operation (and `additionalOperations` for other custom methods). If your tooling is still on 3.1, use an extension (`x-query`) until it catches up, and say which in the human guide. Document the GET twin and the 400/415/422 split.
10. **Clients.** Most HTTP libraries accept any method string. Add a typed helper (`client.Query(path, body)`) rather than raw strings at call sites.

## Fallback when a layer blocks QUERY

If an intermediary you don't control rejects or rewrites the method:
- Prefer moving the route behind a layer that passes it.
- Otherwise accept `POST` with `X-HTTP-Method-Override: QUERY` on that route only, treat it exactly as QUERY (no side effects), and document it. Never accept the override on routes that are not QUERY routes. Clients may switch to the fallback automatically when they see 405 or 501 without a problem body.

## Testing

- Each QUERY route: happy path, missing Content-Type (400), wrong type (415), invalid body (422), oversized body (413), CORS preflight, ETag and 304, and that `Content-Location` returns the same result via GET.
- Run the QUERY tests against the deployed environment, through every layer, not just locally.
