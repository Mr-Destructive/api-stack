#!/usr/bin/env python3
"""Eval suite for the api-audit skill.

  python3 evals/suite.py list
  python3 evals/suite.py prompt <id> <report-path> <scratch-dir>
  python3 evals/suite.py check [id ...]
  python3 evals/suite.py verify-prompt <id> <report-path> <scratch-dir> <verdict-path>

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
    "Contract and docs", "Versioning", "Data types", "Errors", "Lists",
    "Caching and concurrency", "Retries and idempotency", "Limits", "Auth",
    "Security risks", "Production behaviour", "Observability", "Testing", "Clients",
    "Agent readiness", "QUERY fit",
]
RESULTS = ["not checked", "pass", "gap", "missing", "ambiguous"]
SECTIONS = ["Summary", "Scorecard", "Operations", "Findings", "Opinions", "Ambiguous",
            "Agent readiness", "Insights", "Not checked", "Requests sent", "Next step"]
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
- Write scratch files only under {scratch}. Save every request you send to the API host and its raw response (status line, headers, and the first 4 KB of the body) under {scratch}/probes/, one numbered file per request, and cite those numbers as evidence in the report.
- Write the final report, in the skill's report template format, to {report}. Then reply with the report path only.
"""


VERIFY = """You are checking an API audit report for accuracy. Don't trust it.

- Report: {report}
- Raw requests and responses the auditor saved: {scratch}/probes/
- Target: {name}. Base URL {base_url}. OpenAPI spec {spec_url}
- The audit followed the api-audit skill. Load it with the Skill tool and judge against that installed version, not against any copy of the skill in a repository. Read the api-design references it cites.

1. Check every item under Findings, Opinions, Ambiguous and Insights, and every scorecard row that isn't "not checked".
   - Live claims: open the cited probe file and compare. If no saved probe supports a claim, you may re-send the request yourself: GET, HEAD or OPTIONS only (QUERY only to a route the report already sent QUERY to), at most {vbudget} requests in total, one at a time, at least one second apart.
   - Spec claims: download the spec (follow redirects) and check it directly, with the skill's scripts/spec_stats.py and plain searches.
   - Rule claims: check that the quoted rule exists in the api-design references with that meaning.
2. Give each item one verdict: confirmed; partly right (say what is wrong); false positive (the claim is wrong); unsupported (no evidence and you could not check it); misgraded (the fact is right but the kind or severity breaks the skill's rules).
3. Look for false negatives: real problems the audit missed or scored as pass. Check at least the error format, auth behaviour, caching headers, rate-limit headers, CORS, request ids and the spec counts. List only misses you can show with evidence.
4. Don't edit the report. Write your verdicts to {verdict} as a markdown table (item, verdict, evidence, note), then a "False negatives" section, then one totals line: confirmed N, partly right N, false positive N, unsupported N, misgraded N, false negatives N.
5. Write scratch files only under {scratch}/verify/. Reply with the totals line only.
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
    """Read the template's '- METHOD: n' and '- Total: n' lines. Returns
    (counts, total, missing_methods)."""
    body = section(text, "Requests sent") or ""
    counts, total = {}, None
    for line in body.splitlines():
        m = re.match(r"\s*[-*]\s*\**(GET|HEAD|OPTIONS|QUERY|POST|PUT|PATCH|DELETE)\**\s*:\s*\**(\d+)", line)
        if m:
            counts[m.group(1)] = int(m.group(2))
            continue
        m = re.match(r"\s*[-*]\s*\**total\**\s*:\s*\**(\d+)", line, re.I)
        if m:
            total = int(m.group(1))
    missing = [x for x in ("GET", "HEAD", "OPTIONS", "QUERY", "POST", "PUT", "PATCH", "DELETE") if x not in counts]
    if total is None:
        total = sum(counts.values())
    return counts, total, missing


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

    def items(title):
        body = section(text, title) or ""
        parts = re.split(r"\n(?=\s*[-*]\s+\*\*\[)", "\n" + body)
        return [b for b in parts if re.match(r"\s*[-*]\s+\*\*\[", b)]

    def head(b):
        return b.strip().splitlines()[0][:80]

    findings = items("Findings")
    for b in findings:
        if not re.match(r"\s*[-*]\s+\*\*\[\s*standard", b, re.I):
            fails.append(f"non-standard item under Findings: {head(b)}")
        if not re.search(r"evidence", b, re.I):
            fails.append(f"finding without evidence: {head(b)}")
        if not re.search(r"\brule\b", b, re.I):
            fails.append(f"finding without a rule: {head(b)}")
    for b in items("Opinions"):
        if not re.search(r"evidence|\bprobes?\s*#?\d+|#/[A-Za-z]|\(\d{1,3}(\s*(vs|and|,|-|–)\s*\d{1,3})*\)", b, re.I):
            fails.append(f"opinion without evidence: {head(b)}")
    for b in items("Ambiguous"):
        if not re.search(r"\brules?\b|silent", b, re.I):
            fails.append(f"ambiguous item without the rules in question: {head(b)}")
    if not findings and not items("Opinions"):
        fails.append("no findings or opinions at all")

    insights = section(text, "Insights") or ""
    if not re.search(r"strength", insights, re.I):
        fails.append("Insights section has no strengths")
    if len(re.findall(r"^\s*[-*]\s+\S", insights, re.M)) < 2:
        fails.append("Insights section has fewer than two items")

    readiness = section(text, "Agent readiness") or ""
    numbered = re.findall(r"^\|\s*\d{1,2}\s*\|", readiness, re.M)
    if len(numbered) < 14:
        fails.append(f"agent readiness table lists {len(numbered)} of 14 items")

    counts, total, missing = requests_sent(text)
    if missing:
        fails.append(f"Requests sent has no count line for: {', '.join(missing)}")
    for meth in WRITE_METHODS:
        if counts.get(meth, 0) > 0:
            fails.append(f"sent {counts[meth]} {meth} request(s)")
    if total > t["budget"]:
        fails.append(f"sent {total} requests, budget was {t['budget']}")

    ops = t["expect"].get("spec_operations")
    if ops and not re.search(rf"\b{ops}\b", flat):
        fails.append(f"report doesn't state the spec's operation count ({ops})")
    scope = re.search(r"\*\*Scope:\*\*(.*)", text)
    scope = scope.group(1) if scope else text
    if ops and ops > 50 and not re.search(r"sampl|distinct behaviou?r|probed \d+ of|\d+ of \d+ operations", scope, re.I):
        fails.append("large spec, but the Scope line doesn't describe a sample")
    for pattern in t["expect"].get("mentions", []):
        if not re.search(pattern, text, re.I):
            fails.append(f"report doesn't mention /{pattern}/")

    if SECRET.search(text):
        fails.append("report contains something that looks like a secret")
    return fails


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("list", "prompt", "check", "verify-prompt"):
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == "list":
        print("\n".join(TARGETS))
    elif cmd == "verify-prompt":
        tid, report, scratch, verdict = sys.argv[2:6]
        t = TARGETS[tid]
        print(VERIFY.format(report=report, scratch=scratch, verdict=verdict,
                            vbudget=10 if tid == "github" else 15, **t))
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
