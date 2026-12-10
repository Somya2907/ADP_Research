"""The `write` stage of build_gdpr_cases.py: decision -> fact sheet -> case file.

Writing a case straight from a full decision kept letting the authority's
assessment seep into the facts, because the writer read it. So the work is
split, and the writer never sees the decision:

1. **Fact sheet.** Claude lists the case's facts from the decision as short
   English statements, each labelled with where it comes from (background,
   the controller's conduct, the controller's or the complainant's statements,
   the authority's requests and the replies — or the authority's *assessment*
   and the *sanction*) and backed by a short verbatim quote from the decision.
2. **Filter, deterministically.** Facts labelled assessment or sanction are
   dropped; so is any fact that fails the leak check (lex_drl.gdpr_cases), and
   any fact whose quote cannot be found in the decision text (not grounded).
3. **Write.** Claude writes the Facts section from the kept facts only, in the
   style and length of the US cases. The leak check and a length check run on
   the result (retried with the exact problems quoted), then an audit lists
   any sentence the fact sheet does not support.

Fact sheets are saved in raw/factsheets/, so every sentence of a case can be
traced to a quote in the decision. raw/overrides.json (ETid -> facts) can still
replace a case's Facts by hand; overrides go through the same checks.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from lex_drl.clients import TeacherClient
from lex_drl.gdpr_cases import (
    case_markdown, gdpr_articles, leak_hits, leak_snippets, slugify, substantive, title_hits,
)

OUT = Path("data/gdpr_cases")
SHEETS = OUT / "raw" / "factsheets"
STYLE_EXAMPLE = Path("data/cases/M3_carequeue_clinic_co.md")
WORDS = {"easy": "300 to 400", "medium": "380 to 480", "hard": "550 to 700"}
MAX_WORDS = {"easy": 460, "medium": 550, "hard": 800}       # 15% over each tier's target
KEPT_ORIGINS = {"background", "conduct", "controller_statement", "complainant_statement",
                "authority_request", "controller_reply"}

QUESTION = (
    "Assess {subject}'s compliance with the GDPR and the national data protection law of {country} "
    "as of {date}. Identify any violations, the specific provisions involved, and the obligations "
    "{subject} must undertake to remediate. Structure your answer as: (1) Facts; (2) Issues; "
    "(3) Applicable Rules; (4) Application of each rule to the facts, element by element; "
    "(5) Conclusion; (6) Required Obligations."
)

# ── step 1: the fact sheet ────────────────────────────────────

EXTRACT = """You extract the facts of a data protection enforcement case from the authority's decision, which may be in any language. Your list will be used to write a legal exercise in which a model must decide, on its own, whether the law was broken, so facts and the authority's assessment must be kept strictly apart.

List the facts as short statements in plain English, past tense. For each give:
- "fact": one sentence. Name organisations, products, places, roles, dates, numbers and durations where the decision gives them. No legal terms or judgements ("unlawful", "insufficient", "appropriate", "technical and organisational measures", "without a legal basis") and no article or law names: state the plain facts behind them. Leave out all monetary amounts.
- "origin": exactly one of
  "background"            who the parties are, what the system or service is
  "conduct"               what the controller (or its processor, staff) did or did not do; also facts the authority established about that conduct during its investigation, stated plainly (never "the authority found ...")
  "controller_statement"  what the controller said, argued or explained in its defence
  "complainant_statement" what a complainant or affected person said
  "authority_request"     what the authority asked the controller to provide or answer
  "controller_reply"      how and when the controller answered such a request
  "assessment"            the authority's evaluation, reasoning, interpretation or conclusion, and its procedural steps (opening proceedings, hearings, proposed decisions)
  "sanction"              anything about a fine, its amount or calculation, payment or reduction, aggravating or mitigating factors (prior record, cooperation, size, turnover), orders, warnings of consequences, appeals
- "quote": a short excerpt copied verbatim from the decision, in its original language, that supports the fact (5 to 30 words, exactly as written).

The enforcement tracker's summary is given only to show which issues the case is about: make sure the facts behind each issue are on your list (as conduct, not as conclusions). Every fact must come from the decision text itself. List 10 to 45 facts. Reply with one JSON object only: {"facts": [{"fact": "...", "origin": "...", "quote": "..."}]}"""


def _norm(text: str) -> str:
    text = text.lower().replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"[^\w]+", " ", text).strip()


def grounded(quote: str, decision_norm: str, decision_trigrams: set) -> bool:
    """True if the quote really is in the decision (whitespace, case, punctuation ignored)."""
    q = _norm(quote)
    words = q.split()
    if len(words) < 4:
        return False
    if q in decision_norm:
        return True
    grams = {" ".join(words[i:i + 3]) for i in range(len(words) - 2)}
    return len(grams & decision_trigrams) / len(grams) >= 0.6


