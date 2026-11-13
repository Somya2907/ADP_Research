# A. What the patches contain, and whether they conflict

Draft for Prof. Krishnan and Prof. Philipp · 10 November 2026

**Finding:** The current checklist is generated from missed teacher Rules and Obligations, then selected and formatted by code. An audit of the saved first-round T4 store found **one clear conflict between two source items in the same cluster**. That conflicting pair was not shown together in the saved prompts. The audit also found **incorrect citation-to-rule matches in prompts** and **shortened training-party names in three test prompts**. These are separate problems from direct contradiction, but they matter when interpreting the results.

## How the current checklist is created: one rule from H1 to E2

1. **Find a training-case gap.** The stronger teacher LLM and weaker student LLM each produce a FIRACO graph for the same case. **Example:** In training case H1, the teacher's Rule `R2` says a bias audit must be no more than one year old before AEDT use. The unpatched H1 student wrote only a generic NYC compliance Rule, with no one-year audit Rule. Graph comparison therefore recorded the teacher Rule as missed.
2. **Make an item from that gap.** Code keeps missed **Rules** and **Obligations**, using the teacher's wording and citation. It rejects citations the index classifies as fabricated and labels containing a complete training-party name. **Example:** H1's `R2` becomes an item saying “Bias audit required no more than one year prior to use of AEDT,” citing `NYC LL 144 Section 20-871(a)(1); DCWP Section 5-301(a)`. That citation passes the filter, and the label contains no H1 party name. For a missed Obligation, the code instead uses the citation of its requiring Rule.
3. **Combine repeated gaps.** Items with the same node type and canonical statute sections become a **cluster**. **Example:** The audit-age Rules missed in E1, H1, H3, and M6 all map to `R|nyc:20-871+nyc:5-301`. This gives the cluster support from **four training cases**. Their weights are tied, so the shorter H1 wording is selected as the text to display.
4. **Choose and show items for another case.** Code first keeps clusters from the case's jurisdictions, then ranks them by similarity to the case facts and question plus training-case support. **Example:** Test case E2 concerns a NYC promotion tool last audited in March 2025 but scheduled for use in May 2026. The audit-age cluster is selected among E2's **top 10** and appears as item **3**: `A Rule node with citation "NYC LL 144 Section 20-871(a)(1); DCWP Section 5-301(a)" (nyc, binding): Bias audit required no more than one year prior to use of AEDT.` The shared header tells the student to check whether the facts trigger it and then write a Rule and Application. E2's saved answer contains a Rule with that wording and citation; this observation alone does not establish causation.
5. **Update from training results for the next round.** The first round uses the initial pool. Later rounds add newly missed training items, adjust priorities based on training-case uptake, and can swap a cluster's displayed wording. **Example:** After round 1, this audit-age cluster had been shown to **six training cases**. It matched a teacher target in all six, and the student recovered it in four. Its next-round priority became `2 × (4 ÷ 6) − 1 = +0.33`; the H1 wording stayed in place. E2 is a **test** case, so its answer was scored but did not update the pool.

The saved first-round T4 store contains **219 teacher-derived source items in 49 clusters**. These are not 219 independently written checklist prompts: each case receives up to 10 selected cluster representatives. The counts differ slightly from the separate Mac retrieval experiment because the two backends have different student answers. The teacher LLM supplies the original Rules and Obligations; code selects and formats the checklist without a separate LLM writer. [H1 teacher Rule](../review/firaco/H1_teacher.md) · [Implementation](../../src/lex_drl/checklist.py) · [First-round store](../../results/loop/checklist_t4/store_round_1.json) · [Next-round store](../../results/loop/checklist_t4/store_round_2.json) · [Loop update](../../src/lex_drl/checklist_loop.py)

## What an earlier patch and a current checklist item look like

| Earlier advice patches                                      | Current checklists                                                                                      |
| ----------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| Mined missed rules, obligations, and misgrounded citations. | Mine missed teacher **Rules and Obligations** from training cases.                                      |
| Gave general advice such as “apply this rule.”              | Explicitly ask for a **Rule or Obligation node** and an Application when the facts trigger it.          |
| Selected **3** patches using keyword matching.              | Select **10** items using jurisdiction, meaning similarity, and how often the gap appeared in training. |
| Could use an LLM to rewrite failing advice.                 | Code formats the checklist and updates its ranking or displayed wording from training results.          |

