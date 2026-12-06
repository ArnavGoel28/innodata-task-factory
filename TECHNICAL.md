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
- **Whitespace-tolerant edit matching:** if a search block does not match exactly, it is matched line by line
  ignoring indentation and trailing spaces, and only if that finds exactly one location. The result is still a
  normal patch that must pass the full Docker validation, so this cannot let a wrong edit through.
- **Free-tier limits:** at most 2 concurrent model calls; on 429/503 the call backs off 30-90 s (up to 6 tries)
  and then fails loudly. Ideas are built in parallel because they are independent.
- **One shared image per base commit** for validation, built from the same Dockerfile shipped in each task.

## Models and tools

- Model backends (`TASK_FACTORY_BACKEND`): `api` = Gemini via `google-genai` (AI Studio key), `claude` = Claude
  Code CLI in print mode with all tools disabled, `gemini-cli` = Gemini CLI. Each task's `task.toml` records the
  model that generated it. **`gemini-cli` does not work with personal Google accounts** (Google now refuses them
  and points to Antigravity); it is kept only for accounts where the CLI is still served.
- **What generated the submitted tasks:** 1 task by Gemini `gemini-3.5-flash-lite` (free tier), 4 tasks by Claude
  Sonnet through the Claude Code CLI (`TASK_FACTORY_BACKEND=claude`, `TASK_FACTORY_MODEL=sonnet`).
  Why the mix: the run started on `gemini-3.8-flash`, whose free tier allows 20 requests per model per day; that
  quota and `gemini-3.7-flash`'s ran out, `gemini-3.6/3.5-flash` returned 503 (overloaded), and
  `gemini-3.5-flash-lite` hit its quota after one accepted task. The factory resumed on Claude for the rest.
  The full history, including the quota errors, is in `validation/factory-run-*.log`.
- Harbor 0.25.0, Docker, Git, pytest 8.4.
- The pipeline code was written with Claude Code (Anthropic) as a coding assistant.

## Validation evidence

- `tasks/summary.json`: per task, feature-test count, local base/oracle rewards, mutants killed / total,
  attempts needed.
- `validation/harbor_results.json` and `validation/harbor/<task>/<agent>/harbor.log`: Harbor rewards and logs.
- `work/factory-run.log` (copied to `validation/factory-run.log`): the full generation log, including
  rejected attempts and their reasons.

## Results (submitted run, 2026-12-06)

Base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (click 8.5.1). Existing suite in the task image:
2,434 passed, 24 skipped, 0 failed (2,459 collected test ids used as pass_to_pass).

| Task | Area | Model | Feature tests | Mutants killed | Attempts | Harbor nop | Harbor oracle |
|---|---|---|---|---|---|---|---|
| click-choice-type-with-prefix-matching | parameter types | Claude Sonnet | 10 | 2/4 | 2 | 0.0 | 1.0 |
| click-completion-descriptions-for-choice-values-via-dict | shell completion | Claude Sonnet | 7 | 2/3 | 3 | 0.0 | 1.0 |
| click-group-command-aliases-for-alias-resolution | command groups / lifecycle | Claude Sonnet | 7 | 4/4 | 2 | 0.0 | 1.0 |
| click-result-stdout-lines-and-stderr-lines-helpers | CliRunner testing utilities | Claude Sonnet | 7 | 0/0 (single hunk) | 1 | 0.0 | 1.0 |
| click-environment-variable-snapshot-context-manager-in-c | CliRunner testing utilities | Gemini 3.5 flash-lite | 3 | 0/0 (single hunk) | 1 | 0.0 | 1.0 |

**Harbor matrix: 10/10 checks matched** (`validation/harbor_results.json`, logs in `validation/harbor/`).
In every oracle run all 2,459 existing tests passed; in every base run every feature test failed.

Notes, stated plainly:
- **Mutants 0/0:** a single-hunk patch has no partial mutant (removing its only hunk is the base commit, where
  the feature tests are already shown to fail). Surviving mutants elsewhere are hunks the tests do not cover
  (for example docs or `to_info_dict` additions).
- **Two tasks share the CliRunner area.** The model shortened the area label in the second run, so the exact-string
  area check did not match. The behaviours differ (an environment-snapshot context manager vs. output-line
  helpers on `Result`), but both live in `testing.py`. The check now compares label prefixes.
- **`local_base_reward` / `local_oracle_reward` in `tasks/summary.json` are not meaningful** (computed before the
  fail_to_pass list exists, so they read 0.0). Harbor's rewards above are authoritative; the fields were removed
  from the code after this run. The recorded file was left as produced.
- **Rejections are part of the evidence:** `validation/factory-run-*.log` shows candidates rejected for edits that
  did not match the source, patches that broke existing click tests (`test_light_imports`, `test_info_dict`),
  feature tests that failed with the reference patch, and tests that already passed without the feature.
- **One scripted post-run fix (documented manual fix):** `harbor lint` flagged the generated packages for a
  top-level `base_commit` (unknown field; the value is kept under `[metadata]`), an unpinned `pytest==8.4.*`, and a
  shared verifier. `factory/apply_lint_fixes.py` changed only `task.toml` and `environment/Dockerfile` (pin
  `pytest==8.4.2`, the version already installed; shared verifier kept on purpose and the rule ignored with a
  reason, because the tests must run against the agent's edited repo in place). The factory templates now produce
  this form directly. Instructions, patches and tests were not touched. `harbor lint` is clean and the Harbor matrix
  was re-run after the fix (`validation/harbor_results.json`).

## Known limitations

- Feature quality depends on the model; validation proves the tests are consistent with the reference patch
  and catch partial implementations, not that the feature is the best design.
- Mutation testing removes whole hunks; it does not do finer-grained operator mutation.
- The novelty check is name-based; a feature with new names but behaviour equivalent to an existing option
  would not be caught.
