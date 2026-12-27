# Going deep

Generic checks find generic problems. The findings that matter come from where an API's own sources disagree, and from the parts its users depend on most.

## Pick the areas

Choose three to five areas for depth, and name them in Scope:

- the core resources most clients use (the guide's first examples)
- anything that moves money, sends messages or deletes data
- search, filtering and paging
- long-running or async work
- anything unusual: a custom method, header, envelope or paging style

## Compare the three sources

For each area, compare what the docs say, what the spec declares, and what the server does. Every disagreement is a finding. Check:

- **Limits:** the guide's or description's maximum, the schema's `maximum`, `maxItems` and `maxLength`, and what the server accepts. A limit stated only in prose is a Contract and docs finding. Send the maximum and the maximum plus one.
- **Enums and formats:** does the server reject a value outside the enum, or a malformed date?
- **Parameter encoding:** does `a,b` behave the way the spec's `style` and `explode` say, and the way the description says?
- **Required fields and defaults:** what happens when a value is missing, and which default applies.
- **Error shapes:** the same error on different routes, and the spec's error schema against the live body (extra or missing fields).
- **Headers:** documented against sent: rate limits (do the remaining counts fall as you spend them, or jump between instances?), `ETag`, request id, `Location` on 201, and `Vary` for every request header that changes the response, including version headers.
- **Status codes:** documented against returned, for the same case.

- **Results:** read the data, not just the status. Look for duplicates, wrong order, and fields that differ from the schema.
- **Descriptions against shape:** a description that says "form data" or "comma-separated" must match where and how the parameters are declared.
- **Every media type:** if the API serves JSON and XML, check each against the schema (XML element names are case-sensitive).
- **Spec examples:** compare them with live bodies. An example with an error code or field the server never sends misleads every client generated from it.
- **Undocumented headers:** headers the server always sends (a version header, say) but the spec never mentions.
- **Declared URLs:** fetch every URL the spec declares (servers, auth URLs, docs links). A broken one is a Contract and docs finding.

## Push on edges, safely

Read-only probes that show design quality: boundaries (0, negative, maximum plus one), wrong types, unknown parameters, empty and very long strings, unusual `Accept` values, conditional requests, version headers, and trailing slashes or case changes in paths. Watch for silent failures: a 200 with an empty result where an error was due is worse than a 400.

## Look for patterns

- **Consistency:** does one concept (paging, errors, names, timestamps) behave the same across groups?
- **Root causes:** when several findings share a cause, such as a generator default or a missing shared layer, say so once in Insights.
- **Copied definitions:** responses a route can't produce (a 415 on a GET) point to copy-pasted spec entries.

## Record strengths

Note what the API does well and others could copy (a clear idempotency model, consistent conditional requests, precise error codes), with evidence. They go in Insights.

## Turn counts into findings

Every non-zero problem count from spec stats (secured operations without 401 or 403, creates without `Location`, nested GET parameters, numbers that hold money, broken refs, errors documented only as `default`) becomes a finding, an opinion, or a stated reason why not.
