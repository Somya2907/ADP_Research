"""Checks that the review accurately presents frozen research outputs."""

from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from demo.review_data import canonical_sections, citation_details, graph_subset, jaccard, mask_names


def test_citation_formats_and_unknown():
    variants = ["NYC LL 144 §20-871(a)(1)", "NYC Section 20-871(a)(1)", "NYC s20-871(a)(1)"]
    assert all(canonical_sections(v) == {"nyc:20-871"} for v in variants)
    assert canonical_sections("CO AIA 6-1-1701(3)(f)") == {"colorado:6-1-1701"}
    assert canonical_sections("TX § 551.101") == {"texas:551.101"}
    assert citation_details(variants[0])[0]["subsection"] == "(a)(1)"
    assert jaccard(set(), {"nyc:20-871"}) is None
    assert jaccard({"nyc:20-871"}, {"texas:551.101"}) == 0


def test_mask_keeps_legally_relevant_facts():
    s = mask_names("HireFlow is a developer in NYC using AI on April 16, 2026.", ["HireFlow"])
    assert "[ENTITY]" in s and "HireFlow" not in s
    assert "developer in NYC" in s and "April 16, 2026" in s


def test_frozen_bundle_scores_graphs_and_provenance():
    data = ROOT / "demo/data"
    load = lambda n: json.loads((data / n).read_text())
    cases = load("cases.json")
    comp = load("comparisons.json")
    provenance = load("provenance.json")
    assert len(cases) == 30
    train = {c["case_id"] for c in cases if c["role"] == "training"}
    assert len(train) == 15
    tests = [c for c in cases if c["role"] == "test"]
    baseline = sum(comp[c["case_id"]]["baseline"]["l_ged"] for c in tests) / 15
    checklist = sum(comp[c["case_id"]]["checklist"]["l_ged"] for c in tests) / 15
    assert round(baseline, 2) == 133.63 and round(checklist, 2) == 115.17
    assert all(
        comp[c["case_id"]]["checklist"]["l_ged"] < comp[c["case_id"]]["baseline"]["l_ged"]
        for c in tests
    )
    assert len(list((data / "graphs").glob("*.json"))) == 90
    for c in cases:
        for stage in ("teacher", "baseline", "checklist"):
            g = load(f"graphs/{c['case_id']}_{stage}.json")
            nodes, edges = graph_subset(g, list("FIRACO"))
            ids = {n["id"] for n in nodes}
            assert all(e["src"] in ids and e["dst"] in ids for e in g["edges"])
            if stage != "teacher":
                comparison = comp[c["case_id"]][stage]
                assert {x["teacher_id"] for x in comparison["report"]["v_miss"]} == {
                    t for t, s in comparison["teacher_to_student"].items() if s is None
                }
        p = provenance[c["case_id"]]
        assert len(p["items"]) <= 10
        for it in p["items"]:
            assert set(it["source_cases"]) <= train
            assert it["representative"]["label"] in p["notes"]
    manifest = load("manifest.json")
    for name, expected in manifest["artifacts"].items():
        assert hashlib.sha256((data / name).read_bytes()).hexdigest() == expected


def test_analysis_has_no_false_unknown_zeros():
    s = json.loads((ROOT / "demo/data/similarity.json").read_text())
    assert len(s["pairs"]) == 900
    assert (
        len(
            [
                p
                for p in s["pairs"]
                if p["case"] in {r["case"] for r in s["per_case"] if r["role"] == "test"}
                and p["other_role"] == "training"
            ]
        )
        == 225
    )
    for row in s["pairs"]:
        if row["case"] == row["other"]:
            assert abs(row["facts"] - 1) < 1e-5
    for cid in ("E7", "H2", "H9"):
        assert all(r["parsed"] for r in s["citation_audit"] if r["case"] == cid)


def test_review_views_and_stage_switching():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(ROOT / "demo/streamlit_app.py"), default_timeout=30).run()
    assert not app.exception
    for label in (
        "Case explorer",
        "Checklist provenance",
        "Similarity and results",
        "Graph comparison",
    ):
        app.radio(key="view").set_value(label).run()
        assert not app.exception
    app.selectbox(key="case_choice").set_value("H7").run()
    app.selectbox(key="stage").set_value("baseline").run()
    app.checkbox(key="paired").set_value(True).run()
    assert not app.exception
