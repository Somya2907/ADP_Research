"""Public read-only FIRACO review, backed entirely by frozen experiment data."""

from __future__ import annotations

import csv
import html
import io
import json
from pathlib import Path
import sys
import textwrap

import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_agraph import Config, Edge, Node, agraph

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from demo.review_data import COLORS, FIELDS, flatten_graph, graph_subset

DATA = Path(__file__).resolve().parent / "data"
STAGES = {
    "teacher": "Teacher reference",
    "baseline": "Baseline student",
    "checklist": "Checklist student",
}
st.set_page_config(page_title="FIRACO · Legal reasoning review", page_icon="⚖️", layout="wide")
st.markdown(
    '<style>[data-testid="stMainBlockContainer"]{padding-top:2rem;padding-bottom:2rem}</style>',
    unsafe_allow_html=True,
)


@st.cache_data
def load(name):
    return json.loads((DATA / name).read_text())


def score_cards(cid, comparisons):
    a, b = comparisons[cid]["baseline"]["l_ged"], comparisons[cid]["checklist"]["l_ged"]
    cols = st.columns(3)
    cols[0].metric("Baseline L-GED", f"{a:.1f}")
    cols[1].metric("Checklist L-GED", f"{b:.1f}")
    cols[2].metric(
        "Reduction in graph distance",
        f"{a - b:.1f}",
        help="Positive means closer to the saved teacher graph. It is not a legal-correctness judgment.",
    )


def graph_panel(cid, stage, counterpart, comparisons, prefix):
    g = load(f"graphs/{cid}_{stage}.json")
    comparison = comparisons[cid][counterpart if stage == "teacher" else stage]
    st.subheader(STAGES[stage])
    st.caption(str(g.get("model_name", "")))
    options = ["Whole graph"] + [a["aid"] for a in g["applications"]]
    with st.expander("Graph filters: reasoning focus and node types"):
        focus = st.selectbox(
            "Reasoning focus",
            options,
            index=1 if len(options) > 1 else 0,
            key=f"{prefix}_focus",
            help="An Application trace keeps its Issue, Rule, Facts, and connected Conclusions/Obligations.",
        )
        types = st.multiselect(
            "Node types", list(FIELDS), default=list(FIELDS), key=f"{prefix}_types"
        )
    nodes, edges = graph_subset(g, types, None if focus == "Whole graph" else focus)
    report = comparison["report"]
    if stage == "teacher":
        high = {m["teacher_id"] for m in report["v_miss"]}
        meaning = f"Red outlines: reference elements unmatched in the {STAGES[counterpart].lower()} graph."
    else:
        high = {m["student_id"] for m in report["v_halluc"]}
        meaning = "Red outlines: unmatched student elements (candidates for review, not confirmed hallucinations)."
    cite = {m["teacher_id" if stage == "teacher" else "student_id"] for m in report["v_misground"]}
    st.caption(meaning + " Amber: citation disagreement. Colors: F/I/R/A/C/O.")
    anodes = []
    for kind in FIELDS:
        ns = sorted((n for n in nodes if n["type"] == kind), key=lambda n: int(n["id"][1:]))
        for i, n in enumerate(ns):
            anodes.append(
                Node(
                    id=f"{prefix}:{n['id']}",
                    label=n["id"] + "\n" + textwrap.fill(n["label"][:85], 24),
                    title=html.escape(n["label"]),
                    shape="box",
                    x=list(FIELDS).index(kind) * 240,
                    y=i * 100,
                    physics=False,
                    color={
                        "background": COLORS[kind],
                        "border": "#F59E0B"
                        if n["id"] in cite
                        else "#EF4444"
                        if n["id"] in high
                        else COLORS[kind],
                    },
                    borderWidth=4 if n["id"] in high | cite else 1,
                    margin=10,
                    widthConstraint={"maximum": 210},
                    heightConstraint={"minimum": 65},
                    font={"color": "#FFFFFF", "size": 16},
                )
            )
    aedges = [
        Edge(
            source=f"{prefix}:{e['src']}",
            target=f"{prefix}:{e['dst']}",
            title=e["type"],
            color="#94A3B8",
            arrows="to",
        )
        for e in edges
    ]
    if not nodes:
        st.info("No nodes in this filtered trace. Select another node type or trace.")
        return
    selection = agraph(
        anodes,
        aedges,
        Config(
            width="100%",
            height=360 if focus != "Whole graph" else 560,
            directed=True,
            physics=False,
            hierarchical=False,
            interaction={"navigationButtons": True, "zoomView": True},
            layout={"randomSeed": 42},
            groups={},
        ),
    )
    ids = [n["id"] for n in nodes]
    clicked = selection.split(":")[-1] if isinstance(selection, str) else None
    default = ids.index(clicked) if clicked in ids else ids.index(focus) if focus in ids else 0
    click_key = f"{cid}_{stage}_{prefix}_last_click"
    if clicked in ids and st.session_state.get(click_key) != clicked:
        st.session_state[f"{prefix}_node"] = clicked
        st.session_state[click_key] = clicked
    nid = st.selectbox("Inspect node", ids, index=default, key=f"{prefix}_node")
    n = next(n for n in nodes if n["id"] == nid)
    st.markdown(f"**{nid} · {n['type']}** — {n['label']}")
    mapping = comparison["teacher_to_student"]
    if stage == "teacher":
        st.caption(f"Aligned {STAGES[counterpart].lower()} node: {mapping.get(nid) or 'unmatched'}")
    else:
        teacher_id = next((t for t, s in mapping.items() if s == nid), None)
        st.caption(f"Aligned teacher node: {teacher_id or 'unmatched'}")
    with st.expander("Node details and citation", expanded=True):
        st.json(n["raw"])
    if focus != "Whole graph":
        a = next(a for a in g["applications"] if a["aid"] == focus)
        labels = {n["id"]: n["label"] for n in flatten_graph(g)}
        with st.expander("Read the reasoning trace", expanded=False):
            st.markdown(f"**Issue:** {labels.get(a.get('issue_ref'), 'Unresolved reference')}")
            st.markdown(f"**Rule:** {labels.get(a.get('rule_ref'), 'Unresolved reference')}")
            for fid in a.get("fact_refs", []):
                st.markdown(f"- **{fid}:** {labels.get(fid, 'Unresolved reference')}")
            st.markdown(f"**Application:** {a.get('reasoning', '')}")
            st.caption(
                "This is text in the saved model-generated graph. It is not independently validated legal reasoning."
            )
    st.download_button(
        "Download this graph",
        json.dumps(g, indent=2),
        file_name=f"{cid}_{stage}.json",
        key=f"{prefix}_download",
    )


