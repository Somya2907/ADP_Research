"""Check the teacher's violations against the full text of each authority's decision.

The tracker lists only the articles of the fine. The decision itself can say
more: other provisions the authority found infringed, provisions it found
complied with, provisions it discussed without deciding, and provisions it only
mentions (legal framework, powers, fine calculation). This script reads every
decision and sorts each provision it names into one of those groups, then
compares the teacher's "violated" provisions with them.

1. Findings (Claude Opus 4.6, cached; it never sees the teacher's graph): for
   each provision, the status the decision gives it and a verbatim quote.
   A finding whose quote is not in the decision text is dropped.
2. Comparison per case: caught (teacher and authority both say violated),
   missed (authority says violated, teacher does not), and the teacher's extra
   violations split by what the decision says about them.

Usage:
    poetry run python scripts/check_gdpr_against_decisions.py            # all cases
    poetry run python scripts/check_gdpr_against_decisions.py --cases GE6

Outputs:
    data/gdpr_cases/raw/decision_findings/ETid-N.json    the findings per decision
    data/outputs/gdpr/decision_check.json, decision_check.md
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from dotenv import load_dotenv  # noqa: E402

from build_gdpr_write import _json_object, _norm, grounded  # noqa: E402
from lex_drl.clients import TeacherClient  # noqa: E402
from lex_drl.gdpr_citations import NATIONAL_ACT, _NAT_NUM, gdpr_refs, is_gdpr  # noqa: E402

load_dotenv()

CASES = Path("data/gdpr_cases")
DECISIONS = CASES / "raw" / "decisions"
FINDINGS = CASES / "raw" / "decision_findings"
GRAPHS = Path("data/outputs/gdpr/graphs")
OUT = Path("data/outputs/gdpr")
NOT_CONDUCT = set(range(1, 5)) | set(range(51, 100))   # as in run_gdpr_teacher.py
STATUSES = ("violated", "not_violated", "discussed", "mentioned")

PROMPT = """You are reading a document from a data protection authority about a GDPR enforcement case against {controller} ({authority}, {date}). It may be the full decision, or a press release or newsletter that also reports other, unrelated cases. Consider only the case against {controller}: ignore every passage about other cases. List every legal provision the document names in that case: GDPR articles and provisions of national law.

For each provision give:
- "law": "GDPR", or the short name of the national act (for example LOPDGDD, Codice privacy, BDSG, Loi 78-17, DPA 2018)
- "article": the article or section number only, without paragraph or point (for example "6", "2-ter", "130")
- "status", the strongest one that applies:
  "violated"      the authority concludes that the controller (or processor) infringed this provision
  "not_violated"  the authority concludes that this provision was complied with or not infringed, or dismisses that part of the complaint
  "discussed"     the authority or a party analyses or raises it, but the decision reaches no conclusion of infringement or compliance on it
  "mentioned"     only cited as background: legal framework, definitions, the authority's competence and powers, procedure, the fine and how it is calculated
- "quote": a short excerpt copied verbatim from the decision, in its original language, that shows this status (8 to 40 words, exactly as written)

