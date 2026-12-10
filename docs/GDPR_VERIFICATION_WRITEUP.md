# Verifying FIRACO graphs against real GDPR decisions

10 December 2026

## Summary

The teacher's FIRACO graphs agree closely with what data protection authorities actually decided. We tested them on 30 real GDPR fines, scoring the conclusions, every citation and every violation against each authority's own decision.

- **Citations are real.** All 447 GDPR article, paragraph and point references, and all 68 national-law provisions the teacher cited, exist in the law it was given.
- **It finds the authority's violations.** It caught 85 of the 96 GDPR violations the authorities found (89%), and 93% in the 23 cases with a full decision text.
- **It rarely contradicts an authority.** Of the 196 provisions it called violated, 3 go against what the authority decided.
- **It over-reports.** About half of its violations are provisions the authority never ruled on, mostly the broad Articles 5, 24 and 25.

The reasoning was not changed for this test: the teacher used the same FIRACO prompt and graph schema as on the US cases, with only the law swapped.

## Setup

The test gives the teacher real cases whose outcome is known, then compares its graphs with that outcome.

**Cases.** 30 GDPR fines from the CMS Enforcement Tracker, from 11 EU countries and the UK, decided between 2019 and 2026. Difficulty is set by how many GDPR articles the authority cited: 8 easy (1 article), 11 medium (2–3) and 11 hard (4 or more).

- **Source of the facts.** Each case's facts come from the authority's original decision: 23 full decisions and 7 press releases or newsletters. They are written in the same style and length as the US cases.
- **Outcome kept out.** Claude first listed each decision's facts, each with a verbatim quote that was checked against the text. A filter then dropped the authority's assessment, everything about the sanction, and wording that judges the conduct, and the case was written from what remained. The outcome is stored separately and never shown to the model.

**Teacher.** Claude Opus 4.6, with the same FIRACO instructions, JSON graph schema and settings as the US runs. Only these lines of the prompt changed:

- the attorney's field (EU data protection instead of US AI law);
- the analysis date, set to each case's decision date;
- the jurisdiction anchors (where the controller is established, where the data subjects are);
- the example citation ("GDPR Art. 6(1)").

**Law packet.** As the US prompts carry the US statutes, each GDPR prompt carries the GDPR (Articles 1–99, from the Official Journal) and that country's data protection law. There are 12 national laws. Each is the regulator's or government's English translation where one is published, otherwise the official text in the original language (Italy, Spain, Poland, France).

## Results

The graphs were scored on four things: the conclusion, whether the citations exist, how many of the authority's violations they catch, and what their extra violations are.

**Conclusion.** All 30 graphs conclude non-compliant, and all 30 authorities fined. Every case is a fine, so this alone does not discriminate.

**Citations.** 447 of 447 GDPR references and 68 of 68 national provisions exist in the packet. Another 18 rules cite sources outside the packet, such as EDPB guidelines or CJEU judgments, and were not checked.

**The authority's violations.** These are the tracker's articles plus any further provision the decision text says was infringed. An LLM pass over each full decision found 4 such provisions, all of which the teacher had caught.

| Cases | Authority's violations | Caught by the teacher | Missed |
|---|--:|--:|--:|
| All 30 | 96 | 85 (89%) | 11 |
| 23 with a full decision | 68 | 63 (93%) | 5 |
| 7 with a press release only | 28 | 22 (79%) | 6 |

The misses are mostly Articles 12, 28, 6 and 24, two each. Against the tracker's articles alone, recall is 100% on easy cases, 96% on medium and 83% on hard. Of the 5 national-law violations the authorities found, the teacher caught 3: Italy Art. 130 twice and France Art. 82.

**The teacher's own violations.** At article level, the teacher called 196 provisions violated. Each one the authority's list left out was put to its decision document by the same model, without the teacher's reasoning, and the answers were then checked by hand.

| What the authority decided | Provisions |
|---|--:|
| Violated, and on the authority's list | 88 |
| Violated, stated in the decision but left off the fine and the tracker | 6 |
| Not violated: contradicts the teacher | 3 |
| Not ruled on: silent, background mention, or discussed without a finding | 99 |

The 99 unruled provisions are the main gap. Articles 5 (12 times), 24 (10) and 25 (9) lead them. An authority decides only what the complaint and its investigation raise, so these can be neither confirmed nor ruled out from the documents.