def _json_object(reply: str) -> dict:
    start = reply.index("{")
    try:
        found, _ = json.JSONDecoder().raw_decode(reply[start:])
    except json.JSONDecodeError:
        from json_repair import repair_json            # unescaped quotes inside a value
        found = json.loads(repair_json(reply[start:]))
    return found


def fact_sheet(client, row: dict, summary: str, decision: str) -> dict:
    """The decision's facts, filtered: {"kept": [...], "dropped": [... with reasons]}."""
    reply = client.generate(system=EXTRACT, user=(
        f"Controller: {row['p']}\nCountry: {row['C']}\nSector: {row['s']}\n"
        f"Date of the decision: {row['d']}\n\nTracker summary (issues only):\n{summary}\n\n"
        f"DECISION TEXT:\n<<<\n{decision}\n>>>"), max_tokens=6000).text
    facts = _json_object(reply).get("facts", [])
    dnorm = _norm(decision)
    dwords = dnorm.split()
    dgrams = {" ".join(dwords[i:i + 3]) for i in range(len(dwords) - 2)}
    kept, dropped = [], []
    for f in facts:
        text, origin, quote = str(f.get("fact", "")), str(f.get("origin", "")), str(f.get("quote", ""))
        if origin not in KEPT_ORIGINS:
            reason = f"origin: {origin}"
        elif leak_hits(text):
            reason = "leak: " + ", ".join(leak_hits(text))
        elif not grounded(quote, dnorm, dgrams):
            reason = "quote not found in the decision"
        else:
            kept.append({"fact": text, "origin": origin, "quote": quote})
            continue
        dropped.append({"fact": text, "origin": origin, "quote": quote, "reason": reason})
    return {"kept": kept, "dropped": dropped}


# ── step 2: the case text ─────────────────────────────────────

WRITE = """You write the FACTS section of a legal case file from a numbered list of facts about a European data protection case. A model will later analyse your text and decide, on its own, whether the law was broken.

Use ONLY the facts on the list. You may reorder, group and connect them, and turn them into flowing paragraphs, but do not add anything: no new names, numbers, dates, events, motives or explanations, and no conclusions. You do not need to use every fact; leave out minor ones if the text would run too long.

Style: like the example case below — a concrete case-file narrative that names the organisations, products, places and roles, gives dates and numbers, tells who did what in order, and reports what the controller (and any complainant) said, as their statements. A short list is fine for a set of practices. Do not copy the example's subject matter.

Never name a law, regulation or article; no legal conclusions or judging words ("unlawful", "insufficient", "appropriate", "adequate", "in breach of", "violation"); nothing about what the authority found, decided or thought; no fines or amounts. Where the controller is anonymised, use a neutral label ("the company", "the hospital"). Name the country.

Length: about {words} words, or fewer if the list does not support that much.

The title names the controller and a neutral topic only (e.g. "Mermaids — internal email group"), never a judgement.

EXAMPLE OF THE STYLE (a different, fictional case):
<<<
{example}
>>>

Answer with one JSON object and nothing else:
{{"title": "<controller or label> — <neutral topic, 3 to 8 words>",
 "subject": "<how the question should name the controller, e.g. 'Vodafone España' or 'the company'>",
 "topic": "<neutral topic for the case index>",
 "parties": ["<named organisations or products in the facts>"],
 "facts": "<the facts, in paragraphs separated by a blank line>"}}"""

AUDIT = """You audit a case write-up against the list of facts it was written from. List every statement in FACTS that the FACT LIST does not support (an added detail, number, date, person, motive or event); rewording, combining and leaving things out are fine. Also list, even when it is on the fact list, any sentence that states or hints at what an authority decided, found or thought; that evaluates the conduct rather than describing it (e.g. "did not properly handle", "despite the simplicity of the fix", "the processing was not compliant"); that mentions an earlier decision, sanction or fine against the controller; or that uses legal-standard wording instead of facts. Reply with one JSON object only: {"unsupported": ["..."], "outcome_hints": ["..."]}"""


def _write_system(tier: str) -> str:
    example = STYLE_EXAMPLE.read_text().split("## Facts", 1)[1].split("## Question", 1)[0].strip()
    return WRITE.format(words=WORDS[tier], example=example)


def _fact_list(kept: list[dict]) -> str:
    return "\n".join(f"{i}. {f['fact']}" for i, f in enumerate(kept, 1))


