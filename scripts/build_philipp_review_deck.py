"""Create an editable PPTX and matching PDF from a shared slide layout.

Usage: .venv/bin/python scripts/build_philipp_review_deck.py --app-url URL
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import textwrap

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import qrcode

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/philipp_review"
FIG = OUT / "figures"
INK = "#0F172A"
BLUE = "#2563EB"
TEAL = "#0F766E"
PURPLE = "#7C3AED"
GOLD = "#B45309"
MUTED = "#475569"
W, H = 13.333333, 7.5


def rgb(color):
    return RGBColor.from_string(color.lstrip("#"))


class Deck:
    def __init__(self):
        self.prs = Presentation()
        self.prs.slide_width = Inches(W)
        self.prs.slide_height = Inches(H)
        self.prs.core_properties.author = "Somaya Jain"
        self.prs.core_properties.title = "FIRACO checklist feedback — research progress review"
        font = Path("/System/Library/Fonts/Supplemental")
        if (font / "Arial.ttf").exists():
            regular, bold, self.font_family = font / "Arial.ttf", font / "Arial Bold.ttf", "Arial"
        else:
            import matplotlib

            font = Path(matplotlib.get_data_path()) / "fonts/ttf"
            regular, bold, self.font_family = (
                font / "DejaVuSans.ttf",
                font / "DejaVuSans-Bold.ttf",
                "DejaVu Sans",
            )
        pdfmetrics.registerFont(TTFont("Review", str(regular)))
        pdfmetrics.registerFont(TTFont("ReviewBold", str(bold)))
        self.pdf = canvas.Canvas(str(OUT / "PROF_PHILIPP_REVIEW.pdf"), pagesize=(W * 72, H * 72))
        self.pdf.setTitle("FIRACO checklist feedback — Prof. Philipp review")
        self.notes = []
        self.slides = []

    def new(
        self,
        title,
        notes,
        source="T4 checklist experiment · research references await expert validation",
        appendix=False,
    ):
        if self.slides:
            self.pdf.showPage()
        self.slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self.slides.append(title)
        self.text(
            "TECHNICAL APPENDIX" if appendix else "RESEARCH PROGRESS  /  PROF. PHILIPP",
            0.5,
            0.25,
            12,
            0.25,
            11,
            MUTED,
            True,
        )
        self.text(title, 0.5, 0.73, 12.2, 0.75, 29, INK, True)
        self.box(0.5, 1.48, 12.2, 0.035, BLUE, BLUE, rounded=False)
        self.text(source, 0.5, 7.03, 11.8, 0.22, 10, MUTED)
        self.text(str(len(self.slides)), 12.35, 7.0, 0.4, 0.3, 11, MUTED)
        self.slide.notes_slide.notes_text_frame.text = notes + "\n\nSource: " + source
        self.notes.append(f"## {len(self.slides)}. {title}\n\n{notes}\n\nSource: {source}\n")

    def text(self, value, x, y, w, h, size=20, color=INK, bold=False):
        value = str(value)
        font = "ReviewBold" if bold else "Review"
        url = value if value.startswith("https://") else None
        lines = []
        for para in value.split("\n"):
            if not para:
                lines.append("")
                continue
            line = ""
            for word in para.split():
                if pdfmetrics.stringWidth(word, font, size) > w * 72 - 3:
                    fragments, fragment = [], ""
                    for char in word:
                        if (
                            fragment
                            and pdfmetrics.stringWidth(fragment + char, font, size) > w * 72 - 3
                        ):
                            fragments.append(fragment)
                            fragment = char
                        else:
                            fragment += char
                    fragments.append(fragment)
                    if line:
                        lines.append(line)
                        line = ""
                    lines.extend(fragments[:-1])
                    word = fragments[-1]
                candidate = (line + " " + word).strip()
                if line and pdfmetrics.stringWidth(candidate, font, size) > w * 72 - 3:
                    lines.append(line)
                    line = word
                else:
                    line = candidate
            lines.append(line)
        line_height = size * 1.22
        if len(lines) * line_height > h * 72 + 5:
            raise ValueError(
                f"Text overflow on slide {len(self.slides)}: {value[:55]} ({len(lines)} lines in {h})"
            )
        tf = self.slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
        tf.word_wrap = False
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        for i, line in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = line
            p.font.name = self.font_family
            p.font.size = Pt(size)
            p.font.bold = bold
            p.font.color.rgb = rgb(color)
            if url and p.runs:
                p.runs[0].hyperlink.address = url
            p.line_spacing = Pt(line_height)
            p.space_before = p.space_after = Pt(0)
            self.pdf.setFont(font, size)
            self.pdf.setFillColor(color)
            self.pdf.drawString(x * 72, (H - y) * 72 - size - i * line_height, line)
        if url:
            self.pdf.linkURL(
                url, (x * 72, (H - y - h) * 72, (x + w) * 72, (H - y) * 72), relative=0
            )

    def box(self, x, y, w, h, fill="#EFF6FF", stroke="#CBD5E1", rounded=True):
        shape = self.slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,
            Inches(x),
            Inches(y),
            Inches(w),
            Inches(h),
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = rgb(fill)
        shape.line.color.rgb = rgb(stroke)
        if rounded:
            shape.adjustments[0] = 0.10
        self.pdf.setFillColor(fill)
        self.pdf.setStrokeColor(stroke)
        self.pdf.roundRect(
            x * 72, (H - y - h) * 72, w * 72, h * 72, 8 if rounded else 0, fill=1, stroke=1
        )

    def card(self, title, body, x, y, w, h=1.25, fill="#EFF6FF", color=BLUE, size=19):
        self.box(x, y, w, h, fill, color)
        self.text(title, x + 0.16, y + 0.12, w - 0.32, 0.3 if h < 1 else 0.45, size, color, True)
        self.text(
            body,
            x + 0.16,
            y + (0.5 if h < 1 else 0.58),
            w - 0.32,
            h - (0.53 if h < 1 else 0.66),
            12 if h < 1 else 16,
            INK,
        )

    def arrow(self, x1, y1, x2, y2, color="#64748B"):
        # Native freeform connector and matching PDF line, with a small arrowhead.
        from pptx.enum.shapes import MSO_CONNECTOR
        from pptx.oxml.xmlchemy import OxmlElement

        line = self.slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
        )
        line.line.color.rgb = rgb(color)
        line.line.width = Pt(1.5)
        end = OxmlElement("a:tailEnd")
        end.set("type", "triangle")
        line.line._get_or_add_ln().append(end)
        self.pdf.setStrokeColor(color)
        self.pdf.setLineWidth(1.5)
        self.pdf.line(x1 * 72, (H - y1) * 72, x2 * 72, (H - y2) * 72)
        import math

        a = math.atan2(-(y2 - y1), x2 - x1)
        px, py = x2 * 72, (H - y2) * 72
        p = self.pdf.beginPath()
        p.moveTo(px, py)
        p.lineTo(px - 7 * math.cos(a - 0.4), py - 7 * math.sin(a - 0.4))
        p.lineTo(px - 7 * math.cos(a + 0.4), py - 7 * math.sin(a + 0.4))
        p.close()
        self.pdf.setFillColor(color)
        self.pdf.drawPath(p, fill=1, stroke=0)

    def image(self, path, x, y, w, h):
        im = Image.open(path)
        ratio = min(w / im.width, h / im.height)
        nw, nh = im.width * ratio, im.height * ratio
        x += (w - nw) / 2
        y += (h - nh) / 2
        self.slide.shapes.add_picture(
            str(path), Inches(x), Inches(y), width=Inches(nw), height=Inches(nh)
        )
        self.pdf.drawImage(str(path), x * 72, (H - y - nh) * 72, nw * 72, nh * 72, mask="auto")

    def finish(self):
        self.prs.save(OUT / "PROF_PHILIPP_REVIEW.pptx")
        self.pdf.save()
        (OUT / "SPEAKER_NOTES.md").write_text(
            "# Speaker notes · 15-minute review\n\nAim for approximately 11 minutes of slides, 3 minutes of graph exploration, and 1 minute to agree next steps. Appendix slides are optional.\n\n"
            + "\n".join(self.notes)
        )
        (OUT / "SLIDE_INDEX.md").write_text(
            "# Slide index\n\n"
            + "\n".join(f"{i}. {t}" for i, t in enumerate(self.slides, 1))
            + "\n"
        )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app-url", default="")
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args()
    if not args.preview and not args.app_url.startswith("https://"):
        raise SystemExit("Supply the verified HTTPS demo URL")
    app = args.app_url.rstrip("/") if args.app_url else "Demo URL pending deployment"
    qr = qrcode.make(app + "/?case=E2")
    qr.save(FIG / "demo_qr.png")
    s = json.loads((ROOT / "demo/data/similarity.json").read_text())
    r = json.loads((ROOT / "demo/data/results.json").read_text())
    cases = json.loads((ROOT / "demo/data/cases.json").read_text())
    tests = [x for x in s["per_case"] if x["role"] == "test"]
    d = Deck()
    d.new(
        "Can teacher feedback transfer legal reasoning?",
        "Our question is whether a weaker model can use reasoning elements extracted from a stronger teacher to improve on other legal cases. This is prompt-based transfer: we do not update weights. Today I will show the checklist mechanism, the completed T4 evidence, and the open questions that need expert judgment. The main result is structural agreement with the teacher, not independently established legal correctness.",
    )
    d.text("Teacher-derived FIRACO checklists", 0.65, 1.85, 11.8, 0.7, 31, BLUE, True)
    d.text(
        "A progress review focused on legal validity and transfer to new cases",
        0.65,
        2.75,
        11.7,
        1.1,
        25,
    )
    d.card("30 synthetic cases", "15 training · 15 test", 0.65, 4.35, 3.75)
    d.card(
        "13.8% lower L-GED", "Completed T4 comparison", 4.75, 4.35, 3.75, fill="#F0FDFA", color=TEAL
    )
    d.card(
        "Expert review needed",
        "References · reasoning · distance",
        8.85,
        4.35,
        3.8,
        fill="#FAF5FF",
        color=PURPLE,
    )
    d.text(
        "Somaya Jain  ·  Review with Prof. Philipp  ·  12 November 2026",
        0.65,
        6.3,
        12,
        0.4,
        17,
        MUTED,
    )

    d.new(
        "Study setup: what each model sees",
        "The teacher is Claude Opus 4.6 and the student is Llama-3.2-3B-Instruct on a Colab T4. Each case is a synthetic scenario evaluated as of April 2026. We split 30 cases into 15 training and 15 test, five of each difficulty in each split. In this experiment the teacher receives a law packet, while the baseline student does not. The checklist transfers selected teacher elements. Six test cases informed development; they are visibly flagged. The separate A100 experiment is outside today’s presentation.",
    )
    d.card(
        "Teacher: Claude Opus 4.6",
        "Case + law packet → FIRACO reference",
        0.65,
        1.85,
        5.85,
        1.5,
        fill="#FAF5FF",
        color=PURPLE,
    )
    d.card(
        "Student: Llama-3.2-3B",
        "Case; then case + checklist → FIRACO",
        6.85,
        1.85,
        5.85,
        1.5,
        fill="#FAF5FF",
        color=PURPLE,
    )
    d.text("Three legal regimes", 0.65, 3.8, 5, 0.5, 24, INK, True)
    d.text("NYC Local Law 144\nColorado AI Act\nTexas TRAIGA", 0.65, 4.5, 5.4, 1.7, 22)
    d.text("A fixed benchmark", 6.85, 3.8, 5, 0.5, 24, INK, True)
    d.text(
        "15 training / 15 test\n5 easy, 5 medium, 5 hard per split\nStudent weights remain fixed",
        6.85,
        4.5,
        5.4,
        1.7,
        22,
    )

    d.new(
        "FIRACO makes the comparison inspectable",
        "FIRACO represents Facts, Issues, Rules, Applications, Conclusions and Obligations as connected nodes. Applications explain how a rule relates to facts and an issue. The scorer aligns graph elements and computes weighted discrepancies. Unmatched student content is a candidate for review, not automatically a false legal claim. L-GED excludes citation disagreements, so we need separate citation and human validation. The 40.2 percent number later is recovery of teacher Rules and Obligations, not graph distance reduction.",
    )
    labels = [
        ("F", "Facts"),
        ("I", "Issues"),
        ("R", "Rules"),
        ("A", "Applications"),
        ("C", "Conclusions"),
        ("O", "Obligations"),
    ]
    colors = ["#2E86C1", "#16A085", "#7D3C98", "#C0392B", "#A77C00", "#229954"]
    for i, ((k, name), c) in enumerate(zip(labels, colors)):
        x = 0.65 + i * 2.08
        d.box(x, 1.95, 1.85, 1.15, c, c)
        d.text(k, x + 0.15, 2.05, 1.55, 0.4, 26, "#FFFFFF", True)
        d.text(name, x + 0.15, 2.55, 1.6, 0.35, 15, "#FFFFFF")
        # These are node families, not a claim that every graph follows a linear chain.
    d.text(
        "Example link: Rule + Facts → Application → Conclusion / Obligation",
        0.65,
        3.3,
        12,
        0.35,
        18,
        MUTED,
    )
    d.text(
        "L-GED: missing elements + unmatched elements + connection differences",
        0.65,
        3.75,
        12,
        1.0,
        24,
        INK,
        True,
    )
    d.text(
        "Lower means closer to the teacher reference.\nRule/Obligation recovery is a separate coverage measure.\nCitation disagreements are reported outside primary L-GED.",
        0.65,
        5.0,
        12,
        1.5,
        21,
    )

    d.new(
        "Build reminders from training-case gaps",
        "Both models analyze each training case. The teacher gets the law packet. Code aligns the graphs, computes L-GED and identifies detailed discrepancies. Only missing teacher Rules and Obligations supply current checklist items. The code excludes citations flagged as fabricated and labels containing supplied party names, then groups items by node type and normalized statute section set. This is exact grouping, not LLM clustering. The T4 round-1 store has 219 source items in 49 clusters. Student-only nodes and bad connections do not directly generate checklist items.",
    )
    d.card("Training case", "Facts + question", 0.6, 2.15, 2.2, 1.15)
    d.card("Teacher + laws", "FIRACO graph", 3.4, 1.75, 2.7, 1.15, fill="#FAF5FF", color=PURPLE)
    d.card("Baseline student", "FIRACO graph", 3.4, 3.15, 2.7, 1.15, fill="#FAF5FF", color=PURPLE)
    d.card("Align and compare", "L-GED + detailed gaps", 7.0, 2.45, 2.8, 1.2)
    d.arrow(2.8, 2.5, 3.4, 2.3)
    d.arrow(2.8, 2.8, 3.4, 3.6)
    d.arrow(6.1, 2.3, 7, 2.8)
    d.arrow(6.1, 3.7, 7, 3.2)
    d.card("Keep missed R / O", "Teacher content only", 0.6, 5.0, 3.4, 1.25)
    d.card("Filter and group", "Node type + section set", 4.85, 5.0, 3.4, 1.25)
    d.card(
        "Checklist store",
        "219 items · 49 clusters",
        9.1,
        5.0,
        3.6,
        1.25,
        fill="#FFFBEB",
        color=GOLD,
    )
    d.arrow(8.4, 3.65, 8.4, 4.6)
    d.arrow(8.4, 4.6, 2.3, 4.6)
    d.arrow(2.3, 4.6, 2.3, 5)
    d.arrow(4, 5.6, 4.85, 5.6)
    d.arrow(8.25, 5.6, 9.1, 5.6)

    d.new(
        "Use reminders on a separate test case",
        "For a test case, code filters the frozen store to relevant jurisdictions and ranks clusters using embedding similarity plus training support. It selects up to ten items and formats a conditional checklist requiring a Rule or Obligation and an Application when the case facts trigger it. The student creates a new graph. We compare both baseline and checklist outputs against the same test teacher reference. Test reference content does not create the store or select test reminders. Later rounds update the store from training results only.",
    )
    items = [
        ("New case", "Facts + question"),
        ("Retrieve ≤ 10", "Jurisdiction + similarity"),
        ("Checklist", "Applicable R / O + A"),
        ("Student graph", "FIRACO output"),
        ("Evaluate", "Same teacher reference"),
    ]
    for i, (t, b) in enumerate(items):
        x = 0.55 + i * 2.56
        d.card(
            t,
            b,
            x,
            2.65,
            2.3,
            1.5,
            fill="#FAF5FF" if i == 3 else "#EFF6FF",
            color=PURPLE if i == 3 else BLUE,
            size=18,
        )
        if i < 4:
            d.arrow(x + 2.3, 3.4, x + 2.54, 3.4)
    d.card(
        "Frozen training store",
        "Wording · citation · support",
        2.9,
        1.65,
        3,
        0.8,
        fill="#FFFBEB",
        color=GOLD,
        size=16,
    )
    d.arrow(4.4, 2.45, 4.4, 2.65)
    d.text(
        "First-round rank = meaning similarity + 0.5 × normalized training support",
        0.65,
        4.8,
        12,
        1.0,
        23,
        BLUE,
        True,
    )
    d.text(
        "The test teacher graph is used for evaluation.\nRetrieval augmentation = inserting stored reminders into the student prompt.",
        0.65,
        6.0,
        12,
        0.7,
        18,
    )

    d.new(
        "One real example: H1 → checklist → E2",
        "The H1 teacher has a one-year bias-audit Rule missed by the baseline student. Rules from E1, H1, H3 and M6 normalize to the same section set, so the cluster has support four. H1’s wording is selected as the representative. E2 receives the resulting required Rule item in its saved checklist. The cluster includes statements with different details, so section-based grouping is a question for expert review. Open E2 in the live app to compare the reference with baseline and checklist graphs, inspect an Application, then inspect the item’s provenance. Show H7 only if time permits. Allocate roughly three minutes to this demonstration.",
    )
    d.card(
        "H1: missed teacher Rule",
        "Bias audit required no more than one year before AEDT use.",
        0.65,
        1.8,
        7.9,
        1.45,
        fill="#FAF5FF",
        color=PURPLE,
    )
    d.card(
        "Recurring cluster",
        "E1 + H1 + H3 + M6 · support 4\nSections: NYC 20-871 + DCWP 5-301",
        0.65,
        3.5,
        7.9,
        1.45,
        fill="#FFFBEB",
        color=GOLD,
    )
    d.text(
        "E2 reminder: include the applicable Rule and an Application to E2’s facts.",
        0.65,
        5.35,
        7.7,
        1.0,
        22,
        BLUE,
        True,
    )
    d.image(FIG / "demo_qr.png", 9.2, 2.1, 2.8, 2.8)
    d.text("Open E2 in the demo", 9.05, 5.05, 3.3, 0.5, 20, TEAL, True)
    d.text(app, 8.85, 5.65, 3.85, 0.8, 13, MUTED)

    d.new(
        "BM25 advice and checklists differ in three ways",
        "The earlier pipeline uses BM25 keyword matching, three advice patches, and can use an LLM to rewrite failed advice. Current checklist retrieval is deterministic code using embeddings and support, with ten required-element reminders formatted by code. Clustering is also code. These full methods change wording, retrieval and quantity together. The chart is a cleaner retrieval-only comparison at equal k=10 from a separate offline diagnostic: 33 percent useful-item precision for BM25, 52 percent for combined ranking. That diagnostic uses 222 items and 50 clusters and must not be confused with the T4 generation pool or a matched graph-generation experiment.",
        source="Offline retrieval diagnostic: results/c1/RETRIEVAL.md · same pool within that comparison",
    )
    d.text("Earlier advice pipeline", 0.65, 1.9, 5, 0.5, 23, MUTED, True)
    d.text(
        "BM25 keywords\nUp to 3 advice patches\n“Apply this rule”\nOptional LLM rewriting",
        0.65,
        2.65,
        4.5,
        2.4,
        21,
    )
    d.text("Current checklist pipeline", 0.65, 5.25, 5, 0.45, 23, TEAL, True)
    d.text(
        "Embedding + support · up to 10 items\nExplicit R / O + Application · code templates",
        0.65,
        5.9,
        5.4,
        0.8,
        17,
    )
    d.image(FIG / "retrieval.png", 5.6, 2.0, 7.05, 4.5)

    d.new(
        "T4 result: 13.8% less graph distance",
        "On the same 15 test cases, mean L-GED changes from 133.63 to 115.17: a reduction of 18.47 points or 13.8 percent. All fifteen improve. The paired bootstrap interval for the reduction is 14.2 to 22.6 points, with Wilcoxon p rounded to 0.0007. Rule and Obligation recovery rises from 17.8 to 40.2 percent. That forty-percent number is coverage, not distance reduction. These metrics concern the current reference graphs and do not independently verify legal correctness.",
    )
    d.image(FIG / "t4_result.png", 0.6, 1.75, 12.1, 4.5)
    d.text(
        "15/15 improved  ·  paired reduction CI: 14.2–22.6 points  ·  Wilcoxon p = 0.0007",
        0.65,
        6.35,
        12,
        0.4,
        18,
        TEAL,
        True,
    )

    d.new(
        "Controls and iteration: first round was best",
        "The irrelevant-note control reduces mean L-GED by only 1.3 points and is not distinguishable from no effect in the reported paired test. It has three notes rather than ten and is not matched for length, so it does not isolate legal content alone. On repeated checklist updates the test curve worsens from 115.17 to 122.27 and then 118.43. Later training changes did not beat round one on this test set. Test curves were monitored, and six test cases had already been used in development, which limits confirmatory claims.",
    )
    d.image(FIG / "controls_rounds.png", 0.6, 1.8, 12.1, 4.7)
    d.text(
        "The control differs in note count and length; this is not a fully matched ablation.",
        0.65,
        6.45,
        12,
        0.35,
        17,
        MUTED,
    )

    d.new(
        "How similar are the current cases?",
        "We measured factual and question embeddings separately, alongside legal-regime and statutory-section overlap. For factual similarity we mask named organizations and products while preserving legal conditions, dates and actor roles; raw text is retained as a sensitivity check. We use overlapping windows so the hard cases are fully represented. Each test has a nearest-training factual cosine between approximately 0.79 and 0.89. These are not calibrated legal similarity scores. All fifteen test jurisdiction combinations are present in training. Base-section overlap can conceal different duties and exceptions.",
    )
    d.image(FIG / "facts_heatmap.png", 0.6, 1.75, 8.3, 4.9)
    d.text("Nearest factual cosine", 9.1, 1.95, 3.4, 0.8, 23, BLUE, True)
    d.text("0.79–0.89", 9.1, 2.9, 3.3, 0.7, 33, BLUE, True)
    d.text("All 15 jurisdiction combinations already appear in training.", 9.1, 4.0, 3.45, 1.45, 22)
    d.text("Text similarity ≠ legal equivalence", 9.1, 5.75, 3.45, 0.8, 18, MUTED, True)

    d.new(
        "Distant-case performance remains an open question",
        "The masked-facts similarity and observed benefit have a positive exploratory rank correlation, approximately 0.57, but the raw-facts correlation is only approximately 0.11. That sensitivity matters. Across fifteen cases and several related diagnostics, these correlations cannot establish a reliable performance predictor. A factually distant case may still use a familiar duty, while a similar case with a changed exception may need different reasoning. We therefore propose new expert-validated cases, rather than claiming the same gain on remote scenarios.",
    )
    d.image(FIG / "similarity_gain.png", 0.6, 1.9, 8.2, 4.8)
    d.text("Exploratory associations", 9.05, 1.95, 3.5, 0.8, 22, INK, True)
    d.text(
        f"Masked facts: ρ = {s['correlations']['facts']['rho']:.2f}\nRaw facts: ρ = {s['correlations']['facts_raw']['rho']:.2f}\nn = 15 test cases",
        9.05,
        3.0,
        3.5,
        1.45,
        20,
    )
    d.text(
        "No tested guarantee of the same gain on substantially different cases.",
        9.05,
        4.9,
        3.5,
        1.4,
        21,
        TEAL,
        True,
    )

    d.new(
        "Three decisions for Prof. Philipp",
        "The requested decisions are: first, validate or correct the teacher references and agree how to judge acceptable alternative reasoning; second, define case distance using legally meaningful features rather than surface similarity alone; third, approve a fresh-case pilot with distant facts, changed exceptions and unseen duties. The full question sheet and review worksheet are provided separately. The public app can be revisited using the QR code. This presentation reports completed T4 results and a completed existing-case audit; the fresh-case pilot remains proposed.",
    )
    d.text("1  Validate the reference reasoning", 0.65, 1.9, 8.5, 0.6, 25, BLUE, True)
    d.text(
        "Rules, citations, timing, Applications, Conclusions and graph links",
        1.05,
        2.6,
        7.7,
        0.85,
        20,
    )
    d.text("2  Define meaningful case distance", 0.65, 3.6, 8.5, 0.6, 25, BLUE, True)
    d.text(
        "Which roles, triggers, exceptions and duties make cases genuinely different?",
        1.05,
        4.3,
        7.7,
        0.85,
        20,
    )
    d.text("3  Agree on the robustness pilot", 0.65, 5.3, 8.5, 0.6, 25, BLUE, True)
    d.text("Frozen store · reviewed new cases · matched retrieval arms", 1.05, 6.0, 7.7, 0.7, 20)
    d.image(FIG / "demo_qr.png", 9.65, 2.6, 2.6, 2.6)
    d.text("Public graph demo", 9.25, 5.45, 3.4, 0.5, 20, TEAL, True)
    d.text(app, 9.05, 6.05, 3.7, 0.7, 12, MUTED)

    d.new(
        "A1. Hyperparameters and feedback boundaries",
        "The first-round ranking uses similarity plus 0.5 times normalized support. Later rounds add 0.25 times a priority derived from training uptake. We use k=10 checklist items, embedding alignment with threshold 0.55, and combined citation/text rule alignment. The offline useful-item criterion requires same kind, shared section and label similarity at least 0.5. The baseline and checklist student share decoding and backend. Current checklist mining uses missing teacher R/O only. Historical advice mining also handled citation misgrounding.",
        appendix=True,
    )
    rows = [
        ("Student / decoding", "Llama-3.2-3B on T4 · greedy"),
        ("Feedback size", "Checklist k=10; historical advice k=3"),
        ("BM25 defaults", "k1=1.5 · b=0.75 · epsilon=0.25"),
        ("Retrieval", "Jurisdiction filter; similarity + 0.5 × support"),
        ("Later priority", "+0.25 × training-derived priority"),
        ("Clustering", "Exact node kind + normalized section set"),
        ("Alignment / gap match", "Embedding threshold 0.55 / useful-item similarity 0.5"),
        ("Generation", "4096 new tokens · up to 3 loop continuations"),
        ("Pools", "T4: 219 items / 49 clusters; offline retrieval: 222 / 50"),
    ]
    for i, (a, b) in enumerate(rows):
        y = 1.85 + i * 0.52
        d.text(a, 0.65, y, 3.7, 0.45, 16, BLUE, True)
        d.text(b, 4.5, y, 8.1, 0.45, 16)

    d.new(
        "A2. All 15 test cases improved",
        "This table reproduces the published T4 baseline and first checklist-round scores. A positive reduction means a lower L-GED in round one. Development cases are E2, E8, M2, M9, H2 and H10. Cases are not independently sampled population observations; their common templates, laws and development history need to be considered in a publication claim.",
        appendix=True,
    )
    cp = json.loads((ROOT / "demo/data/comparisons.json").read_text())
    headings = ["Case", "Baseline", "Checklist", "Reduction", "Development"]
    xs = [0.65, 2.35, 4.6, 6.9, 9.4]
    for x, h in zip(xs, headings):
        d.text(h, x, 1.8, 2.1, 0.32, 16, BLUE, True)
    for i, t in enumerate(tests):
        cid = t["case"]
        vals = [
            cid,
            f"{cp[cid]['baseline']['l_ged']:.1f}",
            f"{cp[cid]['checklist']['l_ged']:.1f}",
            f"{t['improvement']:.1f}",
            "Yes" if t["used_in_development"] else "No",
        ]
        for x, v in zip(xs, vals):
            d.text(v, x, 2.3 + i * 0.28, 2.1, 0.25, 13)

    d.new(
        "A3. What the primary metric does not establish",
        "The teacher graphs are generated research references, not expert-validated gold standards. There are known citation and source problems, including a fabricated NYC section and limitations of the study-aid corpus. L-GED omits citation disagreement on matched rules. The patch audit found a conflicting source pair within a cluster and shortened training-party names in three test prompts. It did not find that conflicting pair shown together. These problems should inform review and future reruns. Human legal judgment must distinguish teacher errors, student errors, and acceptable alternative reasoning.",
        appendix=True,
    )
    points = [
        "Teacher graphs and source packet await expert legal validation.",
        "Primary L-GED excludes citation disagreements.",
        "Base-section clusters can mix distinct propositions or exceptions.",
        "Historical audit: one conflicting source pair; shortened party names in three test prompts.",
        "Six test cases informed development; synthetic cases cover three familiar regimes.",
    ]
    for i, p in enumerate(points):
        d.text("• " + p, 0.75, 1.9 + i * 0.9, 11.8, 0.8, 21)

    d.new(
        "A4. Similarity measures and uncertainty",
        "These are exploratory Spearman correlations between each test case’s nearest-training measure or duty coverage and its graph-distance reduction. Bootstrap intervals use 2,000 case resamples, seed zero. Unadjusted p values are in the full report; several related metrics were examined. Unknown citations are represented as missing values, and an analysis-only parser handles common format variants. The experimental scorer and saved scores are not modified.",
        appendix=True,
    )
    d.text("Measure", 0.65, 1.9, 4, 0.5, 18, BLUE, True)
    d.text("ρ", 5.1, 1.9, 1, 0.5, 18, BLUE, True)
    d.text("Bootstrap 95% interval", 7.0, 1.9, 5.3, 0.5, 18, BLUE, True)
    for i, (key, z) in enumerate(s["correlations"].items()):
        y = 2.7 + i * 0.65
        d.text(key, 0.65, y, 4, 0.5, 18)
        d.text(f"{z['rho']:.2f}", 5.1, y, 1, 0.5, 18)
        d.text(f"{z['ci'][0]:.2f} to {z['ci'][1]:.2f}", 7, y, 4.5, 0.5, 18)
    d.text(
        "Small n, shared legal regimes, and representation sensitivity limit prediction.",
        0.65,
        6.3,
        12,
        0.6,
        19,
        TEAL,
        True,
    )

    d.new(
        "A5. Proposed fresh-case pilot: not executed",
        "Propose twelve expert-reviewed cases, three in each of four groups. Preserve the legal answer for paraphrases and distant-fact/same-duty cases. Deliberately change the appropriate answer for exception and unseen-duty cases. Freeze the training store. Compare no feedback with BM25 and combined retrieval, giving both retrieval arms identical checklist wording, k=10, model/backend and law context. Evaluate inapplicable added duties, citation quality and expert reasoning judgments alongside graph measures. This is a feasibility pilot before a larger confirmatory benchmark.",
        appendix=True,
    )
    groups = [
        ("3 paraphrases", "Same duties, different wording"),
        ("3 distant fact patterns", "Familiar legal duties"),
        ("3 changed triggers / exceptions", "Some familiar reminders should not apply"),
        ("3 unseen-duty cases", "Required knowledge absent from the store"),
    ]
    for i, (a, b) in enumerate(groups):
        d.card(a, b, 0.65 + (i % 2) * 6.2, 1.9 + (i // 2) * 1.7, 5.85, 1.4)
    d.text(
        "Matched arms: no checklist | BM25 checklist (10) | combined checklist (10)",
        0.65,
        5.75,
        12,
        0.8,
        20,
        BLUE,
        True,
    )

    d.new(
        "A6. Offline graph-demo fallback",
        "This screenshot shows a saved E2 checklist-student Application trace, not a newly generated answer or a verified legal conclusion. Node labels are shortened for readability; the full text and citations are in the app. Colors denote Facts, Issues, Rules, Applications, Conclusions and Obligations; the amber outline indicates a citation disagreement with the teacher. Use this image if the live demonstration is unavailable. The demo contains thirty cases and ninety graphs and makes no model calls. The source reports, questions, worksheet and reproducible builders accompany this deck.",
        appendix=True,
    )
    d.text(
        "E2 checklist-student trace · saved public-demo screenshot",
        0.65,
        1.8,
        12,
        0.6,
        23,
        BLUE,
        True,
    )
    d.image(FIG / "demo_trace.png", 0.65, 2.55, 12, 3.6)
    d.text(
        "Labels shortened; full node text and citations are available in the app.",
        0.65,
        6.15,
        10,
        0.6,
        16,
        TEAL,
        True,
    )
    d.image(FIG / "demo_qr.png", 11.4, 6.0, 0.8, 0.8)
    d.finish()
    if args.preview:
        for ext in ("pptx", "pdf"):
            (OUT / f"PROF_PHILIPP_REVIEW.{ext}").replace(OUT / f"PROF_PHILIPP_REVIEW_DRAFT.{ext}")
    else:
        (OUT / "deployment.json").write_text(
            json.dumps(
                {
                    "app_url": app,
                    "repository": "Somya2907/ADP_Research",
                    "branch": "presentation/philipp-review",
                    "entrypoint": "demo/streamlit_app.py",
                },
                indent=2,
            )
            + "\n"
        )
    print(f"Built {len(d.slides)} slides: 12 main + 6 appendix; PPTX, PDF, notes and QR.")


if __name__ == "__main__":
    main()