One entry per provision (merge paragraphs and points of the same article; keep its strongest status, in the order violated, not_violated, discussed, mentioned). Also say what the document is: "decision" (the authority's full decision) or "summary" (a press release, newsletter or news report). Reply with one JSON object only: {{"document": "decision" or "summary", "provisions": [{{"law": "...", "article": "...", "status": "...", "quote": "..."}}]}}

DECISION:
"""


def _builder():
    spec = importlib.util.spec_from_file_location("b", ROOT / "scripts" / "build_gdpr_cases.py")
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    b.MAX_DECISION_CHARS = 10 ** 9            # full text: the findings are at the end
    return b


def decision_text(etid: int, b) -> str:
    idx = json.loads((DECISIONS / "index.json").read_text())
    f = DECISIONS / idx[str(etid)]["file"]
    return b._text_of(f, "pdf" if f.suffix == ".pdf" else "html")


def findings(case: dict, client: TeacherClient, b) -> dict:
    out = FINDINGS / f"ETid-{case['etid']}.json"
    if out.exists():
        return json.loads(out.read_text())
    text = decision_text(case["etid"], b)
    prompt = PROMPT.format(controller=case["controller"], authority=case["authority"],
                           date=case["decision_date"])
    reply = client.generate(system="You extract legal findings precisely and copy quotes verbatim.",
                            user=prompt + text, max_tokens=16000).text
    parsed = _json_object(reply)
    items = parsed.get("provisions", [])
    norm = _norm(text)
    words = norm.split()
    grams = {" ".join(words[i:i + 3]) for i in range(len(words) - 2)}
    kept, dropped = [], []
    for it in items:
        if not isinstance(it, dict) or it.get("status") not in STATUSES:
            dropped.append({**(it if isinstance(it, dict) else {"item": it}), "why": "bad status"})
        elif not grounded(str(it.get("quote", "")), norm, grams):
            dropped.append({**it, "why": "quote not in the decision"})
        else:
            kept.append(it)
    res = {"case_id": case["case_id"], "etid": case["etid"], "chars": len(text),
           "document": parsed.get("document", "unknown"),
           "provisions": kept, "dropped": dropped}
    FINDINGS.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    return res


VERIFY = """You are reading a document from a data protection authority about a GDPR enforcement case against {controller} ({authority}, {date}). It may also report other, unrelated cases: consider only the case against {controller}.

For each provision listed below, say what the document concludes about {controller} (or its processor, where the document holds the controller responsible):
  "violated"       the authority states it was infringed (anywhere in the document, including findings attributed to the controller in passing)
  "not_violated"   the authority states it was not infringed, does not apply, or rejects the argument that it was infringed
  "not_decided"    it is raised or discussed, but the authority reaches no conclusion on it
  "not_addressed"  the document does not deal with it for this case
Give a verbatim quote (8 to 40 words, original language) that shows the answer, except for "not_addressed".

Provisions:
{items}

Reply with one JSON object only: {{"answers": [{{"provision": "...", "status": "...", "quote": "..."}}]}}

DOCUMENT:
"""


def verify_extras(case: dict, extras: list[str], client: TeacherClient, b) -> list[dict]:
    """Ask the document directly about each provision the teacher found violated and the authority did not."""
    out = FINDINGS / f"ETid-{case['etid']}_extras.json"
    if out.exists():
        cached = json.loads(out.read_text())
        if cached.get("asked") == extras:
            return cached["answers"]
    if not extras:
        return []
    text = decision_text(case["etid"], b)
    prompt = VERIFY.format(controller=case["controller"], authority=case["authority"],
                           date=case["decision_date"], items="\n".join(f"- {e}" for e in extras))
    reply = client.generate(system="You check legal findings precisely and copy quotes verbatim.",
                            user=prompt + text, max_tokens=8000).text
    answers = _json_object(reply).get("answers", [])
    norm = _norm(text)
    words = norm.split()
    grams = {" ".join(words[i:i + 3]) for i in range(len(words) - 2)}
    for a in answers:
        a["grounded"] = a.get("status") == "not_addressed" or grounded(str(a.get("quote", "")), norm, grams)
    out.write_text(json.dumps({"case_id": case["case_id"], "asked": extras, "answers": answers},
                              ensure_ascii=False, indent=1))
    return answers


# ── comparing ──────────────────────────────────────────────────

_RANK = {s: i for i, s in enumerate(STATUSES)}


def _art_num(a: str) -> str:
    m = re.match(r"\s*(\d{1,3}(?:-[a-z]+)?[a-z]?)", str(a).lower())
    return m.group(1) if m else str(a).strip().lower()


def authority_view(f: dict, country: str) -> tuple[dict[int, str], dict[str, str]]:
    """{GDPR article: status}, {national article of the packet's act: status}; strongest status wins."""
    gdpr, nat = {}, {}
    act = NATIONAL_ACT.get(country, "$^")
    for p in f["provisions"]:
        law, num, st = str(p.get("law", "")), _art_num(p.get("article", "")), p["status"]
        if re.search(r"GDPR|RGPD|DSGVO|RODO|AVG|2016/679|GDPR", law, re.I):
            if num.isdigit():
                k = int(num)
                if k not in gdpr or _RANK[st] < _RANK[gdpr[k]]:
                    gdpr[k] = st
        elif re.search(act, law, re.I) or country == "Spain" and re.search(r"LOPD", law) \
                or country == "Italy" and re.search(r"Codice|196", law, re.I) \
                or country == "France" and re.search(r"78-17|Informatique", law, re.I):
            if num not in nat or _RANK[st] < _RANK[nat[num]]:
                nat[num] = st
    return gdpr, nat


def teacher_view(g: dict, country: str) -> tuple[set[int], set[str]]:
    """GDPR articles and packet-act provisions the teacher found violated."""
    res: dict[str, set] = {}
    for a in g["applications"]:
        res.setdefault(a["rule_ref"], set()).add(a["result"])
    gdpr, nat = set(), set()
    act = NATIONAL_ACT.get(country, "$^")
    for r in g["rules"]:
        if "violated" not in res.get(r["rid"], ()):
            continue
        c = r["citation"]
        if is_gdpr(c):
            gdpr |= {art for art, _, _ in gdpr_refs(c)}
        elif re.search(act, c, re.I):
            nat |= {_art_num(n) for n in _NAT_NUM.findall(c)}
    return gdpr, nat


def _sk(x) -> tuple:
    m = re.match(r"\d+", str(x))
    return (int(m.group()) if m else 0, str(x))


def compare(pred: set, auth: dict, tracker: set = frozenset()) -> dict:
    """The authority's violations = the tracker's articles + those the document itself finds violated."""
    from_text = {k for k, s in auth.items() if s == "violated"}
    violated = from_text | set(tracker)
    extra = pred - violated
    return {
        "authority_violated": sorted(violated, key=_sk), "teacher_violated": sorted(pred, key=_sk),
        "only_in_tracker": sorted(set(tracker) - from_text, key=_sk),
        "only_in_document": sorted(from_text - set(tracker), key=_sk),
        "caught": sorted(pred & violated, key=_sk), "missed": sorted(violated - pred, key=_sk),
        "extra_not_violated": sorted((k for k in extra if auth.get(k) == "not_violated"), key=_sk),
        "extra_discussed": sorted((k for k in extra if auth.get(k) == "discussed"), key=_sk),
        "extra_mentioned": sorted((k for k in extra if auth.get(k) == "mentioned"), key=_sk),
        "extra_not_in_decision": sorted((k for k in extra if k not in auth), key=_sk),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cases", nargs="+")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    truth = json.loads((CASES / "ground_truth.json").read_text())
    if args.cases:
        truth = [t for t in truth if t["case_id"] in args.cases]
    b, client = _builder(), TeacherClient()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        found = dict(zip([t["case_id"] for t in truth], pool.map(lambda t: findings(t, client, b), truth)))

    rows = []
    for t in truth:
        g = json.loads((GRAPHS / f"{t['case_id']}_reference.json").read_text())
        f = found[t["case_id"]]
        a_gdpr, a_nat = authority_view(f, t["country"])
        t_gdpr, t_nat = teacher_view(g, t["country"])
        a_gdpr = {k: v for k, v in a_gdpr.items() if k not in NOT_CONDUCT}
        t_gdpr -= NOT_CONDUCT
        tracker_nat = {_art_num(n) for item in re.split(r",\s*(?=Art)", t["quoted_articles"])
                       if not re.search(r"G(?:DP|PD)R", item) and re.search(NATIONAL_ACT.get(t["country"], "$^")
                       + r"|LOPDGDD|Codice|Informatique", item, re.I)
                       for n in re.findall(r"Art\.?\s*(\d{1,3}(?:-[a-z]+)?)", item)}
        rows.append({"case_id": t["case_id"], "tier": t["tier"], "country": t["country"],
                     "source_kind": f.get("document", "unknown"),
                     "tracker_articles": t["substantive_articles"],
                     "gdpr": compare(t_gdpr, a_gdpr, set(t["substantive_articles"])),
                     "national": compare(t_nat, a_nat, tracker_nat),
                     "findings_kept": len(f["provisions"]), "findings_dropped": len(f["dropped"])})
    # second pass: ask each document directly about the teacher's extra violations
    def extras_of(r):
        g, n = r["gdpr"], r["national"]
        ex = [f"GDPR Art. {a}" for k in ("extra_not_violated", "extra_discussed", "extra_mentioned",
                                         "extra_not_in_decision") for a in g[k]]
        ex += [f"{NATIONAL_SHORT.get(r['country'], 'national law')} Art. {a}" for k in
               ("extra_not_violated", "extra_discussed", "extra_mentioned", "extra_not_in_decision") for a in n[k]]
        return sorted(ex, key=lambda e: (not e.startswith("GDPR"), _sk(e.split("Art. ")[1])))
    by_id = {t["case_id"]: t for t in truth}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        answers = list(pool.map(lambda r: verify_extras(by_id[r["case_id"]], extras_of(r), client, b), rows))
    for r, ans in zip(rows, answers):
        r["extras_verified"] = ans
    report(rows)


NATIONAL_SHORT = {"Germany": "BDSG", "Italy": "Codice privacy", "Spain": "LOPDGDD", "Poland": "Polish Act of 10 May 2018",
                  "Romania": "Law 190/2018", "Czech Republic": "Act 110/2019", "Luxembourg": "Luxembourg Act of 1 August 2018",
                  "Belgium": "Belgian Act of 30 July 2018", "Sweden": "Act 2018:218", "Finland": "Act 1050/2018",
                  "France": "Loi 78-17", "United Kingdom": "DPA 2018"}


def report(rows: list[dict]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "decision_check.json").write_text(json.dumps(rows, indent=1))

    def tot(key, part):
        return sum(len(r[part][key]) for r in rows)

    L = ["# Teacher's violations checked against the full decisions", "",
         "Each decision was read in full and every provision it names was sorted by what the authority "
         "says about it (`data/gdpr_cases/raw/decision_findings/`, each with a verbatim quote that was "
         "checked against the decision). The authority's violations are the tracker's articles plus any "
         "other provision the document itself says was violated; the tracker is kept because a press "
         "release can leave articles out. The teacher's \"violated\" provisions are compared with that. "
         "GDPR articles 1–4 and 51–99 (scope, definitions, powers, remedies, fines) are left out on both sides.", ""]
    for part, name in (("gdpr", "GDPR articles"), ("national", "National law (the packet's act)")):
        av, c, m = tot("authority_violated", part), tot("caught", part), tot("missed", part)
        tv = tot("teacher_violated", part)
        L += [f"## {name}", "",
              "| | Count |", "|---|--:|",
              f"| Violations the authority found | {av} |",
              f"| … caught by the teacher | **{c}** ({100 * c / av:.0f}%) |" if av else "| … caught by the teacher | – |",
              f"| … missed by the teacher | {m} |",
              f"| Violations the teacher found | {tv} |",
              f"| … also found by the authority | {c} |",
              f"| … the authority found **not** violated | {tot('extra_not_violated', part)} |",
              f"| … the authority discussed without a finding | {tot('extra_discussed', part)} |",
              f"| … the decision only mentions | {tot('extra_mentioned', part)} |",
              f"| … not in the decision at all | {tot('extra_not_in_decision', part)} |", ""]
    L += ["## Per case (GDPR articles)", "",
          "| Case | Source | Tracker | Authority found violated (tracker + document) | Teacher found violated | Caught | Missed | "
          "Extra: authority said not violated | Extra: discussed | Extra: only mentioned | Extra: not in decision |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    j = lambda xs: ", ".join(map(str, xs)) or "–"
    for r in rows:
        g = r["gdpr"]
        L.append(f"| {r['case_id']} | {r['source_kind'].split(' ')[0]} | {j(r['tracker_articles'])} | "
                 f"{j(g['authority_violated'])} | {j(g['teacher_violated'])} | {j(g['caught'])} | "
                 f"{j(g['missed'])} | {j(g['extra_not_violated'])} | {j(g['extra_discussed'])} | "
                 f"{j(g['extra_mentioned'])} | {j(g['extra_not_in_decision'])} |")
    L += ["", "## Per case (national law)", "",
          "| Case | Country | Authority found violated | Teacher found violated | Caught | Missed | Extra |",
          "|---|---|---|---|---|---|---|"]
    for r in rows:
        n = r["national"]
        if n["authority_violated"] or n["teacher_violated"]:
            extra = n["extra_not_violated"] + n["extra_discussed"] + n["extra_mentioned"] + n["extra_not_in_decision"]
            L.append(f"| {r['case_id']} | {r['country']} | {j(n['authority_violated'])} | {j(n['teacher_violated'])} | "
                     f"{j(n['caught'])} | {j(n['missed'])} | {j(extra)} |")
    ver = [(r["case_id"], a) for r in rows for a in r.get("extras_verified", [])]
    if ver:
        from collections import Counter
        cnt = Counter(a.get("status") for _, a in ver if a.get("grounded"))
        L += ["", "## The teacher's extra violations, asked directly", "",
              "Each document was asked about every provision the teacher found violated and the authority's "
              "list did not include (without the teacher's reasoning). Answers with a quote not found in the "
              "document are left out.", "",
              "| Answer | Count |", "|---|--:|"]
        for st in ("violated", "not_violated", "not_decided", "not_addressed"):
            L.append(f"| {st.replace('_', ' ')} | {cnt.get(st, 0)} |")
        L.append(f"| quote not found (left out) | {sum(1 for _, a in ver if not a.get('grounded'))} |")
        for st, title in (("not_violated", "Teacher says violated, authority says **not** violated"),
                          ("violated", "Teacher's extras the authority does say were violated (missing from the first pass)")):
            items = [(cid, a) for cid, a in ver if a.get("status") == st and a.get("grounded")]
            L += ["", f"### {title}", ""] + ([f"- **{cid}** {a['provision']}: “{a.get('quote', '')}”" for cid, a in items] or ["None."])
    dropped = sum(r["findings_dropped"] for r in rows)
    L += ["", f"{sum(r['findings_kept'] for r in rows)} findings kept; {dropped} dropped because their quote "
          "was not in the decision or their status was invalid."]
    (OUT / "decision_check.md").write_text("\n".join(L) + "\n")
    print((OUT / "decision_check.md").read_text())


if __name__ == "__main__":
    main()
