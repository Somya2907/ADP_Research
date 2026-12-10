"""Tests for the citation check (src/lex_drl/gdpr_citations.py). No network, no API."""
from __future__ import annotations

from pathlib import Path

import pytest

from lex_drl.gdpr_citations import GdprIndex, gdpr_refs, is_gdpr, national_check

GDPR = Path("data/statutes_gdpr/gdpr_2016_679.txt")


def test_refs_are_parsed():
    assert gdpr_refs("GDPR Art. 6(1)(f)") == [(6, 1, "f")]
    assert gdpr_refs("GDPR Art. 13") == [(13, None, None)]
    assert gdpr_refs("GDPR Art. 25(1)-(2)") == [(25, 1, None), (25, 2, None)]
    assert gdpr_refs("GDPR Art. 5(1)(a) and 6(1)(a)") == [(5, 1, "a"), (6, 1, "a")]
    assert gdpr_refs("GDPR Art. 5(1)(b)-(c)") == [(5, 1, "b"), (5, 1, "c")]
    assert gdpr_refs("UK GDPR Art. 12 read with Arts. 13-14") == [(12, None, None), (13, None, None), (14, None, None)]
    assert is_gdpr("UK GDPR Art. 5") and not is_gdpr("BDSG s.38")


@pytest.mark.skipif(not GDPR.exists(), reason="GDPR text not built")
def test_gdpr_index_knows_paragraphs_and_points():
    idx = GdprIndex.from_text(GDPR.read_text())
    assert len(idx.articles) == 99
    assert idx.check(6, 1, "f") is None
    assert idx.check(6, 1, "g") == "Art. 6(1) has no point (g)"
    assert idx.check(32, 5, None) == "Art. 32 has no paragraph 5"
    assert idx.check(4, 11, None) is None          # definitions are numbered items
    assert idx.check(4, 40, None) is not None
    assert idx.check(100, None, None) is not None
    assert idx.check(38, 6, None) is None


def test_national_citations():
    packet = "Art. 2-ter (Base giuridica)\n1. ...\nArt. 130 (Comunicazioni indesiderate)\n"
    assert national_check("Italian Privacy Code Art. 2-ter", "Italy", packet) == "found"
    assert national_check("D.Lgs. 196/2003 Art. 130", "Italy", packet) == "found"
    assert national_check("Italian Privacy Code Art. 2-sexies", "Italy", packet) == "not found"
    assert national_check("EDPB Guidelines 3/2019", "Italy", packet) == "other source"
    assert national_check("Italian Data Protection Code", "Italy", packet) == "no number"
    assert national_check("BDSG s.38", "Germany", "Section 38\nData protection officers") == "found"
