#!/usr/bin/env python3
"""Summarise an OpenAPI document so an audit can score the whole spec,
not just the operations it probes.

Usage: python3 spec_stats.py <spec.json|spec.yaml> [--json]

Reads JSON with the standard library. YAML needs PyYAML installed.
Prints counts only; it never contacts the API.
"""
import json
import re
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


EXTERNAL = {"__external_ref__": True}


def make_resolver(doc):
    def resolve(node, depth=0):
        while isinstance(node, dict) and "$ref" in node and depth < 20:
            ref = node["$ref"]
            if not ref.startswith("#/"):
                return node  # external refs are not followed
            target = doc
            for part in ref[2:].split("/"):
                part = part.replace("~1", "/").replace("~0", "~")
                if isinstance(target, dict) and isinstance(target.get("$ref"), str) \
                        and not target["$ref"].startswith("#"):
                    return EXTERNAL  # the path continues inside another file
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


OFFSET_PARAMS = {"page", "per_page", "page_size", "pagesize", "offset", "skip"}
CURSOR_PARAMS = {"cursor", "after", "before", "starting_after", "ending_before", "page_token",
                 "pagetoken", "next_token", "continuation", "since"}
MONEY_NAME = re.compile(r"(amount|price|cost|fee|balance|spend|charge|usd|eur)", re.I)
NOT_MONEY = re.compile(r"(percent|rate|ratio|quantity|count|time|score)", re.I)
MONEY_DESC = re.compile(r"\b(USD|EUR|currency|cents|dollars)\b")


def is_nested(sch, items):
    """True for inputs that don't fit cleanly in a URL: arrays of objects,
    maps keyed by input, or objects that contain objects or arrays of objects."""
    if not isinstance(sch, dict):
        return False
    if sch.get("type") == "array":
        return isinstance(items, dict) and items.get("type") == "object"
    if sch.get("type") == "object" or "properties" in sch:
        if isinstance(sch.get("additionalProperties"), dict) or sch.get("additionalProperties") is True:
            return True
        for v in (sch.get("properties") or {}).values():
            if isinstance(v, dict) and (v.get("type") == "object" or (
                    v.get("type") == "array" and isinstance(v.get("items"), dict)
                    and v["items"].get("type") == "object")):
                return True
    return False


