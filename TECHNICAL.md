# Technical Explanation

## Pipeline

`factory/factory.py`, one run:

1. **Pin the base.** Checks the full 40-char commit exists in the local clone, builds the task image from
   `factory/templates/Dockerfile` (click fetched at that exact commit, `pip install -e . pytest`), and
   collects every existing test id inside it. That list becomes `pass_to_pass.json` for every task.
2. **Map the API.** Parses `src/click/*.py` with `ast` into a digest of public functions, classes and methods,
   so the model knows what already exists.
3. **Propose features.** One model call proposes one feature per area from a fixed list of seven click areas
   (types, parsing, help formatting, CliRunner, shell completion, terminal UI, context/lifecycle). Each idea
   names the new public identifiers it introduces.
4. **Novelty check.** An idea is dropped if any of its new identifiers already appears in click's source, so
   generated features do not exist upstream at the base commit.
5. **Implement.** A second call gets the full source of the 1-2 files the idea touches and returns
   `instruction.md`, search/replace edits and a pytest module. Edits are applied on a clean `git worktree` at
   the base commit; each search block must match exactly once. `git diff` becomes `solution/solution.patch`.
6. **Validate in Docker** (`templates/validate.sh`, same image as Harbor uses):
   - base run: feature tests must not pass; every existing test must pass;
   - oracle run (patch applied): every feature test passes and no existing test regresses;
   - mutation run: for every hunk of the patch, the patch minus that hunk is applied; the feature tests
     should fail. A task with zero killed mutants is rejected as having tests too weak to matter.
7. **Repair loop.** On rejection the exact reason (apply error, failing ids, log tail, surviving mutants) is
   sent back to the model; up to 3 attempts per idea, then the idea is dropped.
8. **Package** in Harbor layout and record the report in `tasks/summary.json`.

`factory/harbor_check.py` then runs the official matrix on every package:
`harbor run -p <task> -a nop -k 1 -o <out> --no-delete -y` (expect 0.0) and the same with `-a oracle` (expect 1.0).

## Reward (tests/grade.py)

Runs the whole suite in-process with a tiny pytest plugin that records each node id's outcome
(a test passes only if setup, call and teardown pass). Any `pass_to_pass` test failing gives 0.0; otherwise
the reward is the share of `fail_to_pass` tests passing. `--continue-on-collection-errors` keeps a broken
feature-test import (expected at the base commit) from stopping the regression suite. Existing tests that
are skipped at the base commit (platform-specific) count as not failed.

## Task variation strategy

Variation is enforced structurally, not by wording: each accepted task must come from a different area of
the library, so tasks touch different modules and behaviours (validation rules vs. parsing vs. output
formatting vs. test tooling vs. completion). Titles of earlier tasks are fed back so later rounds avoid them.

## Decisions and assumptions

- **click over zod/jsoncpp:** fastest feedback loop (full suite ~11 s in Docker), small image.
- **Base commit:** release tag 8.5.1, the latest release at build time.
- **`less` in the image:** 24 existing `echo_via_pager` tests fail at the base commit without a pager
  binary. Installing `less` fixes the environment; no test was changed or skipped. After the fix:
  2434 passed, 24 skipped, 0 failed.
- **Search/replace edits instead of model-written diffs:** models produce unreliable hunk headers; exact
  text replacement plus `git diff` gives a patch that always applies.
- **One shared image per base commit** for validation, built from the same Dockerfile shipped in each task.

## Models and tools

- Gemini (`gemini-4-argon` by default, `TASK_FACTORY_MODEL` to change) via `google-genai`.
- Harbor 0.25.0, Docker, Git, pytest 8.4.
- The pipeline code was written with Claude Code (Anthropic) as a coding assistant.

## Validation evidence

- `tasks/summary.json`: per task, feature-test count, local base/oracle rewards, mutants killed / total,
  attempts needed.
- `validation/harbor_results.json` and `validation/harbor/<task>/<agent>/harbor.log`: Harbor rewards and logs.
- `work/factory-run.log` (copied to `validation/factory-run.log`): the full generation log, including
  rejected attempts and their reasons.

## Known limitations

- Feature quality depends on the model; validation proves the tests are consistent with the reference patch
  and catch partial implementations, not that the feature is the best design.
- Mutation testing removes whole hunks; it does not do finer-grained operator mutation.
- The novelty check is name-based; a feature with new names but behaviour equivalent to an existing option
  would not be caught.
