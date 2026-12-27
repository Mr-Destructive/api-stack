#!/usr/bin/env python3
"""Summarise an OpenAPI document so an audit can score the whole spec,
not just the operations it probes.

Usage: python3 spec_stats.py <spec.json|spec.yaml> [--json]

Reads JSON with the standard library. YAML needs PyYAML installed.
Prints counts only; it never contacts the API.
"""
import json
import sys
from collections import Counter

METHODS = ("get", "put", "post", "delete", "options", "head", "patch", "trace", "query")
WATCH_HEADERS = ("idempotency-key", "etag", "if-none-match", "if-match", "retry-after",
                 "ratelimit-limit", "ratelimit-remaining", "ratelimit-reset", "ratelimit-policy",
                 "x-ratelimit-limit", "x-ratelimit-remaining", "location", "content-location",
                 "accept-query", "deprecation", "sunset", "x-request-id")


def load(path):
    with open(path, "rb") as f:
        raw = f.read()
    try:
        return json.loads(raw)
    except ValueError:
        try:
            import yaml  # type: ignore
        except ImportError:
            sys.exit("This spec is YAML. Install PyYAML, or convert it to JSON first.")
        return yaml.safe_load(raw)


def make_resolver(doc):
    def resolve(node, depth=0):
        while isinstance(node, dict) and "$ref" in node and depth < 20:
            ref = node["$ref"]
            if not ref.startswith("#/"):
                return node  # external refs are not followed
            target = doc
            for part in ref[2:].split("/"):
                part = part.replace("~1", "/").replace("~0", "~")
                if not isinstance(target, dict) or part not in target:
                    return {}
                target = target[part]
            node, depth = target, depth + 1
        return node
    return resolve


def operations(doc):
    for path, item in (doc.get("paths") or {}).items():
        if not isinstance(item, dict):
            continue
        for method in METHODS:
            if isinstance(item.get(method), dict):
                yield path, method, item[method], item
        for method, op in (item.get("additionalOperations") or {}).items():
            if isinstance(op, dict):
                yield path, method.lower(), op, item


def has_example(media):
    return any(k in media for k in ("example", "examples")) or (
        isinstance(media.get("schema"), dict) and "example" in media["schema"])


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    doc = load(sys.argv[1])
    resolve = make_resolver(doc)
    s = Counter()
    methods = Counter()
    op_ids = Counter()
    error_media = Counter()
    headers_seen = Counter()

    for path, method, op, item in operations(doc):
        s["operations"] += 1
        methods[method] += 1
        if op.get("operationId"):
            op_ids[op["operationId"]] += 1
        else:
            s["missing_operationId"] += 1
        if not op.get("summary"):
            s["missing_summary"] += 1
        if not op.get("description"):
            s["missing_description"] += 1
        if op.get("deprecated"):
            s["deprecated"] += 1
        if "security" in op:
            s["operation_level_security"] += 1

        params = list(item.get("parameters") or []) + list(op.get("parameters") or [])
        for p in params:
            p = resolve(p)
            if isinstance(p, dict) and p.get("in") == "header":
                name = str(p.get("name", "")).lower()
                if name in WATCH_HEADERS:
                    headers_seen["request:" + name] += 1

        body = resolve(op.get("requestBody") or {})
        if body:
            s["request_bodies"] += 1
            content = body.get("content") or {}
            examples = False
            strict = False
            for media in content.values():
                media = media or {}
                examples = examples or has_example(media)
                schema = resolve(media.get("schema") or {})
                if isinstance(schema, dict) and schema.get("additionalProperties") is False:
                    strict = True
            s["request_bodies_with_example"] += examples
            s["request_bodies_strict"] += strict

        for code, resp in (op.get("responses") or {}).items():
            resp = resolve(resp)
            if not isinstance(resp, dict):
                continue
            code = str(code)
            content = resp.get("content") or {}
            if code.startswith("2"):
                s["success_responses"] += 1
                if any(has_example(m or {}) for m in content.values()):
                    s["success_responses_with_example"] += 1
            if code.startswith(("4", "5")) or code == "default":
                s["error_responses"] += 1
                for mt in content:
                    error_media[mt] += 1
            for h in (resp.get("headers") or {}):
                if h.lower() in WATCH_HEADERS:
                    headers_seen["response:" + h.lower()] += 1

    tags = doc.get("tags") or []
    schemes = (doc.get("components") or {}).get("securitySchemes") or {}
    out = {
        "openapi": doc.get("openapi") or doc.get("swagger"),
        "title": (doc.get("info") or {}).get("title"),
        "paths": len(doc.get("paths") or {}),
        "operations_by_method": dict(methods.most_common()),
        "counts": dict(s),
        "duplicate_operationIds": sorted(k for k, v in op_ids.items() if v > 1)[:20],
        "error_response_media_types": dict(error_media.most_common(10)),
        "headers_documented": dict(sorted(headers_seen.items())),
        "tags": len(tags),
        "tags_without_description": sum(1 for t in tags if not (t or {}).get("description")),
        "security_scheme_types": sorted({str((v or {}).get("type")) for v in schemes.values()}),
        "global_security": bool(doc.get("security")),
    }
    if "--json" in sys.argv:
        print(json.dumps(out, indent=2))
        return
    for k, v in out.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
