"""Check the citations in a teacher graph against the law packet it was given.

GDPR citations are checked down to paragraph and point: "GDPR Art. 6(1)(f)"
is valid only if Article 6 has a paragraph 1 with a point (f). National
citations are checked when they name the act in the packet: the article or
section number must exist there as a heading. Citations of anything else
(EDPB guidelines, CJEU judgments, other national acts) are counted as outside
the packet, not as errors.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# ── the GDPR ───────────────────────────────────────────────────


@dataclass
class GdprIndex:
    """article → paragraph (None when the article has no numbered paragraphs) → points."""
    articles: dict[int, dict[int | None, set[str]]] = field(default_factory=dict)

    @classmethod
    def from_text(cls, text: str) -> "GdprIndex":
        idx: dict[int, dict[int | None, set[str]]] = {}
        art = para = None
        for line in text.splitlines():
            m = re.fullmatch(r"Article (\d+)", line.strip())
            if m:
                art, para = int(m.group(1)), None
                idx[art] = {None: set()}
                continue
            if art is None:
                continue
            m = re.match(r"(\d+)\.\s", line)
            if m:
                para = int(m.group(1))
                idx[art].setdefault(para, set())
                continue
            m = re.match(r"\((\w{1,5})\)\s", line)
            if m:
                idx[art].setdefault(para, set()).add(m.group(1))
        return cls(idx)

    def check(self, art: int, para: int | None, point: str | None) -> str | None:
        """None if the reference exists, else what is wrong with it."""
        if art not in self.articles:
            return f"Art. {art} does not exist"
        paras = self.articles[art]
        numbered = [p for p in paras if p is not None]
        if para is not None and not numbered:
            # Art. 4(11): the numbered items of an article without paragraphs are points
            if str(para) in paras[None]:
                return None
            return f"Art. {art} has no item ({para})"
        if para is not None and para not in paras:
            return f"Art. {art} has no paragraph {para}"
        if point is not None and point not in paras.get(para, set()):
            return f"Art. {art}({para}) has no point ({point})"
        return None


_REF = re.compile(r"\bArt(?:icle)?s?\.?\s*(\d{1,2})((?:\s*\(\w{1,5}\))*)"
                  r"((?:\s*(?:-|–|to|and|,)\s*(?:\(\w{1,5}\))+)*)"
                  r"(?:\s*(?:-|–|to)\s*(\d{1,2})\b(?!\s*\())?")
_BARE = re.compile(r"(?:\band\b|,)\s*(\d{1,2})((?:\(\w{1,5}\))+)")


def _chain(tokens: list[str]) -> tuple[int | None, str | None]:
    para = int(tokens[0]) if tokens and tokens[0].isdigit() else None
    rest = tokens[1:] if para is not None else tokens
    point = rest[0] if rest else None
    return para, point


def gdpr_refs(citation: str) -> list[tuple[int, int | None, str | None]]:
    """(article, paragraph, point) for every reference in one citation string."""
    refs = []
    for m in _REF.finditer(citation):
        art = int(m.group(1))
        toks = re.findall(r"\((\w{1,5})\)", m.group(2))
        para, point = _chain(toks)
        refs.append((art, para, point))
        for extra in re.findall(r"\((\w{1,5})\)", m.group(3) or ""):
            if extra.isdigit():
                para, point = int(extra), None
                refs.append((art, para, None))
            elif para is not None:
                refs.append((art, para, extra))
        if m.group(4):                               # "Arts. 12-14"
            hi = int(m.group(4))
            refs += [(a, None, None) for a in range(art + 1, hi + 1) if hi - art <= 10]
    for m in _BARE.finditer(citation):              # "Art. 5(1) and 6(1)(a)"
        toks = re.findall(r"\((\w{1,5})\)", m.group(2))
        para, point = _chain(toks)
        refs.append((int(m.group(1)), para, point))
    return list(dict.fromkeys(refs))


def is_gdpr(citation: str) -> bool:
    return bool(re.search(r"\bGDPR\b|2016/679", citation, re.I))


# ── national law ───────────────────────────────────────────────

# how a citation names each country's act (the packet's act, not other national laws)
NATIONAL_ACT = {
    "Germany": r"\bBDSG\b|Federal Data Protection Act",
    "Italy": r"196/2003|Codice|Privacy Code|Data Protection Code|Personal Data Protection Code",
    "Spain": r"LOPDGDD|LOPD\b|3/2018",
    "Poland": r"ochronie danych|Act on (the )?(Protection of )?Personal Data|Personal Data Protection Act|10 May 2018|UODO Act",
    "Romania": r"190/2018",
    "Czech Republic": r"110/2019",
    "Luxembourg": r"1 August 2018|Loi du 1er ao[uû]t 2018",
    "Belgium": r"30 July 2018|30 juillet 2018|Belgian Data Protection Act|Framework Act|Loi-cadre",
    "Sweden": r"2018:218|Swedish Data Protection Act|Dataskyddslag",
    "Finland": r"1050/2018|Finnish Data Protection Act|Tietosuojalaki",
    "France": r"78-17|Informatique et Libert",
    "United Kingdom": r"\bDPA\s*2018\b|Data Protection Act 2018",
}

_NAT_NUM = re.compile(r"(?:\bArt(?:icle|ículo|ykuł)?s?\.?|\bs\.|\bss\.|\bSection|\bSec\.|§)\s*"
                      r"(\d{1,3}(?:-[a-z]+)?[a-z]?)", re.I)


def national_check(citation: str, country: str, packet: str) -> str:
    """'found', 'not found', 'no number' (act named, no provision), or 'other source'."""
    act = NATIONAL_ACT.get(country)
    if not act or not re.search(act, citation, re.I):
        return "other source"
    nums = [n for n in _NAT_NUM.findall(citation)]
    if not nums:
        return "no number"
    for n in nums:
        head = re.compile(rf"(?mi)^\W{{0,2}}(?:Art(?:icle|ículo|ykuł)?\.?|Section|§)\s*{re.escape(n)}\b(?!-)")
        if not head.search(packet):
            return "not found"
    return "found"
