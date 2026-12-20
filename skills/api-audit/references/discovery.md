# Finding the surface

Use these sources in order. Stop at the first one that gives a complete list, but check it against the next one.

1. **Contract.** An OpenAPI document or similar spec. Also check where the docs page loads its spec from, since the path may not be the standard one.
2. **Written docs.** A README, docs site, API reference or changelog. Note which are about the routes and which are about the product.
3. **Gateway or proxy config,** if the user provides it. It can add, remove or rewrite routes, so the live surface may differ from the code.
4. **Live discovery.** The root index, docs links, and any operation list the API serves about itself. Also check the legacy paths the index mentions.
5. **Code.** Read the entry point and find every call that binds a path and method to a handler. Do not assume a framework. A router may be custom or wrapped in helper functions, so follow the wrappers until you reach the actual path and method.

Record where each operation came from. If two sources disagree, that disagreement is a finding, not something to resolve by choosing one.

Code is evidence, not the contract. A route that exists only in code is a finding, and so is a documented route that code does not implement.
