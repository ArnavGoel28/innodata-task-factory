# Coding Task Factory — Innodata AI Hackathon, Track 1

An automated pipeline that reads a local clone of **pallets/click** at a pinned release commit and produces
**Harbor 0.25.x** feature-development task packages. Every package is validated in Docker before it is
written, then checked with Harbor's `nop` and `oracle` agents.

- Repository: `pallets/click`, base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (release tag `8.5.1`)
- Pipeline language: Python. Generated tasks use click's own Python, dependencies and pytest.

## Requirements

- Docker (running), Git, Python 3.12+
- A model backend, set in the shell or in a `.env` file at the repo root (never commit it):
  - default: Gemini via `GEMINI_API_KEY` (`TASK_FACTORY_MODEL`, default `gemini-3.8-flash`; the free tier allows
    about 20 requests per model per day, so a full run may need a paid key or a second model)
  - or `TASK_FACTORY_BACKEND=claude` with the Claude Code CLI signed in (`TASK_FACTORY_MODEL=sonnet`), which is how
    4 of the 5 sample tasks were generated
  - optional: `TASK_FACTORY_CONCURRENCY` (default 2), `TASK_FACTORY_THINKING` (default `low`, Gemini only)

## Run

```bash
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
git clone https://github.com/pallets/click.git work/click

export GEMINI_API_KEY=...                            # never commit it
python factory/factory.py --repo work/click --count 5 --out tasks
python factory/harbor_check.py tasks                 # official nop / oracle matrix
```

The factory is resumable: it reads `tasks/summary.json` and only generates what is missing.

## Output

```
tasks/click-NN-<slug>/
  instruction.md              the only file the evaluated agent sees
  task.toml                   metadata, base_commit (40 chars), licence
  environment/Dockerfile      click at base_commit, deps installed
  solution/solve.sh           applies solution/solution.patch
  tests/test.sh               Harbor verifier entry point
  tests/grade.py              runs the suite, writes /logs/verifier/reward.txt
  tests/test_feature.py       new feature tests
  tests/fail_to_pass.json     feature test ids
  tests/pass_to_pass.json     every existing test id at base_commit
tasks/summary.json            per-task validation report (incl. mutation score)
validation/harbor_results.json  nop / oracle rewards from Harbor
```

See [TECHNICAL.md](TECHNICAL.md) for the design, assumptions and validation details.
