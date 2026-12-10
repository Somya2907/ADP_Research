"""GDPR verification cases built from the CMS GDPR Enforcement Tracker.

Purpose: check whether the teacher's FIRACO conclusion matches what a data
protection authority actually decided. Each case is a real enforcement action
(enforcementtracker.com) rewritten as neutral facts, in the same markdown
format as the US cases. The authority's outcome (articles found violated,
type of violation, fine) is kept apart in a ground-truth file and never
appears in the case text a model reads.

Tiers follow the number of distinct substantive GDPR articles the authority
cited: easy = 1, medium = 2–3, hard = 4 or more.
"""
from __future__ import annotations

import html as _html
import re
from typing import Optional

TRACKER = "https://www.enforcementtracker.com"

# Articles about the authority's own powers and the fine itself, not about what
# the controller did. They do not count towards a case's difficulty.
PROCEDURAL_ARTICLES = frozenset({58, 83, 84})


def gdpr_articles(quoted: str) -> list[int]:
    """Distinct GDPR article numbers in the tracker's "Article(s)" field.

    'Art. 5 (1) a) GDPR, Art. 6 GDPR, Art. 21 LOPDGDD' -> [5, 6]: only items
    that name the GDPR count (national laws are often cited alongside).

    Items are split at a comma that starts a new "Art." — not at every comma,
    because one item can list several paragraphs ('Art. 32 (1), (2) GDPR').
    The tracker's own typo 'GPDR' counts as GDPR.
    """
    out = set()
    for item in re.split(r",\s*(?=Art)", quoted or ""):
        if not re.search(r"\bG(?:DP|PD)R\b", item):
            continue
        m = re.search(r"Art\.?\s*(\d+)", item)
        if m:
            out.add(int(m.group(1)))
    return sorted(out)


def substantive(articles: list[int]) -> list[int]:
    return [a for a in articles if a not in PROCEDURAL_ARTICLES]


def tier_for(articles: list[int]) -> Optional[str]:
    n = len(substantive(articles))
    if n == 0:
        return None
    return "easy" if n == 1 else "medium" if n <= 3 else "hard"


def parse_detail(page: str) -> dict:
    """Summary text and source links from a tracker detail page (ETid-N)."""
    summary = ""
    m = re.search(r">Summary</h3>\s*<p[^>]*>(.*?)</p>", page, re.S)
    if m:
        summary = _html.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))
        summary = re.sub(r"\s+", " ", summary).strip()
    sources = []
    block = re.search(r'class="et-source-links(.*?)</div>', page, re.S)
    if block:
        sources = [_html.unescape(u) for u in re.findall(r'<a href="([^"]+)"', block.group(1))]
    title = ""
    t = re.search(r"<title>(.*?)</title>", page, re.S)
    if t:
        title = _html.unescape(t.group(1)).strip()
    return {"summary": summary, "sources": sources, "title": title}


