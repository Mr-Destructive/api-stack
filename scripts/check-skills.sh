#!/usr/bin/env bash
# Checks the skills in this repo: frontmatter, description length,
# file references, and no machine-specific paths.
set -u
cd "$(dirname "$0")/.."
fail=0
err() { echo "ERROR: $*"; fail=1; }

for dir in skills/*/; do
  name=$(basename "$dir")
  file="$dir/SKILL.md"
  [ -f "$file" ] || { err "$name: missing SKILL.md"; continue; }

  # Frontmatter: first line is ---, with name and description before the next ---.
  if [ "$(sed -n 1p "$file")" != "---" ]; then err "$name: no frontmatter"; continue; fi
  front=$(awk 'NR>1 && /^---$/ {exit} NR>1 {print}' "$file")
  fname=$(printf '%s\n' "$front" | sed -n 's/^name: *//p' | head -1)
  desc=$(printf '%s\n' "$front" | sed -n 's/^description: *//p' | head -1 | tr -d '"')
  [ "$fname" = "$name" ] || err "$name: frontmatter name is '$fname'"
  [ -n "$desc" ] || err "$name: empty description"
  words=$(printf '%s' "$desc" | wc -w)
  [ "$words" -le 40 ] || err "$name: description is $words words (max 40)"

  # Every references/ path mentioned must exist.
  while read -r ref; do
    [ -e "$dir/$ref" ] || err "$name: mentions $ref, which does not exist"
  done < <(grep -oE 'references/[A-Za-z0-9_./-]+\.md' "$file" | sort -u)

  # Scripts this skill tells the agent to run must exist (mentions of
  # another skill's script name that skill in the same line, and are skipped).
  while read -r line; do
    printf '%s' "$line" | grep -qE '`[a-z-]+` skill' && continue
    for ref in $(printf '%s' "$line" | grep -oE 'scripts/[A-Za-z0-9_./-]+\.(py|sh)'); do
      [ -e "$dir/$ref" ] || err "$name: mentions $ref, which does not exist"
    done
  done < <(grep -E 'scripts/[A-Za-z0-9_./-]+\.(py|sh)' "$file")

  # Length guard: long files are hard to load.
  lines=$(wc -l < "$file")
  [ "$lines" -le 150 ] || err "$name: SKILL.md is $lines lines (max 150)"
done

# No machine-specific or personal paths anywhere in the repo.
if grep -rnE '/home/|/tmp/|scratchpad|/Users/' --exclude-dir=.git --exclude-dir=.github --exclude-dir=__pycache__ --exclude-dir=out --exclude=check-skills.sh --exclude=publish.py . ; then
  err "machine-specific path found (see above)"
fi

[ "$fail" -eq 0 ] && echo "All skill checks passed."
exit "$fail"
