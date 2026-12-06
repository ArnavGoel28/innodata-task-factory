"""Coding Task Factory (Innodata AI Hackathon, Track 1).

Reads a local clone of pallets/click at a pinned commit and produces Harbor 0.25
task packages for new feature work. Every package is validated in Docker before
it is written: feature tests fail on the base commit, pass with the reference
patch, the whole existing suite keeps passing, and mutants of the patch are
caught by the feature tests.

    python factory/factory.py --repo work/click --count 5 --out tasks
"""

import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from google import genai
from google.genai import types

ROOT = Path(__file__).resolve().parent
TEMPLATES = ROOT / "templates"
REPO_URL = "https://github.com/pallets/click.git"
DEFAULT_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"  # click 8.5.1 release tag
# KEY=value lines from .env, without overriding variables already set in the shell.
_env = ROOT.parent / ".env"
for _line in (_env.read_text().splitlines() if _env.exists() else []):
    if "=" in _line and not _line.lstrip().startswith("#"):
        _k, _v = _line.split("=", 1)
        os.environ.setdefault(_k.strip(), _v.strip().strip('"'))

# claude: Claude Code CLI login; api: Gemini via GEMINI_API_KEY; gemini-cli: Gemini CLI login
BACKEND = os.environ.get("TASK_FACTORY_BACKEND", "api")
MODEL = os.environ.get("TASK_FACTORY_MODEL") or {"api": "gemini-3.8-flash"}.get(BACKEND, f"{BACKEND}-default")
MAX_ATTEMPTS = 3
GIT_LOCK = threading.Lock()

