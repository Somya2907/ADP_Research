# Results for Prof. Philipp

The completed T4 checklist run compares 15 test cases against their own baseline. Mean L-GED fell **133.63 → 115.17**, a reduction of **18.47 points (13.8%)**; **15/15 cases improved**. The paired case-bootstrap interval is **14.2–22.6 points** and the paired Wilcoxon p value is **0.0007**.

Teacher Rules/Obligations recovered rose **17.8% → 40.2%** (+22.4 percentage points). **40.2% is recovery, not a 40% L-GED reduction.** Student weights were unchanged; feedback was supplied in the prompt.

The earlier system retrieved three advice patches with BM25. The checklist system retrieves up to ten training-derived items with meaning similarity plus training support and formats them as applicable required graph elements. The full systems differ in retrieval, wording, and quantity, so their difference cannot be attributed to BM25 alone.

The equal-k offline retrieval comparison uses k=10: BM25 useful-item precision **33%**, combined ranker **52%**. These are retrieval measurements, separate from student graph-quality results. The T4 generation result above is not a matched BM25-versus-checklist generation experiment.

Three irrelevant notes produced only a **1.3-point** mean reduction (p=0.66). The control was not matched for item count or length. Test L-GED by round was **133.63 → 115.17 → 122.27 → 118.43**: round 1 remained best.

The similarity audit finds that all test jurisdiction combinations occur in training. It normalizes **829/833** teacher Rule/Obligation citations; unresolved entries remain unknown. Its distance–benefit associations are exploratory and sensitive to the factual representation. There is no completed test on substantially distant fresh cases.

Interpretation: better structural agreement and teacher-element coverage on this benchmark. The teacher references have known citation/source problems and await expert validation. L-GED excludes citation disagreements; the historical store audit also found one conflicting source pair and shortened training-party names in three test prompts. Six test cases informed method development. These facts motivate the requested human validation and fresh-case study.

Sources: [T4 results](../../results/loop/checklist_t4/LOOP_RESULTS.md), [retrieval comparison](../../results/c1/RETRIEVAL.md), [similarity audit](SIMILARITY_AND_ROBUSTNESS.md), [patch audit](../prof_krishnan_questions/A_PATCH_CHARACTERIZATION.md). No A100 results are included.
