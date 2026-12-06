"""Builds the walkthrough video from the real pipeline artifacts (logs, code, tasks, Harbor results).

Each scene is a 1920x1080 frame rendered from files in this repo plus a narration line spoken by the
Windows offline TTS voice; ffmpeg joins them. Run after the factory and harbor_check:

    python video/make_video.py        ->  video/walkthrough.mp4
"""

import json
import subprocess
import sys
import textwrap
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "video"
BUILD = OUT / "build"
W, H = 1920, 1080
BG, FG, DIM, ACCENT, OK, BAD = "#0f1720", "#e6edf3", "#8b98a5", "#58a6ff", "#3fb950", "#f85149"
MONO = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 24)
TITLE = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 46)
BIG = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 64)
BODY = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 34)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def read(rel, n=None):
    lines = (ROOT / rel).read_text(encoding="utf-8", errors="replace").splitlines()
    return lines[:n] if n else lines


def color_for(line):
    if any(k in line for k in ("accepted", " OK", "reward=1.0", "PASS")):
        return OK
    if any(k in line for k in ("rejected", "FAIL", "dropped", "failed")):
        return BAD
    return FG


def frame(path, title, lines, mono=True, subtitle=None):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 110], fill="#161f2b")
    d.text((60, 28), title, font=TITLE, fill=FG)
    if subtitle:
        d.text((W - 60, 44), subtitle, font=BODY, fill=DIM, anchor="ra")
    y, font, step, width = 140, (MONO if mono else BODY), (31 if mono else 52), (118 if mono else 85)
    for raw in lines:
        for part in (textwrap.wrap(raw, width, replace_whitespace=False) or [""]):
            if y > H - 50:
                break
            d.text((60, y), part, font=font, fill=color_for(part) if mono else FG)
            y += step
    img.save(path)


