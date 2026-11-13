"""Build review figures and concise human-facing reports from the frozen bundle."""

from pathlib import Path
import csv
import json
import shutil
import os

os.environ.setdefault(
    "MPLCONFIGDIR", str(Path(__file__).resolve().parents[1] / ".cache/matplotlib")
)

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "demo/data"
OUT = ROOT / "docs/philipp_review"
FIG = OUT / "figures"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 12,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titleweight": "bold",
        "figure.facecolor": "white",
    }
)
BLUE = "#2563EB"
TEAL = "#0F766E"
GRAY = "#94A3B8"
INK = "#0F172A"


def read(n):
    return json.loads((DATA / n).read_text())


def savefig(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=200, bbox_inches="tight")
    fig.savefig(FIG / f"{name}.svg", bbox_inches="tight")
    svg = FIG / f"{name}.svg"
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
    plt.close(fig)


def brief_pdf(stem):
    import html
    import re
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

    fonts = Path("/System/Library/Fonts/Supplemental")
    if (fonts / "Arial.ttf").exists():
        regular, bold = fonts / "Arial.ttf", fonts / "Arial Bold.ttf"
    else:
        fonts = Path(matplotlib.get_data_path()) / "fonts/ttf"
        regular, bold = fonts / "DejaVuSans.ttf", fonts / "DejaVuSans-Bold.ttf"
    pdfmetrics.registerFont(TTFont("Brief", str(regular)))
    pdfmetrics.registerFont(TTFont("BriefBold", str(bold)))
    pdfmetrics.registerFontFamily(
        "Brief", normal="Brief", bold="BriefBold", italic="Brief", boldItalic="BriefBold"
    )
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="ReviewBody",
            fontName="Brief",
            fontSize=10.5,
            leading=14,
            spaceAfter=8,
            textColor=colors.HexColor("#0F172A"),
        )
    )
    styles.add(
        ParagraphStyle(
            name="ReviewHeading",
            fontName="BriefBold",
            fontSize=16,
            leading=20,
            spaceAfter=12,
            textColor=colors.HexColor("#2563EB"),
        )
    )
    story = []
    for raw in (OUT / f"{stem}.md").read_text().split("\n\n"):
        if not raw.strip():
            continue
        heading = raw.startswith("#")
        raw = re.sub(r"^#+\s*", "", raw)
        raw = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", raw)
        text = html.escape(raw).replace("\n", "<br/>")
        text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
        story.append(Paragraph(text, styles["ReviewHeading" if heading else "ReviewBody"]))
    SimpleDocTemplate(
        str(OUT / f"{stem}.pdf"),
        pagesize=A4,
        leftMargin=42,
        rightMargin=42,
        topMargin=36,
        bottomMargin=36,
    ).build(story)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    r = read("results.json")
    s = read("similarity.json")
    comp = read("comparisons.json")
    tests = [x for x in s["per_case"] if x["role"] == "test"]
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.3))
    for a, values, title, unit in [
        (ax[0], [r["baseline"], r["checklist"]], "Graph distance", "Mean L-GED · lower is better"),
        (
            ax[1],
            [17.84, 40.2],
            "Teacher Rules / Obligations recovered",
            "Percent of reference nodes",
        ),
    ]:
        bars = a.bar(["Baseline", "Checklist"], values, color=[GRAY, TEAL], width=0.55)
        a.set_title(title, pad=25)
        a.set_ylabel(unit)
        a.set_ylim(0, max(values) * 1.25)
        a.bar_label(
            bars,
            labels=[f"{v:.2f}" if a == ax[0] else f"{v:.1f}%" for v in values],
            padding=5,
            fontweight="bold",
        )
    fig.tight_layout()
    savefig(fig, "t4_result")
    fig, ax = plt.subplots(figsize=(9, 4))
    bars = ax.bar(
        ["BM25", "Similarity + training support"], [33, 52], color=[GRAY, BLUE], width=0.5
    )
    ax.bar_label(bars, labels=["33%", "52%"], padding=6, fontweight="bold")
    ax.set_ylim(0, 65)
    ax.set_ylabel("Useful retrieved items (%)")
    ax.set_title("Offline retrieval: same training pool, k = 10")
    savefig(fig, "retrieval")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    rounds = r["rounds"]
    axes[0].plot([0, 1, 2, 3], [float(x["mean_test"]) for x in rounds], "-o", color=TEAL, lw=2.5)
    axes[0].set_xticks([0, 1, 2, 3])
    axes[0].set_xlabel("Checklist round")
    axes[0].set_ylabel("Mean test L-GED")
    axes[0].set_title("Round 1 remained best")
    for i, v in enumerate([float(x["mean_test"]) for x in rounds]):
        axes[0].annotate(f"{v:.2f}", (i, v), xytext=(0, 9), textcoords="offset points", ha="center")
    axes[0].set_ylim(108, 140)
    bars = axes[1].bar(
        ["Irrelevant notes\nk = 3", "Checklist\nk = 10"],
        [1.3, r["mean_reduction"]],
        color=[GRAY, TEAL],
        width=0.55,
    )
    axes[1].bar_label(bars, padding=4, fmt="%.1f")
    axes[1].set_ylabel("Mean L-GED reduction")
    axes[1].set_title("Control uses fewer notes")
    axes[1].set_ylim(0, 23)
    fig.tight_layout()
    savefig(fig, "controls_rounds")
    train = [x["case_id"] for x in read("cases.json") if x["role"] == "training"]
    tids = [x["case"] for x in tests]
    for metric, title, name in [
        ("facts", "Factual similarity: test × training", "facts_heatmap"),
        ("sections", "Statutory-section overlap: test × training", "laws_heatmap"),
    ]:
        lookup = {(x["case"], x["other"]): x[metric] for x in s["pairs"]}
        values = np.array(
            [[lookup[a, b] if lookup[a, b] is not None else np.nan for b in train] for a in tids]
        )
        fig, ax = plt.subplots(figsize=(9, 6))
        im = ax.imshow(values, vmin=0, vmax=1, cmap="Blues", aspect="auto")
        ax.set_xticks(range(15), train)
        ax.set_yticks(range(15), tids)
        ax.set_xlabel("Training case")
        ax.set_ylabel("Test case")
        ax.set_title(title)
        fig.colorbar(
            im, ax=ax, label="Cosine similarity" if metric == "facts" else "Jaccard overlap"
        )
        fig.tight_layout()
        savefig(fig, name)
    fig, ax = plt.subplots(figsize=(9, 4.7))
    palette = {"easy": BLUE, "medium": TEAL, "hard": "#7C3AED"}
    for x in tests:
        v = x["nearest"]["facts"][0]["similarity"]
        y = x["improvement"]
        ax.scatter(v, y, c=palette[x["tier"]], s=70)
        ax.annotate(x["case"], (v, y), xytext=(5, 4), textcoords="offset points", fontsize=10)
    ax.set_xlabel("Nearest-training factual similarity (names masked)")
    ax.set_ylabel("L-GED reduction · positive is better")
    ax.set_title("Similarity and benefit: 15 existing test cases")
    ax.set_xlim(0.775, 0.905)
    ax.set_ylim(0, 35)
    fig.tight_layout()
    savefig(fig, "similarity_gain")
    fig, ax = plt.subplots(figsize=(9, 3.8))
    groups = s["groups"]
    bars = ax.bar(
        [
            "Lower\nrelative similarity",
            "Middle\nrelative similarity",
            "Higher\nrelative similarity",
        ],
        [x["mean_improvement"] for x in groups],
        color=[GRAY, BLUE, TEAL],
        width=0.55,
    )
    ax.bar_label(bars, fmt="%.1f", padding=5)
    ax.set_ylabel("Mean L-GED reduction")
    ax.set_title("Five cases per descriptive group")
    ax.set_ylim(0, 30)
    savefig(fig, "similarity_groups")
    for name in ("case_pairs.csv", "case_similarity.csv"):
        shutil.copyfile(DATA / name, OUT / name)

    report = [
        "# Existing-case similarity and robustness audit",
        "",
        "T4 checklist experiment · 30 synthetic cases · 15 training and 15 test cases. No new model generations were performed.",
        "",
        "## What the current benchmark shows",
        "",
        "All 15 test cases use jurisdiction combinations already seen in training. The nearest-training factual cosine similarities range from "
        f"{min(x['nearest']['facts'][0]['similarity'] for x in tests):.3f} to {max(x['nearest']['facts'][0]['similarity'] for x in tests):.3f}. "
        "These are scores from this embedding model, not a calibrated legal-distance scale. The benchmark does not establish performance on genuinely remote cases or new legal regimes.",
        "",
        "## Measures and reproducibility",
        "",
        "- Facts: BAAI/bge-small-en-v1.5 embeddings with metadata-listed entity names masked. Raw-text embeddings are reported as a sensitivity check.",
        "- Questions: separately embedded after removing the repeated FIRACO output instruction.",
        "- Full-document embeddings: 384-token windows with a 320-token stride, mean pooled and normalized. Long hard cases are not silently truncated.",
        "- Legal regimes: Jaccard overlap of jurisdiction sets. Sections: Jaccard overlap after analysis-only citation normalization; subsection strings are retained in the citation audit, but section overlap is at base-section level.",
        "- Store duty coverage: at most one teacher Rule/Obligation matched per frozen cluster, with matching kind, overlapping normalized sections, and label cosine ≥ 0.5. This uses reference graphs retrospectively, never to choose test reminders.",
        "- Citations: support §, Section, s20-871, and bare section numbers. Explicitly flagged fabricated references are excluded from legal-overlap analysis. Unresolved citations remain unknown, not zero overlap. Unverified citations are not certified as legally correct.",
        "- Source and artifact hashes are recorded in the public manifest. Rebuild with `scripts/build_philipp_review_data.py`. The experiment scorer, checklist pool, and published case scores are unchanged.",
        "",
        "## Nearest training case and observed change",
        "",
        "| Test | Nearest facts case | Facts cosine | Nearest section overlap | Store duty coverage | L-GED reduction | Development case |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for x in tests:
        report.append(
            f"| {x['case']} | {x['nearest']['facts'][0]['case']} | {x['nearest']['facts'][0]['similarity']:.3f} | {x['nearest']['sections'][0]['similarity']:.3f} | {100 * x['duty_coverage']:.1f}% | {x['improvement']:.1f} | {'Yes' if x['used_in_development'] else 'No'} |"
        )
    report += [
        "",
        "## Exploratory associations",
        "",
        "| Measure | Spearman rho | Bootstrap 95% interval | Unadjusted p |",
        "|---|---:|---|---:|",
    ]
    for key, z in s["correlations"].items():
        report.append(
            f"| {key} | {z['rho']:.3f} | {z['ci'][0]:.3f} to {z['ci'][1]:.3f} | {z['p']:.3f} |"
        )
    report += [
        "",
        "The masked-facts association is positive, but the raw-facts sensitivity check is much weaker. Question similarity and statutory overlap do not establish dependable prediction here. These are exploratory correlations across only 15 observations, with five related measures and no multiple-testing adjustment. Larger gains may reflect other case properties or baseline gaps; this is not evidence that similarity causes improvement.",
        "",
        "The three factual-similarity groups contain five cases each and are relative to this benchmark. Their mean reductions are "
        + ", ".join(f"{x['mean_improvement']:.1f}" for x in groups)
        + ". They are not validated near/far legal categories.",
        "",
        "## What if a new case is very different?",
        "",
        "The result is unknown. Different facts may still activate a familiar duty, allowing a useful reminder to transfer. A duty absent from the training store cannot be supplied by that store, and irrelevant reminders may add incorrect elements. The present evidence does not promise the same reduction on distant cases.",
        "",
        "## Proposed fresh-case pilot — not executed",
        "",
        "Have Prof. Philipp validate 12 cases: three paraphrases preserving duties, three substantially different fact patterns testing familiar duties, three changed-trigger/exception cases where some reminders should not apply, and three cases requiring duties absent from the store.",
        "",
        "Freeze the store before evaluation. Compare no checklist, BM25-selected checklist, and similarity/support-selected checklist. Both retrieval arms use k=10, identical checklist wording, the same model/backend and law context. Generate a teacher reference and all three student conditions under a fixed protocol; keep expert review separate from automated scores. Report L-GED, Rule/Obligation recovery, added inapplicable duties, citation quality, and expert reasoning judgments. This 12-case study is a pilot, not a paper-sized confirmatory benchmark.",
    ]
    (OUT / "SIMILARITY_AND_ROBUSTNESS.md").write_text("\n".join(report) + "\n")
    audit = s["citation_audit"]
    (OUT / "RESULTS_SUMMARY.md").write_text(f"""# Results for Prof. Philipp

The completed T4 checklist run compares 15 test cases against their own baseline. Mean L-GED fell **133.63 → 115.17**, a reduction of **18.47 points (13.8%)**; **15/15 cases improved**. The paired case-bootstrap interval is **14.2–22.6 points** and the paired Wilcoxon p value is **0.0007**.

Teacher Rules/Obligations recovered rose **17.8% → 40.2%** (+22.4 percentage points). **40.2% is recovery, not a 40% L-GED reduction.** Student weights were unchanged; feedback was supplied in the prompt.

The earlier system retrieved three advice patches with BM25. The checklist system retrieves up to ten training-derived items with meaning similarity plus training support and formats them as applicable required graph elements. The full systems differ in retrieval, wording, and quantity, so their difference cannot be attributed to BM25 alone.

The equal-k offline retrieval comparison uses k=10: BM25 useful-item precision **33%**, combined ranker **52%**. These are retrieval measurements, separate from student graph-quality results. The T4 generation result above is not a matched BM25-versus-checklist generation experiment.

Three irrelevant notes produced only a **1.3-point** mean reduction (p=0.66). The control was not matched for item count or length. Test L-GED by round was **133.63 → 115.17 → 122.27 → 118.43**: round 1 remained best.

The similarity audit finds that all test jurisdiction combinations occur in training. It normalizes **{sum(x["parsed"] for x in audit)}/{len(audit)}** teacher Rule/Obligation citations; unresolved entries remain unknown. Its distance–benefit associations are exploratory and sensitive to the factual representation. There is no completed test on substantially distant fresh cases.

Interpretation: better structural agreement and teacher-element coverage on this benchmark. The teacher references have known citation/source problems and await expert validation. L-GED excludes citation disagreements; the historical store audit also found one conflicting source pair and shortened training-party names in three test prompts. Six test cases informed method development. These facts motivate the requested human validation and fresh-case study.

Sources: [T4 results](../../results/loop/checklist_t4/LOOP_RESULTS.md), [retrieval comparison](../../results/c1/RETRIEVAL.md), [similarity audit](SIMILARITY_AND_ROBUSTNESS.md), [patch audit](../prof_krishnan_questions/A_PATCH_CHARACTERIZATION.md). No A100 results are included.
""")
    questions = """# Questions for Prof. Philipp

## Decisions requested in the meeting

1. **Reference validity:** Are the teacher's controlling Rules, citations, effective dates, Applications, Conclusions, and Obligations correct for each scenario's April 2026 date? Which should be corrected or excluded before publication?
2. **Reasoning links:** Do the FIRACO edges capture defensible legal inferences? Which missing connections matter substantively, and which are representational choices?
3. **Review rubric:** Can we score legal rule accuracy, citation accuracy, applicability, inferential reasoning, outcome/action list, and completeness separately? How should an acceptable alternative answer be treated when it differs from the teacher?
4. **Case distance:** Which features should define legal similarity: actor roles, AI use, decision type, jurisdiction, operative date, triggering conditions, exceptions, and duties? Do text embeddings and citation overlap miss important distinctions?
5. **Transfer categories:** When do different facts still test the same reasoning? When does a changed exception or duty require genuinely new reasoning? Would you review our nearest-neighbor pairs and identify misleading matches?
6. **Fresh-case design:** Are the four proposed groups (paraphrase, distant facts/same duty, changed trigger/exception, unseen duty) appropriate? Which cases would be an informative stress test?
7. **Patch content:** Is grouping by node type and base statute section too coarse? How should contradictory teacher wordings and multiple duties within the same section be separated?
8. **Evidence for a paper:** Which expert-scored outcomes and fresh-case sample would support a reasoning-transfer claim beyond better coverage of teacher graph elements?

## Proposed expert review procedure

Review a stratified initial sample: E2, E8, M2, M9, H2, and H7. Include the teacher graph and baseline/checklist outputs; randomize and blind the two student condition labels for substantive scoring. Report each review dimension independently. Record acceptable alternative reasoning and teacher errors rather than automatically treating teacher disagreement as incorrectness. Confirm this rubric with Prof. Philipp before describing it as validated.

The worksheet records case ID, node ID, dimension, verdict, severity, and comment. Suggested verdicts: correct, incorrect, incomplete, acceptable alternative, uncertain. Suggested dimensions: rule, citation, application, inference/edge, conclusion, obligation, completeness. Edge observations may use the edge ID in the node-ID field and specify inference/edge.
"""
    (OUT / "QUESTIONS_FOR_PROF_PHILIPP.md").write_text(questions)
    with (OUT / "EXPERT_REVIEW_WORKSHEET.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["case_id", "node_id", "dimension", "verdict", "severity", "comment"])
        for cid in ("E2", "E8", "M2", "M9", "H2", "H7"):
            g = read(f"graphs/{cid}_teacher.json")
            for field, key in [
                ("facts", "fid"),
                ("issues", "iid"),
                ("rules", "rid"),
                ("applications", "aid"),
                ("conclusions", "cid"),
                ("obligations", "oid"),
                ("edges", "eid"),
            ]:
                for node in g[field]:
                    w.writerow([cid, node[key], "", "", "", ""])
    brief_pdf("RESULTS_SUMMARY")
    brief_pdf("QUESTIONS_FOR_PROF_PHILIPP")
    print("Built figures, PDF/Markdown briefs, similarity report, expert questions and worksheet.")


if __name__ == "__main__":
    main()