def main():
    if not (DATA / "manifest.json").exists():
        st.error("The versioned review bundle is missing. Build it before deployment.")
        st.stop()
    cases = load("cases.json")
    comparisons = load("comparisons.json")
    sim = load("similarity.json")
    results = load("results.json")
    ids = [c["case_id"] for c in cases]
    requested = st.query_params.get("case", "E2")
    if requested not in ids:
        requested = "E2"
    with st.sidebar:
        st.title("FIRACO review")
        cid = st.selectbox("Case", ids, index=ids.index(requested), key="case_choice")
        view = st.radio(
            "View",
            ["Graph comparison", "Case explorer", "Checklist provenance", "Similarity and results"],
            key="view",
        )
        st.caption("T4 checklist experiment · 30 synthetic cases · 15 training / 15 test")
        st.markdown("**Suggested walkthrough:** E2 (simple), then H7 (multiple jurisdictions).")
        st.caption("Read-only saved outputs. No model calls or API credentials.")
    st.query_params["case"] = cid
    case = next(c for c in cases if c["case_id"] == cid)
    st.title("Teacher-to-student legal reasoning")
    st.markdown(f"**{case['title']}**")
    st.caption(
        f"{case['role'].title()} · {case['tier'].title()} · {', '.join(case['jurisdiction_tags'])} · Scenarios as of April 2026"
    )
    st.caption(
        "Research references await expert validation. L-GED measures agreement with the teacher and excludes citation disagreements."
    )
    if case["used_in_development"]:
        st.caption("Development case: used during earlier method design; not an untouched holdout.")
    if view == "Graph comparison":
        score_cards(cid, comparisons)
        stage_col, compare_col = st.columns([3, 2])
        with stage_col:
            stage = st.selectbox(
                "Student / reference stage",
                list(STAGES),
                index=2,
                format_func=STAGES.get,
                key="stage",
            )
        with compare_col:
            paired = st.checkbox("Show teacher and student side by side", value=False, key="paired")
        if paired:
            student = stage if stage != "teacher" else "checklist"
            left, right = st.columns(2)
            with left:
                graph_panel(cid, "teacher", student, comparisons, "left")
            with right:
                graph_panel(cid, student, student, comparisons, "right")
        else:
            graph_panel(cid, stage, "checklist", comparisons, "single")
    elif view == "Case explorer":
        st.subheader("Facts")
        st.markdown(case["facts"])
        st.subheader("Question")
        st.markdown(case["question"])
        st.markdown(f"**Doctrinal area:** {case['doctrinal_area']}")
        audit = [r for r in sim["citation_audit"] if r["case"] == cid]
        flagged = [r for r in audit if r["flagged_fabricated"] or not r["parsed"]]
        if flagged:
            st.warning(
                "Some reference citations need review. These flags do not revise the published score."
            )
            st.dataframe(
                pd.DataFrame(flagged)[["node", "citation", "parsed", "flagged_fabricated"]],
                hide_index=True,
            )
        teacher = load(f"graphs/{cid}_teacher.json")
        output = io.StringIO()
        w = csv.writer(output)
        w.writerow(["case_id", "node_id", "dimension", "verdict", "severity", "comment"])
        for n in flatten_graph(teacher):
            w.writerow([cid, n["id"], "", "", "", ""])
        st.download_button(
            "Download expert-review worksheet",
            output.getvalue(),
            file_name=f"{cid}_expert_review.csv",
        )
    elif view == "Checklist provenance":
        p = load("provenance.json")[cid]
        st.subheader("The checklist actually inserted for this case")
        st.code(p["notes"], language=None)
        st.caption(
            "Item selection is reconstructed against the frozen round-1 store and verified against this saved prompt text."
        )
        for i, item in enumerate(p["items"], 1):
            r = item["representative"]
            with st.expander(f"{i}. {r['kind']} · {r['label'][:90]}"):
                st.markdown(r["label"])
                st.markdown(f"**Citation:** {r['citation']}")
                st.markdown(
                    f"**Jurisdiction:** {r['jurisdiction']} · **Support:** {item['support']} training cases"
                )
                st.markdown(f"**Representative source:** {r['source_case']}")
                st.markdown("**Contributing cases:** " + ", ".join(item["source_cases"]))
                st.caption("Cluster: " + item["key"])
        st.download_button(
            "Download inserted checklist", p["notes"], file_name=f"{cid}_checklist.txt"
        )
    else:
        st.subheader("Published T4 result · 15 test cases")
        a, b, c = st.columns(3)
        a.metric("Mean L-GED reduction", "13.8%")
        b.metric("Rules/Obligations recovered", "40.2%", "from 17.8%")
        c.metric("Test cases improved", "15 / 15")
        st.caption(
            "Mean L-GED: 133.63 → 115.17. Paired reduction CI: 14.2–22.6 points. Wilcoxon p = 0.0007. The 40.2% figure is recovery, not distance reduction."
        )
        row = next(r for r in sim["per_case"] if r["case"] == cid)
        st.subheader(f"{cid}: nearest training cases")
        rows = [
            {
                "Dimension": kind,
                "Rank": i,
                "Training case": x["case"],
                "Similarity": x["similarity"],
            }
            for kind in ("facts", "facts_raw", "questions", "sections")
            for i, x in enumerate(row["nearest"][kind], 1)
        ]
        st.dataframe(pd.DataFrame(rows), hide_index=True)
        if row["duty_coverage"] is not None:
            st.metric("Teacher duties coverable by the frozen store", f"{row['duty_coverage']:.0%}")
        st.caption(
            f"{row['covered_duties']}/{row['eligible_duties']} eligible duties; {row['unresolved_citations']} unresolved citations. Retrospective teacher-based diagnostic; never used to select reminders."
        )
        tests = [r for r in sim["per_case"] if r["role"] == "test"]
        frame = pd.DataFrame(
            [
                {
                    "Case": r["case"],
                    "Nearest factual similarity": r["nearest"]["facts"][0]["similarity"],
                    "L-GED reduction": r["improvement"],
                    "Difficulty": r["tier"],
                }
                for r in tests
            ]
        )
        st.plotly_chart(
            px.scatter(
                frame,
                x="Nearest factual similarity",
                y="L-GED reduction",
                text="Case",
                color="Difficulty",
            ),
            width="stretch",
        )
        st.caption(
            "Positive reduction means closer to the teacher. With 15 cases this is descriptive, not proof of robustness on new cases."
        )
        st.subheader("Test-to-training similarity")
        metric = st.selectbox(
            "Heatmap measure", ["facts", "questions", "sections", "regimes"], key="heatmap"
        )
        pf = pd.DataFrame(
            [
                r
                for r in sim["pairs"]
                if r["case"] in {c["case"] for c in tests} and r["other_role"] == "training"
            ]
        )
        matrix = pf.pivot(index="case", columns="other", values=metric)
        st.plotly_chart(
            px.imshow(matrix, zmin=0, zmax=1, color_continuous_scale="Blues", aspect="auto"),
            width="stretch",
        )
        st.download_button(
            "Download case-similarity audit",
            (DATA / "case_similarity.csv").read_bytes(),
            file_name="case_similarity.csv",
        )
        with st.expander("Interpretation and reproducibility"):
            st.write(
                "Facts and questions use BAAI/bge-small-en-v1.5 cosine similarity. Names are masked in the primary facts measure. Statutory overlap uses an analysis-only normalizer. Unknown citations are not zero overlap. All current test jurisdiction combinations occur in training. A new-case experiment is still needed."
            )
            st.json(results)
            st.json(load("manifest.json"))


if __name__ == "__main__":
    main()
