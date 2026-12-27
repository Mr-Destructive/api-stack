# Edge cases and judgment calls

## What counts as read-only

- The docs must say the operation creates, stores and changes nothing. A description saying it only renders, previews, validates or calculates and returns the result counts. A bare name with no description doesn't.
- Never send a request that makes the server fetch a URL you supply. Mark those `not checked`.
- Invalid bodies to read-only POSTs are fine. Invalid bodies to writes need the user's approval, and only bodies the API must reject before writing, such as an unknown field.
- With no contract, a route counts as read-only only if the docs say it reads and the code makes no write calls. Say which evidence you used.
- Skip GETs the contract documents as creating or ending a session (login, logout) or changing data. Mark them `not checked`, with the verdict `n/a (session)`.
- A session is a cookie or token that authenticates later requests. Bot-protection and load-balancer cookies set on every response are not sessions.

## Probing edge cases

- **Fake credentials:** send an obviously fake value such as `invalid`. If the API rejects it as malformed before checking it, record that and mark the wrong-credential check `not checked`. Never send or write token-shaped values.
- **Auth first:** if the API answers 401 before checking the route or method and you have no credential, the probe that showed it counts. Skip the 405 check and mark it `not checked`.
- **Edge blocks:** a layer in front of the API may reject a method before the API sees it. Signs: an HTML body, a CDN error page, or missing headers the API always sends. Record it (inferred if unsure), mark the route's 405 check `not checked`, and send no more QUERY probes.
- **Oversized bodies:** only when the limit is documented. Otherwise `not checked`.
- **405 without QUERY:** if the edge blocks QUERY, a GET to a route documented as POST-only is the fallback for the 405 check. GET is safe. Record what came back.
- **Unknown GET parameters:** silently ignored parameters are an opinion, unless the docs promise strict input. A documented enum the API doesn't enforce (`sort=bogus` returns 200) is a Contract and docs finding: the live API contradicts the spec.
- **Budget:** per-group specs and docs pages are docs, not API requests.

## Contract sources

- **No spec at all:** say so, treat the written docs as the promise, and score Contract and docs `missing`.
- **Generated at runtime:** save the served copy to scratch and lint that.
- **Companion docs:** if the contract names another document as normative, it is contract text.
- **Sibling specs:** if the provider publishes several specs for one host (per tier, say), audit the one the user named and list the others in Scope. Routes only in a sibling spec aren't missing.
- **Provider docs:** read them where the spec is thin, and link them when you grade a convention.
- **Docs promise more than the spec:** score the feature from the docs, and raise a second finding under Contract and docs for the missing spec entry.
- **Live versus spec:** report what the API does. If the spec leaves out or contradicts it, that is a Contract and docs finding. For example, if reads reject unknown fields but the spec lacks `additionalProperties: false`, the agent-readiness item is yes and the spec gets a finding.

## Scoring judgment

- **Public by design:** if the contract or docs say the API is public, score Auth `pass` or `ambiguous`. Don't raise a finding per public route. If some routes do need auth but the spec declares no security schemes, that's a Contract and docs finding.
- **Contract-only evidence:** a finding can be high on the spec's evidence alone (a create with no idempotency key, say). Mark it inferred.
- **Declared but not enforced:** the contract declares auth but the server serves the route without it. High, unless the docs say it's a demo; then `gap` at medium, and say so in the summary.
- **No auth and no statement either way:** score Auth `ambiguous`, say what would settle it, and make any finding conditional.
- **Where auth codes go:** a wrong status for missing or bad credentials is scored under Errors. Auth covers who can call what. Optional auth (`security: [{}]`) means public-capable.
- **Two valid codes:** if the standard names only one, the other is low.
- **Deliberate deviation:** a project's own normative document may choose differently. It's a finding only if the reason isn't written down.
- **Rule written for a bigger system:** apply it as written, and say so in the summary.
- **Rows you can't see from outside:** for an API you don't own, score Clients from public official SDKs or CLIs, and Testing and Production behaviour from public evidence (status page, changelog, conformance suite). Otherwise `not checked: no access`.
- **A row with a key check unchecked:** score what you checked and name what you couldn't. A row can't be `pass` if a check that could be high wasn't run.
- **Documented alternative convention:** a provider's own convention instead of the standard's (an error envelope, `X-RateLimit-*` headers, a paging style) scores `gap` at medium, unless the difference hurts security, data or money. It counts only if the provider's docs describe it and the API applies it consistently. Mixed paging styles or a second error shape don't qualify. Score those by wording and impact, one finding per distinct shape.
