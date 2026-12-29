"""Build the 8 to 10 slide final presentation as a pptx, then render to PDF.

Content is fixed here rather than generated, because a deck is an argument and
the argument does not change when a metric moves by a thousandth. Every number
in it is the one in models/*.json and docs/latency_benchmark.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "docs" / "figures"
OUT = ROOT / "docs" / "Sprints_Architecture_Presentation.pptx"

INK = RGBColor(0x1D, 0x1D, 0x1D)
DEEP = RGBColor(0x2F, 0x48, 0x58)
MUTED = RGBColor(0x5A, 0x6A, 0x75)
ACCENT = RGBColor(0xA3, 0x5D, 0x3B)
PAPER = RGBColor(0xFA, 0xFA, 0xF8)

W, H = Inches(13.333), Inches(7.5)


def blank(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def textbox(slide, left, top, width, height, text, size=18, bold=False,
            color=INK, font="Georgia", space_after=8, line=1.15):
    box = slide.shapes.add_textbox(left, top, width, height)
    frame = box.text_frame
    frame.word_wrap = True
    lines = text.split("\n")
    for index, chunk in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = chunk
        paragraph.space_after = Pt(space_after)
        paragraph.line_spacing = line
        for run in paragraph.runs:
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.color.rgb = color
            run.font.name = font
    return box


def heading(slide, text, kicker=None):
    if kicker:
        textbox(slide, Inches(0.7), Inches(0.45), Inches(11.5), Inches(0.35),
                kicker.upper(), size=11, color=ACCENT, font="Arial", space_after=0)
    textbox(slide, Inches(0.7), Inches(0.75), Inches(11.9), Inches(0.8), text, size=30, color=DEEP)
    line = slide.shapes.add_connector(1, Inches(0.7), Inches(1.55), Inches(12.6), Inches(1.55))
    line.line.color.rgb = RGBColor(0xC9, 0xD3, 0xDA)
    line.line.width = Pt(1)


def background(slide):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = PAPER


def table(slide, left, top, width, rows, col_widths=None, size=12, header=True):
    shape = slide.shapes.add_table(len(rows), len(rows[0]), left, top, width,
                                   Emu(int(Inches(0.34)) * len(rows)))
    tbl = shape.table
    if col_widths:
        total = sum(col_widths)
        for index, ratio in enumerate(col_widths):
            tbl.columns[index].width = Emu(int(width * ratio / total))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            cell = tbl.cell(r, c)
            cell.text = str(value)
            for paragraph in cell.text_frame.paragraphs:
                for run in paragraph.runs:
                    run.font.size = Pt(size)
                    run.font.name = "Arial"
                    run.font.color.rgb = INK if not (header and r == 0) else DEEP
                    run.font.bold = bool(header and r == 0)
            cell.margin_left = Inches(0.08)
            cell.margin_top = Inches(0.03)
    return tbl


def build() -> Path:
    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H

    # 1 title
    slide = blank(prs); background(slide)
    textbox(slide, Inches(0.9), Inches(2.0), Inches(11.4), Inches(0.4),
            "SPRINTS  |  AI AND MACHINE LEARNING, INTERMEDIATE", size=12, color=ACCENT, font="Arial")
    textbox(slide, Inches(0.9), Inches(2.45), Inches(11.4), Inches(1.9),
            "Learner Success and\nSupport Agent", size=46, color=DEEP)
    textbox(slide, Inches(0.9), Inches(4.6), Inches(10.5), Inches(1.2),
            "Predicting who leaves, and answering the questions that do not need a human.\n"
            "Graduation project, item 16926. Mariam Adel, 29 December 2026.",
            size=16, color=MUTED)

    # 2 problem
    slide = blank(prs); background(slide)
    heading(slide, "Two problems, one cohort", "the situation")
    textbox(slide, Inches(0.7), Inches(1.95), Inches(5.7), Inches(4.6),
            "Visibility\n"
            "A learner who is drifting leaves evidence in four places: a slipping quiz score, a week with "
            "no submission, a project score that never appears, and a forum post that says they cannot keep up. "
            "Nobody looks at those together.", size=15)
    textbox(slide, Inches(6.9), Inches(1.95), Inches(5.7), Inches(4.6),
            "The support queue\n"
            "Most incoming questions are about the curriculum: which module, which date, how many attempts. "
            "They sit in the same queue as a learner who has lost their laptop and is about to leave, and they "
            "compete with it for attention.", size=15)
    textbox(slide, Inches(0.7), Inches(6.4), Inches(11.9), Inches(0.6),
            "The brief asks for one system across all four sprints: SQL, a classifier, a sequence model, and an NLP pipeline.",
            size=14, color=ACCENT)

    # 3 architecture
    slide = blank(prs); background(slide)
    heading(slide, "What was built", "architecture")
    slide.shapes.add_picture(str(FIG / "architecture.png"), Inches(1.05), Inches(1.68), width=Inches(11.1))
    textbox(slide, Inches(0.7), Inches(6.95), Inches(11.9), Inches(0.4),
            "Seven hops on the request path, each one an endpoint the n8n workflow calls as a node.",
            size=13, color=MUTED)

    # 4 ERD
    slide = blank(prs); background(slide)
    heading(slide, "The data model", "sprint 1")
    slide.shapes.add_picture(str(FIG / "erd.png"), Inches(0.55), Inches(1.75), height=Inches(5.0))
    textbox(slide, Inches(8.3), Inches(1.9), Inches(4.5), Inches(4.8),
            "Nine tables, fourteen documented queries.\n\n"
            "A weekly quiz attaches to a week, not a module, because a week's quiz covers every module taught that week.\n\n"
            "The ticket table is populated by the agent's own routing decisions over 2,000 real posts, not by invented rows.",
            size=14)

    # 5 the finding
    slide = blank(prs); background(slide)
    heading(slide, "The empty cell is the signal", "sprint 1, data")
    rows = [["Assessments missing", "Learners", "Drop-out rate"],
            ["0", "1,274", "3.8%"], ["1", "364", "11.5%"], ["2", "113", "77.9%"],
            ["3", "112", "97.3%"], ["4 or 5", "137", "100%"]]
    table(slide, Inches(0.7), Inches(1.95), Inches(5.4), rows, col_widths=[2, 1, 1.3], size=13)
    textbox(slide, Inches(0.7), Inches(4.6), Inches(5.4), Inches(2.0),
            "1,518 empty cells across six assessments. A learner missing two leaves four times out of five. "
            "Imputing those cells away deletes the strongest predictor in the file.", size=14)
    slide.shapes.add_picture(str(FIG / "fig_missingness.png"), Inches(6.6), Inches(2.1), width=Inches(6.1))

    # 6 classifier
    slide = blank(prs); background(slide)
    heading(slide, "0.832 or 0.960, same network", "sprint 2, classifier")
    rows = [["Feature set", "Features", "F1", "Recall", "False neg."],
            ["A  median imputation only", "25", "0.832", "0.825", "11"],
            ["B  plus missingness flags", "33", "0.959", "0.937", "4"],
            ["C  plus trend features", "39", "0.960", "0.952", "3"]]
    table(slide, Inches(0.7), Inches(1.95), Inches(7.3), rows, col_widths=[3.2, 1, 1, 1, 1], size=13)
    textbox(slide, Inches(0.7), Inches(3.9), Inches(7.3), Inches(2.6),
            "Run A is what you get by following the brief literally: handle the missing engagement metrics, impute, train. "
            "It clears the 0.82 bar by ten thousandths of a point, with four times the error of run C.\n\n"
            "Telling the network which assessments are absent is worth 0.127 of F1.", size=14)
    textbox(slide, Inches(8.4), Inches(2.0), Inches(4.4), Inches(4.0),
            "0.960\nF1 on 300 held out learners\n\n0.952 recall\n3 false negatives\n\n0.69 threshold, chosen on validation only",
            size=15, color=DEEP)

    # 7 latent space
    slide = blank(prs); background(slide)
    heading(slide, "The boundary follows real structure", "sprint 2, latent space")
    slide.shapes.add_picture(str(FIG / "fig_latent.png"), Inches(0.6), Inches(1.85), width=Inches(8.4))
    textbox(slide, Inches(9.2), Inches(1.95), Inches(3.6), Inches(4.6),
            "Two of four clusters are pure: 44 learners all left, 128 all stayed.\n\n"
            "Cluster 2 holds 18 learners, 89% of whom left. That is a worklist small enough to call.\n\n"
            "Silhouette 0.584.", size=14)

    # 8 LSTM
    slide = blank(prs); background(slide)
    heading(slide, "A missed week is not a zero", "sprint 3, sequence model")
    slide.shapes.add_picture(str(FIG / "fig_forget_gate.png"), Inches(0.6), Inches(1.9), width=Inches(6.4))
    textbox(slide, Inches(7.3), Inches(1.9), Inches(5.4), Inches(4.9),
            "Five week sequence, two inputs per step: the score and a flag for whether it was observed. "
            "A masked step leaves the cell state untouched, so the last real observation carries forward.\n\n"
            "The forget gate dips to 0.443 at week three and returns to 0.512 at week five. It keeps the baseline "
            "and the latest state, and is most willing to overwrite the middle.\n\n"
            "R squared 0.842, MAE 4.07 points on the final project score.", size=14)

    # 9 NLP
    slide = blank(prs); background(slide)
    heading(slide, "Sixteen modules, mined from the feed", "sprint 4, NLP")
    textbox(slide, Inches(0.7), Inches(1.9), Inches(6.2), Inches(2.4),
            "The module vocabulary was mined from the posts, not typed from memory: 2 to 4 word n-grams across "
            "distinct posts, then curated. The build refuses a curated name the corpus does not contain.\n\n"
            "On 400 posts: a module found in 388, a date in 382, both in 380. No lexicon name was missed.", size=14)
    rows = [["Term", "Word2Vec", "FastText"],
            ["pytorchs", "no vector", "pytorch, tensors"],
            ["lstms", "no vector", "lstm, gates, forget"],
            ["backprop", "no vector", "backpropagation, gradients"]]
    table(slide, Inches(0.7), Inches(4.5), Inches(7.4), rows, col_widths=[1.4, 1.4, 2.6], size=13)
    textbox(slide, Inches(8.5), Inches(2.0), Inches(4.2), Inches(4.4),
            "Word2Vec produces a vector for none of 8 misspelled module terms. FastText for all 8.\n\n"
            "That is the argument for subword information, in one table.", size=14)

    # 10 agent and close
    slide = blank(prs); background(slide)
    heading(slide, "12.4 ms against a 3.5 s budget", "sprint 4, agent")
    textbox(slide, Inches(0.7), Inches(1.9), Inches(5.6), Inches(4.4),
            "2,000 real queries routed:\n\n344 to a human operator\n1,650 to a teaching assistant\n6 to self serve\n\n"
            "The escalation branch is the point. Churn language outranks everything, and a neutral question "
            "with a module name must not fall through to self serve.", size=14)
    textbox(slide, Inches(6.7), Inches(1.9), Inches(6.0), Inches(4.4),
            "What is not proven:\n\n"
            "The n8n export was not executed inside n8n. No runtime, no Docker, no starter repository.\n\n"
            "The generation step is a deterministic extractive stand-in. No model key was supplied.\n\n"
            "The NER figures are coverage, not accuracy. There is no human gold set.",
            size=14, color=MUTED)
    textbox(slide, Inches(0.7), Inches(6.5), Inches(11.9), Inches(0.6),
            "Next: a temporal holdout, a model call behind the generator, and relative dates resolved against the cohort calendar.",
            size=14, color=ACCENT)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT))
    return OUT


if __name__ == "__main__":
    path = build()
    print("wrote", path, "with", len(Presentation(str(path)).slides), "slides")