**Effect of the national law.** Against a first run with the GDPR text alone, adding the national laws moved tracker recall from 86% to 88% and precision from 43% to 49%. The teacher now cites all three national provisions the authorities relied on, against one before.

## Where the teacher contradicts the authority

In three cases the teacher called a provision violated that the authority's decision rejects. Each is a judgement call, not a misread of the law's text.

| Case | Teacher | Authority |
|---|---|---|
| GH2, Google (Belgium, 2020) | Art. 9 violated: search results labelling the complainant with a party reveal his political opinions | Rejected: a political label "ne révèle pas à lui seul et automatiquement une « opinion » politique" (does not by itself reveal a political opinion), and Google's listing does not either (paras 112–114) |
| GH1, Skellefteå school board (Sweden, 2019) | Art. 6 violated: no valid legal basis for facial-recognition attendance | Recording attendance is a task in the public interest under Art. 6(1)(e). The violations were Art. 5(1)(c), 9, 35 and 36: disproportionate, with no Art. 9 exception. |
| GM7, Region of Tuscany (Italy, 2022) | Art. 28 violated: the processor's failures, including an unauthorised sub-processor | The Region had regulated the processor under Art. 28 by contract. It held the Region responsible under Art. 5(2) and 24 instead, which the teacher also found. |

In the other direction, 6 of the teacher's extra violations turn out to be stated in the decision itself. The clearest is GE10, the Italian ministry: the decision states breaches of GDPR Art. 5 and 9 and Italian Code Art. 2-ter and 2-septies "imputabili al titolare" (attributable to the controller), though the fine and the tracker list only Art. 28(3).

## Caveats

The result supports the graphs' accuracy on what the authorities decided. It does not test cases where the right answer is "compliant".

- **Every case is a fine.** The tracker lists only fines, so the test cannot catch a graph that wrongly concludes non-compliant. Scoring at article level is what makes it informative.
- **Authorities rule narrowly.** A provision the authority never ruled on is not shown to be wrong. The precision figure is a floor, not an error rate.
- **Seven summaries.** For 7 cases the only source is a press release or newsletter, so their facts are thinner and "not in the decision" is weaker evidence.
- **Same model in the checks.** Claude Opus 4.6 wrote the fact sheets, read the decisions and answered the extras check, and it is also the teacher. Every finding carries a verbatim quote checked against the document, and the contradictions and stated violations were checked by hand. The 99 unruled provisions were not reviewed by a person.
- **Law versions.** National laws are the current published texts, except the UK, which is as in force on its decision date. The Czech and Belgian translations date from 2019 and 2018.
- **One quirk.** In several Spanish cases the teacher marks LOPDGDD Art. 72–73 as violated. Those articles only classify how serious an infringement is, for the fine.
- **One run.** One model, temperature 0, one pass per case.

## Next steps

The most useful addition is a set of cases where the authority found no violation, so that the conclusion itself is tested.

1. **Compliant cases.** Add decisions that dismiss a complaint or find no infringement, such as Spanish archival resolutions or Italian dismissals, to measure false "non-compliant" conclusions.
2. **Expert review of the extras.** Have someone with GDPR expertise judge a sample of the 99 unruled violations as justified or over-reach. That settles whether the low precision is a real weakness.
3. **Obligations.** Score the graphs' remedies against the corrective orders in each decision. The tracker does not record those orders, so they would be extracted from the decision texts.
4. **Students.** Run Llama-3.2-3B, with and without the checklist, on these cases to see whether the checklist method carries over to a new area of law.

## Files

| What | Where |
|---|---|
| The 30 cases, outcomes kept separately | `data/gdpr_cases/` (outcomes in `ground_truth.json`) |
| GDPR teacher prompt | `configs/prompts/teacher_firaco_gdpr.txt` |
| Law packets and their sources | `data/statutes_gdpr/`, `PROVENANCE.md` |
| Teacher graphs and article scoring | `results/gdpr/graphs/`, `results/gdpr/verification.md` |
| Check against the full decisions | `results/gdpr/decision_check.md` |
| Hand check of the extras | `results/gdpr/decision_check_hand_review.md` |
| First run, GDPR text only | `results/gdpr/v1_gdpr_text_only/` |