def has_example(media):
    return any(k in media for k in ("example", "examples")) or (
        isinstance(media.get("schema"), dict) and "example" in media["schema"])


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    doc = load(sys.argv[1])
    if not isinstance(doc, dict) or not ("openapi" in doc or "swagger" in doc) or "paths" not in doc:
        sys.exit("Not an OpenAPI document. If you downloaded it, follow redirects "
                 "(curl -L) and check the file starts with an openapi or swagger field.")
    resolve = make_resolver(doc)
    s = Counter()
    methods = Counter()
    op_ids = Counter()
    op_tags = Counter()
    error_media = Counter()
    nested_examples = []
    headers_seen = Counter()
    all_headers = Counter()

    for path, method, op, item in operations(doc):
        s["operations"] += 1
        methods[method] += 1
        for tag in op.get("tags") or []:
            op_tags[str(tag)] += 1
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

        # Operation-level parameters override path-level ones with the same name and location.
        merged = {}
        for p in list(item.get("parameters") or []) + list(op.get("parameters") or []):
            p = resolve(p)
            if isinstance(p, dict):
                merged[(str(p.get("name", "")).lower(), p.get("in"))] = p
        query_names = {name for (name, where) in merged if where == "query"}
        if method == "get":
            paged_offset = bool(query_names & OFFSET_PARAMS)
            paged_cursor = bool(query_names & CURSOR_PARAMS)
            s["paging_offset"] += paged_offset and not paged_cursor
            s["paging_cursor"] += paged_cursor and not paged_offset
            s["paging_both"] += paged_offset and paged_cursor
            for (name, where), p in merged.items():
                sch = resolve(p.get("schema") or {})
                items = resolve(sch.get("items") or {}) if isinstance(sch, dict) else {}
                nested = is_nested(sch, items)
                if where == "query" and nested:
                    s["get_ops_with_nested_query_params"] += 1
                    if len(nested_examples) < 8:
                        nested_examples.append(f"GET {path} ({name})")
                    break
        codes = {str(c) for c in (op.get("responses") or {})}
        if method == "post" and "201" in codes:
            created = resolve((op.get("responses") or {}).get("201") or {})
            s["creates_201"] += 1
            if not any(h.lower() == "location" for h in (created.get("headers") or {})):
                s["creates_201_without_location"] += 1
        secured = op.get("security") if "security" in op else doc.get("security")
        if secured and any(req for req in secured) and not codes & {"401", "403"}:
            if codes & {"4XX", "4xx"}:
                s["secured_ops_with_only_4xx_range"] += 1
            else:
                s["secured_ops_without_401_or_403"] += 1
        for p in merged.values():
            if p.get("in") == "header":
                name = str(p.get("name", "")).lower()
                all_headers["request:" + name] += 1
                if name in WATCH_HEADERS:
                    headers_seen["request:" + name] += 1

        body = resolve(op.get("requestBody") or {})
        content = (body.get("content") or {}) if isinstance(body, dict) else {}
        schemas = [resolve((m or {}).get("schema") or {}) for m in content.values()]
        empty = bool(content) and all(
            isinstance(sc, dict) and sc.get("type", "object") == "object"
            and not sc.get("properties") and not any(
                k in sc for k in ("items", "oneOf", "anyOf", "allOf", "$ref", "additionalProperties")
                if not (k == "additionalProperties" and sc.get(k) is False))
            for sc in schemas)
        if content and method in ("get", "head", "delete"):
            s["get_head_delete_declaring_any_body"] += 1
        if content and empty:
            s["empty_request_bodies"] += 1
        elif content:
            s["request_bodies"] += 1
            if method in ("get", "head", "delete"):
                s["request_bodies_on_get_head_delete"] += 1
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
                if not content:
                    s["error_responses_without_body"] += 1
                s["error_responses_default_only" if code == "default" else "error_responses_specific"] += 1
                for mt in content:
                    error_media[mt] += 1
            for h in (resp.get("headers") or {}):
                all_headers["response:" + h.lower()] += 1
                if h.lower() in WATCH_HEADERS:
                    headers_seen["response:" + h.lower()] += 1

    # Every local $ref must resolve.
    unresolved = []
    via_external = []

    def walk(node):
        if isinstance(node, dict):
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/"):
                target = resolve({"$ref": ref})
                if target is EXTERNAL:
                    via_external.append(ref)
                elif target == {}:
                    unresolved.append(ref)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(doc)

    formats = Counter()
    money = []
    null_keywords = []
    mismatched = []
    dates_without_format = []
    allowed_null = {"default", "example", "const", "nullable", "enum"}

    def walk_schemas(node):
        if isinstance(node, dict):
            fmt = node.get("format")
            if isinstance(fmt, str) and fmt in ("date-time", "date", "unix-time", "int64", "double", "float", "decimal"):
                formats[fmt] += 1
            t = node.get("type")
            if isinstance(t, str):
                tset = {t}
            elif isinstance(t, list) and all(isinstance(x, str) for x in t):
                tset = set(t)
            else:
                tset = set()
            if tset and (("minLength" in node or "maxLength" in node or "pattern" in node) and "string" not in tset
                         or ("minItems" in node or "maxItems" in node) and "array" not in tset):
                mismatched.append(sorted(k for k in ("minLength", "maxLength", "pattern", "minItems", "maxItems") if k in node)[0])
            if "description" in node or "type" in node:
                for k, v in node.items():
                    if v is None and k not in allowed_null:
                        null_keywords.append(k)
            for name, prop in (node.get("properties") or {}).items() if isinstance(node.get("properties"), dict) else []:
                prop = resolve(prop) if isinstance(prop, dict) else prop
                types = prop.get("type") if isinstance(prop, dict) else None
                is_string = types == "string" or (isinstance(types, list) and "string" in types)
                if is_string and re.search(r"(_at|_on|_date|^date)$", str(name)) and not prop.get("format"):
                    dates_without_format.append(name)
                if isinstance(prop, dict) and prop.get("type") == "number" and (
                        (MONEY_NAME.search(str(name)) and not NOT_MONEY.search(str(name)))
                        or MONEY_DESC.search(str(prop.get("description", "")))):
                    money.append(name)
            for k, v in node.items():
                if k not in ("example", "examples", "default", "enum", "const", "x-examples"):
                    walk_schemas(v)
        elif isinstance(node, list):
            for v in node:
                walk_schemas(v)
    walk_schemas(doc)

    tags = doc.get("tags") or []
    schemes = (doc.get("components") or {}).get("securitySchemes") or {}
    out = {
        "openapi": doc.get("openapi") or doc.get("swagger"),
        "title": (doc.get("info") or {}).get("title"),
        "paths": len(doc.get("paths") or {}),
        "operations_by_method": dict(methods.most_common()),
        "counts": {k: s.get(k, 0) for k in (
            "operations", "missing_operationId", "missing_summary", "missing_description",
            "deprecated", "operation_level_security", "request_bodies", "empty_request_bodies",
            "request_bodies_on_get_head_delete", "request_bodies_with_example",
            "request_bodies_strict", "success_responses", "success_responses_with_example",
            "error_responses", "error_responses_specific", "error_responses_default_only", "error_responses_without_body",
            "secured_ops_without_401_or_403", "secured_ops_with_only_4xx_range",
            "get_head_delete_declaring_any_body", "paging_offset", "paging_cursor", "paging_both",
            "get_ops_with_nested_query_params", "creates_201", "creates_201_without_location")},
        "duplicate_operationIds": sorted(k for k, v in op_ids.items() if v > 1)[:20],
        "unresolved_refs": len(unresolved),
        "refs_through_external_files": len(via_external),
        "unresolved_ref_examples": sorted(set(unresolved))[:5],
        "error_response_media_types": dict(error_media.most_common(10)),
        "nested_get_examples": nested_examples,
        "schema_formats": dict(formats.most_common()),
        "keywords_on_wrong_type": len(mismatched),
        "keywords_on_wrong_type_examples": sorted(set(mismatched))[:5],
        "schema_keywords_set_to_null": len(null_keywords),
        "null_keyword_examples": sorted(set(null_keywords))[:6],
        "date_named_fields_without_format": len(dates_without_format),
        "date_field_examples": sorted(set(dates_without_format))[:6],
        "money_like_number_fields": len(money),
        "money_like_examples": sorted(set(money))[:8],
        "watched_headers_documented": dict(sorted(headers_seen.items())),
        "all_headers_documented": dict(all_headers.most_common(15)),
        "tags_defined": len(tags),
        "tags_used_by_operations": len(op_tags),
        "tags_used_but_not_defined": len(set(op_tags) - {str((t or {}).get("name")) for t in tags}),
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
