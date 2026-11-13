# Public FIRACO review demo

[Open the public demo](https://firaco-research.streamlit.app/?case=E2) · [Presentation and review package](../docs/philipp_review/README.md)

Run from repository root:

```bash
.venv/bin/python -m streamlit run demo/streamlit_app.py
```

Deploy on Streamlit Community Cloud using repository `Somya2907/ADP_Research`, branch `presentation/philipp-review`, entrypoint `demo/streamlit_app.py`, and Python 3.13. The adjacent requirements file contains only viewer dependencies. No model secrets are required.

The public bundle contains 30 synthetic cases and 90 saved graphs from the T4 experiment. It makes no model calls. Teacher graphs are research references awaiting expert legal review. L-GED excludes citation disagreements. No A100 outputs are included.

Rebuild the bundle locally with `.venv/bin/python scripts/build_philipp_review_data.py --bundle-only`. This works from the public snapshot without the ignored raw outputs. It requires the research environment and cached embedding model, but deployment does not. For an initial public-model download set `HF_HUB_OFFLINE=0 TRANSFORMERS_OFFLINE=0`. Source and public-artifact hashes, the model snapshot and library versions are recorded in `data/manifest.json`. The source graphs, scorer, and historical scores are unchanged.
