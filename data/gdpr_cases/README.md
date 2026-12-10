# GDPR verification cases

Thirty real GDPR enforcement actions, written as cases in the same format as `data/cases/`. They exist to check whether the teacher's FIRACO graph reaches the conclusion the data protection authority actually reached. Agreement there is evidence that the framework reasons correctly.

## What is here

| File | What it holds |
|---|---|
| `G{E,M,H}{n}_{slug}.md` | The cases: Metadata, Facts, Question, as in the US cases. A model only ever sees Facts and Question. |
| `ground_truth.json` | What the authority decided, per case: GDPR articles cited, type of violation, fine, authority, date, links to the tracker entry and the original decision, and the tracker's own summary. **Never show this to the model being tested.** |
| `MANIFEST.md` | One line per case: tier, country, sector, topic, length, source of the facts, and its audit status. |
| `raw/` | The scraped list of 3,446 fines, the 180 detail summaries fetched, the selection, the original decisions and their text (`decisions/`), the fact sheets (`factsheets/`) and the fidelity audit. |

Load them with `load_all_cases(GDPR_CASES_DIR)` from `lex_drl.cases`. Rebuild them with `scripts/build_gdpr_cases.py --stage all` (fetch → select → decisions → write). Every step is cached.

## How they were made

1. **Source.** The CMS GDPR Enforcement Tracker (enforcementtracker.com), which lists 3,446 fines from 2018 to 2026. Its robots.txt allows crawling. The detail pages were fetched at one request per second.
2. **Tier** = the number of distinct GDPR articles the authority cited about the controller's conduct. The articles on the authority's powers and the fine itself (58, 83, 84) are not counted.
   - easy: 1 article
   - medium: 2–3
   - hard: 4 or more
3. **Selection.** 10 per tier at selection time, spread across the tracker's violation types and 11 countries. No controller appears twice, and at most 3 cases come from one country per tier. Two fines were excluded by hand:
   - ETid-2614: its summary contains no conduct, only "did not comply with an earlier order";
   - ETid-1706: its only source is a press release about six anonymous decisions.
4. **Original decisions.** Each case's decision was downloaded from the authority's site, or from the Internet Archive when that site failed: 19 from the authorities, 11 from archive.org. Most are full decisions in the authority's language; five are official press releases and one is a news report. Text is in `raw/decisions/`.
5. **Fact sheet.** Claude listed each case's facts from the decision as short English statements. Each statement is labelled with where it comes from (background, the controller's conduct, the controller's or the complainant's statements, the authority's requests and the replies, *assessment*, or *sanction*) and backed by a verbatim quote from the decision. A deterministic filter then drops:
   - every fact labelled assessment or sanction;
   - every fact that fails the leak check;
   - every fact whose quote cannot be found in the decision text.

   The fact sheets, including what was dropped and why, are in `raw/factsheets/`.
6. **Writing.** Claude wrote each case's Facts **from the filtered fact sheet only**. It never saw the decision, so it could not repeat the authority's assessment. It followed the style and length of the US cases: named parties, dates, numbers, the order of events, and the controller's own explanations and defences. The leak and length checks ran on the result, and an audit then compared every sentence with the fact sheet.
6a. **Remaining audit flags.** 2 cases carry one:
   - GE5 mentions an earlier warning from the authority, which is part of the case history;
   - GM10 reports the complainant's own claim that the conduct was unlawful.

   An earlier, summary-only version of the cases is kept in `raw/v1_summary_based/` for reference.
7. **Article count corrected.** The first article parser split the tracker's article list at every comma, so an item such as "Art. 32 (1), (2) GDPR" was lost, and so was the tracker's typo "GPDR". This affected 719 of the 3,446 fines. After the fix, six cases gained articles in `ground_truth.json`. Two of them changed tier and were renamed, keeping their facts:
   - GE3 → **GM11** (Mermaids: Art. 5 and 32)
   - GE9 → **GH11** (DPD Polska: Art. 5, 24, 29 and 32)

   The set is now 8 easy, 11 medium and 11 hard. Each renamed entry keeps its old ID in `previous_case_id`. Selection ran with the old parser, so `--stage select` would now choose a different set. Don't rerun it unless you mean to rebuild the cases.

## How to use them for verification

- **Every case is a violation.** The tracker lists fines only. So "did the teacher conclude non-compliant?" is too easy a test on its own. The informative checks are:
  - whether the teacher's rules name **the same GDPR articles** the authority cited (precision and recall at the article level);
  - whether its conclusion identifies **the same kind of violation**.
- **Running the teacher:** `scripts/run_gdpr_teacher.py`. It uses `configs/prompts/teacher_firaco_gdpr.txt`, which is the US prompt with only the law changed. The FIRACO instructions, the JSON schema and the allowed values are word for word the same; diff the two files to see this. Each case gets a law packet, as the US cases get `data/statutes/`: the GDPR (Articles 1–99, from the Official Journal) followed by the data protection law of the case's country. There are 12 national laws, built by `scripts/build_gdpr_law_packets.py`; sources, languages and versions are in `data/statutes_gdpr/PROVENANCE.md`. The operative date is each case's decision date. The scoring also checks the graphs' citations against the packet: every GDPR article, paragraph and point, and every cited provision of the national act, must exist. Graphs and the scored comparison go to `data/outputs/gdpr/`, which is not tracked; a snapshot is in `results/gdpr/`. The first run, which had the GDPR text but no national law, is kept in `data/outputs/gdpr/v1_gdpr_text_only/`.
- **Checking against the full decisions:** `scripts/check_gdpr_against_decisions.py` reads each case's full source document, scoped to that case's company, and sorts every provision it names: violated, not violated, discussed, or only mentioned. Each finding carries a verbatim quote that was checked against the document. The findings are in `raw/decision_findings/`. The authority's violations are then the tracker's articles plus any the document itself says were violated, and the teacher's violations are compared against them in `data/outputs/gdpr/decision_check.md`. Seven sources are summaries (press releases or newsletters), not full decisions, so "not in the decision" is weaker evidence for those cases.
- **Length is close to the US cases.** Medians are 389 / 469 / 509 words for easy / medium / hard, against roughly 345 / 403 / 619 for the US set. Three cases whose only source is a short press release are shorter (144–212 words). Nothing was padded.
