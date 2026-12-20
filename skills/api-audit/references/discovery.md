# Finding the surface

Use these sources in order. Check each against the next one.

1. **Contract:** an OpenAPI document or similar spec. Check where the docs page loads its spec from, since the path may not be the standard one.
2. **Normative companion docs:** if the contract names another document as normative, read it. It is contract text.
3. **Written docs:** a README, docs site, reference or changelog. Note which are about routes and which are about the product.
4. **Gateway or proxy config,** if the user provides it. It can add, remove or rewrite routes.
5. **Live discovery:** the root index, docs links, and any operation list the API serves. Check the legacy paths the index mentions.
6. **Code:** read the entry point, then every call that binds a path and method to a handler. Routers can be custom or wrapped in helpers, so follow the wrappers to the actual path and method.

Code is evidence, not the contract. A route that exists only in code is a finding, and so is a documented route that code does not implement.
