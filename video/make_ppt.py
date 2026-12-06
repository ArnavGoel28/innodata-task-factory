"""Fills the Hack2Skill idea-submission template with this project's real content and results.

Keeps every template slide (header, footer bar, title and closing images) and draws the content as native,
editable PowerPoint shapes. Numbers come from tasks/summary.json and validation/harbor_results.json.

    python video/make_ppt.py <template.pptx> <out.pptx>
"""

import json
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "video" / "build"
REPO = "github.com/ArnavGoel28/innodata-task-factory"

# Palette taken from the template's footer bar (blue to orange) and header (black).
BLUE, ORANGE = RGBColor(0x1D, 0x6F, 0xB8), RGBColor(0xD9, 0x77, 0x1F)
INK, MUTED, LINE = RGBColor(0x16, 0x1A, 0x1F), RGBColor(0x55, 0x5D, 0x66), RGBColor(0xD3, 0xDA, 0xE3)
TINT_B, TINT_O, WHITE = RGBColor(0xEC, 0xF3, 0xFB), RGBColor(0xFD, 0xF2, 0xE7), RGBColor(0xFF, 0xFF, 0xFF)
L, R = 0.4, 9.6  # content margins (inches)


def box(slide, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(1.25)
    s.shadow.inherit = False
    return s


def txt(s, paras, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, margin=0.1):
    """paras: list of (text, size, bold, color)."""
    tf = s.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(margin / 2)
    for i, (t, size, bold, color) in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        if i:
            p.space_before = Pt(3)
        r = p.add_run()
        r.text = t
        f = r.font
        f.size, f.bold, f.name = Pt(size), bold, "Arial"
        f.color.rgb = color
    return s


def label(slide, x, y, w, h, paras, **kw):
    return txt(box(slide, x, y, w, h, shape=MSO_SHAPE.RECTANGLE), paras, **kw)


def badge(slide, x, y, n, color, d=0.36):
    return txt(box(slide, x, y, d, d, fill=color, shape=MSO_SHAPE.OVAL), [(str(n), 11, True, WHITE)],
               align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margin=0)


def arrow(slide, x1, y1, x2, y2, color=BLUE):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(2)
    ln = c.line._get_or_add_ln()
    ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))
    return c


GH = "https://" + REPO
CLICK = "https://github.com/pallets/click/tree/cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
HARBOR = "https://www.harborframework.com/"


def gh(path):
    """Link into the repo on GitHub: a trailing slash means a folder."""
    return f"{GH}/{'tree' if path.endswith('/') else 'blob'}/main/{path.rstrip('/')}"


def set_link(shape, url, tip):
    shape.click_action.hyperlink.address = url
    shape._element.xpath(".//a:hlinkClick")[0].set("tooltip", tip)


def hotspot(slide, x, y, w, h, url, tip):
    """Invisible clickable layer over a card (works in slideshow and in exported PDFs), plus a small link cue."""
    label(slide, x + w - 0.32, y + 0.03, 0.28, 0.28, [("↗", 11, True, MUTED)], align=PP_ALIGN.CENTER, margin=0)
    s = box(slide, x, y, w, h, fill=WHITE, shape=MSO_SHAPE.RECTANGLE)
    clr = s.fill._xPr.find(qn("a:solidFill"))[0]
    clr.append(clr.makeelement(qn("a:alpha"), {"val": "0"}))  # fully transparent but still hit-testable
    set_link(s, url, tip)


def heading(shape, text, top=0.86):
    """Reuse the template's own text box for the slide heading; drop its placeholder guidance text."""
    tf = shape.text_frame
    for p in tf.paragraphs[1:]:
        p._p.getparent().remove(p._p)
    p0 = tf.paragraphs[0]
    for el in list(p0._p):
        if el.tag.endswith("}br") or (el.tag.endswith("}r") and el is not p0.runs[0]._r):
            p0._p.remove(el)
    r = p0.runs[0]
    r.text = text
    r.font.size, r.font.bold = Pt(22), True
    r.font.color.rgb = INK
    shape.top, shape.left, shape.height, shape.width = Inches(top), Inches(L - 0.06), Inches(0.5), Inches(9.3)
    tf.word_wrap, tf.vertical_anchor, p0.space_before = True, MSO_ANCHOR.TOP, Pt(0)
    tf.margin_top = tf.margin_bottom = Inches(0.02)


