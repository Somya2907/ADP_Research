"""Small, model-free data helpers shared by the audit and public demo."""

from __future__ import annotations

import re

FIELDS = {
    "F": ("facts", "fid", "label"),
    "I": ("issues", "iid", "label"),
    "R": ("rules", "rid", "label"),
    "A": ("applications", "aid", "reasoning"),
    "C": ("conclusions", "cid", "determination"),
    "O": ("obligations", "oid", "label"),
}
COLORS = {
    "F": "#2E86C1",
    "I": "#16A085",
    "R": "#7D3C98",
    "A": "#C0392B",
    "C": "#A77C00",
    "O": "#229954",
}
DEV_CASES = {"E2", "E8", "M2", "M9", "H2", "H10"}
# Analysis-only: the experiment's citation matcher and scores are unchanged.
SECTION_RE = re.compile(r"(?<!\d)(20-\d{3}|5-\d{3}|6-1-\d{4}|\d{3}\.\d{3})((?:\([a-zA-Z0-9]+\))*)")


def citation_details(text: str) -> list[dict]:
    out = []
    for m in SECTION_RE.finditer(text or ""):
        base, sub = m.groups()
        regime = (
            "nyc"
            if base.startswith(("20-", "5-"))
            else "colorado"
            if base.startswith("6-1-")
            else "texas"
        )
        out.append({"section": f"{regime}:{base}", "subsection": sub, "raw": m.group(0)})
    return out


def canonical_sections(text: str) -> frozenset[str]:
    return frozenset(x["section"] for x in citation_details(text))


def jaccard(a, b):
    """None means unknown/no evidence, rather than fabricated zero similarity."""
    if not a or not b:
        return None
    return len(set(a) & set(b)) / len(set(a) | set(b))


def mask_names(text: str, names: list[str]) -> str:
    for name in sorted(set(names), key=len, reverse=True):
        if len(name) >= 3:
            text = re.sub(r"(?<!\w)" + re.escape(name) + r"(?!\w)", "[ENTITY]", text, flags=re.I)
    return text


def clean_question(text: str) -> str:
    return re.sub(
        r"\bUse the F[-–]I[-–]R[-–]A[-–]C[-–]O structure\.?", "", text, flags=re.I
    ).strip()


def flatten_graph(graph: dict) -> list[dict]:
    return [
        {"id": n[idkey], "type": kind, "label": str(n.get(labelkey, "")), "raw": n}
        for kind, (field, idkey, labelkey) in FIELDS.items()
        for n in graph.get(field, [])
    ]


def graph_subset(graph: dict, types: list[str], application: str | None = None):
    nodes = flatten_graph(graph)
    keep = {n["id"] for n in nodes}
    if application:
        a = next((a for a in graph.get("applications", []) if a["aid"] == application), None)
        if a:
            keep = {a["aid"], a.get("rule_ref"), a.get("issue_ref"), *a.get("fact_refs", [])}
            keep.update(
                c["cid"]
                for c in graph.get("conclusions", [])
                if keep.intersection(c.get("support_refs", []))
            )
            keep.update(
                o["oid"] for o in graph.get("obligations", []) if o.get("required_by") in keep
            )
    nodes = [n for n in nodes if n["id"] in keep and n["type"] in types]
    ids = {n["id"] for n in nodes}
    edges = [e for e in graph.get("edges", []) if e["src"] in ids and e["dst"] in ids]
    return nodes, edges
