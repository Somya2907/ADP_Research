# Speaker notes · 15-minute review

Aim for approximately 11 minutes of slides, 3 minutes of graph exploration, and 1 minute to agree next steps. Appendix slides are optional.

## 1. Can teacher feedback transfer legal reasoning?

Our question is whether a weaker model can use reasoning elements extracted from a stronger teacher to improve on other legal cases. This is prompt-based transfer: we do not update weights. Today I will show the checklist mechanism, the completed T4 evidence, and the open questions that need expert judgment. The main result is structural agreement with the teacher, not independently established legal correctness.

Source: T4 checklist experiment · research references await expert validation

## 2. Study setup: what each model sees

The teacher is Claude Opus 4.6 and the student is Llama-3.2-3B-Instruct on a Colab T4. Each case is a synthetic scenario evaluated as of April 2026. We split 30 cases into 15 training and 15 test, five of each difficulty in each split. In this experiment the teacher receives a law packet, while the baseline student does not. The checklist transfers selected teacher elements. Six test cases informed development; they are visibly flagged. The separate A100 experiment is outside today’s presentation.

Source: T4 checklist experiment · research references await expert validation

## 3. FIRACO makes the comparison inspectable

FIRACO represents Facts, Issues, Rules, Applications, Conclusions and Obligations as connected nodes. Applications explain how a rule relates to facts and an issue. The scorer aligns graph elements and computes weighted discrepancies. Unmatched student content is a candidate for review, not automatically a false legal claim. L-GED excludes citation disagreements, so we need separate citation and human validation. The 40.2 percent number later is recovery of teacher Rules and Obligations, not graph distance reduction.

Source: T4 checklist experiment · research references await expert validation

## 4. Build reminders from training-case gaps

Both models analyze each training case. The teacher gets the law packet. Code aligns the graphs, computes L-GED and identifies detailed discrepancies. Only missing teacher Rules and Obligations supply current checklist items. The code excludes citations flagged as fabricated and labels containing supplied party names, then groups items by node type and normalized statute section set. This is exact grouping, not LLM clustering. The T4 round-1 store has 219 source items in 49 clusters. Student-only nodes and bad connections do not directly generate checklist items.

Source: T4 checklist experiment · research references await expert validation

Diagram: widescreen export of the approved draw.io MCP source. Click the panel to open its editable diagram. Source file: docs/figures/CHECKLIST_ARCHITECTURE_SLIDES.drawio.

## 5. Use reminders on a separate test case

For a test case, code filters the frozen store to relevant jurisdictions and ranks clusters using embedding similarity plus training support. It selects up to ten items and formats a conditional checklist requiring a Rule or Obligation and an Application when the case facts trigger it. The student creates a new graph. We compare both baseline and checklist outputs against the same test teacher reference. Test reference content does not create the store or select test reminders. Later rounds update the store from training results only.

Source: T4 checklist experiment · research references await expert validation

Diagram: widescreen export of the approved draw.io MCP source. Click the panel to open its editable diagram. Source file: docs/figures/CHECKLIST_ARCHITECTURE_SLIDES.drawio.

## 6. One real example: H1 → checklist → E2

The H1 teacher has a one-year bias-audit Rule missed by the baseline student. Rules from E1, H1, H3 and M6 normalize to the same section set, so the cluster has support four. H1’s wording is selected as the representative. E2 receives the resulting required Rule item in its saved checklist. The cluster includes statements with different details, so section-based grouping is a question for expert review. Open E2 in the live app to compare the reference with baseline and checklist graphs, inspect an Application, then inspect the item’s provenance. Show H7 only if time permits. Allocate roughly three minutes to this demonstration.

Source: T4 checklist experiment · research references await expert validation

## 7. BM25 advice and checklists differ in three ways

The earlier pipeline uses BM25 keyword matching, three advice patches, and can use an LLM to rewrite failed advice. Current checklist retrieval is deterministic code using embeddings and support, with ten required-element reminders formatted by code. Clustering is also code. These full methods change wording, retrieval and quantity together. The chart is a cleaner retrieval-only comparison at equal k=10 from a separate offline diagnostic: 33 percent useful-item precision for BM25, 52 percent for combined ranking. That diagnostic uses 222 items and 50 clusters and must not be confused with the T4 generation pool or a matched graph-generation experiment.

Source: Offline retrieval diagnostic: results/c1/RETRIEVAL.md · same pool within that comparison

## 8. T4 result: 13.8% less graph distance

On the same 15 test cases, mean L-GED changes from 133.63 to 115.17: a reduction of 18.47 points or 13.8 percent. All fifteen improve. The paired bootstrap interval for the reduction is 14.2 to 22.6 points, with Wilcoxon p rounded to 0.0007. Rule and Obligation recovery rises from 17.8 to 40.2 percent. That forty-percent number is coverage, not distance reduction. These metrics concern the current reference graphs and do not independently verify legal correctness.

Source: T4 checklist experiment · research references await expert validation

## 9. Controls and iteration: first round was best

