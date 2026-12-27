#!/usr/bin/env python3
"""Copy one eval round's reports and verifications into evals/receipts/<round>/,
with machine-specific paths removed, and write a summary table.

  python3 evals/publish.py <source-dir> <round-name>

<source-dir> holds <id>.md (audit reports) and <id>.verify.md (verifications).
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOTALS = re.compile(r"confirmed\s+(\d+),\s*partly right\s+(\d+),\s*false positive\s+(\d+),\s*"
                    r"unsupported\s+(\d+),\s*misgraded\s+(\d+),\s*false negatives\s+(\d+)", re.I)


def clean(text):
    # Scratch folders become a plain "probes/" reference; repo paths become relative.
    text = re.sub(r"/tmp/[^\s`)'\"]*?/(eval\d*-[a-z]+)/", "scratch/", text)
    text = re.sub(r"/tmp/[^\s`)'\"]+", "scratch/", text)
    text = re.sub(r"/home/[^\s`)'\"]*?/mstack/", "", text)
    text = re.sub(r"/home/[^\s`)'\"]+", "local/", text)
    return text


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, name = Path(sys.argv[1]), sys.argv[2]
    out = HERE / "receipts" / name
    out.mkdir(parents=True, exist_ok=True)
    rows, sums = [], [0] * 6
    for report in sorted(src.glob("*.md")):
        if report.name.endswith(".verify.md"):
            continue
        tid = report.stem
        (out / report.name).write_text(clean(report.read_text(errors="replace")))
        verify = src / f"{tid}.verify.md"
        nums = None
        if verify.exists():
            vtext = clean(verify.read_text(errors="replace"))
            (out / verify.name).write_text(vtext)
            m = TOTALS.findall(vtext)
            nums = [int(x) for x in m[-1]] if m else None
        if nums:
            sums = [a + b for a, b in zip(sums, nums)]
        cells = " | ".join(str(n) for n in nums) if nums else "not verified | | | | |"
        rows.append(f"| [{tid}]({report.name}) | {cells} |")
    total = " | ".join(f"**{n}**" for n in sums)
    (out / "README.md").write_text(
        f"# Eval receipts: {name}\n\n"
        "Each audit report was checked item by item by a separate agent against the saved raw "
        "requests and responses, the spec, and the rule text. Raw probe files are not published.\n\n"
        "| Target | Confirmed | Partly right | False positive | Unsupported | Misgraded | Missed |\n"
        "|---|---|---|---|---|---|---|\n" + "\n".join(rows) +
        f"\n| **Total** | {total} |\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