# One task per area, so the five tasks differ in behaviour, not wording.
AREAS = [
    "parameter types and value validation (src/click/types.py)",
    "option and argument parsing behaviour (src/click/core.py, src/click/parser.py)",
    "help page and usage formatting (src/click/formatting.py, src/click/core.py)",
    "the CliRunner testing utilities (src/click/testing.py)",
    "shell completion (src/click/shell_completion.py)",
    "terminal UI helpers such as prompt, confirm, style, echo (src/click/termui.py, src/click/utils.py)",
    "context, command groups and command lifecycle (src/click/core.py)",
]


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def sh(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")  # LF: these run in Linux containers


# ---------- repository ----------

def api_digest(repo):
    """Public functions and classes per module, so the model knows what already exists."""
    lines = []
    for f in sorted((repo / "src/click").glob("*.py")):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        names = []
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and not node.name.startswith("_"):
                if isinstance(node, ast.ClassDef):
                    methods = [n.name for n in node.body if isinstance(n, ast.FunctionDef) and not n.name.startswith("__")]
                    names.append(f"{node.name}({', '.join(methods[:25])})")
                else:
                    names.append(node.name)
        if names:
            lines.append(f"src/click/{f.name}: {'; '.join(names)}")
    return "\n".join(lines)


def image_for(commit, task_dir_for_build):
    tag = f"taskfactory-click:{commit[:7]}"
    if sh(["docker", "image", "inspect", tag]).returncode != 0:
        log(f"building {tag}")
        r = sh(["docker", "build", "-q", "-t", tag, str(task_dir_for_build)])
        if r.returncode:
            sys.exit(f"docker build failed:\n{r.stderr[-3000:]}")
    return tag


def existing_tests(image):
    """Node ids of the existing suite at the base commit (the pass_to_pass list)."""
    r = sh(["docker", "run", "--rm", image, "python", "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "tests"])
    ids = [l for l in r.stdout.splitlines() if "::" in l]
    if not ids:
        sys.exit(f"could not collect existing tests:\n{r.stdout[-2000:]}{r.stderr[-2000:]}")
    return ids


# ---------- model ----------

def parse_json(text):
    """The model's reply as JSON; tolerates a Markdown fence or text around the object."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    return json.loads(text[text.find("{"): text.rfind("}") + 1])


_client = None


def ask_api(prompt, temperature):
    global _client  # keep one client: a temporary one is closed before its request is sent
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not set (needed for TASK_FACTORY_BACKEND=api)")
    # 5-minute cap per call (ms): a stalled request otherwise blocks its task forever.
    _client = _client or genai.Client(api_key=key, http_options=types.HttpOptions(timeout=300_000))
    r = _client.models.generate_content(
        model=MODEL, contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json", temperature=temperature,
            thinking_config=types.ThinkingConfig(thinking_level=os.environ.get("TASK_FACTORY_THINKING", "low"))),
    )
    return r.text


def ask_cli(prompt, _temperature):
    """Gemini CLI in headless, read-only mode, signed in with the user's Google account."""
    exe = shutil.which("gemini")
    if not exe:
        raise RuntimeError("gemini CLI not found on PATH (npm install -g @google/gemini-cli, then sign in)")
    args = [exe, "-p", "Reply with the JSON object only.", "-o", "json", "--approval-mode", "plan",
            "--skip-trust"]  # safe: runs in an empty temp dir with no project config
    if os.environ.get("TASK_FACTORY_MODEL"):
        args += ["-m", os.environ["TASK_FACTORY_MODEL"]]
    # Empty cwd so no project config or files leak into the prompt.
    r = subprocess.run(args, input=prompt, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", cwd=tempfile.mkdtemp(prefix="tf-gemini-"), timeout=900)
    if r.returncode:
        raise RuntimeError(f"gemini CLI exit {r.returncode}: {(r.stderr or r.stdout)[-800:]}")
    return json.loads(r.stdout[r.stdout.find("{"):])["response"]


def ask_claude(prompt, _temperature):
    """Claude Code in print mode with every tool disabled: a plain text-in, JSON-out call."""
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("claude CLI not found on PATH")
    args = [exe, "-p", "--output-format", "json", "--tools", "", "--no-session-persistence"]
    if os.environ.get("TASK_FACTORY_MODEL"):
        args += ["--model", os.environ["TASK_FACTORY_MODEL"]]
    r = subprocess.run(args, input=prompt + "\n\nReply with the JSON object only.", capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=tempfile.mkdtemp(prefix="tf-claude-"), timeout=900)
    out = json.loads(r.stdout) if r.stdout.strip().startswith("{") else {}
    if r.returncode or out.get("is_error"):
        raise RuntimeError(f"claude exit {r.returncode}: {(out.get('result') or r.stderr or r.stdout)[-800:]}")
    return out["result"]


# Free-tier quotas are per minute: cap concurrent model calls (TASK_FACTORY_CONCURRENCY, default 2).
MODEL_SLOTS = threading.Semaphore(int(os.environ.get("TASK_FACTORY_CONCURRENCY", "2")))


def ask(client, prompt, temperature=0.4):
    backend = {"api": ask_api, "gemini-cli": ask_cli, "claude": ask_claude}[BACKEND]
    for attempt in range(6):
        try:
            with MODEL_SLOTS:
                return parse_json(backend(prompt, temperature))
        except Exception as e:  # quota, overload or malformed JSON: back off and retry, then give up loudly
            busy = any(c in str(e) for c in ("429", "503", "RESOURCE_EXHAUSTED", "UNAVAILABLE"))
            log(f"model call failed ({str(e)[:160]}); retry {attempt + 1}/6")
            time.sleep(min(90, 30 * (attempt + 1)) if busy else 5)
    raise RuntimeError("model kept failing")


IDEA_PROMPT = """You design realistic feature-development tasks for the Python library click (pallets/click),
at release 8.5.1. Existing public API:
{digest}

Propose exactly one NEW feature for each area below. Rules:
- A genuine new capability or a change to existing behaviour that a maintainer could plausibly merge.
  Not a bug fix, not a refactor, not docs-only.
- It must NOT already exist in click (check the API above). Prefer small-to-medium scope: 20-120 lines of source.
- It must be testable with plain pytest and click.testing.CliRunner, with no network, files outside tmp_path,
  or real credentials.
- Features must differ in behaviour, rules or interactions, not just names.
- Avoid these already-generated features: {avoid}

Areas:
{areas}

Return JSON: {{"ideas": [{{"area": str, "title": str, "summary": str (3-5 sentences describing exact behaviour,
public names, defaults and error cases), "files": [up to 2 paths under src/click/ to change],
"new_names": [new public identifiers or parameter names the feature introduces]}}]}}"""

IMPLEMENT_PROMPT = """You are implementing a feature in click (pallets/click 8.5.1) and writing its task package.

Feature: {title}
{summary}

Current source of the files you may change:
{sources}

Example of the existing test style (excerpt):
{test_style}

Return JSON with:
- "instruction": the complete task statement in Markdown for an engineer who sees only this text and the repo.
  State the public API (names, signatures, defaults), exact behaviour, edge cases and error messages that the
  tests check. Do not mention the hidden tests or the reference solution.
- "edits": list of {{"path": str, "search": str, "replace": str}}. "search" must be copied exactly from the
  current source and occur exactly once in that file; keep edits minimal and in click's style (type hints,
  docstrings with a versionadded/versionchanged note "8.6").
- "test_code": a complete pytest module (imports click and uses click.testing.CliRunner where useful) with
  4-10 focused tests of the new behaviour. Every test must fail on the current code and pass after the edits.
  Do not import new names at module top level; import them inside tests. No network, no sleeps.
{feedback}"""


def propose(client, digest, count, avoid):
    data = ask(client, IDEA_PROMPT.format(
        digest=digest, avoid="; ".join(avoid) or "none",
        areas="\n".join(f"- {a}" for a in AREAS)), temperature=0.9)
    return data["ideas"]


def is_novel(repo, idea):
    src = "\n".join(p.read_text(encoding="utf-8") for p in (repo / "src/click").glob("*.py"))
    taken = [n for n in idea.get("new_names", []) if re.search(rf"\b{re.escape(n)}\b", src)]
    return not taken, taken


# ---------- building one candidate ----------

def fuzzy_replace(text, search, replace):
    """Exact match first; else match line by line ignoring indentation and trailing spaces,
    shifting the replacement by the same indentation offset. Returns (new_text, count)."""
    n = text.count(search)
    if n:
        return (text.replace(search, replace), 1) if n == 1 else (text, n)
    lines, want = text.split("\n"), [l for l in search.strip("\n").split("\n")]
    key = [l.strip() for l in want]
    hits = [i for i in range(len(lines) - len(key) + 1)
            if all(lines[i + k].strip() == key[k] for k in range(len(key)))]
    if len(hits) != 1:
        return text, len(hits)
    i = hits[0]
    indent = lambda s: len(s) - len(s.lstrip())
    shift = indent(lines[i]) - indent(want[0])
    fixed = [(" " * shift + l) if shift > 0 and l.strip() else (l[-shift:] if shift < 0 and l[:-shift].strip() == "" else l)
             for l in replace.strip("\n").split("\n")]
    return "\n".join(lines[:i] + fixed + lines[i + len(key):]), 1


assert fuzzy_replace("a\n    x = 1\n    y\nb", "x = 1  \ny", "x = 2\ny") == ("a\n    x = 2\n    y\nb", 1)
assert fuzzy_replace("x\nx", "x", "y")[1] == 2


def make_patch(repo, commit, edits):
    """Apply search/replace edits on a clean worktree and return the git diff."""
    wt = Path(tempfile.mkdtemp(prefix="tf-wt-"))
    shutil.rmtree(wt)
    with GIT_LOCK:  # git worktree bookkeeping is not safe under concurrent calls
        # LF checkout, matching the Linux container, so the patch has no line-ending noise on Windows.
        sh(["git", "-c", "core.autocrlf=false", "-C", str(repo), "worktree", "add", "-q", "--detach", str(wt), commit])
        sh(["git", "-C", str(wt), "config", "core.autocrlf", "false"])
    try:
        for e in edits:
            f = wt / e["path"]
            if not f.is_file() or not e["path"].startswith("src/click/"):
                return None, f"edit targets a file outside src/click or missing: {e['path']}"
            text = f.read_text(encoding="utf-8")
            new, n = fuzzy_replace(text, e["search"], e["replace"])
            if n != 1:
                return None, f"search block occurs {n} times in {e['path']} (must be exactly once):\n{e['search'][:400]}"
            f.write_text(new, encoding="utf-8", newline="\n")
        diff = sh(["git", "-C", str(wt), "diff"]).stdout
        return (diff or None), (None if diff else "edits produced an empty diff")
    finally:
        with GIT_LOCK:
            sh(["git", "-C", str(repo), "worktree", "remove", "--force", str(wt)])


def split_hunks(patch):
    """[(file_header, [hunk, ...]), ...] for building mutants."""
    files = []
    for chunk in re.split(r"(?m)^(?=diff --git )", patch):
        if not chunk.strip():
            continue
        head, *hunks = re.split(r"(?m)^(?=@@ )", chunk)
        files.append((head, hunks))
    return files


def mutants(patch):
    """Each mutant is the reference patch with one hunk left out: a deliberately incomplete implementation."""
    files = split_hunks(patch)
    out = []
    for fi, (_, hunks) in enumerate(files):
        for hi in range(len(hunks)):
            parts = []
            for fj, (head, hs) in enumerate(files):
                keep = [h for k, h in enumerate(hs) if not (fj == fi and k == hi)]
                if keep:
                    parts.append(head + "".join(keep))
            if parts:
                out.append("".join(parts))
    return out


def package(task_dir, idea, gen, patch, commit, p2p, f2p):
    if task_dir.exists():
        shutil.rmtree(task_dir)
    dockerfile = (TEMPLATES / "Dockerfile").read_text().replace("{repo_url}", REPO_URL).replace("{base_commit}", commit)
    write(task_dir / "environment/Dockerfile", dockerfile)
    write(task_dir / "instruction.md", gen["instruction"].strip() + "\n")
    write(task_dir / "solution/solution.patch", patch)
    write(task_dir / "solution/solve.sh", (TEMPLATES / "solve.sh").read_text())
    write(task_dir / "tests/test.sh", (TEMPLATES / "test.sh").read_text())
    write(task_dir / "tests/grade.py", (TEMPLATES / "grade.py").read_text())
    write(task_dir / "tests/test_feature.py", gen["test_code"].strip() + "\n")
    write(task_dir / "tests/pass_to_pass.json", json.dumps(p2p, indent=1))
    write(task_dir / "tests/fail_to_pass.json", json.dumps(f2p, indent=1))
    write(task_dir / "task.toml", f'''schema_version = "1.4"

[metadata]
title = {json.dumps(idea["title"])}
area = {json.dumps(idea["area"])}
repository = "pallets/click"
repository_url = "{REPO_URL}"
base_commit = "{commit}"
base_ref = "8.5.1"
language = "python"
test_runner = "pytest"
license = "BSD-3-Clause"
task_type = "feature"
generator = "innodata-task-factory"
model = "{MODEL}"

# The verifier must test the agent's edited repo in place (SWE-bench style), so it shares the agent sandbox.
[metadata.harbor.lint]
ignore = ["shared-verifier"]

[verifier]
timeout_sec = 900.0

[agent]
timeout_sec = 1800.0

[environment]
build_timeout_sec = 900.0
''')


def validate(image, task_dir, patch):
    """Run base, oracle and mutant scenarios in the task image. Returns (report, problem)."""
    out = Path(tempfile.mkdtemp(prefix="tf-out-"))
    muts = mutants(patch)
    for i, m in enumerate(muts):
        write(out / "mutants" / f"{i:02d}.patch", m)
    shutil.copy(TEMPLATES / "validate.sh", out / "validate.sh")
    r = sh(["docker", "run", "--rm",
            "-v", f"{(task_dir / 'tests').resolve()}:/tests:ro",
            "-v", f"{(task_dir / 'solution').resolve()}:/solution:ro",
            "-v", f"{out}:/out", image, "bash", "/out/validate.sh"], timeout=1200)
    load = lambda n: json.loads((out / f"{n}.json").read_text()) if (out / f"{n}.json").exists() else None
    base, oracle = load("base"), load("oracle")
    apply_err = (out / "apply.err").read_text().strip() if (out / "apply.err").exists() else ""
    if oracle is None:
        return None, f"reference patch did not apply: {apply_err or r.stderr[-1500:]}"

    feat_oracle = oracle["feature_results"]
    feat_base = base["feature_results"] if base else {}
    log_tail = lambda n: (out / f"{n}.log").read_text(errors="replace")[-2500:]
    if not feat_oracle:
        return None, f"no feature tests ran with the patch applied (import or syntax error?):\n{log_tail('oracle')}"
    failing = [t for t, o in feat_oracle.items() if o != "passed"]
    if failing:
        return None, f"feature tests fail WITH the reference patch: {failing}\n{log_tail('oracle')}"
    if oracle["pass_to_pass_failed"]:
        return None, f"the patch breaks existing tests: {oracle['pass_to_pass_failed'][:10]}\n{log_tail('oracle')}"
    if base and base["pass_to_pass_failed"]:
        return None, f"existing tests fail at the base commit (environment problem): {base['pass_to_pass_failed'][:5]}"
    passing_at_base = [t for t, o in feat_base.items() if o == "passed"]
    if passing_at_base:
        return None, f"these feature tests already pass WITHOUT the feature, so they test nothing new: {passing_at_base}"

    killed = []
    for i in range(len(muts)):
        m = load(f"mutant_{i:02d}")
        if m is not None:
            killed.append(any(o != "passed" for o in m["feature_results"].values()) or bool(m["pass_to_pass_failed"]))
    report = {
        "fail_to_pass": sorted(feat_oracle),
        "feature_tests": len(feat_oracle),
        "pass_to_pass": oracle["pass_to_pass_total"],
        "mutants": len(killed), "mutants_killed": sum(killed),
    }
    if killed and not any(killed):
        return None, "no mutant was caught: removing any single part of the patch still passes all feature tests, so the tests are too weak"
    return report, None


def build_task(client, repo, commit, image, idea, p2p, task_dir, style):
    sources = "\n\n".join(f"### {p}\n```python\n{(repo / p).read_text(encoding='utf-8')}\n```"
                          for p in idea["files"] if (repo / p).is_file())
    feedback = ""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        log(f"  attempt {attempt}: generating implementation and tests")
        gen = ask(client, IMPLEMENT_PROMPT.format(title=idea["title"], summary=idea["summary"],
                                                  sources=sources, test_style=style, feedback=feedback), 0.3)
        patch, problem = make_patch(repo, commit, gen.get("edits", []))
        if patch:
            # f2p is unknown until the oracle run; validate with an empty list, then record it.
            package(task_dir, idea, gen, patch, commit, p2p, [])
            report, problem = validate(image, task_dir, patch)
            if report:
                package(task_dir, idea, gen, patch, commit, p2p, report["fail_to_pass"])
                report["attempts"] = attempt
                return report
        log(f"  rejected: {problem.splitlines()[0][:200]}")
        feedback = (f"\nYour previous attempt was rejected by automated validation:\n{problem}\n"
                    "Fix the cause and return the full JSON again.\nPrevious edits:\n"
                    f"{json.dumps(gen.get('edits', []))[:6000]}\nPrevious tests:\n{gen.get('test_code', '')[:6000]}")
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, required=True, help="local clone of pallets/click")
    ap.add_argument("--commit", default=DEFAULT_COMMIT)
    ap.add_argument("--count", type=int, default=5)
    ap.add_argument("--out", type=Path, default=Path("tasks"))
    args = ap.parse_args()

    client = None  # the backend is chosen in ask()
    repo, commit = args.repo.resolve(), args.commit
    if len(commit) != 40:
        sys.exit("--commit must be the full 40-character hash")
    if sh(["git", "-C", str(repo), "cat-file", "-e", f"{commit}^{{commit}}"]).returncode:
        sys.exit(f"{commit} is not in {repo}")

    build_ctx = Path(tempfile.mkdtemp(prefix="tf-img-"))
    write(build_ctx / "Dockerfile", (TEMPLATES / "Dockerfile").read_text().replace("{repo_url}", REPO_URL).replace("{base_commit}", commit))
    image = image_for(commit, build_ctx)
    p2p = existing_tests(image)
    log(f"base commit {commit[:12]}: {len(p2p)} existing tests")

    digest = api_digest(repo)
    style = sh(["git", "-C", str(repo), "show", f"{commit}:tests/test_options.py"]).stdout[:2500]
    args.out.mkdir(parents=True, exist_ok=True)
    summary = json.loads((args.out / "summary.json").read_text()) if (args.out / "summary.json").exists() else {}
    done = {v["title"] for v in summary.values()}
    used_areas = {v["area"] for v in summary.values()}

    rounds = 0
    while len(summary) < args.count and rounds < 4:
        rounds += 1
        todo = []
        for idea in propose(client, digest, args.count, sorted(done)):
            # Areas are compared by their leading words: the model sometimes shortens the label.
            if any(idea["area"][:25] == a[:25] for a in used_areas) or idea["title"] in done:
                continue
            novel, taken = is_novel(repo, idea)
            if not novel:
                log(f"skip '{idea['title']}': names already exist upstream {taken}")
                continue
            done.add(idea["title"])
            slug = re.sub(r"[^a-z0-9]+", "-", idea["title"].lower()).strip("-")[:50]
            todo.append((idea, args.out / f"click-{slug}"))
            log(f"candidate: {idea['title']}  [{idea['area']}]")
        # Ideas are independent, so build them in parallel; each one is validated on its own.
        with ThreadPoolExecutor(max_workers=len(todo) or 1) as pool:
            futures = {pool.submit(build_task, client, repo, commit, image, idea, p2p, d, style): (idea, d)
                       for idea, d in todo}
            for fut in as_completed(futures):
                idea, task_dir = futures[fut]
                try:
                    report = fut.result()
                except Exception as e:  # one broken idea must not lose the others
                    log(f"'{idea['title']}' crashed: {e}")
                    report = None
                if report is None or len(summary) >= args.count or any(idea["area"][:25] == a[:25] for a in used_areas):
                    log(f"dropped: {idea['title']}")
                    shutil.rmtree(task_dir, ignore_errors=True)
                    continue
                used_areas.add(idea["area"])
                summary[task_dir.name] = {"title": idea["title"], "area": idea["area"], **report}
                write(args.out / "summary.json", json.dumps(summary, indent=2))
                log(f"accepted: {idea['title']}: {report['feature_tests']} feature tests, "
                    f"mutants killed {report['mutants_killed']}/{report['mutants']}")
    log(f"done: {len(summary)} tasks in {args.out}")
    return 0 if len(summary) >= args.count else 1


if __name__ == "__main__":
    sys.exit(main())
