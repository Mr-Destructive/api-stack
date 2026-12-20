# The HTTP QUERY method

Spec: RFC 10008, "The HTTP QUERY Method". Read it before relying on the details below.

## What it is

- **Safe:** the client asks for no change of state. Servers may log or cache.
- **Idempotent:** repeating it has the same effect as sending it once, so clients and proxies may retry it.
- **Has a body:** the query travels in the request content, described by its `Content-Type`.
- **Cacheable:** the cache key must include the body and its media type.

It is GET with a body, done properly. GET with a body has undefined semantics and many intermediaries drop it. POST-as-read tells everyone the request may change state, so it isn't retried, cached or prefetched.

## Does it fit?

Answer in order, and write the answer next to the endpoint in the contract.

| Question | Yes | No |
|---|---|---|
| Does the request change state, even a little (record a view, consume a quota, queue work)? | Not QUERY. Use POST, PUT, PATCH or DELETE. | Continue. |
| Is the input structured or large: nested filters, boolean logic, lists, a query language, a set of items to compute over? | Continue. | Use GET with parameters. |
| Would a URL hurt: length limits, sensitive values in logs and history, lossy encoding? | Continue. | Use GET. |
| Is the only alternative POST-as-read? | QUERY is the honest replacement. | Reconsider. GET may do. |
| Does every layer in the path pass the method? | Use QUERY. | GET, or a per-route fallback. |

Signs it is being forced:
- The body is one or two scalar values that would read fine as `?q=x&limit=10`.
- The endpoint fetches one thing by id.
- The response is a file or a stream subscription.
- A rule that every list endpoint gets QUERY. Decide per endpoint.

Signs it earns its place:
- Clients already build long URLs, or use POST, to search.
- The input is a language (a query DSL, a filter tree) or a computation spec.
- Sensitive values should stay out of URLs and logs.
- A repeated read would benefit from caching keyed on the full query.

## Implementation rules

1. **Pair with GET.** Keep a plain GET with the same parameter names for the simple case.
2. **Require a media type.** A missing `Content-Type` gets 400. An unsupported one gets 415. A well-formed body that can't run (unknown field, invalid filter, policy rejection, timeout) gets 422. All as problem details.
3. **Advertise formats** with the `Accept-Query` header on OPTIONS and on responses.
4. **Point at the equivalent GET** with `Content-Location` when one exists. Test that both return the same body and ETag.
5. **Caching:** ETag and 304 work as with GET. Set `Cache-Control` explicitly. Don't assume shared caches store QUERY responses. Vary on any header that changes the result.
6. **CORS:** QUERY isn't safelisted, so browsers send a preflight. Include it in `Access-Control-Allow-Methods`. Answer OPTIONS with 204. Test cross-origin from a real browser.
7. **Validate strictly.** Unknown keys are errors (422), not silently ignored. Cap body size while reading. Cap anything the query can multiply.
8. **Same authorization as GET.** Safe doesn't mean public.
9. **Document it.** If your spec version has a native `query` operation, use it. Otherwise use an extension, and say so in the guide. Document the GET twin and the 400, 415 and 422 split.
10. **Clients:** add a typed helper rather than passing method strings at each call site.

## Fallback when a layer blocks QUERY

- Prefer moving the route behind a layer that passes the method.
- Otherwise accept POST with `X-HTTP-Method-Override: QUERY` on that route only. Treat it exactly as QUERY, with no side effects, and document it. Never accept the override on other routes.

## Testing

- Each QUERY route: happy path; missing Content-Type (400); wrong type (415); invalid body (422); oversized body (413); CORS preflight; ETag and 304; and `Content-Location` returns the same result through GET.
- Run these tests against the deployed service, through every layer.
