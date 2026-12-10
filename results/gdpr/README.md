# GDPR verification results (snapshot)

A copy of the GDPR outputs, kept here because `data/outputs/` is not tracked. The write-up is `docs/GDPR_VERIFICATION_WRITEUP.md`.

| File | What it holds |
|---|---|
| `graphs/` | The teacher's FIRACO graph for each of the 30 cases (law packet: the GDPR plus the country's data protection law) |
| `verification.md`, `.json` | Conclusions, citation check, and articles against the tracker (`scripts/run_gdpr_teacher.py`) |
| `decision_check.md`, `.json` | The teacher's violations against the full decision texts (`scripts/check_gdpr_against_decisions.py`) |
| `decision_check_hand_review.md` | Hand check of the teacher's extra violations |
| `v1_gdpr_text_only/` | The first run, with the GDPR text and no national law |

The scripts write to `data/outputs/gdpr/`. To refresh this snapshot after a new run, copy the files above again.