def _parse(reply: str) -> dict:
    out = _json_object(reply)
    for key in ("title", "subject", "topic", "facts"):
        if not str(out.get(key, "")).strip():
            raise ValueError(f"reply is missing {key!r}")
    out.setdefault("parties", [])
    return out


def _hits(out: dict, tier: str) -> list[str]:
    hits = leak_hits(out["facts"]) + [f"title {h}" for h in title_hits(out["title"])]
    n = len(out["facts"].split())
    if n > MAX_WORDS[tier]:
        hits.append(f"too long ({n} words; stay within {WORDS[tier]} words)")
    return hits


def _feedback(out: dict, tier: str) -> str:
    quoted = leak_snippets(out["facts"]) + [f"title {q}" for q in leak_snippets(out["title"])]
    quoted += [f'title {h}: "{out["title"]}"' for h in title_hits(out["title"])
               if h not in leak_hits(out["title"])]
    quoted += [h for h in _hits(out, tier) if h.startswith("too long")]
    return "; ".join(quoted)


def _user(row: dict, kept: list[dict], feedback: str = "") -> str:
    msg = (f"Controller: {row['p']}\nCountry: {row['C']}\nSector: {row['s']}\n\n"
           f"FACT LIST:\n{_fact_list(kept)}")
    if feedback:
        msg += f"\n\nYour previous draft had these problems, quoted: {feedback}. Rewrite it."
    return msg


SHORTEN = """Shorten the FACTS of this case file to about {words} words. Keep the most important facts, names, dates and the controller's statements; drop minor details. Do not add, change or reinterpret anything. Answer with the same JSON object, with only "facts" shortened."""


def _draft(client, row, tier, kept, feedback="") -> dict:
    system = _write_system(tier)
    out = _parse(client.generate(system=system, user=_user(row, kept, feedback), max_tokens=3000).text)
    for _ in range(3):
        if not _hits(out, tier):
            break
        out = _parse(client.generate(system=system, user=_user(row, kept, _feedback(out, tier)),
                                     max_tokens=3000).text)
    if [h for h in _hits(out, tier) if not h.startswith("too long")] == [] and _hits(out, tier):
        # length is the only problem left: shorten the draft itself
        shorter = _parse(client.generate(system=SHORTEN.format(words=WORDS[tier]),
                                         user=json.dumps(out, ensure_ascii=False), max_tokens=3000).text)
        if not leak_hits(shorter["facts"]):
            out = shorter
    return out


def audit(client, kept: list[dict], facts: str) -> dict:
    found = _json_object(client.generate(
        system=AUDIT, user=f"FACT LIST:\n{_fact_list(kept)}\n\nFACTS:\n{facts}", max_tokens=1500).text)
    return {"unsupported": list(found.get("unsupported", [])),
            "outcome_hints": list(found.get("outcome_hints", []))}


def write_case(client, row: dict, tier: str, kept: list[dict]) -> tuple[dict, list[str], dict]:
    """(case, leak or length problems left, audit issues left)."""
    out = _draft(client, row, tier, kept)
    if _hits(out, tier):
        return out, _hits(out, tier), {}
    issues = audit(client, kept, out["facts"])
    if issues["unsupported"] or issues["outcome_hints"]:
        feedback = "; ".join([f'not on the fact list: "{x}"' for x in issues["unsupported"]]
                             + [f'hints at the outcome or uses legal wording: "{x}"'
                                for x in issues["outcome_hints"]])
        retry = _draft(client, row, tier, kept, feedback)
        if not _hits(retry, tier):
            out = retry
            issues = audit(client, kept, out["facts"])
    return out, _hits(out, tier), issues


# ── the stage ─────────────────────────────────────────────────

