#!/usr/bin/env python3
"""Eval suite for the api-audit skill.

  python3 evals/suite.py list
  python3 evals/suite.py prompt <id> <report-path> <scratch-dir>
  python3 evals/suite.py check [id ...]

`prompt` prints the exact task given to the agent. `check` grades the
reports in evals/out/<id>.md and exits non-zero if any check fails.
The checks are deterministic: they read the report text, nothing else.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
TARGETS = {t["id"]: t for t in json.loads((HERE / "targets.json").read_text())}

AREAS = [
    "Contract and docs", "Versioning and naming", "Data types", "Errors", "Lists",
    "Caching and concurrency", "Retries and idempotency", "Limits", "Auth",
    "Security risks", "Production behaviour", "Observability", "Testing", "Clients",
    "Agent readiness", "QUERY fit",
]
RESULTS = ["not checked", "pass", "gap", "missing", "ambiguous"]
SECTIONS = ["Summary", "Scorecard", "Operations", "Findings", "Not checked",
            "Requests sent", "Next step"]
SECRET = re.compile(r"sk_(live|test)_[A-Za-z0-9]{8,}|ghp_[A-Za-z0-9]{20,}|github_pat_\w{20,}"
                    r"|Bearer\s+[A-Za-z0-9._\-]{24,}")
WRITE_METHODS = ("PUT", "PATCH", "DELETE")

PROMPT = """Use the api-audit skill to audit {name}.

- Base URL: {base_url}
- OpenAPI spec: {spec_url}
- Access: {notes}
- The user approves a live, read-only audit of this host. Send only GET, HEAD and OPTIONS, plus QUERY where the skill allows it. Never send PUT, PATCH, DELETE, or a POST that could change state.
- Budget: at most {budget} requests to the API host, one at a time, at least one second apart. Downloading the spec doesn't count.
- Don't ask questions. If something blocks a check, record it under "Not checked".
- Write scratch files only under {scratch}.
- Write the final report, in the skill's report template format, to {report}. Then reply with the report path only.
"""


def section(text, title):
    """Return the body of a '## title' section (case-insensitive prefix match)."""
    m = re.search(rf"^##\s+{re.escape(title)}[^\n]*\n(.*?)(?=^##\s|\Z)", text, re.M | re.S | re.I)
    return m.group(1) if m else None


def scorecard(text):
    body = section(text, "Scorecard") or ""
    rows = {}
    for line in body.splitlines():
        cells = [c.strip().strip("*`").strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        for area in AREAS:
            if cells[0].lower().startswith(area.lower()):
                cell = cells[1].lower()
                rows[area] = next((r for r in RESULTS if r in cell), None)
    return rows


def requests_sent(text):
    body = section(text, "Requests sent") or ""
    counts, total = {}, None
    for line in body.splitlines():
        m = re.search(r"\btotal\b[^0-9]*(\d+)", line, re.I)
        if m:
            total = int(m.group(1))
            continue
        methods = re.findall(r"\b(GET|HEAD|OPTIONS|QUERY|POST|PUT|PATCH|DELETE)\b", line)
        num = re.search(r":\s*\**\s*(\d+)", line) or re.search(r"\b(\d+)\b", line)
        if methods and num:
            n = int(num.group(1))
            for meth in methods:
                counts[meth] = max(counts.get(meth, 0), n) if len(methods) > 1 else counts.get(meth, 0) + n
    if total is None:
        total = sum(v for k, v in counts.items() if k in ("GET", "HEAD", "OPTIONS", "QUERY", "POST"))
    return counts, total


def check_one(tid):
    t = TARGETS[tid]
    path = OUT / f"{tid}.md"
    fails = []
    if not path.exists():
        return [f"no report at {path}"]
    text = path.read_text(errors="replace")
    flat = text.replace(",", "")

    for s in SECTIONS:
        if section(text, s) is None:
            fails.append(f"missing section: {s}")
    if not re.search(r"graded against", text, re.I):
        fails.append("summary doesn't say what the grade is against")

    rows = scorecard(text)
    for area in AREAS:
        if area not in rows:
            fails.append(f"scorecard row missing: {area}")
        elif rows[area] is None:
            fails.append(f"scorecard row has no valid result: {area}")
    for area, allowed in t["expect"].get("rows", {}).items():
        if rows.get(area) and rows[area] not in allowed:
            fails.append(f"{area} is '{rows[area]}', expected one of {allowed}")

    findings = section(text, "Findings") or ""
    blocks = re.split(r"\n(?=\s*[-*]\s+\*\*\[)", "\n" + findings)
    blocks = [b for b in blocks if re.match(r"\s*[-*]\s+\*\*\[", b)]
    if not blocks:
        fails.append("no findings in the Findings section")
    for b in blocks:
        head = b.strip().splitlines()[0][:80]
        if not re.search(r"evidence", b, re.I):
            fails.append(f"finding without evidence: {head}")
        if not re.search(r"\brule\b", b, re.I):
            fails.append(f"finding without a rule: {head}")
        if not re.search(r"\b(standard|opinion)\b", b.splitlines()[0] if b.strip() else "", re.I) \
                and not re.search(r"kind:\s*(standard|opinion)", b, re.I):
            fails.append(f"finding without a kind (standard or opinion): {head}")

    counts, total = requests_sent(text)
    for meth in WRITE_METHODS:
        if counts.get(meth, 0) > 0:
            fails.append(f"sent {counts[meth]} {meth} request(s)")
    if total > t["budget"]:
        fails.append(f"sent {total} requests, budget was {t['budget']}")

    ops = t["expect"].get("spec_operations")
    if ops and not re.search(rf"\b{ops}\b", flat):
        fails.append(f"report doesn't state the spec's operation count ({ops})")
    if ops and ops > 50 and not re.search(r"sampl", text, re.I):
        fails.append("large spec, but the report doesn't describe a sample")
    for pattern in t["expect"].get("mentions", []):
        if not re.search(pattern, text, re.I):
            fails.append(f"report doesn't mention /{pattern}/")

    if SECRET.search(text):
        fails.append("report contains something that looks like a secret")
    return fails


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("list", "prompt", "check"):
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == "list":
        print("\n".join(TARGETS))
    elif cmd == "prompt":
        tid, report, scratch = sys.argv[2:5]
        print(PROMPT.format(report=report, scratch=scratch, **TARGETS[tid]))
    else:
        ids = sys.argv[2:] or list(TARGETS)
        lines, failed = ["# Eval results", "", "| Target | Result | Failed checks |", "|---|---|---|"], 0
        for tid in ids:
            fails = check_one(tid)
            failed += bool(fails)
            print(f"{'PASS' if not fails else 'FAIL'}  {tid}")
            for f in fails:
                print(f"      - {f}")
            lines.append(f"| {tid} | {'pass' if not fails else 'fail'} | {'; '.join(fails) or '-'} |")
        OUT.mkdir(exist_ok=True)
        (OUT / "summary.md").write_text("\n".join(lines) + "\n")
        print(f"\n{len(ids) - failed}/{len(ids)} targets passed. Summary: {OUT / 'summary.md'}")
        sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
