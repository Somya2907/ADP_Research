# Existing-case similarity and robustness audit

T4 checklist experiment · 30 synthetic cases · 15 training and 15 test cases. No new model generations were performed.

## What the current benchmark shows

All 15 test cases use jurisdiction combinations already seen in training. The nearest-training factual cosine similarities range from 0.788 to 0.887. These are scores from this embedding model, not a calibrated legal-distance scale. The benchmark does not establish performance on genuinely remote cases or new legal regimes.

## Measures and reproducibility

- Facts: BAAI/bge-small-en-v1.5 embeddings with metadata-listed entity names masked. Raw-text embeddings are reported as a sensitivity check.
- Questions: separately embedded after removing the repeated FIRACO output instruction.
- Full-document embeddings: 384-token windows with a 320-token stride, mean pooled and normalized. Long hard cases are not silently truncated.
- Legal regimes: Jaccard overlap of jurisdiction sets. Sections: Jaccard overlap after analysis-only citation normalization; subsection strings are retained in the citation audit, but section overlap is at base-section level.
- Store duty coverage: at most one teacher Rule/Obligation matched per frozen cluster, with matching kind, overlapping normalized sections, and label cosine ≥ 0.5. This uses reference graphs retrospectively, never to choose test reminders.
- Citations: support §, Section, s20-871, and bare section numbers. Explicitly flagged fabricated references are excluded from legal-overlap analysis. Unresolved citations remain unknown, not zero overlap. Unverified citations are not certified as legally correct.
- Source and artifact hashes are recorded in the public manifest. Rebuild with `scripts/build_philipp_review_data.py`. The experiment scorer, checklist pool, and published case scores are unchanged.

## Nearest training case and observed change

| Test | Nearest facts case | Facts cosine | Nearest section overlap | Store duty coverage | L-GED reduction | Development case |
|---|---|---:|---:|---:|---:|---|
| E2 | H1 | 0.845 | 0.714 | 90.5% | 9.5 | Yes |
| E7 | E3 | 0.860 | 0.846 | 100.0% | 19.5 | No |
| E8 | H1 | 0.853 | 0.778 | 90.0% | 28.5 | Yes |
| E9 | M4 | 0.827 | 0.750 | 30.4% | 30.0 | No |
| E10 | M3 | 0.788 | 0.444 | 35.3% | 5.0 | No |
| H2 | M1 | 0.887 | 1.000 | 36.7% | 26.0 | Yes |
| H7 | H1 | 0.840 | 0.750 | 60.5% | 4.0 | No |
| H8 | E4 | 0.875 | 0.889 | 65.0% | 23.5 | No |
| H9 | M1 | 0.811 | 1.000 | 39.3% | 8.0 | No |
| H10 | H1 | 0.815 | 0.800 | 42.4% | 19.0 | Yes |
| M2 | H1 | 0.856 | 1.000 | 35.7% | 20.0 | Yes |
| M7 | H1 | 0.857 | 1.000 | 33.3% | 29.0 | No |
| M8 | E5 | 0.855 | 1.000 | 42.3% | 20.5 | No |
| M9 | H1 | 0.847 | 0.727 | 90.5% | 23.5 | Yes |
| M10 | H1 | 0.794 | 0.667 | 61.1% | 11.0 | No |

## Exploratory associations

| Measure | Spearman rho | Bootstrap 95% interval | Unadjusted p |
|---|---:|---|---:|
| facts | 0.568 | 0.060 to 0.857 | 0.027 |
| facts_raw | 0.111 | -0.487 to 0.699 | 0.694 |
| questions | 0.023 | -0.492 to 0.540 | 0.934 |
| sections | 0.361 | -0.224 to 0.777 | 0.187 |
| duty_coverage | -0.210 | -0.727 to 0.445 | 0.452 |

The masked-facts association is positive, but the raw-facts sensitivity check is much weaker. Question similarity and statutory overlap do not establish dependable prediction here. These are exploratory correlations across only 15 observations, with five related measures and no multiple-testing adjustment. Larger gains may reflect other case properties or baseline gaps; this is not evidence that similarity causes improvement.

The three factual-similarity groups contain five cases each and are relative to this benchmark. Their mean reductions are 14.6, 17.2, 23.6. They are not validated near/far legal categories.

## What if a new case is very different?

The result is unknown. Different facts may still activate a familiar duty, allowing a useful reminder to transfer. A duty absent from the training store cannot be supplied by that store, and irrelevant reminders may add incorrect elements. The present evidence does not promise the same reduction on distant cases.

## Proposed fresh-case pilot — not executed

Have Prof. Philipp validate 12 cases: three paraphrases preserving duties, three substantially different fact patterns testing familiar duties, three changed-trigger/exception cases where some reminders should not apply, and three cases requiring duties absent from the store.

Freeze the store before evaluation. Compare no checklist, BM25-selected checklist, and similarity/support-selected checklist. Both retrieval arms use k=10, identical checklist wording, the same model/backend and law context. Generate a teacher reference and all three student conditions under a fixed protocol; keep expert review separate from automated scores. Report L-GED, Rule/Obligation recovery, added inapplicable duties, citation quality, and expert reasoning judgments. This 12-case study is a pilot, not a paper-sized confirmatory benchmark.
