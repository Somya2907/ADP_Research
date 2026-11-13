# Prof. Philipp research review

Prepared for 12 November 2026. The presentation covers the completed T4 checklist experiment and an audit of the existing cases. The fresh-case robustness pilot is proposed; it has not been run.

## Open these first

- [PowerPoint: 12 main slides + 6 appendix slides](PROF_PHILIPP_REVIEW.pptx)
- [Matching presentation PDF](PROF_PHILIPP_REVIEW.pdf)
- [Public FIRACO graph demo](https://firaco-research.streamlit.app/?case=E2)
- [Speaker notes and demonstration script](SPEAKER_NOTES.md)

The deck is designed for approximately 11 minutes of slides, 3 minutes of graph exploration, and 1 minute to agree next steps. PowerPoint text and tables are editable. Slides 4–5 use high-resolution exports of the approved draw.io panels, adapted to widescreen; click either panel to open it in draw.io. Their shapes are editable in the included draw.io source. Chart figures and underlying data are supplied separately.

## Supporting documents

- Results summary: [PDF](RESULTS_SUMMARY.pdf) · [Markdown](RESULTS_SUMMARY.md)
- Questions for Prof. Philipp: [PDF](QUESTIONS_FOR_PROF_PHILIPP.pdf) · [Markdown](QUESTIONS_FOR_PROF_PHILIPP.md)
- [Expert-review worksheet](EXPERT_REVIEW_WORKSHEET.csv)
- [Similarity and robustness report](SIMILARITY_AND_ROBUSTNESS.md)
- [Per-case similarity data](case_similarity.csv) · [all-case pair data](case_pairs.csv)
- Architecture: [PDF](../figures/CHECKLIST_ARCHITECTURE.pdf) · [editable draw.io](../figures/CHECKLIST_ARCHITECTURE.drawio)
- [Editable widescreen draw.io panels used in slides 4–5](../figures/CHECKLIST_ARCHITECTURE_SLIDES.drawio)
- [Slide index](SLIDE_INDEX.md) · [verification record](QA.md)
- Offline demonstration images: [E2 app view](figures/demo_e2.png) · [focused reasoning trace](figures/demo_trace.png)

## Main findings

On the 15 T4 test cases, L-GED fell **133.63 → 115.17**, a reduction of **13.8%**. All 15 improved. Teacher Rule/Obligation recovery rose **17.8% → 40.2%**; 40.2% is not a reduction in L-GED. The separate equal-k offline retrieval diagnostic reports 33% useful-item precision for BM25 and 52% for similarity/support ranking.

The existing test cases use jurisdiction combinations found in training. Their nearest-training factual cosine similarities lie between approximately 0.79 and 0.89. The positive association with observed gain is sensitive to how names are handled. The audit does not establish the same improvement on substantially different cases or unseen duties.

Teacher references await expert legal validation. L-GED excludes citation disagreements, and six test cases informed method development. The separate A100 experiment is outside this review package.

## Three-minute graph walkthrough

1. Open E2. Read its question in **Case explorer**.
2. In **Graph comparison**, select the baseline and checklist stages. Open a focused Application trace, inspect its Rule/citation, and use the teacher comparison to locate missing elements. Node IDs are local to each graph; the displayed alignment supplies the correspondence.
3. Open **Checklist provenance**. Find the one-year audit reminder and inspect H1's wording, the four source cases, and support count.
4. Open **Similarity and results** to see E2's nearest training cases by different measures. If time permits, switch to H7 for the multi-jurisdiction example.

The app reads 30 cases and 90 saved graphs. Its public runtime uses precomputed scores and alignments and makes no model calls.

## Rebuild and deployment

The public app uses repository `Somya2907/ADP_Research`, branch `presentation/philipp-review`, entrypoint `demo/streamlit_app.py`, Python 3.13, and the adjacent lightweight requirements file. It requires no secrets.

From the repository root, in the research environment:

```bash
# Rebuild the audit from the public snapshot; original ignored outputs are unnecessary.
.venv/bin/python scripts/build_philipp_review_data.py --bundle-only
.venv/bin/python scripts/build_philipp_review_materials.py
.venv/bin/python scripts/build_philipp_review_deck.py --app-url https://firaco-research.streamlit.app
.venv/bin/python -m pytest -q tests/test_philipp_review.py
```

The audit needs the research dependencies and the cached BGE model. For the first public-model download, run the data builder with `HF_HUB_OFFLINE=0 TRANSFORMERS_OFFLINE=0`. The public manifest records the embedding snapshot, library versions, original input hashes and public-artifact hashes. Presentation build dependencies are listed in `build_requirements.txt`; the source charts are in `figures/`.

Research sources: [T4 results](../../results/loop/checklist_t4/LOOP_RESULTS.md), [equal-k retrieval diagnostic](../../results/c1/RETRIEVAL.md), [patch-content audit](../prof_krishnan_questions/A_PATCH_CHARACTERIZATION.md), [public data manifest](../../demo/data/manifest.json).
