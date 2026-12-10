"""Run the teacher on the GDPR verification cases and check its FIRACO graphs
against what the data protection authority actually decided.

The teacher reasons exactly as on the US cases: same FIRACO instructions,
same JSON graph schema, same model and settings. Only the law changes:
configs/prompts/teacher_firaco_gdpr.txt (diff it against teacher_firaco.txt),
the law packet, and the operative date, which is each case's decision date
(the same date the case's Question names).

Law packet, as data/statutes/ is for the US cases: the GDPR
(data/statutes_gdpr/gdpr_2016_679.txt) followed by the data protection law of
the case's country (data/statutes_gdpr/national/, see PROVENANCE.md there).

Besides the conclusion and the articles, the graphs' citations are checked
against the packet: every GDPR article/paragraph/point cited must exist, and
every provision cited from the packet's national act must exist there.

Usage:
    poetry run python scripts/run_gdpr_teacher.py                  # run all, then score
    poetry run python scripts/run_gdpr_teacher.py --cases GE1 GH2  # some cases
    poetry run python scripts/run_gdpr_teacher.py --score-only     # score saved graphs

Outputs (kept apart from the US graphs):
    data/outputs/gdpr/graphs/{case_id}_reference.json
    data/outputs/gdpr/analysis/{case_id}_reference_raw.txt
    data/outputs/gdpr/verification.json, verification.md
    (the earlier run with the GDPR text only is kept in data/outputs/gdpr/v1_gdpr_text_only/)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
OUT = Path("data/outputs/gdpr")
os.environ.setdefault("LEX_DRL_GRAPHS_DIR", str(OUT / "graphs"))      # read at import
os.environ.setdefault("LEX_DRL_ANALYSIS_DIR", str(OUT / "analysis"))

from dotenv import load_dotenv  # noqa: E402

from lex_drl.cases import GDPR_CASES_DIR, load_all_cases  # noqa: E402
from lex_drl.extraction import (  # noqa: E402
    GDPR_STATUTES_DIR, OUTPUT_DIR, PROMPT_DIR, extract_teacher_graph, save_graph,
)
from lex_drl.gdpr_citations import GdprIndex, gdpr_refs, is_gdpr, national_check  # noqa: E402
from lex_drl.schema import LegalReasoningGraph  # noqa: E402

load_dotenv()

PROMPT = "teacher_firaco_gdpr.txt"
TRUTH = GDPR_CASES_DIR / "ground_truth.json"
GDPR_TEXT = GDPR_STATUTES_DIR / "gdpr_2016_679.txt"
NATIONAL_DIR = GDPR_STATUTES_DIR / "national"
V1 = OUT / "v1_gdpr_text_only" / "verification.json"


def national_laws() -> dict[str, Path]:
    """country → its national law file, read from each file's 'Country: X.' header line."""
    out = {}
    for fp in sorted(NATIONAL_DIR.glob("*.txt")):
        m = re.search(r"^Country: ([^.]+)\.", fp.read_text(encoding="utf-8")[:2000], re.M)
        if m:
            out[m.group(1)] = fp
    return out


def packet(country: str) -> list[Path]:
    laws = national_laws()
    if country not in laws:
        raise SystemExit(f"no national law packet for {country}; run scripts/build_gdpr_law_packets.py")
    return [GDPR_TEXT, laws[country]]

# Articles that are never about the controller's conduct: subject matter, scope
# and definitions (1-4), and the chapters on authorities, remedies and fines
# (51-99, which include 58, 83 and 84 that the tiers already leave out).
NOT_CONDUCT = set(range(1, 5)) | set(range(51, 100))

# The tracker's violation type, as the GDPR articles that express it.
TYPE_ARTICLES = {
    "Insufficient legal basis for data processing": {6, 7, 8, 9, 10},
    "Non-compliance with general data processing principles": {5},
    "Insufficient technical and organisational measures to ensure information security": {24, 25, 32},
    "Insufficient fulfilment of information obligations": {12, 13, 14},
    "Insufficient fulfilment of data subjects rights": {12, 15, 16, 17, 18, 19, 20, 21, 22},
    "Insufficient data processing agreement": {26, 28, 29},
    "Insufficient involvement of data protection officer": {37, 38, 39},
    "Lack of appointment of data protection officer": {37},
    "Insufficient fulfilment of data breach notification obligations": {33, 34},
    "Insufficient cooperation with supervisory authority": {31},
}

