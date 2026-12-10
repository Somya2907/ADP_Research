"""Build GDPR verification cases from the CMS GDPR Enforcement Tracker.

Each case is a real enforcement action rewritten as neutral facts, in the same
markdown format as data/cases. The authority's actual outcome goes into a
separate ground-truth file, so the teacher's FIRACO conclusion can later be
checked against what the authority really decided.

Stages (each cached, so a re-run only does what is missing):

    fetch      download the tracker's list of fines and the detail pages of a
               candidate pool (summary + link to the original decision)
    select     pick the cases: 10 per tier, spread over violation types and countries
    decisions  download each selected case's original decision (from the authority,
               or the Internet Archive's copy when the authority's site fails) and
               extract its text
    write      write each case's facts from its decision, in the style and length of
               the US cases (Claude), check that nothing gives the outcome away, and
               write the case files, ground truth and manifest

    poetry run python scripts/build_gdpr_cases.py --stage all
    poetry run python scripts/build_gdpr_cases.py --stage write      # after editing the selection

Outputs in data/gdpr_cases/: {ID}_{slug}.md, ground_truth.json, MANIFEST.md,
raw/ (the scraped list, detail summaries, the selection).
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv()

from lex_drl.gdpr_cases import (  # noqa: E402
    TRACKER, case_markdown, gdpr_articles, leak_hits, parse_detail, slugify, substantive, tier_for,
)

OUT = Path("data/gdpr_cases")
RAW = OUT / "raw"
UA = "Mozilla/5.0 (academic research, L-DRL project; polite crawler, 1 request/s)"
PER_TIER = 10
POOL_PER_TIER = 60            # detail pages fetched per tier before choosing
MIN_SUMMARY_WORDS = {"easy": 60, "medium": 70, "hard": 90}
MAX_PER_COUNTRY = 3           # per tier, so one country does not dominate
SEED = 2026
TIER_LETTER = {"easy": "E", "medium": "M", "hard": "H"}

# Fines left out by hand after reading their summary, with the reason. A case
# whose only substance is the authority's own earlier findings cannot be told
# as facts without giving the outcome away.
EXCLUDE = {
    2614: "summary is only 'did not comply with an earlier remedy'; the substance is the "
          "authority's earlier findings, so there are no facts to analyse",
    1706: "its only source is a press release covering six anonymous decisions at once, so "
          "there are no facts about this controller to write from",
}

# Decisions whose live page no longer holds the text (rendered by JavaScript, or
# taken down after the publication period): use the Internet Archive's copy
# from this date instead.
FORCE_ARCHIVE = {
    744: "20210701",    # Finlex now renders the decision with JavaScript
    1891: "20230701",   # CNIL removed the article after the publication period
}


def _get(url: str) -> str:
    import httpx

    for attempt in range(4):
        try:
            r = httpx.get(url, headers={"User-Agent": UA}, timeout=60, follow_redirects=True)
            r.raise_for_status()
            return r.text
        except httpx.HTTPError:
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))
    return ""


# ── fetch ─────────────────────────────────────────────────────

def fetch_list() -> list[dict]:
    path = RAW / "cases_list.json"
    if path.exists():
        return json.loads(path.read_text())
    page = _get(TRACKER + "/")
    m = re.search(r'<script type="application/json" id="et-cases"[^>]*>(.*?)</script>', page, re.S)
    if not m:
        raise SystemExit("could not find the case list on the tracker page (site layout changed?)")
    rows = json.loads(m.group(1))
    RAW.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=0))
    return rows


def eligible(row: dict) -> bool:
    return (bool(re.match(r"^\d{4}-\d{2}-\d{2}$", row.get("d") or ""))
            and (row.get("t") or "Unknown") != "Unknown"
            and (row.get("f") or 0) > 0
            and bool((row.get("p") or "").strip())
            and tier_for(gdpr_articles(row.get("r", ""))) is not None)


def candidate_pool(rows: list[dict]) -> dict[str, list[dict]]:
    """Per tier, POOL_PER_TIER fines spread round-robin over violation types."""
    rng = random.Random(SEED)
    pool: dict[str, list[dict]] = {}
    for tier in ("easy", "medium", "hard"):
        by_type = defaultdict(list)
        for r in rows:
            if eligible(r) and tier_for(gdpr_articles(r["r"])) == tier:
                by_type[r["t"]].append(r)
        for lst in by_type.values():
            lst.sort(key=lambda r: r["e"])
            rng.shuffle(lst)
        picked, types = [], sorted(by_type)
        while len(picked) < POOL_PER_TIER and any(by_type.values()):
            for t in types:
                if by_type[t] and len(picked) < POOL_PER_TIER:
                    picked.append(by_type[t].pop())
        pool[tier] = picked
    return pool


def fetch_details(eids: list[int]) -> dict[str, dict]:
    path = RAW / "details.json"
    details = json.loads(path.read_text()) if path.exists() else {}
    todo = [e for e in eids if str(e) not in details]
    for i, e in enumerate(todo, 1):
        details[str(e)] = parse_detail(_get(f"{TRACKER}/ETid-{e}"))
        if i % 20 == 0 or i == len(todo):
            path.write_text(json.dumps(details, ensure_ascii=False, indent=1))
            print(f"  fetched {i}/{len(todo)} detail pages", flush=True)
        time.sleep(1.0)
    return details


# ── decisions ─────────────────────────────────────────────────

DECISIONS = RAW / "decisions"
MAX_DECISION_CHARS = 100_000      # long decisions are cut; the facts are at the start


def _download(url: str, archive_ts: str | None = None) -> tuple[bytes, str, str]:
    """(bytes, content type, where it came from): the authority first, then the Internet Archive.

    With ``archive_ts`` the authority is skipped and the archived copy nearest that date is used.
    """
    import httpx

    if archive_ts is None:
        try:
            r = httpx.get(url, headers={"User-Agent": UA}, timeout=60, follow_redirects=True)
            if r.status_code == 200 and r.content:
                return r.content, r.headers.get("content-type", ""), url
        except httpx.HTTPError:
            pass
    params = {"url": url} | ({"timestamp": archive_ts} if archive_ts else {})
    api = httpx.get("https://archive.org/wayback/available", params=params, timeout=60).json()
    snap = api.get("archived_snapshots", {}).get("closest", {})
    if not snap.get("available"):
        raise RuntimeError(f"not reachable and not archived: {url}")
    raw_url = snap["url"].replace("/http", "id_/http", 1)      # id_ = the original bytes
    r = httpx.get(raw_url, headers={"User-Agent": UA}, timeout=90, follow_redirects=True)
    r.raise_for_status()
    return r.content, r.headers.get("content-type", ""), raw_url


def _text_of(path: Path, content_type: str) -> str:
    import html as _html
    import subprocess

    if "pdf" in content_type or path.suffix == ".pdf":
        out = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True,
                             timeout=120, check=False)
        text = out.stdout.decode("utf-8", errors="replace")
    else:
        raw = path.read_bytes().decode("utf-8", errors="replace")
        raw = re.sub(r"(?is)<(script|style|nav|header|footer|noscript)\b.*?</\1>", " ", raw)
        text = _html.unescape(re.sub(r"<[^>]+>", "\n", raw))
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln)[:MAX_DECISION_CHARS]


def fetch_decisions(selection: list[dict]) -> None:
    DECISIONS.mkdir(parents=True, exist_ok=True)
    index_path = DECISIONS / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else {}
    for c in selection:
        e = str(c["row"]["e"])
        if e in index and not (int(e) in FORCE_ARCHIVE and "archive.org" not in index[e]["fetched_from"]):
            index[e]["case_id"] = c["case_id"]          # the selection may renumber cases
            continue
        url = (c["detail"]["sources"] or [""])[0]
        try:
            data, ctype, got_from = _download(url, FORCE_ARCHIVE.get(int(e)))
        except Exception as err:                                  # noqa: BLE001
            print(f"  [missing] {c['case_id']} ETid-{e}: {err}")
            continue
        ext = ".pdf" if "pdf" in ctype or data[:4] == b"%PDF" else ".html"
        path = DECISIONS / f"ETid-{e}{ext}"
        path.write_bytes(data)
        text = _text_of(path, "pdf" if ext == ".pdf" else ctype)
        (DECISIONS / f"ETid-{e}.txt").write_text(text, encoding="utf-8")
        index[e] = {"case_id": c["case_id"], "source": url, "fetched_from": got_from,
                    "file": path.name, "chars": len(text)}
        index_path.write_text(json.dumps(index, indent=1, ensure_ascii=False))
        print(f"  {c['case_id']:>4} ETid-{e:<5} {ext:5} {len(text):>7} chars  "
              f"{'archive.org' if 'archive.org' in got_from else 'authority'}", flush=True)
        time.sleep(1.0)


# ── select ────────────────────────────────────────────────────

def select(pool: dict[str, list[dict]], details: dict[str, dict]) -> list[dict]:
    chosen = []
    for tier, rows in pool.items():
        ok = [r for r in rows if r["e"] not in EXCLUDE
              and len(details.get(str(r["e"]), {}).get("summary", "").split()) >= MIN_SUMMARY_WORDS[tier]]
        by_type = defaultdict(list)
        for r in ok:
            by_type[r["t"]].append(r)
        countries, controllers, picked = Counter(), set(), []
        while len(picked) < PER_TIER and any(by_type.values()):
            progressed = False
            for t in sorted(by_type):
                while by_type[t]:
                    r = by_type[t].pop(0)
                    ctrl = r["p"].strip().lower()
                    if countries[r["C"]] >= MAX_PER_COUNTRY or ctrl in controllers:
                        continue
                    picked.append(r); countries[r["C"]] += 1; controllers.add(ctrl); progressed = True
                    break
                if len(picked) == PER_TIER:
                    break
            if not progressed:
                break
        if len(picked) < PER_TIER:
            print(f"  [warning] only {len(picked)} {tier} cases met the criteria")
        picked.sort(key=lambda r: r["d"])
        for i, r in enumerate(picked, 1):
            chosen.append({"case_id": f"G{TIER_LETTER[tier]}{i}", "tier": tier, "row": r,
                           "detail": details[str(r["e"])]})
    return chosen


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--stage", choices=["fetch", "select", "decisions", "write", "all"], default="all")
    args = ap.parse_args()
    stages = ["fetch", "select", "decisions", "write"] if args.stage == "all" else [args.stage]

    rows = fetch_list()
    print(f"tracker list: {len(rows)} fines, {sum(map(eligible, rows))} eligible")
    pool = candidate_pool(rows)
    if "fetch" in stages:
        fetch_details([r["e"] for tier in pool.values() for r in tier])
    details = json.loads((RAW / "details.json").read_text())
    sel_path = RAW / "selection.json"
    if "select" in stages:
        chosen = select(pool, details)
        sel_path.write_text(json.dumps(chosen, ensure_ascii=False, indent=1))
        for c in chosen:
            r = c["row"]
            print(f"  {c['case_id']:>4} ETid-{r['e']:<5} {r['C']:<14} {r['d']}  "
                  f"arts {substantive(gdpr_articles(r['r']))}  {r['t'][:45]:<45} "
                  f"{len(c['detail']['summary'].split())}w  {r['p'][:40]}")
    if "decisions" in stages:
        fetch_decisions(json.loads(sel_path.read_text()))
    if "write" in stages:
        from build_gdpr_write import write_cases  # noqa: E402  (kept separate: needs the API)
        write_cases(json.loads(sel_path.read_text()))


if __name__ == "__main__":
    main()
