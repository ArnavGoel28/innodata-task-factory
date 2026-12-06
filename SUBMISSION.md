# Submission — Innodata AI Hackathon, Track 1: Coding Task Factory

**Repository:** https://github.com/ArnavGoel28/innodata-task-factory
**Chosen repository:** pallets/click, release `8.5.1`, base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
**Demo video:** _(link added by the team)_

## One-line summary

A Python pipeline that reads pallets/click at a pinned release and automatically produces Harbor 0.25.x
feature-development task packages. Each package is validated in Docker before it is kept: its feature tests fail
on the base commit, pass with the reference patch, all 2,459 existing tests keep passing, and mutants of the patch
are caught.

## The pain point it solves

Public coding benchmarks leak into model training data, and once they do, scores stop measuring skill. This factory
turns any release of a repository into **fresh, never-published, Docker-validated feature tasks on demand**, so an
evaluation set can be regenerated before every model is tested. Every task proves itself: its tests fail without the
feature, pass with the reference patch, keep the whole existing suite green, and catch partial implementations
(mutation testing per patch hunk). Rejected candidates and their reasons are kept as evidence.

**Roadmap** (not built for this submission): difficulty calibration by running real coding agents through Harbor on
each task; checking proposed features against the upstream default branch, not only the base release; a per-task
quality report scoring instruction clarity against what the tests check.

## How it works

1. Builds the task image from the base commit and collects every existing test (pass_to_pass).
2. Maps click's public API with `ast` and asks Gemini for one new feature per library area (7 areas), so tasks
   differ in behaviour, not wording. Ideas whose new names already exist upstream are dropped.
3. For each idea, Gemini writes `instruction.md`, exact search/replace edits and a pytest module. Edits are applied
   on a clean git worktree; `git diff` is the reference patch.
4. Docker validation: base run, oracle run, and one mutant per patch hunk. Rejections are fed back to the model
   (up to 3 attempts per idea).
5. Packages are written in Harbor layout and checked with `harbor run -a nop` (expect 0.0) and
   `harbor run -a oracle` (expect 1.0).

## Results

See the Results section of TECHNICAL.md (filled from `tasks/summary.json` and `validation/harbor_results.json`).

## Deliverables in the repository

| Deliverable | Where |
|---|---|
| Runnable source code + setup | `factory/`, `README.md`, `requirements.txt` |
| Sample outputs (task packages) | `tasks/` |
| Validation evidence | `tasks/summary.json`, `validation/` (Harbor results + logs, factory run logs incl. rejections) |
| Technical explanation | `TECHNICAL.md` |
| Walkthrough demo | video link above |

## Models and tools declared

Gemini `gemini-3.8-flash` (Google AI Studio free tier) via `google-genai`; Harbor 0.25.0; Docker; Git; pytest 8.4.
The pipeline code was written with Claude Code (Anthropic) as a coding assistant.