Both examples below concern the NYC bias-audit timing rule. They are copied from the saved outputs; the older patch and T4 checklist come from separate model runs.

| | Earlier advice patch: BM25 loop | Current checklist: E2, item 3 |
| --- | --- | --- |
| Source | Training-case graph discrepancy; one of **219** original round-1 patches | Missed training-case Rule placed in one of **49** first-round clusters |
| Selection | BM25 keywords, **3** patches per case | Jurisdiction, description similarity, and training-case support; **10** items per case |
| Text shown | “When a matter involves 20-871(a)(1), apply NYC LL 144 §20-871(a)(1); DCWP Rules §5-301(a) (nyc, binding): Bias audit required no more than one year prior to AEDT use; cannot use AEDT if more than one year since most recent audit.” Followed by: “Applies only in NYC; not triggered for matters outside it.” | `A Rule node with citation "NYC LL 144 Section 20-871(a)(1); DCWP Section 5-301(a)" (nyc, binding): Bias audit required no more than one year prior to use of AEDT.` The shared checklist header asks for an Application when the facts trigger an item. |

The earlier patch is advice about what to consider; the checklist explicitly names the graph element to write. The earlier method could also mine **misgrounded citations** and use an LLM to rewrite failing advice. The current checklist mines missed Rules and Obligations and formats them deterministically. [Earlier patch `p_3819875a6309`](../../results/loop/full/store_round_1.json) · [E2 checklist actually shown (local run artifact)](../../data/outputs/loop/checklist_t4/round_1/E2_notes.txt)

## What the consistency audit found

I enumerated the **219 underlying source items**, the **49 selected cluster representatives**, and the **30 first-round case checklists** saved on disk. I reviewed candidate inconsistencies against the official NYC law and final DCWP rules and the enrolled Texas bill. This is a targeted content audit, not a proof that every possible pair of statements is consistent.

### 1. A direct conflict inside a cluster

The `R|nyc:5-300` cluster contains both of these teacher-derived Rules:

- **H6, R4:** “Substantially assist or replace means relying solely on simplified output with no other factors considered.”
- **M6, R2:** “Substantially assist means: (i) rely solely on simplified output; (ii) simplified output weighted more than any other criterion; or (iii) simplified output overrules other factors.”

Read as complete definitions, the first excludes cases that the second includes. The [final DCWP rule, §5-300](https://www.nyc.gov/assets/dcas/downloads/pdf/cityrecord/2023/cityrecord-04-06-23.pdf) lists **three alternatives**. H6 states only the first and is too narrow. The two source items were merged because they cite the same section. The saved representative of this cluster was instead an independent-auditor Rule in round 1, so **this conflicting pair was not shown together in the first-round prompts**. This is a conflict **generated and stored during training**, with a plausible exposure path if representative wording changes.

### 2. Rules shown with the wrong NYC citation

The first-round representative of `R|nyc:20-874` says the law applies to employers or agencies using AEDTs for employment screening in NYC. It appeared in **6 of 15 test checklists**, including E2. The representative of `R|nyc:20-872+nyc:5-304` assigns the **candidate-notice duty** to §20-872 and appeared in **4 of 15**. In the [NYC Administrative Code, Subchapter 25](https://codelibrary.amlegal.com/codes/newyorkcity/latest/NYCadmin/0-0-0-135843), §20-871 contains the use and notice requirements, §20-872 concerns penalties, and §20-874 concerns construction. These examples are citation-to-proposition errors, **not** opposing checklist items. The current “fabricated citation” filter cannot catch them because the section numbers exist.


**Yes, the stored training items can contain conflicting definitions.** We found a concrete NYC example. We did **not** find that pair simultaneously injected in the first-round prompts. More immediate prompt-level issues are wrong citations and a Texas rule that omits a healthcare exception. Section-based grouping is useful for retrieval but does not guarantee that the grouped claims describe the same duty or agree. Prof. Philipp should review the flagged claims, and the filter and reference material should be corrected before treating the current checklist as legally validated.

The saved results remain a measurement against the original teacher graphs. Corrections to the teacher, the checklist pool, or the name filter would define a new experiment with its own baseline.