_ART = re.compile(r"\bArt(?:icle)?s?\.?\s*(\d{1,2})(?:\s*(?:-|–|to)\s*(\d{1,2}))?", re.I)
_OTHER_ACT = re.compile(r"LOPDGDD|BDSG|Codice|Code|Act\b|Law\b|Ustaw|Loi|LSSI|Lei|Gesetz|§", re.I)


def operative_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%B} {d.day}, {d.year}"            # "December 29, 2022", as in the US prompt


def rule_articles(citation: str, jurisdiction: str) -> set[int]:
    """GDPR article numbers in one rule's citation; national-law citations give none."""
    is_gdpr = "GDPR" in citation.upper() or (
        jurisdiction.strip().upper() in {"EU", "EEA"} and not _OTHER_ACT.search(citation))
    if not is_gdpr:
        return set()
    out = set()
    for m in _ART.finditer(citation):
        lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
        out.update(range(lo, hi + 1) if 0 <= hi - lo <= 10 else {lo})
    return out


def graph_articles(g: LegalReasoningGraph) -> dict:
    by_rule = {r.rid: rule_articles(r.citation, r.jurisdiction) for r in g.rules}
    results: dict[str, set[str]] = {}
    for a in g.applications:
        results.setdefault(a.rule_ref, set()).add(a.result.value)
    cited = set().union(*by_rule.values()) if by_rule else set()
    violated = {n for rid, arts in by_rule.items() if "violated" in results.get(rid, ()) for n in arts}
    partial = {n for rid, arts in by_rule.items()
               if results.get(rid, set()) & {"violated", "partial"} for n in arts}
    return {k: sorted(v - NOT_CONDUCT) for k, v in
            (("cited", cited), ("violated", violated), ("violated_or_partial", partial))}


def citation_check(g: LegalReasoningGraph, country: str, gdpr: GdprIndex, national_text: str) -> dict:
    refs, invalid, unparsed, nat = 0, [], [], {}
    for r in g.rules:
        if is_gdpr(r.citation):
            found = gdpr_refs(r.citation)
            if not found:
                unparsed.append(r.citation)
            for ref in found:
                refs += 1
                err = gdpr.check(*ref)
                if err:
                    invalid.append(f"{r.citation}: {err}")
        else:
            res = national_check(r.citation, country, national_text)
            nat.setdefault(res, []).append(r.citation)
    return {"gdpr_refs": refs, "gdpr_invalid": invalid, "gdpr_unparsed": unparsed,
            "national": {k: v for k, v in nat.items()}}


def score_case(g: LegalReasoningGraph, truth: dict, gdpr: GdprIndex, national_text: str) -> dict:
    gt = set(truth["substantive_articles"])
    arts = graph_articles(g)
    det = [c.determination.value for c in g.conclusions]

    def pr(pred):
        p, hit = set(pred), set(pred) & gt
        return {"recall": len(hit) / len(gt) if gt else None,
                "precision": len(hit) / len(p) if p else None, "hit": len(hit), "n_pred": len(p)}

    typ = TYPE_ARTICLES.get(truth["violation_type"], set())
    return {
        "case_id": truth["case_id"], "tier": truth["tier"], "country": truth["country"],
        "authority_articles": sorted(gt), "violation_type": truth["violation_type"],
        "determinations": det,
        "non_compliant": "non-compliant" in det,
        **{f"teacher_{k}": v for k, v in arts.items()},
        "cited": pr(arts["cited"]), "violated": pr(arts["violated"]),
        "violated_or_partial": pr(arts["violated_or_partial"]),
        "missed": sorted(gt - set(arts["violated"])),
        "extra": sorted(set(arts["violated"]) - gt),
        "type_match": bool(typ & set(arts["violated"])) if typ else None,
        "n_rules": len(g.rules), "n_applications": len(g.applications),
        "citations": citation_check(g, truth["country"], gdpr, national_text),
    }


