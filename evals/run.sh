#!/usr/bin/env bash
# Run the api-audit eval suite against live APIs, then grade the reports.
#
#   AGENT_CMD='<command>' ./evals/run.sh [target-id ...]
#
# AGENT_CMD must read a task on stdin and run it with these skills installed,
# with network access. It is split on spaces, so use a wrapper script if your
# command needs quoting.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${AGENT_CMD:?Set AGENT_CMD to a command that reads a task on stdin}"

if [ "$#" -gt 0 ]; then ids=("$@"); else mapfile -t ids < <(python3 evals/suite.py list); fi
mkdir -p evals/out

for id in "${ids[@]}"; do
  report="$PWD/evals/out/$id.md"
  scratch="$(mktemp -d)"
  rm -f "$report"
  echo "== $id"
  python3 evals/suite.py prompt "$id" "$report" "$scratch" \
    | $AGENT_CMD > "evals/out/$id.log" 2>&1 \
    || echo "   agent exited with an error (see evals/out/$id.log)"
done

python3 evals/suite.py check "${ids[@]}"