The irrelevant-note control reduces mean L-GED by only 1.3 points and is not distinguishable from no effect in the reported paired test. It has three notes rather than ten and is not matched for length, so it does not isolate legal content alone. On repeated checklist updates the test curve worsens from 115.17 to 122.27 and then 118.43. Later training changes did not beat round one on this test set. Test curves were monitored, and six test cases had already been used in development, which limits confirmatory claims.

Source: T4 checklist experiment · research references await expert validation

## 10. How similar are the current cases?

We measured factual and question embeddings separately, alongside legal-regime and statutory-section overlap. For factual similarity we mask named organizations and products while preserving legal conditions, dates and actor roles; raw text is retained as a sensitivity check. We use overlapping windows so the hard cases are fully represented. Each test has a nearest-training factual cosine between approximately 0.79 and 0.89. These are not calibrated legal similarity scores. All fifteen test jurisdiction combinations are present in training. Base-section overlap can conceal different duties and exceptions.

Source: T4 checklist experiment · research references await expert validation

## 11. Distant-case performance remains an open question

The masked-facts similarity and observed benefit have a positive exploratory rank correlation, approximately 0.57, but the raw-facts correlation is only approximately 0.11. That sensitivity matters. Across fifteen cases and several related diagnostics, these correlations cannot establish a reliable performance predictor. A factually distant case may still use a familiar duty, while a similar case with a changed exception may need different reasoning. We therefore propose new expert-validated cases, rather than claiming the same gain on remote scenarios.

Source: T4 checklist experiment · research references await expert validation

## 12. Three decisions for Prof. Philipp

The requested decisions are: first, validate or correct the teacher references and agree how to judge acceptable alternative reasoning; second, define case distance using legally meaningful features rather than surface similarity alone; third, approve a fresh-case pilot with distant facts, changed exceptions and unseen duties. The full question sheet and review worksheet are provided separately. The public app can be revisited using the QR code. This presentation reports completed T4 results and a completed existing-case audit; the fresh-case pilot remains proposed.

Source: T4 checklist experiment · research references await expert validation

## 13. A1. Hyperparameters and feedback boundaries

The first-round ranking uses similarity plus 0.5 times normalized support. Later rounds add 0.25 times a priority derived from training uptake. We use k=10 checklist items, embedding alignment with threshold 0.55, and combined citation/text rule alignment. The offline useful-item criterion requires same kind, shared section and label similarity at least 0.5. The baseline and checklist student share decoding and backend. Current checklist mining uses missing teacher R/O only. Historical advice mining also handled citation misgrounding.

Source: T4 checklist experiment · research references await expert validation

## 14. A2. All 15 test cases improved

This table reproduces the published T4 baseline and first checklist-round scores. A positive reduction means a lower L-GED in round one. Development cases are E2, E8, M2, M9, H2 and H10. Cases are not independently sampled population observations; their common templates, laws and development history need to be considered in a publication claim.

Source: T4 checklist experiment · research references await expert validation

## 15. A3. What the primary metric does not establish

The teacher graphs are generated research references, not expert-validated gold standards. There are known citation and source problems, including a fabricated NYC section and limitations of the study-aid corpus. L-GED omits citation disagreement on matched rules. The patch audit found a conflicting source pair within a cluster and shortened training-party names in three test prompts. It did not find that conflicting pair shown together. These problems should inform review and future reruns. Human legal judgment must distinguish teacher errors, student errors, and acceptable alternative reasoning.

Source: T4 checklist experiment · research references await expert validation

## 16. A4. Similarity measures and uncertainty

These are exploratory Spearman correlations between each test case’s nearest-training measure or duty coverage and its graph-distance reduction. Bootstrap intervals use 2,000 case resamples, seed zero. Unadjusted p values are in the full report; several related metrics were examined. Unknown citations are represented as missing values, and an analysis-only parser handles common format variants. The experimental scorer and saved scores are not modified.

Source: T4 checklist experiment · research references await expert validation

## 17. A5. Proposed fresh-case pilot: not executed

Propose twelve expert-reviewed cases, three in each of four groups. Preserve the legal answer for paraphrases and distant-fact/same-duty cases. Deliberately change the appropriate answer for exception and unseen-duty cases. Freeze the training store. Compare no feedback with BM25 and combined retrieval, giving both retrieval arms identical checklist wording, k=10, model/backend and law context. Evaluate inapplicable added duties, citation quality and expert reasoning judgments alongside graph measures. This is a feasibility pilot before a larger confirmatory benchmark.

Source: T4 checklist experiment · research references await expert validation

## 18. A6. Offline graph-demo fallback

This screenshot shows a saved E2 checklist-student Application trace, not a newly generated answer or a verified legal conclusion. Node labels are shortened for readability; the full text and citations are in the app. Colors denote Facts, Issues, Rules, Applications, Conclusions and Obligations; the amber outline indicates a citation disagreement with the teacher. Use this image if the live demonstration is unavailable. The demo contains thirty cases and ninety graphs and makes no model calls. The source reports, questions, worksheet and reproducible builders accompany this deck.

Source: T4 checklist experiment · research references await expert validation