# Words that would give the outcome away. Case facts must describe what the
# controller did, not what the authority decided about it.
_LEAK_PATTERNS = [
    (r"\bArt(?:icle)?s?\.?\s*\d", "cites an article"),
    (r"\bGDPR\b|General Data Protection Regulation|Regulation \(EU\) 2016/679", "names the GDPR"),
    (r"\bfin(?:e|ed|es|ing)\b", "mentions a fine"),
    (r"€|\bEUR\b|\beuros?\b", "mentions an amount"),
    (r"\bviolat", "says violation"),
    (r"\binfring", "says infringement"),
    (r"\bunlawful|\billegal(?:ly)?\b(?!\s+(?:waste|dumping|parking|immigra|entry|content))|\bnon-?complian",
     "draws a legal conclusion"),
    (r"\b(?:insufficient|inadequate|improper(?:ly)?|deficien\w*|negligen\w*|(?:in)?appropriate(?:ly)?|sufficient(?:ly)?|adequate(?:ly)?)\b",
     "judges the conduct"),
    (r"technical and organi[sz]ational measures|\bmet the requirements\b|\bas required\b|\brequired by\b|\bin accordance with\b|\bin a position of dependency\b"
     r"|\blarge[- ]scale\b|\bsystematic(?:ally)? monitor\w*|\bpublicly accessible areas?\b|\bhigh risk to the rights\b",
     "uses the regulator's legal standard"),
    (r"\bunauthori[sz]ed\b(?!\s+(?:access|accesses|person|persons|people|third|part(?:y|ies)|recipient|individual|user|actor|attacker))",
     "judges the conduct"),
    (r"\bin breach of\b", "says breach of"),
    (r"\bsanction|\bpenalt|\breprimand", "mentions a sanction"),
    (r"\b(?:authority|authority's|DPA|regulator|commission|garante|aepd|cnil|ico|it|inspectors?)\b[^.]{0,40}\b(?:found|concluded|decided|held|ruled|determined|considered)\s+that\b",
     "reports the authority's finding"),
    (r"\b(?:authority|DPA|regulator|inspectors?)\b[^.]{0,60}\b(?:not(?:ed|ing)|look(?:ed)? at|examin\w*|consider\w*|assess\w*|review\w*|weigh\w*|investigat\w*|proceedings|establish\w*)\b",
     "describes the authority's reasoning or procedure"),
    (r"\bit was established\b|\bsubsequent investigation\b", "describes the authority's reasoning or procedure"),
    (r"\b(?:did )?not properly\b|\bdespite the relative\b|\brelative simplicity\b|\bnot (?:in )?complian\w*",
     "judges the conduct"),
    (r"\b(?:prior|previous|earlier) (?:decision|sanction|fine|proceeding|infringement)s?\b(?=[^.]{0,60}\b(?:against|concerning|by the same|authority|no\.))|\bsubject of a (?:prior|previous) decision\b|\bpreviously (?:sanctioned|fined)\b",
     "mentions the sanction stage"),
    (r"\bvoluntar(?:y|ily) pa(?:y|id)|\breduc(?:ed|tion) (?:of|in) the\b|\bmitigat\w*|\baggravat\w*|\bprior (?:infractions?|record|offen[cs]es)\b|\bturnover\b|\badministrative appeal\b|\bconsequences\b",
     "mentions the sanction stage"),
]


# Extra checks for a title: it names the controller and a neutral topic, so even
# a factual phrase that frames the legal issue does not belong there.
_TITLE_PATTERNS = [
    (r"\bwithout\b[^.]{0,30}\b(?:consent|permission|authori[sz]ation|basis|notice|informing)\b",
     "frames the legal issue"),
    (r"\bfailure\b|\bfail(?:ed|s)?\s+to\b", "frames the legal issue"),
]


def title_hits(title: str) -> list[str]:
    return leak_hits(title) + [why for pat, why in _TITLE_PATTERNS if re.search(pat, title, re.I)]


def leak_hits(text: str) -> list[str]:
    """Reasons the text gives away the outcome (empty list = clean)."""
    return [why for pat, why in _LEAK_PATTERNS if re.search(pat, text, re.I)]


def leak_snippets(text: str) -> list[str]:
    """Each leak with the words that triggered it, for feedback to a rewriter."""
    out = []
    for pat, why in _LEAK_PATTERNS:
        for m in re.finditer(pat, text, re.I):
            out.append(f'{why}: "{text[max(0, m.start() - 30):m.end() + 20].strip()}"')
    return out


def slugify(name: str, max_len: int = 40) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return s[:max_len].rstrip("_") or "case"


def case_markdown(case_id: str, title: str, facts: str, question: str, *, jurisdiction: str,
                  doctrinal_area: str, tier: str, parties: list[str], source: str) -> str:
    """A case file in the same format as data/cases (Metadata, Facts, Question)."""
    return (
        f"# {case_id} — {title}\n\n"
        "## Metadata\n"
        f"- jurisdiction: {jurisdiction}\n"
        f"- doctrinal_area: {doctrinal_area}\n"
        "- statutes: GDPR (Regulation (EU) 2016/679), national data protection law\n"
        f"- tier: {tier}\n"
        "- role: verification\n"
        f"- parties: {', '.join(parties)}\n"
        f"- source: {source}\n\n"
        f"## Facts\n\n{facts.strip()}\n\n"
        f"## Question\n\n{question.strip()}\n"
    )


__all__ = ["TRACKER", "PROCEDURAL_ARTICLES", "gdpr_articles", "substantive", "tier_for",
           "parse_detail", "leak_hits", "title_hits", "leak_snippets", "slugify", "case_markdown"]
