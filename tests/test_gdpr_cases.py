"""Tests for the GDPR verification cases (src/lex_drl/gdpr_cases.py, data/gdpr_cases). No network, no API."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from lex_drl.cases import GDPR_CASES_DIR, load_all_cases, load_case
from lex_drl.gdpr_cases import (
    case_markdown, gdpr_articles, leak_hits, parse_detail, substantive, tier_for, title_hits,
)

TRUTH = GDPR_CASES_DIR / "ground_truth.json"


# ── parsing the tracker ──

def test_articles_count_only_gdpr_items():
    assert gdpr_articles("Art. 5 (1) a) GDPR, Art. 6 GDPR, Art. 21 LOPDGDD") == [5, 6]
    assert gdpr_articles("Art. 13 GDPR, Art. 13 GDPR") == [13]
    assert gdpr_articles("Art. 82 LSSI") == []
    assert gdpr_articles("") == []
    # one item may list several paragraphs; the tracker sometimes writes "GPDR"
    assert gdpr_articles("Art. 5 (1) f) GDPR, Art. 32 (1), (2) GDPR") == [5, 32]
    assert gdpr_articles("Art. 12 (3), (4) GDPR") == [12]
    assert gdpr_articles("Art. 6 (1) GDPR, Art. 13 GPDR, Art. 14 GDPR") == [6, 13, 14]
    assert gdpr_articles("Art. 5 GDPR, Art. 2-ter Codice della privacy") == [5]


def test_tiers_ignore_procedural_articles():
    assert substantive([5, 58, 83]) == [5]
    assert tier_for([83]) is None
    assert tier_for([13]) == "easy"
    assert tier_for([5, 6, 83]) == "medium"
    assert tier_for([5, 6, 12, 13]) == "hard"


def test_parse_detail_reads_summary_and_sources():
    page = """<title>ETid-1: GDPR fine against X</title>
      <h3 class="x">Summary</h3>
      <p class="y">The controller&apos;s camera <b>filmed</b>   the street.</p>
      <div class="et-source-links mt-6"><a href="https://dpa.example/decision.pdf" target="_blank">Open</a></div>"""
    d = parse_detail(page)
    assert d["summary"] == "The controller's camera filmed the street."
    assert d["sources"] == ["https://dpa.example/decision.pdf"]
    assert d["title"].startswith("ETid-1")


# ── the leak check ──

@pytest.mark.parametrize("text", [
    "The company was fined EUR 30,000.",
    "This breached Art. 13.",
    "The processing was unlawful.",
    "The authority found that the company had not appointed an officer.",
    "Security measures were insufficient.",
    "The company lacked appropriate technical and organisational measures.",
    "The authority examined the form.",
    "It was established that no assessment existed.",
    "The GDPR applies to the company.",
])
def test_leaks_are_caught(text):
    assert leak_hits(text)


@pytest.mark.parametrize("text", [
    "Cameras were installed to monitor illegal waste disposal.",
    "Hackers gained unauthorized access to the server.",
    "At a later inspection, the company still had not appointed a new officer.",
    "The authority asked the company for information twice and received no reply.",
    "The company did not carry out a data protection impact assessment.",
])
def test_plain_facts_pass(text):
    assert leak_hits(text) == []


def test_titles_must_not_frame_the_issue():
    assert title_hits("change of energy supplier without customer consent")
    assert title_hits("failure to respond to requests")
    assert title_hits("change of energy supplier") == []


# ── the case files ──

def test_case_markdown_round_trips_through_the_loader(tmp_path: Path):
    md = case_markdown("GE1", "Acme — camera placement", "Acme filmed the street.",
                       "Assess Acme's compliance.", jurisdiction="EU, Spain",
                       doctrinal_area="video surveillance", tier="easy",
                       parties=["Acme"], source="enforcementtracker.com ETid-1")
    (tmp_path / "GE1_acme.md").write_text(md)
    case = load_case("GE1", tmp_path)
    assert case.facts == "Acme filmed the street."
    assert case.question == "Assess Acme's compliance."
    assert (case.tier, case.role, case.jurisdiction_tags) == ("easy", "verification", ["EU", "Spain"])
    assert "ETid" not in case.facts + case.question


@pytest.mark.skipif(not TRUTH.exists(), reason="GDPR cases not built")
def test_built_cases_are_complete_and_do_not_give_the_outcome_away():
    cases = load_all_cases(GDPR_CASES_DIR)
    truth = {t["case_id"]: t for t in json.loads(TRUTH.read_text())}
    assert {c.case_id for c in cases} == set(truth)
    for tier in ("easy", "medium", "hard"):
        assert sum(c.tier == tier for c in cases) >= 8
    for c in cases:
        t = truth[c.case_id]
        assert c.facts and c.question and c.role == "verification"
        assert leak_hits(c.facts) == [], c.case_id
        assert title_hits(c.title.split("—", 1)[-1]) == [], c.case_id
        assert f"{t['fine_eur']:,}" not in c.facts and str(t["fine_eur"]) not in c.facts
        assert tier_for(t["gdpr_articles"]) == c.tier
        assert t["substantive_articles"], c.case_id