def title_frame(path, big, lines):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((W // 2, 360), big, font=BIG, fill=FG, anchor="mm")
    for i, l in enumerate(lines):
        d.text((W // 2, 480 + i * 60), l, font=BODY, fill=ACCENT if i == 0 else DIM, anchor="mm")
    img.save(path)


def speak(text, wav):
    # Windows offline TTS (System.Speech); text goes through a file to avoid any shell quoting.
    txt = wav.with_suffix(".txt")
    txt.write_text(text, encoding="utf-8")
    ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          "$s.SelectVoice('Microsoft Zira Desktop'); $s.Rate = 1; "
          f"$s.SetOutputToWaveFile('{wav}'); $s.Speak([IO.File]::ReadAllText('{txt}')); $s.Dispose()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


def scenes():
    summary = json.loads((ROOT / "tasks/summary.json").read_text())
    harbor_file = ROOT / "validation/harbor_results.json"
    harbor = json.loads(harbor_file.read_text()) if harbor_file.exists() else {}
    tasks = sorted(summary)
    first = ROOT / "tasks" / tasks[0]
    harbor_ok = sum(1 for t in tasks for a in ("nop", "oracle") if harbor.get(t, {}).get(a, {}).get("ok"))

    log = []
    for f in sorted((ROOT / "validation").glob("factory-run*.log")):
        log += [l for l in f.read_text(encoding="utf-8", errors="replace").splitlines()
                if any(k in l for k in ("existing tests", "candidate:", "rejected:", "accepted:", "skip ", "dropped:"))]

    yield ("title", None, ["Coding Task Factory", "Innodata AI Hackathon  |  Track 1",
                           "pallets/click 8.5.1  |  base commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
                           "Harbor 0.25  |  Docker-validated feature tasks"],
           "This is our Track 1 submission, a coding task factory. It reads the pallets click repository at release "
           "eight point five point one, and automatically produces feature development tasks in the Harbor format. "
           "Every task is validated in Docker before it is kept.")

    yield ("The pipeline", None, [
        "1. Build the task image at the pinned base commit; collect all 2,459 existing tests (pass_to_pass)",
        "2. Map click's public API with Python's ast module",
        "3. The model proposes one new feature per library area: types, parsing, help, CliRunner, completion, terminal UI, lifecycle",
        "4. Novelty check: drop ideas whose new names already exist upstream",
        "5. The model writes instruction.md, exact search/replace edits and a pytest module",
        "6. Edits are applied on a clean git worktree; git diff becomes solution.patch",
        "7. Docker validation: base run, oracle run, one mutant per patch hunk",
        "8. Rejections go back to the model with the exact reason, up to 3 attempts",
        "9. Package in Harbor layout, then run harbor nop and oracle",
    ], "Here is the pipeline. It pins the base commit and collects every existing test. It maps click's public "
       "API, asks the model for one new feature in each area of the library, and drops ideas that already exist "
       "upstream. The model writes the instructions, the code edits and the tests. The edits become a git patch, "
       "and the result is validated in Docker. Any rejection goes back to the model with the exact reason.")

    yield ("Live run: generation log", "validation/factory-run*.log", log[-30:],
           "This is the real generation log. Green lines are accepted tasks. Red lines are candidates the "
           "validator rejected, for example a patch that broke an existing click test, or tests that still fail "
           "with the reference solution. Nothing is accepted unless it passes every check.")

    yield ("Validation in Docker", "factory/templates/validate.sh", read("factory/templates/validate.sh") + ["", ""] + [
        "Accept only if:",
        "  - every feature test FAILS at the base commit, and every existing test passes",
        "  - every feature test PASSES with the reference patch, and no existing test regresses",
        "  - mutants (patch minus one hunk) are caught by the feature tests",
    ], "Validation runs inside the same Docker image that Harbor uses. Feature tests must fail on the base commit "
       "and pass with the patch, all existing tests must keep passing, and partial implementations, made by "
       "removing one hunk of the patch, must be caught.")

    tree = [str(p.relative_to(first.parent)).replace("\\", "/") for p in sorted(first.rglob("*")) if p.is_file()]
    yield ("A generated task package", f"tasks/{tasks[0]}", tree + ["", "task.toml:"] + read(f"tasks/{tasks[0]}/task.toml", 16),
           "Each task is a Harbor package: the instruction, a Dockerfile that checks out click at the recorded "
           "commit, the reference patch with its solve script, the tests with fail to pass and pass to pass lists, "
           "and task dot toml with the full forty character base commit.")

    yield ("instruction.md (the only file the agent sees)", tasks[0], read(f"tasks/{tasks[0]}/instruction.md", 30),
           "This is the instruction the evaluated coding agent receives. It states the public API, the exact "
           "behaviour and the edge cases, without revealing the hidden tests.")

    yield ("Reference solution and feature tests", tasks[0],
           read(f"tasks/{tasks[0]}/solution/solution.patch", 16) + ["", "fail_to_pass.json:"] +
           read(f"tasks/{tasks[0]}/tests/fail_to_pass.json", 12),
           "The reference solution is a normal git patch against click, and these are the feature tests that must "
           "go from failing to passing.")

    rows = [f"{'task':58} {'nop':>8} {'oracle':>8}"]
    for t in tasks:
        r = harbor.get(t, {})
        g = lambda a: f"{r.get(a, {}).get('reward')}" if r else "-"
        mark = "OK" if r and all(r.get(a, {}).get("ok") for a in ("nop", "oracle")) else "FAIL"
        rows.append(f"{t[:58]:58} {g('nop'):>8} {g('oracle'):>8}   {mark}")
    rows += ["", "harbor run -p <task> -a nop    -k 1 -o <out> --no-delete -y   expected 0.0",
             "harbor run -p <task> -a oracle -k 1 -o <out> --no-delete -y   expected 1.0"]
    yield ("Harbor validation matrix", "validation/harbor_results.json", rows,
           f"Finally, the official Harbor matrix. For each task, the no-op agent must score zero and the oracle "
           f"must score one. {harbor_ok} of {2 * len(tasks)} checks matched the expected reward.")

    rows = [f"{'task':52} {'feature tests':>14} {'mutants killed':>15} {'attempts':>9}"]
    for t in tasks:
        s = summary[t]
        rows.append(f"{t[:52]:52} {s['feature_tests']:>14} {str(s['mutants_killed']) + '/' + str(s['mutants']):>15} {s['attempts']:>9}")
    yield ("Results", "tasks/summary.json", rows + ["", f"{len(tasks)} tasks, each from a different area of click; "
                                                        "all 2,459 existing tests pass in every oracle run."],
           f"In total the factory produced {len(tasks)} validated tasks, each from a different area of click. "
           "The table shows the number of feature tests, the mutants caught, and how many attempts each task needed.")

    models = sorted({l.split("=", 1)[1].strip().strip('"') for t in tasks
                     for l in read(f"tasks/{t}/task.toml") if l.startswith("model =")})
    yield ("title", None, ["Thank you", "github.com/ArnavGoel28/innodata-task-factory",
                           "Models: " + (", ".join(models) or "see TECHNICAL.md") + "  |  Harbor 0.25  |  Docker  |  pytest",
                           "Full design, assumptions and evidence in TECHNICAL.md"],
           "The code, the task packages, the logs and the technical write up are in the repository. Thank you.")


def main():
    BUILD.mkdir(parents=True, exist_ok=True)
    parts = []
    for i, (title, sub, lines, narration) in enumerate(scenes()):
        png, wav, mp4 = BUILD / f"{i:02d}.png", BUILD / f"{i:02d}.wav", BUILD / f"{i:02d}.mp4"
        if title == "title":
            title_frame(png, lines[0], lines[1:])
        else:
            frame(png, title, lines, subtitle=sub)
        speak(narration, wav)
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-loop", "1", "-i", str(png), "-i", str(wav),
                        "-af", "apad=pad_dur=0.8", "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
                        "-r", "30", "-c:a", "aac", "-b:a", "160k", "-shortest", str(mp4)], check=True)
        parts.append(mp4)
        print(f"scene {i}: {title}", flush=True)
    listing = BUILD / "parts.txt"
    listing.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts))
    final = OUT / "walkthrough.mp4"
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                    "-c", "copy", str(final)], check=True)
    print(final)
    return 0


if __name__ == "__main__":
    sys.exit(main())