def stat(slide, x, y, w, h, value, caption, color=BLUE, fill=TINT_B):
    box(slide, x, y, w, h, fill=fill)
    box(slide, x, y, 0.07, h, fill=color, shape=MSO_SHAPE.RECTANGLE)
    label(slide, x + 0.15, y + 0.12, w - 0.25, 0.62, [(value, 28, True, color)])
    label(slide, x + 0.15, y + 0.74, w - 0.25, h - 0.8, [(caption, 10, False, MUTED)])


def chips(slide, x, y, w, items, color, fill):
    cx, cy = x, y
    for t, url in items:
        t = t + "  ↗" if url else t
        cw = 0.075 * len(t) + 0.35  # shortcut: width estimated from character count, fine for short Arial labels
        if cx + cw > x + w:
            cx, cy = x, cy + 0.42
        chip = txt(box(slide, cx, cy, cw, 0.32, fill=fill, line=color, radius=0.5), [(t, 10, False, INK)],
                   align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margin=0.04)
        if url:
            set_link(chip, url, url)
        cx += cw + 0.1
    return cy + 0.42


def main(template, out):
    summary = json.loads((ROOT / "tasks/summary.json").read_text())
    harbor = json.loads((ROOT / "validation/harbor_results.json").read_text())
    ok = sum(1 for t in harbor.values() for a in t.values() if a["ok"])
    total = sum(len(t) for t in harbor.values())
    p2p = next(iter(summary.values()))["pass_to_pass"]
    prs = Presentation(template)
    s = prs.slides

    # 1. Title
    for sh in s[0].shapes:
        if sh.has_text_frame and sh.text_frame.text.startswith("Problem Statement"):
            sh.text_frame.paragraphs[0].runs[0].text = "Problem Statement : Track 1, Coding Task Factory (pallets/click)"
        elif sh.has_text_frame and sh.text_frame.text.startswith("Team Name"):
            sh.text_frame.paragraphs[0].runs[0].text = "Team Name : Innovaters404"
        elif sh.has_text_frame and sh.text_frame.text.startswith("Team Leader Name"):
            sh.text_frame.paragraphs[0].runs[0].text = "Team Leader Name : Amisha Paliwal"

    shape = lambda i, start: next(x for x in s[i].shapes if x.has_text_frame and x.text_frame.text.strip().startswith(start))

    # 2. Brief: one-line idea, a 4-step strip (continuity), 4 proof numbers (similarity)
    sl = s[1]
    body = shape(1, "Brief about the Idea: \x0b")
    body._element.getparent().remove(body._element)
    heading(shape(1, "Brief about the Idea"), "Brief about the Idea")
    label(sl, L, 1.38, R - L, 0.62, [(
        "A reusable pipeline that turns a pinned release of pallets/click into validated, Harbor-ready "
        "feature-development tasks for evaluating AI coding agents.", 14, False, INK)])
    steps = ["Repo at a pinned commit", "AI proposes + implements", "Docker proves every task", "Harbor task package"]
    w, gap = 2.04, 0.35
    step_links = {0: (CLICK, "pallets/click at the pinned base commit"), 3: (gh("tasks/"), "The generated task packages")}
    for i, t in enumerate(steps):
        x = L + i * (w + gap)
        last = i == len(steps) - 1
        pill = txt(box(sl, x, 2.15, w, 0.5, fill=ORANGE if last else BLUE, radius=0.5),
                   [(t + ("  ↗" if i in step_links else ""), 11, True, WHITE)],
                   align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        if i in step_links:
            set_link(pill, *step_links[i])
        if not last:
            arrow(sl, x + w + 0.04, 2.4, x + w + gap - 0.04, 2.4, MUTED)
    stats = [(str(len(summary)), "validated tasks, each a different feature"),
             (f"{ok}/{total}", "official Harbor checks as expected (nop 0.0, oracle 1.0)"),
             (f"{p2p:,}", "existing click tests kept green in every oracle run"),
             ("7", "library areas used to force real variation")]
    w, gap = 2.15, 0.2
    stat_links = [(gh("tasks/"), "Open the 5 task packages"),
                  (gh("validation/harbor_results.json"), "Open the Harbor results"),
                  (CLICK + "/tests", "click's existing test suite at the base commit"),
                  (gh("factory/factory.py"), "The area list in factory.py")]
    for i, (v, c) in enumerate(stats):
        stat(sl, L + i * (w + gap), 3.05, w, 1.5, v, c)
        hotspot(sl, L + i * (w + gap), 3.05, w, 1.5, *stat_links[i])
    label(sl, L, 4.7, R - L, 0.5, [
        ("RESEARCHED BEFORE BUILDING", 9, True, ORANGE),
        ("3 starter repos compared, the Harbor 0.25 task format, all 17 click modules (12,706 lines, 442 public "
         f"functions and classes) and its {p2p:,} existing tests.", 10, False, MUTED)])

    # 3. Opportunity: three cards, the USP isolated in orange (Von Restorff)
    sl = s[2]
    heading(shape(2, "Opportunity"), "Opportunity")
    # Published evidence first (the problem), then our answer to each finding. Figures quoted from the abstracts.
    label(sl, L, 1.36, R - L, 0.3, [("WHAT PUBLISHED RESEARCH FOUND ABOUT TODAY'S CODING BENCHMARKS", 9, True, ORANGE)])
    swe_plus, illusion = "https://arxiv.org/abs/2410.06992", "https://arxiv.org/abs/2506.12286"
    research = [
        ("32.67%", "of SWE-bench patches counted as solved had the fix given away in the issue or its comments",
         "Our answer: new features that do not exist upstream", "Aleithan et al., SWE-Bench+ (2024)", swe_plus),
        ("31.08%", "of passing SWE-bench patches were suspicious because the tests were too weak to check them",
         "Our answer: mutation testing, partial patches must fail", "Aleithan et al., SWE-Bench+ (2024)", swe_plus),
        ("76% vs 53%", "accuracy naming the buggy file from the issue text alone: SWE-bench vs. repos outside it",
         "Our answer: never-published tasks, regenerated per eval", "Liang et al., The SWE-Bench Illusion (2025)", illusion),
    ]
    w, gap = 2.95, 0.175
    for i, (v, c, ans, src, url) in enumerate(research):
        x = L + i * (w + gap)
        box(sl, x, 1.68, w, 1.72, fill=TINT_O)
        box(sl, x, 1.68, 0.07, 1.72, fill=ORANGE, shape=MSO_SHAPE.RECTANGLE)
        label(sl, x + 0.15, 1.7, w - 0.45, 0.48, [(v, 22, True, ORANGE)])
        label(sl, x + 0.15, 2.17, w - 0.25, 0.6, [(c, 9, False, INK)])
        label(sl, x + 0.15, 2.77, w - 0.25, 0.32, [(ans, 9, True, BLUE)])
        label(sl, x + 0.15, 3.08, w - 0.25, 0.28, [(src, 7.5, False, MUTED)])
        hotspot(sl, x, 1.68, w, 1.72, url, src)
    cols = [
        ("How it is different", ["Fails without the feature", "Passes with the reference patch",
                                 f"Keeps all {p2p:,} existing tests green"], BLUE, TINT_B),
        ("How it solves the problem", ["A release in, validated tasks out", "Repair loop with the exact failure",
                                       "Rejections kept as evidence"], BLUE, TINT_B),
        ("USP: fresh, uncontaminated", ["Never-published tasks on demand", "Regenerate before every model test",
                                        "New base commit, new benchmark"], ORANGE, TINT_O),
    ]
    for i, (title, points, color, fill) in enumerate(cols):
        x = L + i * (w + gap)
        box(sl, x, 3.55, w, 1.78, fill=fill, line=color if color is ORANGE else None)
        badge(sl, x + 0.15, 3.65, i + 1, color, d=0.32)
        label(sl, x + 0.55, 3.6, w - 0.6, 0.42, [(title, 11.5, True, color)], anchor=MSO_ANCHOR.MIDDLE)
        label(sl, x + 0.12, 4.08, w - 0.25, 1.2, [("✓  " + p, 10, True if color is ORANGE else False, INK)
                                                  for p in points])
        hotspot(sl, x, 3.55, w, 1.78, *[(gh("TECHNICAL.md"), "How validation works (TECHNICAL.md)"),
                                        (gh("validation/"), "Generation logs, including rejections"),
                                        (gh("SUBMISSION.md"), "The contamination pain point (SUBMISSION.md)")][i])

    # 4. Features: two common regions, Generate (blue) and Prove (orange)
    sl = s[3]
    heading(shape(3, "List of features"), "List of features offered by the solution")
    groups = [
        ("GENERATE", BLUE, TINT_B, [
            ("Pinned base", "Builds the image at the exact commit, records every existing test"),
            ("Variation by design", "One feature per library area (types, parsing, help, CliRunner, ...)"),
            ("Novelty check", "Drops ideas whose new names already exist upstream"),
            ("Clean edits", "Search/replace on a git worktree, so the patch always applies")]),
        ("PROVE", ORANGE, TINT_O, [
            ("Docker validation", "Base run, oracle run and one mutant per patch hunk"),
            ("Repair loop", "Up to 3 attempts, each with the exact rejection reason"),
            ("Harbor ready", "harbor lint clean, official nop/oracle matrix per task"),
            ("Honest by default", "Bounded concurrency, backoff, fails loudly, never fakes output")]),
    ]
    w = 4.5
    for g, (name, color, fill, rows) in enumerate(groups):
        x = L + g * (w + 0.2)
        box(sl, x, 1.45, w, 3.85, fill=fill)
        label(sl, x + 0.18, 1.52, w - 0.3, 0.38, [(name, 11, True, color)], anchor=MSO_ANCHOR.MIDDLE)
        for j, (t, d) in enumerate(rows):
            y = 1.98 + j * 0.82
            badge(sl, x + 0.2, y + 0.06, g * 4 + j + 1, color)
            label(sl, x + 0.68, y - 0.02, w - 0.8, 0.3, [(t, 11.5, True, INK)])
            label(sl, x + 0.68, y + 0.27, w - 0.8, 0.45, [(d, 9.5, False, MUTED)])
        hotspot(sl, x, 1.45, w, 3.85, *[(gh("factory/factory.py"), "Generation code (factory.py)"),
                                        (gh("factory/templates/"), "Validation templates (Dockerfile, validate.sh, grade.py)")][g])

    # 5. Process flow: one row of steps (continuity) with the repair loop drawn as a closed cycle
    sl = s[4]
    heading(shape(4, "Process flow"), "Process flow diagram")
    flow = [("Pin base commit", "Build image at cf19179, collect all tests"),
            ("Map the API", "ast digest of public classes and functions"),
            ("Propose features", "One per library area, novelty check"),
            ("Implement", "instruction.md, edits, pytest module"),
            ("Validate in Docker", "Base, oracle and mutant runs"),
            ("Package for Harbor", "harbor lint, nop 0.0 / oracle 1.0")]
    w, gap = 1.38, 0.184
    for i, (t, d) in enumerate(flow):
        x = L + i * (w + gap)
        color, fill = (ORANGE, TINT_O) if i >= 4 else (BLUE, TINT_B)
        box(sl, x, 1.55, w, 1.85, fill=fill, line=color)
        badge(sl, x + w / 2 - 0.18, 1.67, i + 1, color)
        label(sl, x + 0.05, 2.08, w - 0.1, 0.5, [(t, 11, True, INK)], align=PP_ALIGN.CENTER)
        label(sl, x + 0.05, 2.62, w - 0.1, 0.75, [(d, 9, False, MUTED)], align=PP_ALIGN.CENTER)
        hotspot(sl, x, 1.55, w, 1.85, *[(gh("factory/templates/Dockerfile"), "Task image Dockerfile"),
                                        (gh("factory/factory.py"), "api_digest in factory.py"),
                                        (gh("factory/factory.py"), "propose and is_novel in factory.py"),
                                        (gh("factory/factory.py"), "build_task and make_patch in factory.py"),
                                        (gh("factory/templates/validate.sh"), "validate.sh: base, oracle, mutants"),
                                        (HARBOR, "Harbor framework")][i])
        if i < len(flow) - 1:
            arrow(sl, x + w + 0.02, 2.47, x + w + gap - 0.02, 2.47, MUTED)
    x4, x5 = L + 3 * (w + gap) + w / 2, L + 4 * (w + gap) + w / 2
    arrow(sl, x5, 3.42, x5, 3.82, ORANGE)
    txt(box(sl, x4 - 0.6, 3.84, x5 - x4 + 1.2, 0.52, fill=WHITE, line=ORANGE, radius=0.5),
        [("Rejected? Exact reason goes back to the model (max 3 tries)", 9, True, ORANGE)],
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    arrow(sl, x4, 3.82, x4, 3.42, ORANGE)
    for i, (k, v) in enumerate([("INPUT", "Local clone of pallets/click at a pinned commit"),
                                ("OUTPUT", "Validated Harbor task packages + evidence logs")]):
        x = L + i * 4.7
        box(sl, x, 4.6, 4.5, 0.62, fill=INK if i else WHITE, line=INK)
        label(sl, x + 0.12, 4.6, 4.3, 0.62, [(f"{k}   {v}", 10.5, True, WHITE if i else INK)], anchor=MSO_ANCHOR.MIDDLE)
        hotspot(sl, x, 4.6, 4.5, 0.62, *[(CLICK, "pallets/click at the base commit"), (gh("tasks/"), "Task packages")][i])

    # 6. Real outputs, framed with captions
    sl = s[5]
    heading(shape(5, "Wireframes"), "Real outputs (no UI by design: the deliverable is a CLI pipeline)", top=0.8)
    shots = [("02.png", "Generation log: accepted (green) and rejected (red) candidates"),
             ("07.png", f"Harbor matrix: {ok}/{total} checks as expected")]
    for i, (f, cap) in enumerate(shots):
        x = L + i * 4.7
        box(sl, x - 0.04, 1.46, 4.58, 2.66, fill=WHITE, line=LINE, radius=0.03)
        sl.shapes.add_picture(str(BUILD / f), Inches(x), Inches(1.5), width=Inches(4.5))
        badge(sl, x, 4.3, i + 1, BLUE, d=0.3)
        label(sl, x + 0.38, 4.25, 4.1, 0.42, [(cap, 10.5, False, INK)], anchor=MSO_ANCHOR.MIDDLE)
        hotspot(sl, x - 0.04, 1.46, 4.58, 3.25, *[(gh("validation/factory-run-5-claude.log"), "Full generation log"),
                                                  (gh("validation/harbor_results.json"), "Harbor results JSON")][i])
    # Counts from validation/factory-run-*.log (grep "candidate:", "skip", "rejected:", "dropped:", "accepted:").
    funnel = [("23", "ideas proposed"), ("5", "skipped: name already upstream"), ("13", "attempts rejected"),
              ("2", "dropped after 3 tries"), ("5", "accepted")]
    fw, fg = 1.76, 0.1
    for i, (n, t) in enumerate(funnel):
        x = L + i * (fw + fg)
        last = i == len(funnel) - 1
        box(sl, x, 4.75, fw, 0.6, fill=ORANGE if last else TINT_B)
        label(sl, x + 0.06, 4.75, 0.55, 0.6, [(n, 18, True, WHITE if last else BLUE)], anchor=MSO_ANCHOR.MIDDLE, margin=0.04)
        label(sl, x + 0.58, 4.75, fw - 0.62, 0.6, [(t, 8.5, True, WHITE if last else INK)], anchor=MSO_ANCHOR.MIDDLE,
              margin=0.02)
    hotspot(sl, L, 4.75, R - L, 0.6, gh("validation/"), "All factory logs")

    # 7. Architecture: orchestrator on top, components in a snake so every arrow is short
    sl = s[6]
    heading(shape(6, "Architecture"), "Architecture diagram of the proposed solution", top=0.8)
    txt(box(sl, L, 1.4, R - L, 0.58, fill=INK, radius=0.15),
        [("factory.py orchestrator   |   parallel candidates, quota-aware model calls, resumable summary.json",
          11, True, WHITE)], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    set_link(sl.shapes[-1], gh("factory/factory.py"), "factory.py")
    w, gap = 2.8, 0.4
    comps = [("Model backend", ["Gemini API (google-genai)", "or Claude Code CLI, tools off"]),
             ("Git worktree", ["Apply edits at base commit", "git diff = solution.patch"]),
             ("Docker task image", ["validate.sh + grade.py", "base / oracle / mutants"])]
    for i, (t, lines) in enumerate(comps):
        x = L + i * (w + gap)
        box(sl, x, 2.35, w, 1.3, fill=TINT_B, line=BLUE)
        label(sl, x + 0.1, 2.42, w - 0.2, 0.36, [(t, 12, True, BLUE)], align=PP_ALIGN.CENTER)
        label(sl, x + 0.1, 2.8, w - 0.2, 0.8, [(l, 10, False, INK) for l in lines], align=PP_ALIGN.CENTER)
        hotspot(sl, x, 2.35, w, 1.3, *[(gh("factory/factory.py"), "ask() backends in factory.py"),
                                       (gh("factory/factory.py"), "make_patch in factory.py"),
                                       (gh("factory/templates/"), "validate.sh and grade.py")][i])
        if i < 2:
            arrow(sl, x + w + 0.03, 3.0, x + w + gap - 0.03, 3.0)
    arrow(sl, L + w / 2, 1.99, L + w / 2, 2.33)
    w3 = 4.4
    xp, xh = R - w3, L
    arrow(sl, L + 2 * (w + gap) + w / 2, 3.67, L + 2 * (w + gap) + w / 2, 4.03, ORANGE)
    for x, t, d in [(xp, "Task package", "instruction.md, solution/, tests/, environment/, task.toml"),
                    (xh, "Harbor 0.25", "harbor lint + nop/oracle runs, harbor_results.json")]:
        box(sl, x, 4.05, w3, 1.12, fill=TINT_O, line=ORANGE)
        label(sl, x + 0.12, 4.1, w3 - 0.24, 0.36, [(t, 12, True, ORANGE)])
        label(sl, x + 0.12, 4.46, w3 - 0.24, 0.65, [(d, 10, False, INK)])
        hotspot(sl, x, 4.05, w3, 1.12, *((gh("tasks/"), "Task packages") if x == xp else (HARBOR, "Harbor framework")))
    arrow(sl, xp - 0.03, 4.61, xh + w3 + 0.03, 4.61, ORANGE)

    # 8. Technologies: chips grouped in common regions
    sl = s[7]
    heading(shape(7, "Technologies"), "Technologies used in the solution", top=0.8)
    cats = [("Pipeline", BLUE, TINT_B, [("Python 3.13", "https://docs.python.org/3.13/"), ("ast", None),
                                        ("threading", None), ("concurrent.futures", None), ("subprocess", None)]),
            ("Evaluation", BLUE, TINT_B, [("Harbor 0.25.0", HARBOR), ("Docker", "https://docs.docker.com/"),
                                          ("Git worktrees", "https://git-scm.com/docs/git-worktree"),
                                          ("pytest 8.4.2", "https://docs.pytest.org/")]),
            ("Models", ORANGE, TINT_O, [("Gemini 3.5 flash-lite: 1 task", "https://ai.google.dev/gemini-api/docs"),
                                        ("Claude Sonnet: 4 tasks", "https://docs.claude.com/")]),
            ("Build tooling", BLUE, TINT_B, [("Claude Code (coding assistant)", "https://claude.com/claude-code"),
                                             ("Pillow + ffmpeg", None), ("python-pptx", None)])]
    w, h = 4.5, 1.72
    for i, (name, color, fill, items) in enumerate(cats):
        x, y = L + (i % 2) * (w + 0.2), 1.42 + (i // 2) * (h + 0.18)
        box(sl, x, y, w, h, fill=fill)
        label(sl, x + 0.15, y + 0.08, w - 0.3, 0.36, [(name.upper(), 11, True, color)])
        chips(sl, x + 0.18, y + 0.52, w - 0.3, items, color, WHITE)
    label(sl, L, 5.1, R - L, 0.32, [("Models: the run started on Gemini; free-tier daily quotas ran out, so Claude "
                                     "generated the rest. Each task.toml records its model.", 9, False, MUTED)])

    # 9. Cost: three numbers, one constraint called out
    sl = s[8]
    heading(shape(8, "Estimated implementation cost"), "Estimated implementation cost", top=0.8)
    for i, (v, c) in enumerate([("₹0", "paid API spend in the submitted run (free tier + existing subscription)"),
                                ("2-4", "model calls per task: shared proposal, implementation, repairs"),
                                ("~11 s", "to run the full click suite in Docker, per validation pass")]):
        stat(sl, L + i * 3.13, 1.45, 2.94, 1.4, v, c)
    box(sl, L, 3.1, R - L, 0.95, fill=TINT_O)
    box(sl, L, 3.1, 0.07, 0.95, fill=ORANGE, shape=MSO_SHAPE.RECTANGLE)
    label(sl, L + 0.2, 3.15, R - L - 0.3, 0.85, [
        ("Plan for this limit", 11.5, True, ORANGE),
        ("The Gemini free tier allows about 20 requests per model per day, so a 5-task run needs a paid key, "
         "several models, or the Claude backend.", 10.5, False, INK)], anchor=MSO_ANCHOR.MIDDLE)
    hotspot(sl, L, 3.1, R - L, 0.95, "https://ai.google.dev/gemini-api/docs/rate-limits", "Gemini API rate limits")
    label(sl, L, 4.25, R - L, 0.5, [("Docker and Harbor run locally; no cloud infrastructure is required.",
                                    10.5, False, MUTED)])

    # 10. Deliverables checklist + per-task results table
    sl = s[9]
    heading(shape(9, "Add as per the requirements"), "Deliverables and results", top=0.8)
    items = [("Runnable source code", f"{REPO}", GH),
             ("Sample outputs", f"{len(summary)} task packages in tasks/, base_commit cf19179e8e2f", gh("tasks/")),
             ("Validation evidence", f"Harbor {ok}/{total}, lint clean, mutation scores, all logs", gh("validation/")),
             ("Technical explanation", "TECHNICAL.md: design, models, limits", gh("TECHNICAL.md")),
             ("Walkthrough demo", "video/walkthrough.mp4", gh("video/walkthrough.mp4"))]
    for j, (t, d, url) in enumerate(items):
        y = 1.42 + j * 0.76
        txt(box(sl, L, y + 0.04, 0.34, 0.34, fill=BLUE, shape=MSO_SHAPE.OVAL), [("✓", 11, True, WHITE)],
            align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margin=0)
        label(sl, L + 0.45, y - 0.02, 3.6, 0.3, [(t, 11, True, INK)])
        desc = label(sl, L + 0.45, y + 0.27, 3.6, 0.42, [(d, 8.5, False, MUTED)])
        desc.text_frame.paragraphs[0].runs[0].hyperlink.address = url  # visible link text (also clickable in PDFs)
        hotspot(sl, L, y - 0.05, 4.05, 0.72, url, url)
    short = {"choice-type": "Choice prefix matching", "completion-desc": "Completion descriptions",
             "environment-var": "Env snapshot context manager", "group-command": "Group command aliases",
             "result-stdout": "Result stdout/stderr lines"}
    keys = sorted(summary)
    rows = [(next(n for p, n in short.items() if k.startswith("click-" + p)), str(summary[k]["feature_tests"]),
             f'{summary[k]["mutants_killed"]}/{summary[k]["mutants"]}',
             f'{harbor[k]["nop"]["reward"]:.1f}', f'{harbor[k]["oracle"]["reward"]:.1f}') for k in keys]
    tbl = sl.shapes.add_table(len(rows) + 1, 5, Inches(4.55), Inches(1.42), Inches(5.05), Inches(3.3)).table
    for c, wd in enumerate([2.45, 0.6, 0.7, 0.62, 0.68]):
        tbl.columns[c].width = Inches(wd)
    for r, vals in enumerate([("Task", "Tests", "Mutants", "nop", "oracle")] + rows):
        for c, v in enumerate(vals):
            cell = tbl.cell(r, c)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = INK if r == 0 else (TINT_B if r % 2 else WHITE)
            good = r and c >= 3
            txt(cell, [(v, 9, r == 0 or good, WHITE if r == 0 else (BLUE if good else INK))],
                align=PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margin=0.06)
            if r and c == 0:
                cell.text_frame.paragraphs[0].runs[0].hyperlink.address = gh(f"tasks/{keys[r - 1]}/")
            elif r and c == 3:
                cell.text_frame.paragraphs[0].runs[0].hyperlink.address = gh(f"validation/harbor/{keys[r - 1]}/nop/harbor.log")
            elif r and c == 4:
                cell.text_frame.paragraphs[0].runs[0].hyperlink.address = gh(f"validation/harbor/{keys[r - 1]}/oracle/harbor.log")
    label(sl, 4.55, 4.8, 5.05, 0.4, [("Click a task or score to open it. nop = no changes (must score 0.0); "
                                      "oracle = reference patch (must score 1.0)",
                                      8.5, False, MUTED)])

    prs.save(out)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