# ── running ────────────────────────────────────────────────────

def run(cases, truth: dict, workers: int) -> None:
    template = (PROMPT_DIR / PROMPT).read_text(encoding="utf-8")
    left = set(re.findall(r"<<([A-Z_]+)>>", template)) - {"STATUTES", "CASE_FACTS", "CASE_QUESTION", "OPERATIVE_DATE"}
    assert not left, f"unfilled placeholders in {PROMPT}: {left}"

    def one(case):
        t = truth[case.case_id]
        g = extract_teacher_graph(case, prompt_file=PROMPT, statutes_dir=packet(t["country"]),
                                  placeholders={"OPERATIVE_DATE": operative_date(t["decision_date"])})
        save_graph(g)
        return case.case_id, g

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(one, c): c.case_id for c in cases}
        for f in as_completed(futs):
            cid = futs[f]
            try:
                _, g = f.result()
                print(f"  {cid:>5}  ok   {len(g.rules):2} rules  {len(g.applications):2} applications  "
                      f"{[c.determination.value for c in g.conclusions]}", flush=True)
            except Exception as e:  # keep going; the case is reported as missing
                print(f"  {cid:>5}  FAIL {type(e).__name__}: {str(e)[:200]}", flush=True)


# ── the report ─────────────────────────────────────────────────

def _mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else float("nan")


def summary(rows: list[dict]) -> dict:
    def block(rs):
        out = {"n": len(rs), "non_compliant": sum(r["non_compliant"] for r in rs),
               "type_match": sum(bool(r["type_match"]) for r in rs)}
        for k in ("cited", "violated", "violated_or_partial"):
            hit = sum(r[k]["hit"] for r in rs)
            gt = sum(len(r["authority_articles"]) for r in rs)
            pred = sum(r[k]["n_pred"] for r in rs)
            out[k] = {"micro_recall": hit / gt if gt else None,
                      "micro_precision": hit / pred if pred else None,
                      "macro_recall": _mean(r[k]["recall"] for r in rs),
                      "all_found": sum(r[k]["recall"] == 1 for r in rs)}
        return out
    s = {"all": block(rows)}
    for tier in ("easy", "medium", "hard"):
        rs = [r for r in rows if r["tier"] == tier]
        if rs:
            s[tier] = block(rs)
    return s


