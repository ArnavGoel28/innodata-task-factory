"""Fills the Hack2Skill idea-submission template with this project's real content and results.

    python video/make_ppt.py <template.pptx> <out.pptx>
"""

import copy
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "video" / "build"
REPO = "github.com/ArnavGoel28/innodata-task-factory"


def fill(shape, heading, lines, size=12):
    tf = shape.text_frame
    paras = tf.paragraphs
    runs = [r for p in paras for r in p.runs]
    body_rpr = copy.deepcopy(runs[-1]._r.find("{http://schemas.openxmlformats.org/drawingml/2006/main}rPr"))
    p0 = paras[0]
    for p in paras[1:]:
        p._p.getparent().remove(p._p)
    for el in list(p0._p):
        if el.tag.endswith("}r") and el is not p0.runs[0]._r or el.tag.endswith("}br"):
            p0._p.remove(el)
    p0.runs[0].text = heading
    for line in lines:
        p = tf.add_paragraph()
        r = p.add_run()
        r.text = line
        if body_rpr is not None:
            r._r.insert(0, copy.deepcopy(body_rpr))
        r.font.size = Pt(size)
        r.font.bold = line.endswith(":")
        p.space_before = Pt(4)


def diagram(path, title, boxes, cols):
    W, H = 1800, 760
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 30)
    fb = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 32)
    rows = (len(boxes) + cols - 1) // cols
    bw, bh, gx, gy = (W - 80 - (cols - 1) * 60) // cols, 250, 60, 90
    for i, (head, body) in enumerate(boxes):
        r, c = divmod(i, cols)
        c = c if r % 2 == 0 else cols - 1 - c  # snake layout so arrows stay short
        x, y = 40 + c * (bw + gx), 60 + r * (bh + gy)
        d.rounded_rectangle([x, y, x + bw, y + bh], 24, fill="#eaf2ff", outline="#1f5fbf", width=4)
        d.text((x + 24, y + 20), f"{i + 1}. {head}", font=fb, fill="#0b2a5b")
        yy = y + 72
        for line in body:
            d.text((x + 24, yy), line, font=f, fill="#1b1b1b")
            yy += 40
        if i + 1 < len(boxes):
            nr, nc = divmod(i + 1, cols)
            nc = nc if nr % 2 == 0 else cols - 1 - nc
            if nr == r:
                ax = x + bw if nc > c else x
                bx = ax + (gx if nc > c else -gx)
                d.line([ax, y + bh // 2, bx, y + bh // 2], fill="#1f5fbf", width=6)
                d.polygon([(bx, y + bh // 2), (bx - 18 * (1 if nc > c else -1), y + bh // 2 - 14),
                           (bx - 18 * (1 if nc > c else -1), y + bh // 2 + 14)], fill="#1f5fbf")
            else:
                cx = x + bw // 2
                d.line([cx, y + bh, cx, y + bh + gy], fill="#1f5fbf", width=6)
                d.polygon([(cx, y + bh + gy), (cx - 14, y + bh + gy - 18), (cx + 14, y + bh + gy - 18)], fill="#1f5fbf")
    img.save(path)


def main(template, out):
    summary = json.loads((ROOT / "tasks/summary.json").read_text())
    harbor = json.loads((ROOT / "validation/harbor_results.json").read_text())
    ok = sum(1 for t in harbor.values() for a in t.values() if a["ok"])
    total = sum(len(t) for t in harbor.values())
    prs = Presentation(template)
    s = prs.slides

    for sh in s[0].shapes:
        if sh.has_text_frame and sh.text_frame.text.startswith("Problem Statement"):
            sh.text_frame.paragraphs[0].runs[0].text = "Problem Statement : Track 1, Coding Task Factory (pallets/click)"
        elif sh.has_text_frame and sh.text_frame.text.startswith("Team Name"):
            sh.text_frame.paragraphs[0].runs[0].text = "Team Name : Innovaters404"
        elif sh.has_text_frame and sh.text_frame.text.startswith("Team Leader Name"):
            sh.text_frame.paragraphs[0].runs[0].text = "Team Leader Name : Amisha Paliwal"

    shape = lambda i, start: next(x for x in s[i].shapes if x.has_text_frame and x.text_frame.text.strip().startswith(start))
    fill(shape(1, "Brief about the Idea: "), "Brief about the Idea:", [
        "A reusable Python pipeline that reads pallets/click at a pinned release (8.5.1, commit cf19179e8e2f) and generates "
        "realistic feature-development tasks for evaluating AI coding systems, as Harbor 0.25 task packages.",
        "Each package has a clear instruction.md, a reference patch, feature tests plus the full regression suite, and a "
        "Dockerfile that builds the exact starting commit.",
        f"Every task proves itself in Docker before it is kept. Submitted run: {len(summary)} tasks, Harbor matrix {ok}/{total} "
        "checks as expected (nop 0.0, oracle 1.0), all 2,459 existing tests passing in every oracle run.",
    ], 13)

    fill(shape(2, "Opportunity"), "Opportunity", [
        "How different is it:",
        "Most generators stop at 'the model wrote a task'. Ours rejects anything it cannot prove: feature tests must fail "
        "without the feature, pass with the reference patch, keep all 2,459 existing tests green, and catch partial "
        "implementations (mutation testing per patch hunk). Rejected candidates and their reasons are kept as evidence.",
        "How it solves the problem:",
        "Turns a repository release into evaluation tasks automatically, with a repair loop that feeds the exact failure "
        "back to the model, so no hand-fixing of outputs.",
        "USP:",
        "Benchmark contamination: public coding benchmarks leak into training data. This factory mints fresh, "
        "never-published, validated tasks on demand, so an evaluation set can be regenerated before every model test.",
    ], 11)

    fill(shape(3, "List of features"), "List of features offered by the solution", [
        "Pinned base: builds the task image at the exact commit and records all existing tests (pass_to_pass).",
        "Variation by design: one feature per library area (types, parsing, help, CliRunner, completion, terminal UI, lifecycle).",
        "Novelty check: drops ideas whose new names already exist upstream.",
        "Search/replace edits on a clean git worktree, so the reference patch always applies.",
        "Docker validation: base run, oracle run, and one mutant per patch hunk.",
        "Automatic repair loop: up to 3 attempts per idea with the exact rejection reason.",
        "Harbor packaging, harbor lint clean, and the official nop/oracle matrix on every task.",
        "Resumable, parallel, quota-aware (bounded concurrency, backoff, loud failure, never fake output).",
    ], 11)

    flow = BUILD / "ppt_flow.png"
    diagram(flow, "flow", [
        ("Pin base commit", ["Build image at cf19179", "Collect 2,459 tests"]),
        ("Map the API", ["ast digest of public", "classes and functions"]),
        ("Propose features", ["One per library area", "Novelty check"]),
        ("Implement", ["instruction.md, edits,", "pytest module"]),
        ("Validate in Docker", ["base / oracle / mutants", "reject -> repair loop"]),
        ("Package + Harbor", ["harbor lint", "nop 0.0, oracle 1.0"]),
    ], 3)
    fill(shape(4, "Process flow"), "Process flow diagram", [
        "Input: a local clone of pallets/click at a pinned commit. Output: validated Harbor task packages plus evidence."], 12)
    s[4].shapes.add_picture(str(flow), Inches(0.9), Inches(1.75), width=Inches(8.2))

    fill(shape(5, "Wireframes"), "Real outputs (no UI by design: the deliverable is a CLI pipeline)", [
        "Left: the real generation log, accepted (green) and rejected (red) candidates. Right: the real Harbor matrix."], 12)
    s[5].shapes.add_picture(str(BUILD / "02.png"), Inches(0.45), Inches(1.75), width=Inches(4.45))
    s[5].shapes.add_picture(str(BUILD / "07.png"), Inches(5.1), Inches(1.75), width=Inches(4.45))

    arch = BUILD / "ppt_arch.png"
    diagram(arch, "arch", [
        ("factory.py", ["Orchestrator, threads,", "resumable summary.json"]),
        ("Model backend", ["Gemini API or", "Claude Code CLI"]),
        ("git worktree", ["Apply edits at base,", "git diff = patch"]),
        ("Docker task image", ["validate.sh + grade.py", "base/oracle/mutants"]),
        ("Task package", ["instruction, solution,", "tests, env, task.toml"]),
        ("Harbor 0.25", ["lint + nop/oracle", "harbor_results.json"]),
    ], 3)
    fill(shape(6, "Architecture"), "Architecture diagram of the proposed solution", [], 12)
    s[6].shapes.add_picture(str(arch), Inches(0.9), Inches(1.4), width=Inches(8.2))

    fill(shape(7, "Technologies"), "Technologies used in the solution:", [
        "Python 3.13 pipeline (standard library: ast, subprocess, threading, concurrent.futures).",
        "Harbor 0.25.0 (task format, harbor lint, nop/oracle validation), Docker, Git worktrees.",
        "pytest 8.4.2 inside the task image; a small pytest plugin computes the Track 1 reward.",
        "Models: Gemini via google-genai (gemini-3.5-flash-lite generated 1 task) and Claude Sonnet via the Claude Code CLI "
        "(generated 4 tasks), after the Gemini free-tier daily quotas ran out. All declared in TECHNICAL.md.",
        "Pipeline code written with Claude Code as a coding assistant.",
    ], 12)

    fill(shape(8, "Estimated implementation cost"), "Estimated implementation cost:", [
        "Submitted run: no paid API spend. Gemini AI Studio free tier plus an existing Claude Code subscription; Docker "
        "and Harbor run locally.",
        "Per task: about 2 to 4 model calls (proposal shared, implementation plus repairs) and under a minute of Docker "
        "validation; the full click suite runs in about 11 seconds.",
        "Limit to plan for: the Gemini free tier allows about 20 requests per model per day, so a 5-task run needs a "
        "paid key, several models, or the Claude backend.",
    ], 12)

    fill(shape(9, "Add as per the requirements"), "Deliverables (Track 1 requirements)", [
        f"Runnable source code: {REPO} (factory/, README.md, requirements.txt).",
        f"Sample outputs: {len(summary)} task packages in tasks/, each recording base_commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1.",
        f"Validation evidence: Harbor {ok}/{total} as expected, harbor lint clean, mutation scores, and every factory log "
        "including rejections and quota errors (validation/).",
        "Technical explanation: TECHNICAL.md (design, assumptions, models, variation strategy, limitations).",
        "Walkthrough demo: video/walkthrough.mp4.",
    ], 12)

    prs.save(out)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
