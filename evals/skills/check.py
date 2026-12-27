#!/usr/bin/env python3
"""Deterministic checks for the design and CLI skill evals.

  python3 evals/skills/check.py design <invoices|telemetry> <openapi.json>
  python3 evals/skills/check.py cli <schema.json> <design.md>

Each check prints PASS or FAIL. Exit code is the number of failures.
A judge agent scores the parts these checks can't see.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATS = ROOT / "skills" / "api-audit" / "scripts" / "spec_stats.py"
METHODS = ("get", "put", "post", "delete", "patch", "head", "options", "query")


def stats(path):
    out = subprocess.run([sys.executable, "-I", str(STATS), str(path), "--json"],
                         capture_output=True, text=True)
    if out.returncode:
        sys.exit(f"spec_stats failed: {out.stderr or out.stdout}")
    return json.loads(out.stdout)


def ops(doc):
    for path, item in (doc.get("paths") or {}).items():
        for m in METHODS:
            if isinstance(item.get(m), dict):
                yield path, m, item[m], item


def params(op, item):
    return [p for p in (item.get("parameters") or []) + (op.get("parameters") or []) if isinstance(p, dict)]


def resolve(doc, node):
    while isinstance(node, dict) and "$ref" in node and node["$ref"].startswith("#/"):
        cur = doc
        for part in node["$ref"][2:].split("/"):
            cur = cur.get(part, {}) if isinstance(cur, dict) else {}
        node = cur
    return node


def header_param(doc, op, item, name):
    return any(str(resolve(doc, p).get("name", "")).lower() == name and resolve(doc, p).get("in") == "header"
               for p in params(op, item))


def check_design(brief, path):
    doc = json.load(open(path))
    st = stats(path)
    c = st["counts"]
    text = json.dumps(doc).lower()
    results = []

    def ok(name, cond):
        results.append((name, bool(cond)))

    ok("spec parses and has operations", c["operations"] > 0)
    ok("every operation has an operationId", c["missing_operationId"] == 0)
    ok("every operation has a description", c["missing_description"] == 0)
    ok("no unresolved refs", st["unresolved_refs"] == 0)
    ok("error responses use one or two media types", 0 < len(st["error_response_media_types"]) <= 2)
    ok("no money held in binary floats", st["money_like_number_fields"] == 0)
    ok("date-named fields have a format", st["date_named_fields_without_format"] == 0)
    all_ops = list(ops(doc))

    if brief == "invoices":
        ok("a QUERY operation exists for the nested search", any(m == "query" for _, m, _, _ in all_ops))
        ok("a plain GET list of invoices exists",
           any(m == "get" and re.search(r"/invoices/?$", p) for p, m, _, _ in all_ops))
        creates = [(p, o, i) for p, m, o, i in all_ops if m == "post" and re.search(r"/(invoices|payments)/?$", p)]
        ok("creating invoices and payments accepts Idempotency-Key",
           creates and all(header_param(doc, o, i, "idempotency-key") for _, o, i in creates))
        ok("sending is a POST action sub-resource", any(m == "post" and "send" in p for p, m, _, _ in all_ops))
        ok("export is a job (202 on create, a status read)",
           any(m == "post" and "export" in p and "202" in (o.get("responses") or {}) for p, m, o, _ in all_ops)
           and any(m == "get" and "export" in p for p, m, _, _ in all_ops))
        ok("errors carry code, retryable and next_step (agent-ready)",
           all(k in text for k in ('"code"', '"retryable"', '"next_step"')))
        ok("lists return a next step (cursor or link)", "next_cursor" in text or "next" in text and "link" in text)
    else:
        ok("no QUERY operations (flat time ranges fit a GET)", not any(m == "query" for _, m, _, _ in all_ops))
        ok("a batch ingest operation caps items at 500", '"maxitems": 500' in text)
        ok("a live stream is described as text/event-stream", "text/event-stream" in text)
        ok("readings are read with a GET and from/to parameters",
           any(m == "get" and "reading" in p and {"from", "to"} <= {str(resolve(doc, x).get("name")) for x in params(o, i)}
               for p, m, o, i in all_ops))
        ok("config updates use If-Match", any(m in ("put", "patch") and header_param(doc, o, i, "if-match")
                                              for _, m, o, i in all_ops))
        ok("429 with Retry-After is documented", '"429"' in text and "retry-after" in text)
    return results


def check_cli(schema_path, doc_path):
    schema = json.load(open(schema_path))
    doc = Path(doc_path).read_text().lower()
    cmds = schema.get("commands") or []
    results = []

    def ok(name, cond):
        results.append((name, bool(cond)))

    flag_names = set()

    def collect(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if isinstance(v, str) and v.startswith("--") and k in ("name", "flag", "long", "option"):
                    flag_names.add(v.split("=")[0].split()[0].lower())
                collect(v)
        elif isinstance(node, list):
            for v in node:
                collect(v)
    collect(cmds)
    flags = " ".join(sorted(flag_names))
    ok("schema has schema_version", "schema_version" in schema)
    ok("schema lists at least 10 commands", len(cmds) >= 10)
    ok("every command declares an effect", cmds and all(str(c.get("effect")) in ("read", "write", "destructive") for c in cmds))
    ok("every command declares idempotency", cmds and all(isinstance(c.get("idempotent"), bool) for c in cmds))
    ok("delete commands are destructive",
       all(c.get("effect") == "destructive" for c in cmds if "delete" in str(c.get("name", "")).lower()))
    ok("no secret is taken as a flag", not any(re.fullmatch(r"--(api-key|apikey|token|password|secret)", f) for f in flag_names))
    ok("the doc requires --yes for destructive commands", "--yes" in doc)
    ok("the doc documents --json", "--json" in doc)
    ok("the doc has an exit code table with 0, 2 and 3", all(re.search(rf"\|\s*{n}\s*\|", doc) for n in (0, 2, 3)))
    ok("no --dry-run is offered (the API can't preview writes)", "--dry-run" not in flags)
    return results


def main():
    if len(sys.argv) != 4 or sys.argv[1] not in ("design", "cli"):
        sys.exit(__doc__)
    results = check_design(sys.argv[2], sys.argv[3]) if sys.argv[1] == "design" else check_cli(sys.argv[2], sys.argv[3])
    fails = 0
    for name, passed in results:
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
        fails += not passed
    print(f"\n{len(results) - fails}/{len(results)} checks passed")
    sys.exit(fails)


if __name__ == "__main__":
    main()
