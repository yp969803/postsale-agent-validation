#!/usr/bin/env bash
# Reproduce the post-sale benchmark. Synthetic accounts; see README.md.
#   bash demo.sh            tests, regenerate cases, rules checker, results.md (no paid calls)
#   RUN_LLM=1 bash demo.sh  also runs the two LLM checkers (276 calls to `claude -p`)
set -euo pipefail
cd "$(dirname "$0")"

echo "== 1. tests"
python3 -m unittest discover -s tests

echo "== 2. regenerate cases and answer key (deterministic, seed 42)"
python3 generate.py

echo "== 3. rules checker (deterministic, k=3)"
python3 run_checkers.py --checker rules --split all --k 3

if [ "${RUN_LLM:-0}" = "1" ]; then
  echo "== 4. LLM checkers (needs the claude CLI, logged in)"
  python3 run_checkers.py --checker llm_brief_only --split all --k 3
  python3 run_checkers.py --checker llm_with_sources --split all --k 3
else
  echo "== 4. LLM checkers skipped (set RUN_LLM=1 to run them); saved findings are used if present"
fi

echo "== 5. score and write results"
python3 make_results.py --k 3
echo "done: results/results.md"