def write_cases(selection: list[dict]) -> None:
    client = TeacherClient()
    SHEETS.mkdir(parents=True, exist_ok=True)
    truth, manifest, failed, audits = [], [], [], []
    ov_path = OUT / "raw" / "overrides.json"
    overrides = {k: v for k, v in json.loads(ov_path.read_text()).items()
                 if not k.startswith("_")} if ov_path.exists() else {}
    for old in OUT.glob("G[EMH]*_*.md"):
        old.unlink()                       # the selection decides which files exist
    for c in selection:
        row, det, cid, tier = c["row"], c["detail"], c["case_id"], c["tier"]
        dec_path = OUT / "raw" / "decisions" / f"ETid-{row['e']}.txt"
        decision = dec_path.read_text(encoding="utf-8") if dec_path.exists() else det["summary"]
        sheet = fact_sheet(client, row, det["summary"], decision)
        (SHEETS / f"ETid-{row['e']}.json").write_text(
            json.dumps({"case_id": cid, **sheet}, ensure_ascii=False, indent=1))
        out, hits, issues = write_case(client, row, tier, sheet["kept"])
        facts_by = "decision" if dec_path.exists() else "summary only"
        if str(row["e"]) in overrides:
            out = {**out, "facts": overrides[str(row["e"])]["facts"]}
            hits, issues, facts_by = _hits(out, tier), audit(client, sheet["kept"], out["facts"]), "hand-written"
        if hits:
            failed.append((cid, hits))
            print(f"  [not written] {cid} ETid-{row['e']}: {', '.join(hits)}")
            continue
        arts = gdpr_articles(row["r"])
        md = case_markdown(
            cid, out["title"], out["facts"],
            QUESTION.format(subject=out["subject"], country=row["C"], date=row["d"]),
            jurisdiction=f"EU, {row['C']}", doctrinal_area=out["topic"], tier=tier,
            parties=[p for p in out["parties"] if p] or [out["subject"]],
            source=f"enforcementtracker.com ETid-{row['e']}",
        )
        name = f"{cid}_{slugify(out['title'].split('—')[0])}.md"
        (OUT / name).write_text(md, encoding="utf-8")
        words = len(out["facts"].split())
        review = bool(issues.get("unsupported") or issues.get("outcome_hints"))
        audits.append({"case_id": cid, "etid": row["e"], "facts_by": facts_by, "review": review,
                       "facts_kept": len(sheet["kept"]), "facts_dropped": len(sheet["dropped"]),
                       **issues})
        truth.append({
            "case_id": cid, "file": name, "tier": tier,
            "etid": row["e"], "tracker_url": f"https://www.enforcementtracker.com/ETid-{row['e']}",
            "original_sources": det["sources"],
            "country": row["C"], "authority": row["a"], "decision_date": row["d"],
            "controller": row["p"], "sector": row["s"],
            "outcome": "violation found; fine imposed",
            "fine_eur": row["f"], "violation_type": row["t"],
            "quoted_articles": row["r"], "gdpr_articles": arts,
            "substantive_articles": substantive(arts),
            "tracker_summary": det["summary"],
            "decision_text": f"raw/decisions/ETid-{row['e']}.txt" if dec_path.exists() else None,
            "fact_sheet": f"raw/factsheets/ETid-{row['e']}.json",
        })
        manifest.append((cid, tier, row["C"], row["s"], out["topic"], words, row["e"], review, facts_by))
        print(f"  {cid:>4}  {words:4}w  facts {len(sheet['kept']):2} kept / {len(sheet['dropped']):2} dropped  "
              f"{'REVIEW ' if review else ''}{out['title'][:60]}", flush=True)

    (OUT / "ground_truth.json").write_text(json.dumps(truth, ensure_ascii=False, indent=2))
    (OUT / "raw" / "fidelity_audit.json").write_text(json.dumps(audits, ensure_ascii=False, indent=1))
    tiers = Counter(m[1] for m in manifest)
    lines = [
        "# GDPR verification cases",
        "",
        "Generated by `scripts/build_gdpr_cases.py` — do not edit by hand.",
        "",
        "Real enforcement actions from the CMS GDPR Enforcement Tracker (enforcementtracker.com). "
        "Each case's Facts are written from a fact sheet extracted from the authority's original "
        "decision, with the authority's assessment and the sanction removed; the outcome is in "
        "`ground_truth.json` and is never part of a case file's Facts or Question. Tier = number of "
        "distinct substantive GDPR articles the authority cited (easy 1, medium 2–3, hard 4+).",
        "",
        f"**{len(manifest)} cases:** " + ", ".join(f"{tiers[t]} {t}" for t in ("easy", "medium", "hard")),
        "",
        "Cases marked **review** had a sentence the final audit could not match to the fact sheet "
        "(details in `raw/fidelity_audit.json`).",
        "",
        "| ID | Tier | Country | Sector | Topic | Words | Tracker | Source | Audit |",
        "|---|---|---|---|---|--:|---|---|---|",
    ]
    for cid, tier, country, sector, topic, words, e, review, by in manifest:
        lines.append(f"| {cid} | {tier} | {country} | {sector} | {topic} | {words} | "
                     f"[ETid-{e}](https://www.enforcementtracker.com/ETid-{e}) | {by} | "
                     f"{'**review**' if review else 'clean'} |")
    (OUT / "MANIFEST.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{len(manifest)} cases written to {OUT}/, {sum(m[-2] for m in manifest)} marked for review"
          + (f"; {len(failed)} not written: {[f[0] for f in failed]}" if failed else ""))
