#!/bin/bash
# Factory-side validation (not part of the task). Runs in the task image with
# /tests, /solution and /out mounted. Writes one grade JSON per scenario.
cd /app
run() { bash /tests/test.sh > "/out/$1.log" 2>&1; cp /logs/verifier/grade.json "/out/$1.json"; }
reset() { git checkout -q . && git clean -fdq src tests; }

run base
if ! git apply --whitespace=nowarn /solution/solution.patch 2> /out/apply.err; then
  exit 0
fi
run oracle
for m in /out/mutants/*.patch; do
  [ -e "$m" ] || continue
  reset
  git apply --whitespace=nowarn "$m" 2>/dev/null && run "mutant_$(basename "$m" .patch)"
done
reset
