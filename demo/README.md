# Public FIRACO review demo

Run from repository root:

```bash
.venv/bin/python -m streamlit run demo/streamlit_app.py
```

Deploy on Streamlit Community Cloud using repository `Somya2907/ADP_Research`, branch `presentation/philipp-review`, entrypoint `demo/streamlit_app.py`, and Python 3.13. The adjacent requirements file contains only viewer dependencies. No model secrets are required.

The public bundle contains 30 synthetic cases and 90 saved graphs from the T4 experiment. It makes no model calls. Teacher graphs are research references awaiting expert legal review. L-GED excludes citation disagreements. No A100 outputs are included.

Rebuild the bundle locally with `.venv/bin/python scripts/build_philipp_review_data.py`. This requires the research environment and cached embedding model, but deployment does not. Source and public-artifact hashes are recorded in `data/manifest.json`. The source graphs, scorer, and historical scores are unchanged.