def write_report(rows: list[dict], missing: list[str]) -> None:
    s = summary(rows)
    (OUT / "verification.json").write_text(json.dumps({"summary": s, "cases": rows}, indent=1))
    pct = lambda x: "–" if x is None else f"{100 * x:.0f}%"
    L = ["# GDPR verification: teacher graphs vs. the authorities' decisions", "",
         f"Teacher: same FIRACO prompt and schema as the US cases (`configs/prompts/{PROMPT}`), "
         "law packet = GDPR + the country's data protection law, operative date = decision date. Scored against "
         "`data/gdpr_cases/ground_truth.json`. Articles 1–4 and 51–99 (scope, definitions, "
         "authorities, remedies, fines) are left out of the teacher's articles, as 58/83/84 are "
         "left out of the authority's.", ""]
    if missing:
        L += [f"**No graph for:** {', '.join(missing)}", ""]
    L += ["Law packet per case: the GDPR plus the national data protection law of the case's country "
          "(`data/statutes_gdpr/PROVENANCE.md`).", ""]
    L += ["| Set | Cases | Non-compliant | Same violation type | Articles found (recall) | "
          "Teacher's violated articles the authority also cited (precision) | All authority articles found |",
          "|---|--:|--:|--:|--:|--:|--:|"]
    for name, b in s.items():
        v = b["violated"]
        L.append(f"| {name} | {b['n']} | {b['non_compliant']}/{b['n']} | {b['type_match']}/{b['n']} | "
                 f"{pct(v['micro_recall'])} | {pct(v['micro_precision'])} | {v['all_found']}/{b['n']} |")
    if V1.exists():
        v1 = json.loads(V1.read_text())["summary"]["all"]
        L += ["", "**Compared with the earlier run that had the GDPR text only (no national law):** "
              f"recall {pct(v1['violated']['micro_recall'])} → {pct(s['all']['violated']['micro_recall'])}, "
              f"precision {pct(v1['violated']['micro_precision'])} → {pct(s['all']['violated']['micro_precision'])}, "
              f"same violation type {v1['type_match']} → {s['all']['type_match']} of {s['all']['n']}."]
    cit = [r["citations"] for r in rows]
    n_ref = sum(c["gdpr_refs"] for c in cit)
    bad = [x for c in cit for x in c["gdpr_invalid"]]
    unp = [x for c in cit for x in c["gdpr_unparsed"]]
    nat = {k: sum(len(c["national"].get(k, [])) for c in cit)
           for k in ("found", "not found", "no number", "other source")}
    nat_checked = nat["found"] + nat["not found"]
    L += ["", "## Are the citations real?", "",
          f"- **GDPR:** {n_ref - len(bad)} of {n_ref} article/paragraph/point references exist in the GDPR text"
          + (f"; not found: {'; '.join(bad)}" if bad else "") + "."
          + (f" Not parsed: {'; '.join(unp)}." if unp else ""),
          f"- **National law in the packet:** {nat['found']} of {nat_checked} cited provisions exist in the "
          f"country's act" + (f" ({nat['no number']} more name the act without a provision)" if nat["no number"] else "")
          + ". Not found: " + ("; ".join(f"{r['case_id']}: {x}" for r in rows for x in r["citations"]["national"].get("not found", [])) or "none") + ".",
          f"- **Outside the packet:** {nat['other source']} rule citations name something else (EDPB guidelines, "
          "CJEU judgments, other national acts). They are not checked."]
    a = s["all"]
    L += ["", f"Counting every GDPR article the teacher **cited** in its rules (not only those it found "
          f"violated): recall {pct(a['cited']['micro_recall'])}, precision {pct(a['cited']['micro_precision'])}. "
          f"Counting violated **or partial**: recall {pct(a['violated_or_partial']['micro_recall'])}, "
          f"precision {pct(a['violated_or_partial']['micro_precision'])}.", "",
          "## Per case", "",
          "| Case | Tier | Country | Authority's articles | Teacher: violated | Missed | Extra | Type | Conclusion |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['case_id']} | {r['tier']} | {r['country']} | {r['authority_articles']} | "
                 f"{r['teacher_violated']} | {r['missed'] or '–'} | {r['extra'] or '–'} | "
                 f"{'yes' if r['type_match'] else 'no'} | {', '.join(r['determinations'])} |")
    (OUT / "verification.md").write_text("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cases", nargs="+")
    ap.add_argument("--score-only", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    truth = {t["case_id"]: t for t in json.loads(TRUTH.read_text())}
    cases = load_all_cases(GDPR_CASES_DIR)
    if args.cases:
        unknown = set(args.cases) - set(truth)
        if unknown:
            raise SystemExit(f"unknown case id(s): {sorted(unknown)}")
        cases = [c for c in cases if c.case_id in args.cases]
    OUT.mkdir(parents=True, exist_ok=True)
    if not args.score_only:
        print(f"teacher on {len(cases)} GDPR cases, {args.workers} at a time", flush=True)
        run(cases, truth, args.workers)

    rows, missing = [], []
    gdpr = GdprIndex.from_text(GDPR_TEXT.read_text(encoding="utf-8"))
    laws = national_laws()
    for c in load_all_cases(GDPR_CASES_DIR):
        p = OUTPUT_DIR / f"{c.case_id}_reference.json"
        if not p.exists():
            missing.append(c.case_id)
            continue
        g = LegalReasoningGraph.model_validate_json(p.read_text())
        country = truth[c.case_id]["country"]
        rows.append(score_case(g, truth[c.case_id], gdpr, laws[country].read_text(encoding="utf-8")))
    write_report(rows, missing)
    print((OUT / "verification.md").read_text())


if __name__ == "__main__":
    main()
